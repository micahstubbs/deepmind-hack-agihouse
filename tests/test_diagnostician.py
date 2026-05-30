"""Tests for the run pipeline and the Diagnostician."""

import json
from pathlib import Path

from cellforge.assay import AssaySpec
from cellforge.catalog import default_cell_instruments
from cellforge.diagnostician import diagnose
from cellforge.pipeline import BreakSpec, run_cell
from cellforge.repair import design_cell

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "assay_pcr_prep.json"


def _model():
    spec = AssaySpec.from_dict(json.loads(FIXTURE.read_text()))
    result = design_cell(spec, default_cell_instruments())
    assert result.feasible
    return result.model


def test_clean_run_reconciles_all_samples():
    model = _model()
    events = run_cell(model)
    report = diagnose(events, model)
    assert report.healthy
    assert all(t.bioinformatics_ok for t in report.traces)
    assert "cleanly" in report.summary


def test_silent_drop_is_localized_to_handoff():
    model = _model()
    events = run_cell(model, BreakSpec(kind="silent_drop", sample_id="S003"))
    report = diagnose(events, model)
    assert not report.healthy
    finding = next(f for f in report.findings if f.detail.get("sample_id") == "S003")
    assert finding.code == "HANDOFF_SILENT_DROP"
    assert finding.detail["layer"] == "handoff"
    # The robot layer is exonerated: S003 ran fine on the cell.
    s003 = next(t for t in report.traces if t.sample_id == "S003")
    assert s003.cell_ok and not s003.handoff_ok


def test_wrong_id_is_localized_and_names_the_bad_id():
    model = _model()
    events = run_cell(model, BreakSpec(kind="wrong_id", sample_id="S002", wrong_id="S020"))
    report = diagnose(events, model)
    finding = next(f for f in report.findings if f.detail.get("sample_id") == "S002")
    assert finding.code == "HANDOFF_WRONG_ID"
    assert finding.detail["landed_as"] == "S020"


def test_lims_reject_is_localized_to_lims():
    model = _model()
    events = run_cell(model, BreakSpec(kind="lims_reject", sample_id="S001"))
    report = diagnose(events, model)
    finding = next(f for f in report.findings if f.detail.get("sample_id") == "S001")
    assert finding.code == "LIMS_REJECT"
    assert finding.detail["layer"] == "lims"


def test_timeline_is_sorted_and_spans_all_layers():
    model = _model()
    events = run_cell(model)
    report = diagnose(events, model)
    ts = [e.ts for e in report.timeline]
    assert ts == sorted(ts)
    assert {e.layer for e in report.timeline} == {"cell", "handoff", "lims", "bioinformatics"}


def test_only_broken_sample_is_flagged():
    model = _model()
    events = run_cell(model, BreakSpec(kind="silent_drop", sample_id="S004"))
    report = diagnose(events, model)
    flagged = {f.detail.get("sample_id") for f in report.findings}
    assert flagged == {"S004"}
