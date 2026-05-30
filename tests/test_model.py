"""Tests for the canonical cell model (the IR spine)."""

import pytest

from cellforge.model import (
    Capability,
    CellError,
    CellModel,
    Instrument,
    InstrumentKind,
    Labware,
    Operation,
    Process,
    Topology,
)


def test_instrument_supports_capability():
    inst = Instrument(
        id="ot2",
        kind=InstrumentKind.LIQUID_HANDLER,
        vendor="Opentrons",
        model="OT-2",
        capabilities=[Capability("transfer", {"max_volume_ul": 1000})],
    )
    cap = inst.supports("transfer")
    assert cap is not None
    assert cap.limits["max_volume_ul"] == 1000
    assert inst.supports("thermocycle") is None


def test_topology_lookup_and_filter():
    topo = Topology()
    topo.add(Instrument("ot2", InstrumentKind.LIQUID_HANDLER, "Opentrons", "OT-2"))
    topo.add(Instrument("tc", InstrumentKind.THERMOCYCLER, "Bio-Rad", "CFX"))
    assert topo.instrument("ot2").vendor == "Opentrons"
    assert len(topo.of_kind(InstrumentKind.THERMOCYCLER)) == 1
    with pytest.raises(CellError):
        topo.instrument("nope")


def test_process_topo_order_respects_dependencies():
    p = Process(
        operations=[
            Operation("c", "move", depends_on=["b"]),
            Operation("a", "transfer"),
            Operation("b", "transfer", depends_on=["a"]),
        ]
    )
    order = [o.id for o in p.topo_order()]
    assert order.index("a") < order.index("b") < order.index("c")


def test_process_topo_order_detects_cycle():
    p = Process(
        operations=[
            Operation("a", "transfer", depends_on=["b"]),
            Operation("b", "transfer", depends_on=["a"]),
        ]
    )
    with pytest.raises(CellError, match="cycle"):
        p.topo_order()


def test_process_topo_order_detects_dangling_dependency():
    p = Process(operations=[Operation("a", "transfer", depends_on=["ghost"])])
    with pytest.raises(CellError, match="unknown"):
        p.topo_order()


def test_labware_defaults_display_name():
    lw = Labware(id="pcr_plate", kind="pcr_plate")
    assert lw.display_name == "pcr_plate"


def test_cellmodel_assignment_lookup():
    model = CellModel()
    ot2 = model.topology.add(
        Instrument("ot2", InstrumentKind.LIQUID_HANDLER, "Opentrons", "OT-2")
    )
    model.process.operations.append(Operation("op1", "transfer"))
    with pytest.raises(CellError):
        model.assigned_instrument("op1")
    model.assignments["op1"] = "ot2"
    assert model.assigned_instrument("op1") is ot2
