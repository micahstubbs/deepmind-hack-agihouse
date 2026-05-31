"""Advisory artifacts (Tier 1): the human-facing views over the cell model.

Three personas, one model (design doc section 1): the deck diagram for the
automation engineer, the bill of materials for the director, and the throughput
estimate for capacity planning.
"""

from __future__ import annotations

from cellforge.model import CellModel, InstrumentKind

# OT-2 deck is a 3-wide grid; render it the way it sits on the bench.
_OT2_GRID = [[10, 11, 12], [7, 8, 9], [4, 5, 6], [1, 2, 3]]


def deck_layout_diagram(model: CellModel) -> str:
    """ASCII deck map for the first liquid handler with a layout."""
    handlers = [
        i for i in model.topology.of_kind(InstrumentKind.LIQUID_HANDLER)
        if i.id in model.deck_layout
    ]
    if not handlers:
        return "(no liquid-handler deck to render)"
    # Prefer the handler that actually has labware on its deck (the one doing work).
    inst = max(handlers, key=lambda i: len(model.deck_layout.get(i.id, {})))
    layout = model.deck_layout[inst.id]

    header = f"Deck layout — {inst.vendor} {inst.model} ({inst.id})"

    # The ASCII grid is OT-2 specific (slots 1-12). Only use it for actual
    # OT-2 decks; otherwise render a neutral slot-ordered list so no labware is
    # dropped or made to look like it sits on an OT-2 grid.
    grid_slots = {s for row in _OT2_GRID for s in row}
    is_ot2 = inst.vendor == "Opentrons" and inst.model == "OT-2"
    if not is_ot2 or (layout and not set(layout).issubset(grid_slots)):
        lines = [header]
        for slot, lw in sorted(layout.items()):
            lines.append(f"  slot {slot:>2}: {lw}")
        return "\n".join(lines)

    lines = [header]
    for row in _OT2_GRID:
        cells = []
        for slot in row:
            if slot == 12:
                label = "trash"
            else:
                label = layout.get(slot, "")
            cells.append(f"[{slot:>2}] {label:<26}")
        lines.append("  ".join(cells).rstrip())
    return "\n".join(lines)


def bill_of_materials(model: CellModel) -> list[dict]:
    """One row per instrument actually used by the design."""
    used_ids = set(model.assignments.values())
    rows = []
    for inst_id in sorted(used_ids):
        inst = model.topology.instrument(inst_id)
        rows.append(
            {
                "id": inst.id,
                "vendor": inst.vendor,
                "model": inst.model,
                "kind": inst.kind.value,
                "unit_cost_usd": inst.unit_cost_usd,
            }
        )
    return rows


def bom_table(model: CellModel) -> str:
    rows = bill_of_materials(model)
    lines = ["Bill of materials:"]
    for r in rows:
        lines.append(
            f"  - {r['vendor']:<16} {r['model']:<14} "
            f"({r['kind']:<14}) ${r['unit_cost_usd']:>10,.0f}"
        )
    total = sum(r["unit_cost_usd"] for r in rows)
    lines.append(f"  {'TOTAL':<48} ${total:>10,.0f}")
    return "\n".join(lines)


def throughput_estimate(model: CellModel) -> dict:
    """Makespan + samples/hour for the (sequential) plate-based process."""
    makespan_s = sum(op.duration_s for op in model.process.operations)
    samples = 0
    for op in model.process.operations:
        if op.sample_ids:
            samples = len(op.sample_ids)
            break
    hours = makespan_s / 3600.0 if makespan_s else 0.0
    return {
        "makespan_s": round(makespan_s, 1),
        "makespan_min": round(makespan_s / 60.0, 1),
        "samples_per_run": samples,
        "samples_per_hour": round(samples / hours, 1) if hours else 0.0,
    }


def throughput_summary(model: CellModel) -> str:
    t = throughput_estimate(model)
    return (
        f"Throughput: {t['samples_per_run']} samples/run, "
        f"makespan {t['makespan_min']} min "
        f"(~{t['samples_per_hour']} samples/hour)."
    )
