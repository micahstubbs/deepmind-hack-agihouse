"""Compile the cell model into a real Opentrons Protocol API v2 Python file.

This is Tier 2 made visible: the neutral cell model is compiled *outward* into
a machine-consumable artifact a human can import and run -- and that
``opentrons_simulate`` can validate (design doc sections 3, 9).

Only the liquid-handler operations become Opentrons commands; thermocycler,
microfluidic, and transport steps belong to other instruments and other
backends. The emitted file is genuine, runnable OT-2/Flex protocol code.
"""

from __future__ import annotations

from cellforge.model import CellModel, Instrument, InstrumentKind

_PIPETTE_MAX_UL = {
    "p20_single_gen2": 20,
    "p300_single_gen2": 300,
    "p1000_single_gen2": 1000,
}


def _pick_pipette(instrument: Instrument, volume_ul: float) -> tuple[str, str]:
    """Choose (mount, pipette_name) whose range fits the volume; prefer smallest."""
    pipettes: dict[str, str] = instrument.metadata.get("pipettes", {})
    candidates = sorted(
        pipettes.items(),
        key=lambda kv: _PIPETTE_MAX_UL.get(kv[1], 1e9),
    )
    for mount, name in candidates:
        if volume_ul <= _PIPETTE_MAX_UL.get(name, 1e9):
            return mount, name
    # Nothing fits exactly; fall back to the largest available.
    return candidates[-1] if candidates else ("right", "p300_single_gen2")


def _resolve_load_name(instrument: Instrument, kind: str, pipette_name: str | None) -> str:
    if kind == "tiprack" and pipette_name:
        return instrument.metadata.get("tiprack_load_name", {}).get(
            pipette_name, "opentrons_96_tiprack_300ul"
        )
    return instrument.metadata.get("labware", {}).get(kind, "corning_96_wellplate_360ul_flat")


def compile_opentrons_protocol(model: CellModel) -> str:
    """Return Opentrons API v2 Python source for the cell's liquid-handler steps."""
    handlers = [
        i
        for i in model.topology.of_kind(InstrumentKind.LIQUID_HANDLER)
        if i.id in model.deck_layout
    ]
    if not handlers:
        raise ValueError("no liquid handler with a deck layout to compile")
    inst = handlers[0]
    layout = model.deck_layout[inst.id]
    api_level = inst.metadata.get("api_level", "2.15")

    # Determine the pipettes we actually need from the transfer volumes.
    lh_ops = [
        op
        for op in model.process.topo_order()
        if model.assignments.get(op.id) == inst.id and op.action in ("transfer", "mix")
    ]
    needed_pipettes: dict[str, str] = {}  # mount -> name
    op_pipette: dict[str, tuple[str, str]] = {}
    for op in lh_ops:
        mount, name = _pick_pipette(inst, float(op.params.get("volume_ul", 0)))
        needed_pipettes[mount] = name
        op_pipette[op.id] = (mount, name)

    lines: list[str] = []
    lines.append("from opentrons import protocol_api")
    lines.append("")
    lines.append("metadata = {")
    lines.append(f"    \"protocolName\": \"{_protocol_name(model)}\",")
    lines.append("    \"author\": \"cellforge\",")
    lines.append(f"    \"description\": \"Compiled from the cellforge cell model for {inst.vendor} {inst.model}.\",")
    lines.append("}")
    lines.append("")
    lines.append("requirements = {\"robotType\": \"" + inst.metadata.get("robot", "OT-2") + "\", \"apiLevel\": \"" + api_level + "\"}")
    lines.append("")
    lines.append("")
    lines.append("def run(protocol: protocol_api.ProtocolContext):")

    # Load labware by deck slot.
    var_of_labware: dict[str, str] = {}
    tiprack_vars: list[str] = []
    # Resolve the tiprack load name using the first needed pipette.
    first_pipette = next(iter(needed_pipettes.values()), "p300_single_gen2")
    for slot, lw_id in sorted(layout.items()):
        lw = model.process.labware_by_id(lw_id)
        var = _safe_var(lw_id)
        var_of_labware[lw_id] = var
        load_name = _resolve_load_name(
            inst, lw.kind, first_pipette if lw.kind == "tiprack" else None
        )
        lines.append(f"    {var} = protocol.load_labware(\"{load_name}\", {slot})")
        if lw.kind == "tiprack":
            tiprack_vars.append(var)
    lines.append("")

    # Load pipettes.
    pipette_var: dict[str, str] = {}  # mount -> var
    tip_racks_expr = "[" + ", ".join(tiprack_vars) + "]" if tiprack_vars else "[]"
    for mount, name in needed_pipettes.items():
        var = f"pipette_{mount}"
        pipette_var[mount] = var
        lines.append(
            f"    {var} = protocol.load_instrument(\"{name}\", \"{mount}\", tip_racks={tip_racks_expr})"
        )
    lines.append("")

    # Emit the transfer/mix commands in dependency order.
    n_samples = _sample_count(model)
    for op in lh_ops:
        mount, _ = op_pipette[op.id]
        pvar = pipette_var[mount]
        volume = op.params.get("volume_ul", 0)
        src_var = _first_io_var(op.inputs, var_of_labware)
        dst_var = _first_io_var(op.outputs, var_of_labware)
        comment = f"    # {op.id}: {op.params.get('reagent', op.action)}"
        lines.append(comment)
        if op.action == "transfer" and src_var and dst_var:
            dest_wells = f"{dst_var}.wells()[:{n_samples}]" if n_samples else f"{dst_var}.wells()"
            lines.append(
                f"    {pvar}.transfer({volume}, {src_var}.wells()[0], {dest_wells})"
            )
        elif op.action == "mix" and dst_var:
            lines.append(f"    {pvar}.mix(3, {volume}, {dst_var}.wells()[0])")
        else:
            lines.append(f"    # (no liquid-handler command emitted for {op.id})")
    lines.append("")
    return "\n".join(lines)


def _protocol_name(model: CellModel) -> str:
    return "cellforge protocol"


def _sample_count(model: CellModel) -> int:
    for op in model.process.operations:
        if op.sample_ids:
            return len(op.sample_ids)
    return 0


def _first_io_var(refs: list[str], var_of_labware: dict[str, str]) -> str | None:
    for r in refs:
        if r in var_of_labware:
            return var_of_labware[r]
    return None


def _safe_var(name: str) -> str:
    return "lw_" + "".join(c if c.isalnum() else "_" for c in name)
