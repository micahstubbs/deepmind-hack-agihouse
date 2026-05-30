"""Tests for the Opentrons protocol compiler."""

import ast
import json
from pathlib import Path

import pytest

from cellforge.assay import AssaySpec, build_process
from cellforge.catalog import default_cell_instruments
from cellforge.compilers import compile_opentrons_protocol
from cellforge.model import CellModel, Topology
from cellforge.solver import solve

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "assay_pcr_prep.json"


def _solved_model() -> CellModel:
    topo = Topology()
    for inst in default_cell_instruments():
        topo.add(inst)
    process = build_process(AssaySpec.from_dict(json.loads(FIXTURE.read_text())))
    result = solve(process, topo)
    assert result.feasible
    return result.model


def test_compiled_protocol_is_valid_python():
    src = compile_opentrons_protocol(_solved_model())
    ast.parse(src)  # raises SyntaxError if the emitted code is malformed


def test_compiled_protocol_has_run_entrypoint_and_imports():
    src = compile_opentrons_protocol(_solved_model())
    assert "from opentrons import protocol_api" in src
    assert "def run(protocol: protocol_api.ProtocolContext):" in src
    assert "apiLevel" in src


def test_compiled_protocol_loads_labware_pipette_and_transfers():
    src = compile_opentrons_protocol(_solved_model())
    assert "load_labware" in src
    assert "load_instrument" in src
    assert ".transfer(" in src
    # The PCR-plate labware load name is resolved from the catalog.
    assert "biorad_96_wellplate_200ul_pcr" in src


def test_compiler_picks_small_pipette_for_small_volume():
    # add_template moves 2 ul -> should use the p20.
    src = compile_opentrons_protocol(_solved_model())
    assert "p20_single_gen2" in src


def test_compile_without_liquid_handler_raises():
    model = CellModel()
    with pytest.raises(ValueError):
        compile_opentrons_protocol(model)
