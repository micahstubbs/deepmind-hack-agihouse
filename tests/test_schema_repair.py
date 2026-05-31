"""Integration tests: capability schemas drive validation + repair (W1 / udc)."""

import json
from pathlib import Path

from cellforge.assay import AssaySpec, build_process
from cellforge.catalog import default_cell_instruments, opentrons_ot2, transport_arm
from cellforge.model import (
    CellModel,
    Instrument,
    InstrumentKind,
    Operation,
    Topology,
)
from cellforge.repair import design_cell
from cellforge.solver import solve
from cellforge.validate import validate, validate_structural

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "assay_pcr_prep.json"


def _solved_pcr():
    topo = Topology()
    for inst in default_cell_instruments():
        topo.add(inst)
    process = build_process(AssaySpec.from_dict(json.loads(FIXTURE.read_text())))
    return solve(process, topo).model


def test_good_model_has_no_schema_violation():
    diags = validate_structural(_solved_pcr())
    assert not any(d.code == "SCHEMA_VIOLATION" for d in diags)
    assert not any(d.is_error for d in diags)


def test_out_of_range_cycles_flagged_by_schema():
    # Thermocycler schema caps cycles at 99; ask for 200.
    model = CellModel()
    from cellforge.catalog import biorad_cfx

    tc = biorad_cfx()
    model.topology.add(tc)
    model.process.operations.append(
        Operation("amplify", "thermocycle", params={"cycles": 200})
    )
    model.assignments["amplify"] = tc.id
    diags = validate_structural(model)
    sv = [d for d in diags if d.code == "SCHEMA_VIOLATION"]
    assert sv and "cycles" in sv[0].message


def test_missing_required_param_flagged_by_schema():
    # Opentrons transfer schema requires volume_ul.
    model = CellModel()
    ot2 = opentrons_ot2()
    model.topology.add(ot2)
    model.process.operations.append(Operation("t", "transfer", params={}))
    model.assignments["t"] = ot2.id
    diags = validate_structural(model)
    assert any(d.code == "SCHEMA_VIOLATION" and "required" in d.message for d in diags)


def test_schema_volume_violation_is_repairable_via_flex():
    # 800 ul transfer: OT-2 schema max is 300 ul -> repair loop should add a Flex.
    spec = AssaySpec(
        name="hi-vol",
        labware=[{"id": "res", "kind": "reservoir"}, {"id": "plate", "kind": "plate"}],
        steps=[{"action": "transfer", "params": {"volume_ul": 800, "source": "res", "dest": "plate"}}],
    )
    result = design_cell(spec, [opentrons_ot2(), transport_arm()])
    assert result.feasible
    assert any("Flex" in r for r in result.repairs)
