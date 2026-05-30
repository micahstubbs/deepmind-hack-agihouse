"""Tests for the solver: assignment, transport injection, deck layout."""

import json
from pathlib import Path

from cellforge.assay import AssaySpec, build_process
from cellforge.catalog import default_cell_instruments, opentrons_ot2, transport_arm
from cellforge.model import InstrumentKind, Process, Topology
from cellforge.solver import solve

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "assay_pcr_prep.json"


def _cell_topology() -> Topology:
    topo = Topology()
    for inst in default_cell_instruments():
        topo.add(inst)
    return topo


def _pcr_process() -> Process:
    return build_process(AssaySpec.from_dict(json.loads(FIXTURE.read_text())))


def test_solve_assigns_each_science_op_to_right_paradigm():
    result = solve(_pcr_process(), _cell_topology())
    assert result.feasible
    a = result.model.assignments
    assert result.model.topology.instrument(a["add_mastermix"]).kind is InstrumentKind.LIQUID_HANDLER
    assert result.model.topology.instrument(a["amplify"]).kind is InstrumentKind.THERMOCYCLER
    assert result.model.topology.instrument(a["cleanup"]).kind is InstrumentKind.MICROFLUIDIC


def test_solve_injects_transport_between_instruments():
    result = solve(_pcr_process(), _cell_topology())
    moves = [o for o in result.model.process.operations if o.action == "move"]
    # ot2 -> thermocycler, and thermocycler -> microfluidic.
    assert len(moves) == 2
    for m in moves:
        assert result.model.topology.instrument(result.model.assignments[m.id]).kind is InstrumentKind.TRANSPORT
        assert m.params["from"] != m.params["to"]


def test_injected_moves_preserve_topological_order():
    result = solve(_pcr_process(), _cell_topology())
    order = [o.id for o in result.model.process.topo_order()]
    # amplify must come after the move that delivers the plate to the thermocycler.
    move_before_amplify = result.model.process.op("amplify").depends_on[0]
    assert order.index(move_before_amplify) < order.index("amplify")


def test_solve_lays_out_liquid_handler_deck_with_tiprack():
    result = solve(_pcr_process(), _cell_topology())
    layout = result.model.deck_layout["ot2"]
    assert "tips" in layout.values()
    assert "pcr_plate" in layout.values()


def test_solve_reports_volume_exceeds_capability():
    # OT-2 maxes at 300 ul; ask for 800.
    spec = AssaySpec(
        name="too big",
        labware=[{"id": "res", "kind": "reservoir"}, {"id": "plate", "kind": "plate"}],
        steps=[{"action": "transfer", "params": {"volume_ul": 800, "source": "res", "dest": "plate"}}],
    )
    topo = Topology()
    topo.add(opentrons_ot2())
    topo.add(transport_arm())
    result = solve(build_process(spec), topo)
    assert not result.feasible
    assert any(d.code == "VOLUME_EXCEEDS_CAPABILITY" for d in result.diagnostics)


def test_solve_reports_missing_capability():
    spec = AssaySpec(
        name="no thermocycler",
        labware=[{"id": "plate", "kind": "pcr_plate"}],
        steps=[{"action": "thermocycle", "params": {"cycles": 10, "input": "plate", "output": "plate"}}],
    )
    topo = Topology()
    topo.add(opentrons_ot2())
    result = solve(build_process(spec), topo)
    assert any(d.code == "NO_CAPABLE_INSTRUMENT" for d in result.diagnostics)
