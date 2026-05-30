"""Tests for the continuous-flow microfluidics primitive (design doc section 7).

This promotes microfluidics from a sealed plate-in/plate-out black box to a
first-class continuous-flow primitive in the IR, while keeping the original
sealed sub-cell working. Both coexist.

Tests cover:
  - microfluidic_flow_rig() advertises "microfluidic_flow" capability with a
    schema that validates flow_rate_ul_min, duration_s, and chip_id.
  - An assay with a "microfluidic_flow" step compiles to a Process and solves
    feasibly, with the flow op assigned to the flow rig.
  - Duration estimate for a flow step is positive (derived from duration_s param).
  - FlowParams helper captures continuous-flow semantics (not a plate transfer).
  - The existing sealed microfluidic_cleanup path still solves feasibly (no
    regression).
  - The flow rig is NOT a sealed sub-cell (metadata.sealed is absent/False).
  - Capability schema validation on flow rig correctly flags bad params.
"""

from __future__ import annotations

import pytest

from cellforge.assay import AssaySpec, build_process
from cellforge.catalog import (
    CATALOG,
    microfluidic_flow_rig,
    microfluidic_subcell,
    transport_arm,
)
from cellforge.model import (
    FlowParams,
    InstrumentKind,
    Topology,
)
from cellforge.solver import solve


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _flow_topology() -> Topology:
    """Minimal topology: just a flow rig + transport arm."""
    topo = Topology()
    topo.add(microfluidic_flow_rig())
    topo.add(transport_arm())
    return topo


def _flow_assay_spec() -> AssaySpec:
    """A single continuous-flow step."""
    return AssaySpec(
        name="Continuous-flow bead wash",
        labware=[
            {"id": "sample_plate", "kind": "plate"},
            {"id": "output_plate", "kind": "plate"},
        ],
        samples=["S001", "S002"],
        steps=[
            {
                "id": "flow_wash",
                "action": "microfluidic_flow",
                "params": {
                    "flow_rate_ul_min": 50.0,
                    "duration_s": 300.0,
                    "chip_id": "chip_A1",
                    "input": "sample_plate",
                    "output": "output_plate",
                },
            }
        ],
    )


def _sealed_assay_spec() -> AssaySpec:
    """The original sealed microfluidic_cleanup assay (regression fixture)."""
    return AssaySpec(
        name="Sealed cleanup",
        labware=[
            {"id": "pcr_plate", "kind": "pcr_plate"},
        ],
        samples=["S001"],
        steps=[
            {
                "id": "cleanup",
                "action": "microfluidic_cleanup",
                "params": {"input": "pcr_plate", "output": "pcr_plate"},
            }
        ],
    )


# ---------------------------------------------------------------------------
# catalog tests
# ---------------------------------------------------------------------------


def test_flow_rig_advertises_microfluidic_flow_capability():
    rig = microfluidic_flow_rig()
    cap = rig.supports("microfluidic_flow")
    assert cap is not None


def test_flow_rig_is_microfluidic_kind():
    rig = microfluidic_flow_rig()
    assert rig.kind is InstrumentKind.MICROFLUIDIC


def test_flow_rig_is_not_sealed():
    rig = microfluidic_flow_rig()
    # The continuous-flow rig is NOT the sealed black-box; it exposes flow
    # primitives directly.
    assert not rig.metadata.get("sealed", False)


def test_flow_rig_schema_has_flow_rate_and_duration():
    rig = microfluidic_flow_rig()
    cap = rig.supports("microfluidic_flow")
    assert cap.schema is not None
    assert "flow_rate_ul_min" in cap.schema.params
    assert "duration_s" in cap.schema.params


def test_flow_rig_schema_validates_good_params():
    rig = microfluidic_flow_rig()
    cap = rig.supports("microfluidic_flow")
    violations = cap.validate_params(
        {"flow_rate_ul_min": 50.0, "duration_s": 120.0, "chip_id": "chip_A1"}
    )
    assert violations == []


def test_flow_rig_schema_rejects_negative_flow_rate():
    rig = microfluidic_flow_rig()
    cap = rig.supports("microfluidic_flow")
    violations = cap.validate_params(
        {"flow_rate_ul_min": -5.0, "duration_s": 120.0}
    )
    assert any("flow_rate_ul_min" in v for v in violations)


def test_flow_rig_schema_rejects_zero_duration():
    rig = microfluidic_flow_rig()
    cap = rig.supports("microfluidic_flow")
    violations = cap.validate_params(
        {"flow_rate_ul_min": 50.0, "duration_s": 0.0}
    )
    assert any("duration_s" in v for v in violations)


def test_flow_rig_in_catalog_registry():
    assert "microfluidic_flow_rig" in CATALOG
    rig = CATALOG["microfluidic_flow_rig"]()
    assert rig.supports("microfluidic_flow") is not None


# ---------------------------------------------------------------------------
# FlowParams model tests
# ---------------------------------------------------------------------------


def test_flow_params_captures_continuous_flow_semantics():
    fp = FlowParams(
        flow_rate_ul_min=50.0,
        duration_s=300.0,
        chip_id="chip_A1",
        channels=2,
    )
    assert fp.flow_rate_ul_min == 50.0
    assert fp.duration_s == 300.0
    assert fp.chip_id == "chip_A1"
    assert fp.channels == 2


def test_flow_params_defaults():
    fp = FlowParams(flow_rate_ul_min=10.0, duration_s=60.0)
    assert fp.chip_id == ""
    assert fp.channels == 1


def test_flow_params_is_frozen():
    """FlowParams must be immutable (frozen dataclass)."""
    fp = FlowParams(flow_rate_ul_min=10.0, duration_s=60.0)
    with pytest.raises((AttributeError, TypeError)):
        fp.duration_s = 999.0  # type: ignore[misc]


def test_flow_params_volume_dispensed():
    """volume dispensed = flow_rate × (duration / 60)."""
    fp = FlowParams(flow_rate_ul_min=60.0, duration_s=120.0)
    assert abs(fp.volume_dispensed_ul() - 120.0) < 1e-9


# ---------------------------------------------------------------------------
# assay + process tests
# ---------------------------------------------------------------------------


def test_flow_assay_builds_process():
    proc = build_process(_flow_assay_spec())
    assert any(op.action == "microfluidic_flow" for op in proc.operations)


def test_flow_duration_estimate_is_positive():
    proc = build_process(_flow_assay_spec())
    flow_op = next(op for op in proc.operations if op.action == "microfluidic_flow")
    # duration_s param = 300 → estimate should equal 300 seconds
    assert flow_op.duration_s == 300.0


def test_flow_duration_defaults_when_param_missing():
    spec = AssaySpec(
        name="no-duration flow",
        labware=[{"id": "p", "kind": "plate"}],
        samples=[],
        steps=[
            {
                "id": "f1",
                "action": "microfluidic_flow",
                "params": {
                    "flow_rate_ul_min": 10.0,
                    "input": "p",
                    "output": "p",
                },
            }
        ],
    )
    proc = build_process(spec)
    flow_op = proc.operations[0]
    # Should still produce a positive (non-zero) fallback estimate
    assert flow_op.duration_s > 0.0


# ---------------------------------------------------------------------------
# solver tests
# ---------------------------------------------------------------------------


def test_flow_op_solves_feasibly():
    proc = build_process(_flow_assay_spec())
    result = solve(proc, _flow_topology())
    assert result.feasible, [d.message for d in result.diagnostics]


def test_flow_op_assigned_to_flow_rig():
    proc = build_process(_flow_assay_spec())
    result = solve(proc, _flow_topology())
    assert result.feasible
    assigned_id = result.model.assignments["flow_wash"]
    assigned_inst = result.model.topology.instrument(assigned_id)
    assert assigned_inst.kind is InstrumentKind.MICROFLUIDIC
    assert assigned_inst.supports("microfluidic_flow") is not None


def test_flow_op_has_no_transport_when_single_instrument():
    """Single-instrument topology: no move ops should be injected."""
    topo = Topology()
    topo.add(microfluidic_flow_rig())
    # No transport arm — but also only one instrument, so no cross-instrument moves needed.
    proc = build_process(_flow_assay_spec())
    result = solve(proc, topo)
    assert result.feasible
    move_ops = [op for op in result.model.process.operations if op.action == "move"]
    assert len(move_ops) == 0


# ---------------------------------------------------------------------------
# Regression: sealed microfluidic_cleanup path still works
# ---------------------------------------------------------------------------


def test_sealed_cleanup_still_solves():
    """The original sealed sub-cell path must remain unbroken."""
    topo = Topology()
    topo.add(microfluidic_subcell())
    topo.add(transport_arm())
    proc = build_process(_sealed_assay_spec())
    result = solve(proc, topo)
    assert result.feasible, [d.message for d in result.diagnostics]


def test_sealed_cleanup_assigned_to_subcell():
    topo = Topology()
    topo.add(microfluidic_subcell())
    topo.add(transport_arm())
    proc = build_process(_sealed_assay_spec())
    result = solve(proc, topo)
    assigned_id = result.model.assignments["cleanup"]
    inst = result.model.topology.instrument(assigned_id)
    assert inst.metadata.get("sealed") is True
    assert inst.supports("microfluidic_cleanup") is not None


def test_both_flow_rig_and_subcell_can_coexist_in_topology():
    """Both instruments can live in the same topology without conflict."""
    topo = Topology()
    topo.add(microfluidic_subcell())
    topo.add(microfluidic_flow_rig())
    topo.add(transport_arm())
    # Both are MICROFLUIDIC kind but support different actions — no ambiguity.
    assert topo.of_kind(InstrumentKind.MICROFLUIDIC) is not None
    assert len(topo.of_kind(InstrumentKind.MICROFLUIDIC)) == 2
