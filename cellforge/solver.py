"""The solver (grounding layer 2): assignment, transport, deck layout.

The agent proposes a Process; the solver decides which instrument runs each
operation, injects the transport (``move``) operations needed to carry labware
between instruments, and lays out the liquid-handler deck. It reports any
infeasibility as structured Diagnostics rather than guessing -- the repair loop
acts on those (design doc sections 2-3).
"""

from __future__ import annotations

from dataclasses import dataclass, field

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
