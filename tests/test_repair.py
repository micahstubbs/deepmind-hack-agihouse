"""Tests for the propose -> validate -> repair loop."""

import json
from pathlib import Path

from cellforge.assay import AssaySpec
from cellforge.catalog import default_cell_instruments, opentrons_ot2, transport_arm
from cellforge.repair import design_cell

FIXTURE_PCR = Path(__file__).resolve().parents[1] / "fixtures" / "assay_pcr_prep.json"
FIXTURE_REPAIR = Path(__file__).resolve().parents[1] / "fixtures" / "assay_repair_demo.json"


def test_clean_assay_needs_no_repair():
    spec = AssaySpec.from_dict(json.loads(FIXTURE_PCR.read_text()))
    result = design_cell(spec, default_cell_instruments())
    assert result.feasible
    assert result.repairs == []
    assert result.iterations == 1
    assert "def run(" in result.protocol_src


def test_repair_loop_adds_flex_for_high_volume():
    # OT-2 (max 300ul) cannot do an 800ul transfer; the loop should add a Flex.
    spec = AssaySpec.from_dict(json.loads(FIXTURE_REPAIR.read_text()))
    result = design_cell(spec, [opentrons_ot2(), transport_arm()])
    assert result.feasible
    assert any("Flex" in r for r in result.repairs)
    assert result.iterations >= 2
    # The high-volume transfer is now assigned to the Flex.
    fill = result.model.assignments["fill_buffer"]
    assert result.model.topology.instrument(fill).model == "Flex"


def test_repair_audit_log_records_each_iteration():
    spec = AssaySpec.from_dict(json.loads(FIXTURE_REPAIR.read_text()))
    result = design_cell(spec, [opentrons_ot2(), transport_arm()])
    assert len(result.audit_log) == result.iterations
    assert "VOLUME_EXCEEDS_CAPABILITY" in result.audit_log[0]["errors"]


def test_unrepairable_design_reports_infeasible():
    # No thermocycler anywhere and no rule to synthesize one.
    spec = AssaySpec(
        name="impossible",
        labware=[{"id": "p", "kind": "pcr_plate"}],
        steps=[{"action": "thermocycle", "params": {"cycles": 5, "input": "p", "output": "p"}}],
    )
    result = design_cell(spec, [opentrons_ot2(), transport_arm()])
    assert not result.feasible
    assert any(d.code == "NO_CAPABLE_INSTRUMENT" for d in result.diagnostics)
