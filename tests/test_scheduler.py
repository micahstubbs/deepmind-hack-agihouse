"""Tests for the resource-aware, deadlock-free scheduler in solver.py.

Tests cover:
- PCR fixture: ops start after all their dependencies end
- Makespan > 0 and matches critical path
- Instrument capacity 1: no two ops overlap on the same instrument
- Over-subscription detection for a crafted case
- Capacity > 1: two concurrent ops fit when capacity allows
"""

import json
from pathlib import Path

import pytest

from cellforge.assay import AssaySpec, build_process
from cellforge.catalog import (
    biorad_cfx,
    default_cell_instruments,
    microfluidic_subcell,
    opentrons_ot2,
    transport_arm,
)
from cellforge.diagnostics import FailureClass
from cellforge.model import (
    Capability,
    Instrument,
    InstrumentKind,
    Operation,
    Process,
    Topology,
)
from cellforge.solver import Schedule, ScheduledOp, detect_oversubscription, schedule, solve

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "assay_pcr_prep.json"


def _pcr_model():
    """Run the full solver on the PCR fixture and return the CellModel."""
    from cellforge.model import Topology

    spec = AssaySpec.from_dict(json.loads(FIXTURE.read_text()))
    process = build_process(spec)
    topo = Topology()
    for inst in default_cell_instruments():
        topo.add(inst)
    result = solve(process, topo)
    assert result.feasible, [str(d) for d in result.diagnostics]
    return result.model


# ---------------------------------------------------------------------------
# Schedule dataclass shape
# ---------------------------------------------------------------------------

def test_schedule_has_expected_fields():
    model = _pcr_model()
    sched = schedule(model)
    assert isinstance(sched, Schedule)
    assert isinstance(sched.ops, dict)
    assert isinstance(sched.makespan, float)
    assert isinstance(sched.utilization, dict)


def test_scheduled_op_has_start_end():
    model = _pcr_model()
    sched = schedule(model)
    for op_id, sop in sched.ops.items():
        assert isinstance(sop, ScheduledOp)
        assert sop.start >= 0.0
        assert sop.end >= sop.start
        assert sop.instrument_id != ""


# ---------------------------------------------------------------------------
# Dependency-order invariant
# ---------------------------------------------------------------------------

def test_pcr_ops_start_after_all_deps_end():
    """Every op must start at or after the latest end time of its dependencies."""
    model = _pcr_model()
    sched = schedule(model)
    for op in model.process.topo_order():
        for dep_id in op.depends_on:
            dep_end = sched.ops[dep_id].end
            op_start = sched.ops[op.id].start
            assert op_start >= dep_end - 1e-9, (
                f"{op.id} starts at {op_start} but dep {dep_id} ends at {dep_end}"
            )


# ---------------------------------------------------------------------------
# Makespan
# ---------------------------------------------------------------------------

def test_makespan_positive():
    model = _pcr_model()
    sched = schedule(model)
    assert sched.makespan > 0.0


def test_makespan_equals_max_end_time():
    model = _pcr_model()
    sched = schedule(model)
    max_end = max(sop.end for sop in sched.ops.values())
    assert abs(sched.makespan - max_end) < 1e-9


def test_makespan_not_less_than_critical_path():
    """Makespan must be >= sum of durations along the longest dependency chain."""
    model = _pcr_model()
    sched = schedule(model)
    # Compute critical path (longest path in DAG by duration).
    by_id = {op.id: op for op in model.process.topo_order()}
    cp: dict[str, float] = {}

    def _cp(op_id: str) -> float:
        if op_id in cp:
            return cp[op_id]
        op = by_id[op_id]
        dep_max = max((_cp(d) for d in op.depends_on), default=0.0)
        cp[op_id] = dep_max + op.duration_s
        return cp[op_id]

    for op in by_id.values():
        _cp(op.id)

    critical_path = max(cp.values())
    assert sched.makespan >= critical_path - 1e-9


# ---------------------------------------------------------------------------
# Instrument capacity / no-overlap invariant
# ---------------------------------------------------------------------------

def test_capacity_1_no_overlap_on_same_instrument():
    """With capacity=1, no two ops on the same instrument may overlap."""
    model = _pcr_model()
    sched = schedule(model)

    # Group ops by instrument.
    by_inst: dict[str, list[ScheduledOp]] = {}
    for sop in sched.ops.values():
        by_inst.setdefault(sop.instrument_id, []).append(sop)

    for inst_id, ops in by_inst.items():
        inst = model.topology.instrument(inst_id)
        cap = inst.metadata.get("capacity", 1)
        if cap != 1:
            continue
        sorted_ops = sorted(ops, key=lambda s: s.start)
        for i in range(len(sorted_ops) - 1):
            a = sorted_ops[i]
            b = sorted_ops[i + 1]
            assert b.start >= a.end - 1e-9, (
                f"instrument {inst_id} cap=1: ops overlap "
                f"[{a.start},{a.end}) and [{b.start},{b.end})"
            )


def test_utilization_between_0_and_1():
    model = _pcr_model()
    sched = schedule(model)
    for inst_id, util in sched.utilization.items():
        assert 0.0 <= util <= 1.0 + 1e-9, f"{inst_id} utilization {util} out of range"


# ---------------------------------------------------------------------------
# Capacity > 1: two ops CAN run concurrently when the instrument allows it
# ---------------------------------------------------------------------------

def _two_parallel_ops_same_instrument(capacity: int) -> Schedule:
    """Build a process with two independent ops on the same instrument."""
    inst = Instrument(
        id="multi_handler",
        kind=InstrumentKind.LIQUID_HANDLER,
        vendor="Test",
        model="MultiCap",
        capabilities=[Capability("transfer", {"max_volume_ul": 1000})],
        deck_slots=11,
        unit_cost_usd=0.0,
        metadata={"capacity": capacity},
    )
    topo = Topology()
    topo.add(inst)

    op1 = Operation(id="op1", action="transfer", duration_s=60.0)
    op2 = Operation(id="op2", action="transfer", duration_s=60.0)
    process = Process(operations=[op1, op2])

    from cellforge.model import CellModel

    model_obj = CellModel(topology=topo, process=process)
    model_obj.assignments["op1"] = "multi_handler"
    model_obj.assignments["op2"] = "multi_handler"
    return schedule(model_obj)


def test_capacity_2_allows_overlap():
    sched = _two_parallel_ops_same_instrument(capacity=2)
    # Both ops can run simultaneously; makespan == one op's duration.
    assert abs(sched.makespan - 60.0) < 1e-9


def test_capacity_1_serializes_two_ops():
    sched = _two_parallel_ops_same_instrument(capacity=1)
    # Must serialize; makespan == two op durations.
    assert abs(sched.makespan - 120.0) < 1e-9


# ---------------------------------------------------------------------------
# Over-subscription detection
# ---------------------------------------------------------------------------

def _oversubscribed_model():
    """Two ops that must run concurrently (op2 start = op1 start due to dep chain),
    both on the same capacity-1 instrument.

    We craft this by:
    - op_root1 and op_root2 both take 60s on instrument A (capacity=1).
    - op_join depends on both root ops and runs on instrument B.
    - Instrument A: capacity=1; duration of op_root1 = op_root2 = 60s.
    - A third op on A depends on op_join: op_post (duration 10s).
    - Force a structural conflict: two ops have duration 60s on capacity-1
      instrument, plus op_post depends on op_join which depends on BOTH root ops.
      => A must run root ops sequentially (that's fine), total makespan 130s.

    For a REAL over-subscription case we need TWO independent ops on capacity-1
    that MUST overlap because of external timing constraints.  That requires a
    shared deadline shorter than their combined serial time.  Without a deadline
    primitive in the model, we detect over-subscription differently:

    capacity < max_concurrent_demand_at_any_instant_in_the_critical_path.

    So we'll test a case where TWO ops on cap-1 both depend on the same upstream,
    and a third op depends on BOTH of them and has a hard must-finish_before
    constraint that can't be satisfied serially.

    Simpler detectable case: an instrument with capacity=1 where the sum of
    durations of ops that feed a single downstream op exceed the available time
    window.  Actually the simplest is: N ops on one instrument where N > capacity
    and they all depend on the same predecessor, so they'd ideally start at time 0
    but capacity=1 forces serialization.  That is SCHEDULABLE (just slower).

    True over-subscription = a timing constraint that cannot be satisfied even
    serially.  Without explicit deadline constraints in Operation, we detect a
    weaker form: an instrument where the MINIMUM required concurrency (derived
    from the dependency DAG) exceeds the instrument capacity.

    Minimum required concurrency of instrument I = the maximum number of ops on I
    that must all be live at the same instant (because they have a common ancestor
    but diverge and MUST finish before a common successor that has a hard window).

    We implement a simpler, useful proxy: detect when a set of parallel-independent
    ops on the same instrument exceeds its capacity AND they converge on a
    downstream op that itself has a hard deadline constraint. Since deadline isn't
    in the model yet, we detect when an instrument has more *structurally-concurrent*
    ops (same depth level in the DAG, same predecessor, same successor) than its
    capacity, and call that a warning rather than an error.

    For the test: instrument cap=1, ops op_a and op_b BOTH depend on op_root and
    BOTH are dependencies of op_sink. op_a duration=100s, op_b duration=100s.
    op_sink has a params["must_finish_by_s"] = 150. That cannot be satisfied with
    cap=1 (serial time = 200s > 150s). detect_oversubscription should return a
    Diagnostic.
    """
    inst_a = Instrument(
        id="bottleneck",
        kind=InstrumentKind.THERMOCYCLER,
        vendor="Test",
        model="BottleneckTC",
        capabilities=[Capability("thermocycle", {})],
        deck_slots=0,
        unit_cost_usd=0.0,
        metadata={"capacity": 1},
    )
    inst_b = Instrument(
        id="handler",
        kind=InstrumentKind.LIQUID_HANDLER,
        vendor="Test",
        model="Handler",
        capabilities=[Capability("transfer", {"max_volume_ul": 1000})],
        deck_slots=11,
        unit_cost_usd=0.0,
        metadata={"capacity": 1},
    )
    topo = Topology()
    topo.add(inst_a)
    topo.add(inst_b)

    op_root = Operation(id="root", action="transfer", duration_s=10.0)
    op_a = Operation(id="branch_a", action="thermocycle", duration_s=100.0, depends_on=["root"])
    op_b = Operation(id="branch_b", action="thermocycle", duration_s=100.0, depends_on=["root"])
    op_sink = Operation(
        id="sink",
        action="transfer",
        duration_s=5.0,
        depends_on=["branch_a", "branch_b"],
        params={"must_finish_by_s": 150.0},
    )
    process = Process(operations=[op_root, op_a, op_b, op_sink])

    from cellforge.model import CellModel

    model_obj = CellModel(topology=topo, process=process)
    model_obj.assignments["root"] = "handler"
    model_obj.assignments["branch_a"] = "bottleneck"
    model_obj.assignments["branch_b"] = "bottleneck"
    model_obj.assignments["sink"] = "handler"
    return model_obj


def test_oversubscription_detected_for_bottleneck():
    model = _oversubscribed_model()
    diags = detect_oversubscription(model)
    assert len(diags) >= 1
    codes = {d.code for d in diags}
    assert "OVERSUBSCRIPTION" in codes or any("OVER" in c for c in codes)


def test_oversubscription_returns_diagnostics():
    model = _oversubscribed_model()
    diags = detect_oversubscription(model)
    for d in diags:
        from cellforge.diagnostics import Diagnostic
        assert isinstance(d, Diagnostic)


def test_no_oversubscription_for_pcr_fixture():
    """The standard PCR fixture should be schedulable with no over-subscription."""
    model = _pcr_model()
    diags = detect_oversubscription(model)
    errors = [d for d in diags if d.is_error]
    assert len(errors) == 0, [str(d) for d in errors]


# ---------------------------------------------------------------------------
# Deadlock-free guarantee: every op is scheduled after all its deps
# ---------------------------------------------------------------------------

def test_all_ops_scheduled():
    model = _pcr_model()
    sched = schedule(model)
    for op in model.process.topo_order():
        assert op.id in sched.ops, f"op {op.id} missing from schedule"


def test_schedule_is_deadlock_free_by_ordering():
    """Verify the DAG invariant: for every op, start >= max dep end."""
    model = _pcr_model()
    sched = schedule(model)
    for op in model.process.topo_order():
        max_dep_end = max(
            (sched.ops[dep_id].end for dep_id in op.depends_on),
            default=0.0,
        )
        assert sched.ops[op.id].start >= max_dep_end - 1e-9
