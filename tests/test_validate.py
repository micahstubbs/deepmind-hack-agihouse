"""Tests for the validation layers."""

import json
from pathlib import Path

from cellforge.assay import AssaySpec, build_process
from cellforge.catalog import default_cell_instruments, opentrons_ot2
from cellforge.model import CellModel, Instrument, InstrumentKind, Operation, Topology
from cellforge.solver import solve
from cellforge.validate import (
    opentrons_available,
    validate,
    validate_opentrons_simulation,
    validate_structural,
)

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "assay_pcr_prep.json"


def _solved():
    topo = Topology()
    for inst in default_cell_instruments():
        topo.add(inst)
    process = build_process(AssaySpec.from_dict(json.loads(FIXTURE.read_text())))
    return solve(process, topo).model


def test_structural_validation_passes_for_good_model():
    diags = validate_structural(_solved())
    assert not any(d.is_error for d in diags)


def test_structural_validation_flags_unassigned_operation():
    model = CellModel()
    model.topology.add(opentrons_ot2())
    model.process.operations.append(Operation("orphan", "transfer"))
    diags = validate_structural(model)
    assert any(d.code == "UNASSIGNED_OPERATION" for d in diags)


def test_structural_validation_flags_capability_mismatch():
    model = CellModel()
    ot2 = opentrons_ot2()
    model.topology.add(ot2)
    model.process.operations.append(Operation("bad", "thermocycle"))
    model.assignments["bad"] = ot2.id  # OT-2 can't thermocycle
    diags = validate_structural(model)
    assert any(d.code == "CAPABILITY_MISMATCH" for d in diags)


def test_opentrons_simulation_degrades_gracefully_when_absent():
    diags = validate_opentrons_simulation(_solved())
    # Either the real simulator ran (SIM_OK) or it's unavailable (info, not error).
    assert not any(d.is_error for d in diags)
    if not opentrons_available():
        assert any(d.code == "SIM_BACKEND_UNAVAILABLE" for d in diags)


def test_validate_skips_expensive_sim_when_structural_fails():
    model = CellModel()
    model.process.operations.append(Operation("orphan", "transfer"))
    diags = validate(model, run_opentrons_sim=True)
    # structural error present, sim not attempted
    assert any(d.code == "UNASSIGNED_OPERATION" for d in diags)
    assert not any(d.code.startswith("SIM_") for d in diags)
