"""The solver (grounding layer 2): assignment, transport, deck layout, and
resource-aware scheduling.

The agent proposes a Process; the solver decides which instrument runs each
operation, injects the transport (``move``) operations needed to carry labware
between instruments, and lays out the liquid-handler deck. It reports any
infeasibility as structured Diagnostics rather than guessing -- the repair loop
acts on those (design doc sections 2-3).

The scheduler (``schedule`` / ``Schedule``) is a separate, additive layer that
computes start/end times for every operation in topological order, respecting
both dependency order and per-instrument concurrency capacity.  It is
deadlock-free by construction: the list-scheduling algorithm processes the DAG
in topological order and never starts an op before all its predecessors finish.
"""

from __future__ import annotations

import heapq
from dataclasses import dataclass, field
from typing import Dict, List

from cellforge.diagnostics import Diagnostic, FailureClass
from cellforge.model import (
    CellModel,
    Instrument,
    InstrumentKind,
    Operation,
    Process,
    Topology,
)


@dataclass
class SolveResult:
    model: CellModel
    diagnostics: list[Diagnostic] = field(default_factory=list)

    @property
    def feasible(self) -> bool:
        return not any(d.is_error for d in self.diagnostics)


def _find_instrument(topology: Topology, op: Operation) -> Instrument | None:
    """First instrument whose capability satisfies the operation's needs."""
    needed_volume = op.params.get("volume_ul")
    for inst in topology.instruments.values():
        cap = inst.supports(op.action)
        if cap is None:
            continue
        if needed_volume is not None and "max_volume_ul" in cap.limits:
            if needed_volume > cap.limits["max_volume_ul"]:
                continue
        return inst
    return None


def _transport_instrument(topology: Topology) -> Instrument | None:
    arms = topology.of_kind(InstrumentKind.TRANSPORT)
    return arms[0] if arms else None


def solve(process: Process, topology: Topology) -> SolveResult:
    """Assign operations, inject transport, lay out decks; collect diagnostics."""
    model = CellModel(topology=topology, process=process)
    diagnostics: list[Diagnostic] = []

    # 1. Assign each science operation to a capable instrument.
    for op in process.operations:
        inst = _find_instrument(topology, op)
        if inst is None:
            # Distinguish "nothing can do this" from "volume too big".
            any_action = any(i.supports(op.action) for i in topology.instruments.values())
            if any_action:
                diagnostics.append(
                    Diagnostic(
                        code="VOLUME_EXCEEDS_CAPABILITY",
                        message=(
                            f"no instrument can {op.action} "
                            f"{op.params.get('volume_ul')}ul (exceeds capability)"
                        ),
                        failure_class=FailureClass.DESIGN_FLAW,
                        op_id=op.id,
                        detail={"volume_ul": op.params.get("volume_ul")},
                    )
                )
            else:
                diagnostics.append(
                    Diagnostic(
                        code="NO_CAPABLE_INSTRUMENT",
                        message=f"no instrument in the cell can perform '{op.action}'",
                        failure_class=FailureClass.DESIGN_FLAW,
                        op_id=op.id,
                    )
                )
            continue
        model.assignments[op.id] = inst.id

    # If core assignment failed, transport/deck steps would be meaningless.
    if not all(op.id in model.assignments for op in process.operations):
        return SolveResult(model=model, diagnostics=diagnostics)

    # 2. Inject transport operations between instruments.
    _inject_transport(model, diagnostics)

    # 3. Lay out liquid-handler decks.
    _layout_decks(model, diagnostics)

    return SolveResult(model=model, diagnostics=diagnostics)


# ---------------------------------------------------------------------------
# Scheduler — resource-aware, deadlock-free list scheduling
# ---------------------------------------------------------------------------


@dataclass
class ScheduledOp:
    """The scheduled time window for a single operation."""

    op_id: str
    instrument_id: str
    start: float   # seconds from t=0
    end: float     # seconds from t=0 (start + op.duration_s)


@dataclass
class Schedule:
    """The full schedule produced by ``schedule()``.

    ``ops``        — mapping from operation id to its ScheduledOp.
    ``makespan``   — total wall-clock time (max end time across all ops).
    ``utilization`` — per-instrument busy fraction: sum(durations) / makespan.
    """

    ops: Dict[str, ScheduledOp] = field(default_factory=dict)
    makespan: float = 0.0
    utilization: Dict[str, float] = field(default_factory=dict)


def _instrument_capacity(instrument: Instrument) -> int:
    """Return the concurrency capacity for an instrument.

    The default is 1 (one operation at a time).  Override by setting
    ``instrument.metadata["capacity"]`` to a positive integer.

    Example::

        Instrument(..., metadata={"capacity": 4})   # can run 4 ops in parallel
    """
    cap = instrument.metadata.get("capacity", 1)
    return int(cap) if cap and int(cap) > 0 else 1


def schedule(model: CellModel) -> Schedule:
    """Compute a deadlock-free, resource-aware schedule for *model*.

    Algorithm — deterministic list scheduling (no randomness):
    1. Process operations in topological order (guaranteed acyclic by
       ``Process.topo_order``; any cycle raises ``CellError`` before we get here).
    2. For each operation, compute ``earliest_start`` as the maximum end time
       of all its dependencies (dependency constraint).
    3. Per instrument, maintain a min-heap of slot release times (one entry per
       capacity unit).  Pop the earliest free slot, advance ``earliest_start``
       to that slot if it is later (resource constraint), assign the op, push
       ``start + duration`` back onto the heap.
    4. Record the ScheduledOp.

    Deadlock-freedom is structural: because we process a strict topological
    order, an op is always scheduled *after* all its predecessors have been
    assigned start/end times.  We additionally assert this invariant.

    Returns a ``Schedule`` with ``ops``, ``makespan``, and ``utilization``.
    """
    # Build a fast op lookup.
    op_by_id: dict[str, Operation] = {op.id: op for op in model.process.topo_order()}

    # Per-instrument capacity slots: min-heap of release times.
    # Each instrument gets ``capacity`` slots, all initially free at t=0.
    slot_heaps: dict[str, list[float]] = {}
    for inst_id, inst in model.topology.instruments.items():
        cap = _instrument_capacity(inst)
        slot_heaps[inst_id] = [0.0] * cap
        heapq.heapify(slot_heaps[inst_id])

    result_ops: dict[str, ScheduledOp] = {}
    end_time: dict[str, float] = {}   # op_id -> end time (for dependency lookups)

    for op in model.process.topo_order():
        inst_id = model.assignments.get(op.id)
        if inst_id is None:
            # Unassigned ops (shouldn't happen post-solve, but be defensive).
            sop = ScheduledOp(op_id=op.id, instrument_id="", start=0.0, end=op.duration_s)
            result_ops[op.id] = sop
            end_time[op.id] = op.duration_s
            continue

        # 1. Dependency constraint: must start after all predecessors finish.
        dep_end = max((end_time[dep_id] for dep_id in op.depends_on), default=0.0)

        # 2. Resource constraint: must wait for a free slot on the instrument.
        heap = slot_heaps[inst_id]
        earliest_slot = heapq.heappop(heap)
        actual_start = max(dep_end, earliest_slot)
        actual_end = actual_start + op.duration_s

        # 3. Return the slot (now busy until actual_end).
        heapq.heappush(heap, actual_end)

        sop = ScheduledOp(
            op_id=op.id,
            instrument_id=inst_id,
            start=actual_start,
            end=actual_end,
        )
        result_ops[op.id] = sop
        end_time[op.id] = actual_end

        # Deadlock-freedom assertion: every dep must have ended before we start.
        for dep_id in op.depends_on:
            assert end_time[dep_id] <= actual_start + 1e-9, (
                f"Scheduler invariant violated: {op.id} starts at {actual_start} "
                f"but dep {dep_id} ends at {end_time[dep_id]}"
            )

    makespan = max((sop.end for sop in result_ops.values()), default=0.0)

    # Compute per-instrument utilization = total busy time / makespan.
    busy: dict[str, float] = {}
    for sop in result_ops.values():
        if sop.instrument_id:
            busy[sop.instrument_id] = busy.get(sop.instrument_id, 0.0) + (sop.end - sop.start)

    utilization: dict[str, float] = {}
    if makespan > 0:
        for inst_id in busy:
            inst = model.topology.instruments.get(inst_id)
            cap = _instrument_capacity(inst) if inst else 1
            # Maximum possible busy time = makespan × capacity.
            utilization[inst_id] = busy[inst_id] / (makespan * cap)
    else:
        utilization = {inst_id: 0.0 for inst_id in busy}

    return Schedule(ops=result_ops, makespan=makespan, utilization=utilization)


def detect_oversubscription(model: CellModel) -> list[Diagnostic]:
    """Detect instruments whose capacity structurally cannot satisfy demand.

    Approach
    --------
    We run ``schedule()`` on the model to get actual start/end times, then
    check for two independent signals:

    1. **Deadline violation** — if an operation has ``params["must_finish_by_s"]``,
       verify the scheduled end time does not exceed it.  This fires when
       serialization forced by capacity=1 pushes ops past their deadline.

    2. **Structural concurrency > capacity** — for each instrument, compute the
       maximum number of *simultaneously ready* ops at any moment in the DAG
       (i.e. ops whose dependency sets all finish at the same time and that
       target the same instrument).  If this exceeds capacity, capacity cannot
       reduce makespan further and the design is over-subscribed.

    Returns a list of ``Diagnostic`` (possibly empty = no issues detected).
    """
    diagnostics: list[Diagnostic] = []
    sched = schedule(model)

    # --- Signal 1: deadline violations ---
    for op in model.process.operations:
        deadline = op.params.get("must_finish_by_s")
        if deadline is None:
            continue
        sop = sched.ops.get(op.id)
        if sop is None:
            continue
        if sop.end > deadline + 1e-9:
            diagnostics.append(
                Diagnostic(
                    code="OVERSUBSCRIPTION",
                    message=(
                        f"op '{op.id}' finishes at {sop.end:.1f}s but "
                        f"must_finish_by_s={deadline:.1f}s — "
                        f"instrument '{sop.instrument_id}' capacity "
                        f"{_instrument_capacity(model.topology.instruments[sop.instrument_id])} "
                        f"cannot serialize the required concurrent ops in time"
                    ),
                    severity="error",
                    failure_class=FailureClass.DESIGN_FLAW,
                    op_id=op.id,
                    instrument_id=sop.instrument_id,
                    detail={
                        "scheduled_end_s": sop.end,
                        "must_finish_by_s": deadline,
                        "instrument_id": sop.instrument_id,
                    },
                )
            )

    # --- Signal 2: structural concurrency > capacity ---
    # Group ops by instrument; for each instrument find the maximum number of
    # ops whose dependency sets all finish at the same earliest-start time
    # (i.e. they would all be released to run simultaneously if capacity were
    # unlimited).
    by_inst: dict[str, list[Operation]] = {}
    for op in model.process.operations:
        inst_id = model.assignments.get(op.id)
        if inst_id:
            by_inst.setdefault(inst_id, []).append(op)

    # Compute the earliest possible start (ignoring capacity) for each op.
    # We do a simple DAG pass using only dependency constraints.
    earliest: dict[str, float] = {}
    by_id = {op.id: op for op in model.process.topo_order()}

    def _earliest(op_id: str) -> float:
        if op_id in earliest:
            return earliest[op_id]
        op = by_id.get(op_id)
        if op is None:
            return 0.0
        dep_max = max((_earliest(d) + by_id[d].duration_s for d in op.depends_on), default=0.0)
        earliest[op_id] = dep_max
        return dep_max

    for op in by_id.values():
        _earliest(op.id)

    for inst_id, ops in by_inst.items():
        inst = model.topology.instruments.get(inst_id)
        if inst is None:
            continue
        cap = _instrument_capacity(inst)
        # Find the maximum number of ops that share the same earliest-start time.
        from collections import Counter

        start_counts: Counter[float] = Counter()
        for op in ops:
            t = round(earliest[op.id], 6)  # round to avoid float noise
            start_counts[t] += 1
        max_concurrent = max(start_counts.values(), default=0)
        if max_concurrent > cap:
            diagnostics.append(
                Diagnostic(
                    code="OVERSUBSCRIPTION",
                    message=(
                        f"instrument '{inst_id}' has capacity {cap} but "
                        f"{max_concurrent} ops are structurally ready to run "
                        f"simultaneously — design requires higher capacity or "
                        f"serialization will increase makespan"
                    ),
                    severity="warning",
                    failure_class=FailureClass.DESIGN_FLAW,
                    instrument_id=inst_id,
                    detail={
                        "capacity": cap,
                        "max_structural_concurrency": max_concurrent,
                    },
                )
            )

    return diagnostics


def _inject_transport(model: CellModel, diagnostics: list[Diagnostic]) -> None:
    process = model.process
    arm = _transport_instrument(model.topology)
    new_ops: list[Operation] = []
    move_counter = 0

    ordered = process.topo_order()
    for op in ordered:
        for i, dep_id in enumerate(list(op.depends_on)):
            dep = process.op(dep_id)
            src = model.assignments[dep_id]
            dst = model.assignments[op.id]
            if src == dst:
                continue
            if arm is None:
                diagnostics.append(
                    Diagnostic(
                        code="NO_TRANSPORT",
                        message=(
                            f"labware must move {src} -> {dst} between "
                            f"{dep_id} and {op.id}, but the cell has no transport"
                        ),
                        failure_class=FailureClass.DESIGN_FLAW,
                        op_id=op.id,
                    )
                )
                continue
            shared = (set(dep.outputs) & set(op.inputs)) or set(dep.outputs) or set(op.inputs)
            labware_id = sorted(shared)[0] if shared else ""
            move_counter += 1
            move = Operation(
                id=f"move{move_counter}",
                action="move",
                params={"from": src, "to": dst, "labware": labware_id},
                inputs=[labware_id] if labware_id else [],
                outputs=[labware_id] if labware_id else [],
                depends_on=[dep_id],
                duration_s=20.0,
                sample_ids=list(op.sample_ids),
            )
            new_ops.append(move)
            model.assignments[move.id] = arm.id
            # Rewire: op now depends on the move, not directly on dep.
            op.depends_on[i] = move.id

    process.operations.extend(new_ops)


def _layout_decks(model: CellModel, diagnostics: list[Diagnostic]) -> None:
    for inst in model.topology.of_kind(InstrumentKind.LIQUID_HANDLER):
        slots = list(inst.metadata.get("deck_slots", range(1, inst.deck_slots + 1)))
        # Labware touched by operations assigned to this liquid handler.
        used: list[str] = []
        for op in model.process.operations:
            if model.assignments.get(op.id) != inst.id:
                continue
            for lw in op.inputs + op.outputs:
                if lw and lw not in used:
                    used.append(lw)
        # Every liquid-handler run needs at least one tiprack on deck.
        has_tiprack = any(
            model.process.labware_by_id(lw).kind == "tiprack" for lw in used
        )
        if not has_tiprack:
            tipracks = [lw.id for lw in model.process.labware if lw.kind == "tiprack"]
            if tipracks:
                used.append(tipracks[0])

        if len(used) > len(slots):
            diagnostics.append(
                Diagnostic(
                    code="DECK_OVERFLOW",
                    message=(
                        f"{inst.id} needs {len(used)} deck positions "
                        f"but has {len(slots)}"
                    ),
                    failure_class=FailureClass.DESIGN_FLAW,
                    instrument_id=inst.id,
                    detail={"needed": len(used), "available": len(slots)},
                )
            )
        layout = {slot: lw for slot, lw in zip(slots, used)}
        model.deck_layout[inst.id] = layout
