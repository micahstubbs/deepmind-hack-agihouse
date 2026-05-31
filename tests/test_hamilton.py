"""Tests for the Hamilton STAR VENUS pseudo-method compiler.

Proves the IR is not Opentrons-shaped: the same cell model compiles to a
second vendor backend (design doc sections 3 and 7).
"""

import json
from pathlib import Path

import pytest

from cellforge.assay import AssaySpec, build_process
from cellforge.catalog import hamilton_star, biorad_cfx, microfluidic_subcell, transport_arm
from cellforge.compilers import compile_hamilton_protocol
from cellforge.model import CellModel, Topology
from cellforge.solver import solve

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "assay_pcr_prep.json"


def _hamilton_cell_instruments():
    """Hamilton STAR-based cell: same assay roles, different vendor."""
    return [
        hamilton_star(),
        biorad_cfx(),
        microfluidic_subcell(),
        transport_arm(),
    ]


def _solved_model() -> CellModel:
    topo = Topology()
    for inst in _hamilton_cell_instruments():
        topo.add(inst)
    process = build_process(AssaySpec.from_dict(json.loads(FIXTURE.read_text())))
    result = solve(process, topo)
    assert result.feasible, f"Solve was not feasible: {result.diagnostics}"
    return result.model


# ---------------------------------------------------------------------------
# Basics: output is non-empty text that names Hamilton / VENUS
# ---------------------------------------------------------------------------


def test_output_is_non_empty_string():
    text = compile_hamilton_protocol(_solved_model())
    assert isinstance(text, str)
    assert len(text.strip()) > 0


def test_output_names_hamilton_and_venus():
    text = compile_hamilton_protocol(_solved_model())
    lower = text.lower()
    assert "hamilton" in lower
    assert "venus" in lower


# ---------------------------------------------------------------------------
# Structure: labware deck / sequence declaration block
# ---------------------------------------------------------------------------


def test_output_contains_labware_section():
    text = compile_hamilton_protocol(_solved_model())
    # The emitted method should declare sequences / labware positions.
    assert "Sequence" in text or "sequence" in text or "Labware" in text or "labware" in text


def test_output_references_known_labware_ids():
    model = _solved_model()
    text = compile_hamilton_protocol(model)
    # Every labware that ended up on the Hamilton deck should appear in the output.
    inst_id = "hamilton_star"
    layout = model.deck_layout.get(inst_id, {})
    for lw_id in layout.values():
        assert lw_id in text, f"labware id {lw_id!r} not found in emitted method"


# ---------------------------------------------------------------------------
# Structure: liquid-handling steps
# ---------------------------------------------------------------------------


def test_output_contains_transfer_steps():
    text = compile_hamilton_protocol(_solved_model())
    # The emitted method must reference transfer steps.
    assert "transfer" in text.lower() or "Transfer" in text or "Aspirate" in text or "Dispense" in text


def test_output_contains_channel_or_pipette_info():
    text = compile_hamilton_protocol(_solved_model())
    # Hamilton pipetting commands include a channel count or channel descriptor.
    lower = text.lower()
    assert "channel" in lower or "pipette" in lower or "tip" in lower


def test_liquid_handler_steps_are_ordered():
    """Operations should appear in dependency order."""
    text = compile_hamilton_protocol(_solved_model())
    # add_mastermix depends-on nothing; add_template depends-on nothing but
    # conventionally comes after. Both must appear before amplify.
    # Simple proxy: add_mastermix appears before amplify in the text.
    if "add_mastermix" in text and "amplify" in text:
        assert text.index("add_mastermix") < text.index("amplify")


# ---------------------------------------------------------------------------
# Error case: no liquid handler with a deck layout
# ---------------------------------------------------------------------------


def test_compile_without_liquid_handler_raises():
    model = CellModel()
    with pytest.raises(ValueError):
        compile_hamilton_protocol(model)


def test_compile_without_deck_layout_raises():
    """A Hamilton STAR in the topology but no deck layout assigned raises."""
    topo = Topology()
    topo.add(hamilton_star())
    process = build_process(AssaySpec.from_dict(json.loads(FIXTURE.read_text())))
    # Build the model manually without calling solve so deck_layout stays empty.
    model = CellModel(topology=topo, process=process)
    with pytest.raises(ValueError):
        compile_hamilton_protocol(model)
