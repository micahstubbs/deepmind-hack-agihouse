"""Tests for the humanoid instrument node and perception/safety grounding layer.

Design doc section 8: the humanoid is a general-purpose, PROBABILISTIC-capability
instrument that absorbs the long tail of steps that vendor-specific drivers never
fully solve. It is a node in the topology like any other, but peculiar in that:

  - its capabilities are soft / probabilistic (each action encodes a
    success_probability < 1.0 in metadata)
  - a 5th grounding layer (perception + physical safety) is MANDATORY before any
    motion: vision-based verification and Tier-3 interlocks must be satisfied.

Tests are grouped as:
  A) catalog — humanoid() factory returns a well-formed HUMANOID instrument
  B) perception — verify_action() flags a mismatched pickup and passes a correct one
  C) safety — safety_check() blocks motion when a human is in the workspace
"""

from __future__ import annotations

import pytest

from cellforge.catalog import CATALOG, humanoid
from cellforge.diagnostics import Diagnostic, FailureClass
from cellforge.model import InstrumentKind
from cellforge.perception import (
    mandatory_simulation_check,
    safety_check,
    verify_action,
)


# ---------------------------------------------------------------------------
# A. Catalog — humanoid() factory
# ---------------------------------------------------------------------------


def test_humanoid_kind():
    """humanoid() must have kind=HUMANOID."""
    h = humanoid()
    assert h.kind is InstrumentKind.HUMANOID


def test_humanoid_has_broad_capabilities():
    """Humanoid advertises the broad set of actions it can perform."""
    h = humanoid()
    required_actions = {"move", "transfer", "open_lid", "press_button", "load_instrument"}
    advertised = {cap.action for cap in h.capabilities}
    assert required_actions.issubset(advertised), (
        f"Missing actions: {required_actions - advertised}"
    )


def test_humanoid_capabilities_are_probabilistic():
    """Every capability must carry a success_probability < 1.0 in its limits."""
    h = humanoid()
    for cap in h.capabilities:
        prob = cap.limits.get("success_probability")
        assert prob is not None, (
            f"Capability '{cap.action}' lacks success_probability in limits"
        )
        assert 0.0 < prob < 1.0, (
            f"Capability '{cap.action}' probability {prob} must be in (0, 1)"
        )


def test_humanoid_metadata_marks_probabilistic():
    """Instrument-level metadata also flags probabilistic operation mode."""
    h = humanoid()
    assert h.metadata.get("probabilistic") is True


def test_humanoid_metadata_requires_simulation():
    """Metadata must declare that simulation/verification is mandatory."""
    h = humanoid()
    assert h.metadata.get("simulation_mandatory") is True


def test_humanoid_metadata_tier3_interlock():
    """Metadata must include tier3_interlock_required True (design doc section 8)."""
    h = humanoid()
    assert h.metadata.get("tier3_interlock_required") is True


def test_humanoid_deck_slots_zero():
    """Humanoid is not mounted on a liquid-handler deck."""
    h = humanoid()
    assert h.deck_slots == 0


def test_humanoid_supports_move():
    h = humanoid()
    cap = h.supports("move")
    assert cap is not None


def test_humanoid_supports_open_lid():
    h = humanoid()
    cap = h.supports("open_lid")
    assert cap is not None


def test_humanoid_registered_in_catalog():
    """humanoid must appear in the CATALOG registry."""
    assert "humanoid" in CATALOG
    h = CATALOG["humanoid"]()
    assert h.kind is InstrumentKind.HUMANOID


def test_humanoid_move_has_payload_schema():
    """The 'move' capability should carry a typed schema for payload_g."""
    h = humanoid()
    cap = h.supports("move")
    assert cap is not None
    assert cap.schema is not None
    assert "payload_g" in cap.schema.params


# ---------------------------------------------------------------------------
# B. Perception — verify_action()
# ---------------------------------------------------------------------------


def test_verify_action_passes_correct_pickup():
    """Correct pickup: expected == observed → no diagnostic."""
    result = verify_action(
        expected={"action": "pickup", "labware_id": "plate_B7"},
        observed={"action": "pickup", "labware_id": "plate_B7"},
    )
    assert result is None


def test_verify_action_flags_wrong_labware():
    """Wrong labware ID → returns an error-level Diagnostic."""
    result = verify_action(
        expected={"action": "pickup", "labware_id": "plate_B7"},
        observed={"action": "pickup", "labware_id": "plate_C3"},
    )
    assert isinstance(result, Diagnostic)
    assert result.is_error
    assert result.code == "PERCEPTION_MISMATCH"


def test_verify_action_flags_wrong_action():
    """Wrong action verb → returns an error-level Diagnostic."""
    result = verify_action(
        expected={"action": "pickup", "labware_id": "plate_B7"},
        observed={"action": "place", "labware_id": "plate_B7"},
    )
    assert isinstance(result, Diagnostic)
    assert result.is_error


def test_verify_action_includes_expected_and_observed_in_detail():
    """Diagnostic detail must contain both expected and observed payloads."""
    result = verify_action(
        expected={"action": "pickup", "labware_id": "plate_B7"},
        observed={"action": "pickup", "labware_id": "plate_C3"},
    )
    assert result is not None
    assert "expected" in result.detail
    assert "observed" in result.detail


def test_verify_action_failure_class_is_science_or_transient():
    """Perception mismatches are non-deterministic → SCIENCE or TRANSIENT."""
    result = verify_action(
        expected={"action": "pickup", "labware_id": "plate_B7"},
        observed={"action": "pickup", "labware_id": "plate_X9"},
    )
    assert result is not None
    assert result.failure_class in (FailureClass.SCIENCE, FailureClass.TRANSIENT)


# ---------------------------------------------------------------------------
# C. Safety — safety_check()
# ---------------------------------------------------------------------------


def test_safety_check_blocks_when_human_in_workspace():
    """A humanoid motion op is BLOCKED if a human is detected in the workspace."""
    diags = safety_check(
        op_id="op_open_lid",
        action="open_lid",
        human_in_workspace=True,
    )
    errors = [d for d in diags if d.is_error]
    assert errors, "Expected at least one error diagnostic when human is present"
    codes = {d.code for d in errors}
    assert any("HUMAN" in c or "SAFETY" in c or "WORKSPACE" in c for c in codes), (
        f"Expected a human-presence safety code, got: {codes}"
    )


def test_safety_check_allows_when_workspace_clear():
    """No humans in workspace and no other flags → no error diagnostics."""
    diags = safety_check(
        op_id="op_move_plate",
        action="move",
        human_in_workspace=False,
    )
    errors = [d for d in diags if d.is_error]
    assert not errors, f"Expected no errors, got: {errors}"


def test_safety_check_returns_list_of_diagnostics():
    """Return type must always be a list (possibly empty)."""
    result = safety_check(
        op_id="op_press",
        action="press_button",
        human_in_workspace=False,
    )
    assert isinstance(result, list)
    for item in result:
        assert isinstance(item, Diagnostic)


def test_safety_check_blocks_without_sim_pass():
    """If sim_passed=False (or omitted), the check should add a warning or error."""
    diags = safety_check(
        op_id="op_load",
        action="load_instrument",
        human_in_workspace=False,
        sim_passed=False,
    )
    # At minimum a warning must be emitted when sim hasn't been run
    assert any(d.severity in ("warning", "error") for d in diags), (
        "Expected at least a warning when simulation has not passed"
    )


def test_safety_check_clean_with_sim_pass():
    """sim_passed=True, no humans → safety check is clean (no errors)."""
    diags = safety_check(
        op_id="op_load",
        action="load_instrument",
        human_in_workspace=False,
        sim_passed=True,
    )
    errors = [d for d in diags if d.is_error]
    assert not errors


def test_safety_check_human_code_has_design_flaw_or_config_class():
    """Human-in-workspace errors route as DESIGN_FLAW or CONFIG (Tier-3 interlock)."""
    diags = safety_check(
        op_id="op_t",
        action="transfer",
        human_in_workspace=True,
    )
    for d in diags:
        if d.is_error:
            assert d.failure_class in (FailureClass.DESIGN_FLAW, FailureClass.CONFIG)


# ---------------------------------------------------------------------------
# D. Mandatory simulation check
# ---------------------------------------------------------------------------


def test_mandatory_simulation_check_returns_error_for_humanoid_without_sim():
    """Humanoid requires simulation; if not run, must return an error Diagnostic."""
    h = humanoid()
    diag = mandatory_simulation_check(h, sim_passed=False)
    assert isinstance(diag, Diagnostic)
    assert diag.is_error
    assert diag.code == "SIM_MANDATORY_NOT_RUN"


def test_mandatory_simulation_check_returns_none_when_sim_passed():
    """Simulation passed for humanoid → no diagnostic."""
    h = humanoid()
    diag = mandatory_simulation_check(h, sim_passed=True)
    assert diag is None


def test_mandatory_simulation_check_returns_none_for_non_humanoid():
    """For deterministic instruments, simulation is optional → no mandatory error."""
    from cellforge.catalog import transport_arm
    arm = transport_arm()
    diag = mandatory_simulation_check(arm, sim_passed=False)
    assert diag is None
