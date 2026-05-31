"""Validation (grounding layers 1-3), cheapest checks first.

Two backends:
  - ``structural`` — always available. Catalog + solver-output checks: every op
    assigned, capability match, volume within limits, deck fits, transport sane.
  - ``opentrons_simulate`` — the *real* Opentrons simulator, used when the
    ``opentrons`` package is importable. Catches errors the structural layer
    can't (design doc section 2: fail fast at the cheapest layer).

The expensive backend is optional so the slice runs with zero lab dependencies;
when present it is the authority on the compiled protocol.
"""

from __future__ import annotations

from cellforge.compilers import compile_opentrons_protocol
from cellforge.diagnostics import Diagnostic, FailureClass
from cellforge.model import CellModel, InstrumentKind


def validate_structural(model: CellModel) -> list[Diagnostic]:
    """Cheap, always-available checks over the solved cell model."""
    diags: list[Diagnostic] = []
    topo = model.topology

    for op in model.process.operations:
        inst_id = model.assignments.get(op.id)
        if inst_id is None:
            diags.append(
                Diagnostic(
                    code="UNASSIGNED_OPERATION",
                    message=f"operation '{op.id}' ({op.action}) has no instrument",
                    op_id=op.id,
                )
            )
            continue
        inst = topo.instrument(inst_id)
        cap = inst.supports(op.action)
        if cap is None:
            diags.append(
                Diagnostic(
                    code="CAPABILITY_MISMATCH",
                    message=f"{inst.id} cannot perform '{op.action}'",
                    op_id=op.id,
                    instrument_id=inst.id,
                )
            )
            continue
        vol = op.params.get("volume_ul")
        if vol is not None and "max_volume_ul" in cap.limits and vol > cap.limits["max_volume_ul"]:
            diags.append(
                Diagnostic(
                    code="VOLUME_EXCEEDS_CAPABILITY",
                    message=f"{inst.id} max {cap.limits['max_volume_ul']}ul < requested {vol}ul",
                    op_id=op.id,
                    instrument_id=inst.id,
                    detail={"volume_ul": vol, "max_volume_ul": cap.limits["max_volume_ul"]},
                )
            )

        # Typed per-instrument capability schema (grounding layer 1 enrichment).
        # Catches what the volume check can't: missing required params, bad types,
        # out-of-range cycles/temps, etc. Capabilities with no schema pass freely.
        for violation in cap.validate_params(op.params):
            # Avoid double-reporting the volume-over-max case already flagged above.
            if vol is not None and "max_volume_ul" in cap.limits and "volume_ul" in violation:
                continue
            diags.append(
                Diagnostic(
                    code="SCHEMA_VIOLATION",
                    message=f"{inst.id} {op.action}: {violation}",
                    op_id=op.id,
                    instrument_id=inst.id,
                    failure_class=FailureClass.DESIGN_FLAW,
                    detail={"violation": violation, "action": op.action},
                )
            )

    # Deck layout sanity for every liquid handler.
    for inst in topo.of_kind(InstrumentKind.LIQUID_HANDLER):
        layout = model.deck_layout.get(inst.id)
        if layout is None:
            continue
        slots = inst.metadata.get("deck_slots", list(range(1, inst.deck_slots + 1)))
        if len(layout) > len(slots):
            diags.append(
                Diagnostic(
                    code="DECK_OVERFLOW",
                    message=f"{inst.id} deck has {len(slots)} slots but {len(layout)} labware",
                    instrument_id=inst.id,
                )
            )
        kinds = {model.process.labware_by_id(lw).kind for lw in layout.values()}
        does_lh_work = any(
            model.assignments.get(op.id) == inst.id and op.action in ("transfer", "mix")
            for op in model.process.operations
        )
        if does_lh_work and "tiprack" not in kinds:
            diags.append(
                Diagnostic(
                    code="NO_TIPRACK",
                    message=f"{inst.id} pipettes but has no tiprack on deck",
                    instrument_id=inst.id,
                )
            )
    return diags


def opentrons_available() -> bool:
    try:
        import opentrons.simulate  # noqa: F401
        return True
    except Exception:
        return False


def validate_opentrons_simulation(model: CellModel) -> list[Diagnostic]:
    """Run the compiled protocol through the real Opentrons simulator if present.

    Returns an INFO diagnostic (not an error) when opentrons is not installed,
    so the structural layer remains the gate in a hardware-free environment.
    """
    try:
        from opentrons.simulate import simulate
    except Exception:
        return [
            Diagnostic(
                code="SIM_BACKEND_UNAVAILABLE",
                message="opentrons not installed; relying on structural validation",
                severity="info",
                failure_class=FailureClass.CONFIG,
            )
        ]

    src = compile_opentrons_protocol(model)
    import io

    try:
        simulate(io.StringIO(src))
        return [
            Diagnostic(
                code="SIM_OK",
                message="opentrons_simulate accepted the compiled protocol",
                severity="info",
                failure_class=FailureClass.CONFIG,
            )
        ]
    except Exception as exc:  # protocol error surfaced by the real simulator
        return [
            Diagnostic(
                code="SIM_PROTOCOL_ERROR",
                message=f"opentrons_simulate rejected the protocol: {exc}",
                failure_class=FailureClass.CONFIG,
                detail={"exception": type(exc).__name__},
            )
        ]


def validate(model: CellModel, *, run_opentrons_sim: bool = False) -> list[Diagnostic]:
    """Cheap structural checks first; the expensive simulator only if asked."""
    diags = validate_structural(model)
    # Only spend the expensive simulator when the cheap layer is clean.
    if run_opentrons_sim and not any(d.is_error for d in diags):
        diags.extend(validate_opentrons_simulation(model))
    return diags
