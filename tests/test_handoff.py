"""Tests for hardened hand-off layer instrumentation.

Covers three new reconciliation failure modes:
- HANDOFF_COUNT_MISMATCH : fewer results landed in LIMS than the run produced
                           (run_level_findings)
- HANDOFF_DUPLICATE      : the same lims_id landed in LIMS/bio more than once
                           (run_level_findings)
- LIMS_ORPHAN            : a LIMS/bio record whose id does not match any
                           expected sample (run_level_findings)

Run-level findings live in report.run_level_findings (additive) so that
existing code iterating report.findings by sample_id is not broken.
All existing tests (test_diagnostician.py) must keep passing.
"""

from __future__ import annotations

import json
from pathlib import Path

from cellforge.assay import AssaySpec
from cellforge.catalog import default_cell_instruments
from cellforge.diagnostician import diagnose
from cellforge.pipeline import BreakSpec, LogEvent, run_cell
from cellforge.repair import design_cell

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "assay_pcr_prep.json"


def _model():
    spec = AssaySpec.from_dict(json.loads(FIXTURE.read_text()))
    result = design_cell(spec, default_cell_instruments())
    assert result.feasible
    return result.model


# ---------------------------------------------------------------------------
# 1. Count mismatch: silent drop reduces LIMS count below robot count
# ---------------------------------------------------------------------------

def test_count_mismatch_on_silent_drop():
    """A silent-drop should trigger both HANDOFF_SILENT_DROP (per-sample) and
    HANDOFF_COUNT_MISMATCH (run-level), and the reconciliation dict must show
    the three counts correctly."""
    model = _model()
    events = run_cell(model, BreakSpec(kind="silent_drop", sample_id="S003"))
    report = diagnose(events, model)

    # Per-sample finding still fires in report.findings.
    sample_codes = [f.code for f in report.findings]
    assert "HANDOFF_SILENT_DROP" in sample_codes

    # Run-level count mismatch is detected in run_level_findings.
    run_codes = [f.code for f in report.run_level_findings]
    assert "HANDOFF_COUNT_MISMATCH" in run_codes

    mismatch = next(f for f in report.run_level_findings if f.code == "HANDOFF_COUNT_MISMATCH")
    assert mismatch.detail["expected"] == 4       # 4 samples in the assay
    assert mismatch.detail["lims_received"] == 3  # S003 silently dropped

    # reconciliation dict is present on the report.
    rec = report.reconciliation
    assert rec is not None
    assert rec["expected_count"] == 4
    assert rec["lims_count"] == 3
    assert rec["bio_count"] <= rec["lims_count"]   # bio can only be ≤ lims


def test_clean_run_has_no_count_mismatch():
    """A clean run must not produce a HANDOFF_COUNT_MISMATCH finding, and
    reconciliation counts must all agree."""
    model = _model()
    events = run_cell(model)
    report = diagnose(events, model)

    run_codes = [f.code for f in report.run_level_findings]
    assert "HANDOFF_COUNT_MISMATCH" not in run_codes

    rec = report.reconciliation
    assert rec["expected_count"] == rec["lims_count"] == rec["bio_count"]


# ---------------------------------------------------------------------------
# 2. Orphan detection: wrong_id creates a record under an unexpected id
# ---------------------------------------------------------------------------

def test_orphan_flagged_for_wrong_id():
    """When a sample lands under the wrong id, the orphan id (S020) that has
    no corresponding expected sample must be flagged as LIMS_ORPHAN in
    run_level_findings, in addition to the per-sample HANDOFF_WRONG_ID finding."""
    model = _model()
    events = run_cell(model, BreakSpec(kind="wrong_id", sample_id="S002", wrong_id="S020"))
    report = diagnose(events, model)

    sample_codes = [f.code for f in report.findings]
    assert "HANDOFF_WRONG_ID" in sample_codes

    run_codes = [f.code for f in report.run_level_findings]
    assert "LIMS_ORPHAN" in run_codes

    orphan = next(f for f in report.run_level_findings if f.code == "LIMS_ORPHAN")
    assert orphan.detail["orphan_id"] == "S020"
    # LIMS_ORPHAN is a CONFIG failure (mirrors HANDOFF_WRONG_ID).
    from cellforge.diagnostics import FailureClass
    assert orphan.failure_class == FailureClass.CONFIG


def test_no_orphan_on_clean_run():
    """A clean run must not produce any LIMS_ORPHAN findings."""
    model = _model()
    events = run_cell(model)
    report = diagnose(events, model)
    run_codes = [f.code for f in report.run_level_findings]
    assert "LIMS_ORPHAN" not in run_codes


# ---------------------------------------------------------------------------
# 3. Duplicate detection
# ---------------------------------------------------------------------------

def test_duplicate_via_break_spec():
    """BreakSpec(kind='duplicate', sample_id=...) causes a sample result to
    land twice under the same lims_id, which must be detected as
    HANDOFF_DUPLICATE in run_level_findings."""
    model = _model()
    events = run_cell(model, BreakSpec(kind="duplicate", sample_id="S001"))
    report = diagnose(events, model)

    run_codes = [f.code for f in report.run_level_findings]
    assert "HANDOFF_DUPLICATE" in run_codes

    dup = next(f for f in report.run_level_findings if f.code == "HANDOFF_DUPLICATE")
    assert dup.detail["lims_id"] == "S001"
    assert dup.detail["count"] == 2


def test_duplicate_via_synthetic_events():
    """Duplicate detection also works when events are injected directly,
    without going through run_cell — the diagnostician must not depend on
    a specific pipeline code path."""
    model = _model()
    # Obtain a clean baseline event stream.
    base_events = run_cell(model)
    # Find the BIO_RECEIVED event for S002 and duplicate it.
    s002_bio = next(e for e in base_events if e.code == "BIO_RECEIVED" and e.lims_id == "S002")
    # Add a second arrival slightly later.
    duplicate_event = LogEvent(
        ts=s002_bio.ts + 0.5,
        layer="bioinformatics",
        source="bioinformatics",
        level="info",
        code="BIO_RECEIVED",
        message="bioinformatics ingested S002 (duplicate)",
        sample_id="S002",
        lims_id="S002",
    )
    events_with_dup = base_events + [duplicate_event]
    report = diagnose(events_with_dup, model)

    run_codes = [f.code for f in report.run_level_findings]
    assert "HANDOFF_DUPLICATE" in run_codes
    dup = next(f for f in report.run_level_findings if f.code == "HANDOFF_DUPLICATE")
    assert dup.detail["lims_id"] == "S002"
    assert dup.detail["count"] == 2


def test_no_duplicate_on_clean_run():
    """A clean run must not produce any HANDOFF_DUPLICATE findings."""
    model = _model()
    events = run_cell(model)
    report = diagnose(events, model)
    run_codes = [f.code for f in report.run_level_findings]
    assert "HANDOFF_DUPLICATE" not in run_codes


# ---------------------------------------------------------------------------
# 4. reconciliation dict structure
# ---------------------------------------------------------------------------

def test_reconciliation_dict_keys_always_present():
    """The reconciliation dict must always be present (not None) and carry
    the three mandatory keys, even on a perfectly healthy run."""
    model = _model()
    events = run_cell(model)
    report = diagnose(events, model)

    rec = report.reconciliation
    assert rec is not None
    for key in ("expected_count", "lims_count", "bio_count"):
        assert key in rec, f"missing key: {key}"


# ---------------------------------------------------------------------------
# 5. healthy flag accounts for run-level findings
# ---------------------------------------------------------------------------

def test_healthy_false_when_run_level_error_exists():
    """report.healthy must be False when run_level_findings contains an error,
    even if per-sample findings are empty."""
    model = _model()
    # A duplicate break: all samples reach bioinformatics (so findings is empty)
    # but a run-level HANDOFF_DUPLICATE is raised.
    events = run_cell(model, BreakSpec(kind="duplicate", sample_id="S001"))
    report = diagnose(events, model)

    # All samples still reach bioinformatics, so per-sample findings are empty.
    assert all(t.bioinformatics_ok for t in report.traces)
    assert not report.findings

    # But the run-level duplicate makes the run unhealthy.
    assert not report.healthy
