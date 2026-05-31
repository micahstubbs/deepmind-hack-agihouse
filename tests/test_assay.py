"""Tests for assay -> Process compilation."""

import json
from pathlib import Path

import pytest

from cellforge.assay import AssaySpec, build_process
from cellforge.model import CellError

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "assay_pcr_prep.json"


def _pcr_spec() -> AssaySpec:
    return AssaySpec.from_dict(json.loads(FIXTURE.read_text()))


def test_fixture_spec_loads():
    spec = _pcr_spec()
    assert spec.name == "PCR amplification prep"
    assert len(spec.steps) == 4
    assert spec.samples == ["S001", "S002", "S003", "S004"]


def test_build_process_chains_steps_in_order():
    process = build_process(_pcr_spec())
    order = [o.id for o in process.topo_order()]
    assert order == ["add_mastermix", "add_template", "amplify", "cleanup"]


def test_build_process_propagates_sample_ids():
    process = build_process(_pcr_spec())
    for op in process.operations:
        assert op.sample_ids == ["S001", "S002", "S003", "S004"]


def test_build_process_extracts_labware_io():
    process = build_process(_pcr_spec())
    mastermix = process.op("add_mastermix")
    assert mastermix.inputs == ["reagents"]
    assert mastermix.outputs == ["pcr_plate"]


def test_build_process_estimates_nonzero_durations():
    process = build_process(_pcr_spec())
    assert process.op("amplify").duration_s == 30 * 90.0
    assert process.op("add_mastermix").duration_s > 0


def test_unknown_labware_reference_is_rejected():
    spec = AssaySpec(
        name="bad",
        labware=[{"id": "a", "kind": "plate"}],
        steps=[{"action": "transfer", "params": {"source": "ghost", "dest": "a"}}],
    )
    with pytest.raises(CellError, match="unknown labware"):
        build_process(spec)


def test_missing_required_keys_rejected():
    with pytest.raises(CellError, match="missing required keys"):
        AssaySpec.from_dict({"labware": []})
