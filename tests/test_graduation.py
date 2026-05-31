"""Tests for the tier-graduation / trust-gradient mechanism (design doc §3).

TDD: these tests were written BEFORE graduation.py was implemented.

Trust is per (cell_id, capability) key. A track record of prediction-vs-reality
agreement promotes the agent tier-by-tier; a single disagreement demotes by one
tier and resets the streak.
"""

from __future__ import annotations

import pytest

from cellforge.diagnostics import Diagnostic, FailureClass
from cellforge.diagnostician import DiagnosisReport, SampleTrace
from cellforge.graduation import (
    PROMOTION_STREAK,
    Tier,
    TierLedger,
    record_from_objects,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _clean_diags() -> list[Diagnostic]:
    """Validation result with no error-severity diagnostics (predicted OK)."""
    return [
        Diagnostic(
            code="SIM_OK",
            message="simulator accepted protocol",
            severity="info",
            failure_class=FailureClass.CONFIG,
        )
    ]


def _error_diags() -> list[Diagnostic]:
    """Validation result that contains an error-severity diagnostic (predicted FAIL)."""
    return [
        Diagnostic(
            code="VOLUME_EXCEEDS_CAPABILITY",
            message="max 300 ul < requested 500 ul",
            severity="error",
            failure_class=FailureClass.CONFIG,
        )
    ]


def _healthy_report() -> DiagnosisReport:
    """DiagnosisReport with no error findings (reality OK)."""
    trace = SampleTrace(sample_id="S001", cell_ok=True, handoff_ok=True, lims_ok=True, bioinformatics_ok=True)
    return DiagnosisReport(timeline=[], traces=[trace], findings=[], summary="all good")


def _broken_report() -> DiagnosisReport:
    """DiagnosisReport with an error-severity finding (reality FAIL)."""
    trace = SampleTrace(sample_id="S001", cell_ok=False)
    finding = Diagnostic(
        code="CELL_FAILURE",
        message="instrument errored",
        severity="error",
        failure_class=FailureClass.TRANSIENT,
    )
    return DiagnosisReport(timeline=[], traces=[trace], findings=[finding], summary="broken")


KEY = ("cell-A", "transfer")


# ---------------------------------------------------------------------------
# Tier enum ordering
# ---------------------------------------------------------------------------

def test_tier_ordering():
    assert Tier.ADVISORY < Tier.CONFIG
    assert Tier.CONFIG < Tier.OPERATOR
    assert Tier.ADVISORY < Tier.OPERATOR


# ---------------------------------------------------------------------------
# Starting state
# ---------------------------------------------------------------------------

def test_new_ledger_starts_at_advisory():
    ledger = TierLedger()
    assert ledger.tier_for(KEY) == Tier.ADVISORY


def test_unknown_key_returns_advisory():
    ledger = TierLedger()
    assert ledger.tier_for(("unknown-cell", "mix")) == Tier.ADVISORY


# ---------------------------------------------------------------------------
# Promotion via consecutive agreements
# ---------------------------------------------------------------------------

def test_N_agreements_promote_advisory_to_config():
    ledger = TierLedger()
    for _ in range(PROMOTION_STREAK):
        ledger.record(KEY, predicted_ok=True, observed_ok=True)
    assert ledger.tier_for(KEY) == Tier.CONFIG


def test_N_minus_one_agreements_stay_at_advisory():
    ledger = TierLedger()
    for _ in range(PROMOTION_STREAK - 1):
        ledger.record(KEY, predicted_ok=True, observed_ok=True)
    assert ledger.tier_for(KEY) == Tier.ADVISORY


def test_2N_agreements_promote_advisory_to_operator():
    """Two complete streaks: advisory→config, then config→operator."""
    ledger = TierLedger()
    for _ in range(PROMOTION_STREAK * 2):
        ledger.record(KEY, predicted_ok=True, observed_ok=True)
    assert ledger.tier_for(KEY) == Tier.OPERATOR


def test_operator_stays_at_operator_with_more_agreements():
    """Already at the top tier; additional agreements don't break anything."""
    ledger = TierLedger()
    for _ in range(PROMOTION_STREAK * 3):
        ledger.record(KEY, predicted_ok=True, observed_ok=True)
    assert ledger.tier_for(KEY) == Tier.OPERATOR


# ---------------------------------------------------------------------------
# Demotion on disagreement
# ---------------------------------------------------------------------------

def test_disagreement_from_advisory_stays_advisory_and_resets():
    """Predicted OK but reality failed — demote (can't go below ADVISORY) and reset streak."""
    ledger = TierLedger()
    # Build up a partial streak then disagree
    for _ in range(PROMOTION_STREAK - 1):
        ledger.record(KEY, predicted_ok=True, observed_ok=True)
    ledger.record(KEY, predicted_ok=True, observed_ok=False)
    assert ledger.tier_for(KEY) == Tier.ADVISORY
    # After disagreement the streak is reset; need full N more agreements to promote
    for _ in range(PROMOTION_STREAK - 1):
        ledger.record(KEY, predicted_ok=True, observed_ok=True)
    assert ledger.tier_for(KEY) == Tier.ADVISORY  # still one short
    ledger.record(KEY, predicted_ok=True, observed_ok=True)
    assert ledger.tier_for(KEY) == Tier.CONFIG


def test_disagreement_from_config_demotes_to_advisory():
    ledger = TierLedger()
    # Reach CONFIG
    for _ in range(PROMOTION_STREAK):
        ledger.record(KEY, predicted_ok=True, observed_ok=True)
    assert ledger.tier_for(KEY) == Tier.CONFIG
    # Disagree
    ledger.record(KEY, predicted_ok=True, observed_ok=False)
    assert ledger.tier_for(KEY) == Tier.ADVISORY


def test_disagreement_from_operator_demotes_to_config():
    ledger = TierLedger()
    # Reach OPERATOR
    for _ in range(PROMOTION_STREAK * 2):
        ledger.record(KEY, predicted_ok=True, observed_ok=True)
    assert ledger.tier_for(KEY) == Tier.OPERATOR
    # Disagree once → CONFIG
    ledger.record(KEY, predicted_ok=True, observed_ok=False)
    assert ledger.tier_for(KEY) == Tier.CONFIG


def test_double_disagreement_from_operator_demotes_to_advisory():
    ledger = TierLedger()
    for _ in range(PROMOTION_STREAK * 2):
        ledger.record(KEY, predicted_ok=True, observed_ok=True)
    assert ledger.tier_for(KEY) == Tier.OPERATOR
    ledger.record(KEY, predicted_ok=True, observed_ok=False)
    assert ledger.tier_for(KEY) == Tier.CONFIG
    ledger.record(KEY, predicted_ok=True, observed_ok=False)
    assert ledger.tier_for(KEY) == Tier.ADVISORY


# ---------------------------------------------------------------------------
# Both-fail is an agreement (prediction said fail, reality confirmed fail)
# ---------------------------------------------------------------------------

def test_both_fail_counts_as_agreement():
    ledger = TierLedger()
    for _ in range(PROMOTION_STREAK):
        ledger.record(KEY, predicted_ok=False, observed_ok=False)
    assert ledger.tier_for(KEY) == Tier.CONFIG


# ---------------------------------------------------------------------------
# Trust is independent per key
# ---------------------------------------------------------------------------

def test_trust_independent_per_key():
    ledger = TierLedger()
    key_a = ("cell-A", "transfer")
    key_b = ("cell-B", "thermocycle")

    for _ in range(PROMOTION_STREAK):
        ledger.record(key_a, predicted_ok=True, observed_ok=True)

    assert ledger.tier_for(key_a) == Tier.CONFIG
    assert ledger.tier_for(key_b) == Tier.ADVISORY  # unaffected


def test_demotion_is_independent_per_key():
    ledger = TierLedger()
    key_a = ("cell-X", "transfer")
    key_b = ("cell-X", "mix")

    # Both reach CONFIG
    for _ in range(PROMOTION_STREAK):
        ledger.record(key_a, predicted_ok=True, observed_ok=True)
        ledger.record(key_b, predicted_ok=True, observed_ok=True)

    # Disagree only on key_a
    ledger.record(key_a, predicted_ok=True, observed_ok=False)

    assert ledger.tier_for(key_a) == Tier.ADVISORY
    assert ledger.tier_for(key_b) == Tier.CONFIG  # unaffected


# ---------------------------------------------------------------------------
# record_from_objects helper
# ---------------------------------------------------------------------------

def test_helper_clean_prediction_healthy_reality_is_agreement():
    """Clean validation + healthy DiagnosisReport → predicted_ok=True, observed_ok=True."""
    ledger = TierLedger()
    for _ in range(PROMOTION_STREAK):
        record_from_objects(ledger, KEY, _clean_diags(), _healthy_report())
    assert ledger.tier_for(KEY) == Tier.CONFIG


def test_helper_clean_prediction_broken_reality_is_disagreement():
    """Predicted OK but reality failed → disagreement (doesn't promote; demotes if we'd built up)."""
    ledger = TierLedger()
    # Reach CONFIG first
    for _ in range(PROMOTION_STREAK):
        record_from_objects(ledger, KEY, _clean_diags(), _healthy_report())
    assert ledger.tier_for(KEY) == Tier.CONFIG
    # Now a disagreement
    record_from_objects(ledger, KEY, _clean_diags(), _broken_report())
    assert ledger.tier_for(KEY) == Tier.ADVISORY


def test_helper_error_prediction_healthy_reality_is_disagreement():
    """Predicted FAIL but reality was fine → also a disagreement (model was wrong)."""
    ledger = TierLedger()
    for _ in range(PROMOTION_STREAK):
        record_from_objects(ledger, KEY, _clean_diags(), _healthy_report())
    assert ledger.tier_for(KEY) == Tier.CONFIG
    record_from_objects(ledger, KEY, _error_diags(), _healthy_report())
    assert ledger.tier_for(KEY) == Tier.ADVISORY


def test_helper_error_prediction_broken_reality_is_agreement():
    """Both predicted and observed failure → agreement (model correctly predicted doom)."""
    ledger = TierLedger()
    for _ in range(PROMOTION_STREAK):
        record_from_objects(ledger, KEY, _error_diags(), _broken_report())
    assert ledger.tier_for(KEY) == Tier.CONFIG
