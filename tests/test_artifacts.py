"""Tests for the advisory artifacts (Tier 1 views)."""

import json
from pathlib import Path

from cellforge.artifacts import (
    bill_of_materials,
    deck_layout_diagram,
    throughput_estimate,
)
from cellforge.assay import AssaySpec
from cellforge.catalog import default_cell_instruments
from cellforge.repair import design_cell

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "assay_pcr_prep.json"


def _model():
    spec = AssaySpec.from_dict(json.loads(FIXTURE.read_text()))
    return design_cell(spec, default_cell_instruments()).model


def test_deck_diagram_shows_slots_and_labware():
    diagram = deck_layout_diagram(_model())
    assert "OT-2" in diagram
    assert "pcr_plate" in diagram
    assert "trash" in diagram


def test_bom_lists_used_instruments_with_costs():
    bom = bill_of_materials(_model())
    vendors = {r["vendor"] for r in bom}
    assert "Opentrons" in vendors
    assert "Bio-Rad" in vendors
    assert all(r["unit_cost_usd"] > 0 for r in bom)


def test_throughput_estimate_is_positive():
    t = throughput_estimate(_model())
    assert t["samples_per_run"] == 4
    assert t["makespan_s"] > 0
    assert t["samples_per_hour"] > 0
