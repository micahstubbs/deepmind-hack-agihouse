"""Tests for historical-log backlog mining (cellforge/log_mining.py).

Uses synthetic LogEvent lists — no model required; detection is purely
event-driven (error-level events + silent-drop absence patterns).
"""

from __future__ import annotations

from cellforge.diagnostics import FailureClass
from cellforge.log_mining import FailureReport, FailureSignature, mine_failures
from cellforge.pipeline import LogEvent


# ---------------------------------------------------------------------------
# Helpers to build synthetic runs
# ---------------------------------------------------------------------------

def _error_event(layer: str, source: str, code: str, sample_id: str | None = None) -> LogEvent:
    return LogEvent(
        ts=1.0,
        layer=layer,
        source=source,
        level="error",
        code=code,
        message=f"synthetic {code} error",
        sample_id=sample_id,
    )


def _info_event(layer: str, source: str, code: str, sample_id: str | None = None, lims_id: str | None = None) -> LogEvent:
    return LogEvent(
        ts=2.0,
        layer=layer,
        source=source,
        level="info",
        code=code,
        message=f"synthetic {code} info",
        sample_id=sample_id,
        lims_id=lims_id,
    )


def _complete_sample_events(sample_id: str, source: str = "OT2_1") -> list[LogEvent]:
    """A sample that makes it all the way to bioinformatics (healthy path)."""
    return [
        _info_event("cell", source, "OP_COMPLETE", sample_id=sample_id),
        _info_event("handoff", source, "TX_TO_LIMS", sample_id=sample_id, lims_id=sample_id),
        _info_event("lims", "lims", "LIMS_ACCEPT", sample_id=sample_id, lims_id=sample_id),
        _info_event("bioinformatics", "bioinformatics", "BIO_RECEIVED", sample_id=sample_id, lims_id=sample_id),
    ]


def _cell_error_run(source: str = "OT2_1", sample_id: str = "S001") -> list[LogEvent]:
    """Run with one cell-layer error event."""
    return [_error_event("cell", source, "CELL_FAILURE", sample_id=sample_id)]


def _lims_reject_run(sample_id: str = "S001", source: str = "lims") -> list[LogEvent]:
    """Run with one LIMS-layer error event."""
    return [
        _info_event("handoff", "OT2_1", "TX_TO_LIMS", sample_id=sample_id, lims_id=sample_id),
        _error_event("lims", source, "LIMS_REJECT", sample_id=sample_id),
    ]


def _silent_drop_run(sample_id: str = "S001", source: str = "OT2_1") -> list[LogEvent]:
    """Run where a sample completed its cell ops but never got a TX_TO_LIMS event (silent drop).

    We mark the sample's cell completion with an OP_COMPLETE for that sample_id,
    then include NO TX_TO_LIMS for it — the absence is the signature.
    """
    return [
        _info_event("cell", source, "OP_COMPLETE", sample_id=sample_id),
        # No TX_TO_LIMS — this is the silent drop
    ]


def _clean_run(n_samples: int = 3) -> list[LogEvent]:
    """A run with no errors and all samples completing."""
    events: list[LogEvent] = []
    for i in range(1, n_samples + 1):
        events.extend(_complete_sample_events(f"S{i:03d}"))
    return events


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestMineFailures:
    """Core mine_failures contract."""

    def test_returns_failure_report(self):
        report = mine_failures([_clean_run()])
        assert isinstance(report, FailureReport)
        assert isinstance(report.signatures, list)

    def test_clean_corpus_yields_no_signatures(self):
        runs = [_clean_run() for _ in range(5)]
        report = mine_failures(runs)
        assert report.signatures == []

    def test_single_cell_error_surfaced(self):
        runs = [_cell_error_run()]
        report = mine_failures(runs)
        assert len(report.signatures) >= 1
        sig = report.signatures[0]
        assert isinstance(sig, FailureSignature)
        assert sig.code == "CELL_FAILURE"
        assert sig.layer == "cell"

    def test_repeated_cell_error_on_same_instrument_aggregated(self):
        """Three runs, same instrument, same error — one signature."""
        runs = [_cell_error_run(source="OT2_1") for _ in range(3)]
        report = mine_failures(runs)
        assert len(report.signatures) == 1
        sig = report.signatures[0]
        assert sig.count == 3
        assert sig.runs_affected == 3

    def test_repeated_lims_error_aggregated(self):
        runs = [_lims_reject_run() for _ in range(4)]
        report = mine_failures(runs)
        sigs = [s for s in report.signatures if s.code == "LIMS_REJECT"]
        assert len(sigs) == 1
        assert sigs[0].count == 4
        assert sigs[0].runs_affected == 4

    def test_silent_drop_detected(self):
        """Samples that completed the cell layer but never appeared in TX_TO_LIMS."""
        runs = [_silent_drop_run() for _ in range(3)]
        report = mine_failures(runs)
        sigs = [s for s in report.signatures if s.code == "SILENT_DROP"]
        assert len(sigs) >= 1
        assert sigs[0].runs_affected >= 3

    def test_frequency_is_fraction_of_runs(self):
        total = 10
        broken = 4
        runs = [_cell_error_run() for _ in range(broken)] + [_clean_run() for _ in range(total - broken)]
        report = mine_failures(runs)
        sigs = [s for s in report.signatures if s.code == "CELL_FAILURE"]
        assert len(sigs) >= 1
        assert abs(sigs[0].frequency - broken / total) < 1e-9

    def test_signatures_ranked_by_impact(self):
        """Signature with higher (count * runs_affected) should come first."""
        # 5 runs with LIMS_REJECT, 1 run with a CELL_FAILURE
        runs = [_lims_reject_run() for _ in range(5)] + [_cell_error_run()]
        report = mine_failures(runs)
        assert len(report.signatures) >= 2
        impacts = [s.impact for s in report.signatures]
        assert impacts == sorted(impacts, reverse=True)

    def test_distinct_codes_yield_distinct_signatures(self):
        runs = [_cell_error_run() + _lims_reject_run()]
        report = mine_failures(runs)
        codes = {s.code for s in report.signatures}
        assert "CELL_FAILURE" in codes
        assert "LIMS_REJECT" in codes

    def test_different_sources_yield_distinct_signatures(self):
        """Errors from OT2_1 vs OT2_2 on the same code are tracked separately."""
        runs = [
            _cell_error_run(source="OT2_1"),
            _cell_error_run(source="OT2_2"),
        ]
        report = mine_failures(runs)
        # Two distinct (code, layer, source) keys -> two signatures
        assert len(report.signatures) == 2

    def test_routing_transient_cell_error(self):
        """Cell errors with rising rate on one instrument -> catalog reliability fix."""
        runs = [_cell_error_run(source="OT2_1") for _ in range(5)]
        report = mine_failures(runs)
        sig = report.signatures[0]
        assert sig.failure_class == FailureClass.TRANSIENT
        suggestion = sig.routing_suggestion.lower()
        assert "catalog" in suggestion or "reliability" in suggestion

    def test_routing_design_flaw_silent_drop(self):
        """Silent-drop signature routes to design_flaw -> fix constraint in cell model."""
        runs = [_silent_drop_run() for _ in range(3)]
        report = mine_failures(runs)
        sigs = [s for s in report.signatures if s.code == "SILENT_DROP"]
        assert sigs[0].failure_class == FailureClass.DESIGN_FLAW
        suggestion = sigs[0].routing_suggestion.lower()
        assert "constraint" in suggestion or "model" in suggestion or "design" in suggestion

    def test_routing_config_lims_reject(self):
        """LIMS_REJECT routes to config -> fix compiler/mapping."""
        runs = [_lims_reject_run() for _ in range(3)]
        report = mine_failures(runs)
        sigs = [s for s in report.signatures if s.code == "LIMS_REJECT"]
        assert sigs[0].failure_class == FailureClass.CONFIG
        suggestion = sigs[0].routing_suggestion.lower()
        assert "compiler" in suggestion or "config" in suggestion or "mapping" in suggestion

    def test_top_n_limits_signatures(self):
        """mine_failures respects top_n parameter."""
        # Create 5 distinct (code, source) combinations
        runs = []
        for i in range(5):
            runs.append([_error_event("cell", f"OT2_{i}", f"ERR_{i}")])
        report = mine_failures(runs, top_n=3)
        assert len(report.signatures) <= 3

    def test_total_runs_recorded(self):
        runs = [_clean_run() for _ in range(7)]
        report = mine_failures(runs)
        assert report.total_runs == 7

    def test_empty_corpus_is_fine(self):
        report = mine_failures([])
        assert report.signatures == []
        assert report.total_runs == 0
