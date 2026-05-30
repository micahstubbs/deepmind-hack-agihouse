"""Tests for the NL -> AssaySpec front-end (design doc section 9, step 1).

The deterministic heuristic parser must produce an AssaySpec that
``build_process`` accepts and compiles to an ordered Process DAG.
"""

from __future__ import annotations

import pytest

from cellforge.assay import AssaySpec, build_process
from cellforge.nl_frontend import assay_spec_from_text


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

PCR_DESCRIPTION = """\
PCR amplification prep
for samples S001-S004
add 18 ul mastermix to the pcr plate from reagents
dispense 2 ul template into the pcr plate from samples
thermocycle 30 cycles at 95/55/72
clean up on the microfluidic
"""


# ---------------------------------------------------------------------------
# Basic contract: returns an AssaySpec
# ---------------------------------------------------------------------------


def test_returns_assay_spec_instance():
    spec = assay_spec_from_text(PCR_DESCRIPTION)
    assert isinstance(spec, AssaySpec)


def test_name_extracted_from_first_meaningful_line():
    spec = assay_spec_from_text(PCR_DESCRIPTION)
    assert spec.name  # non-empty


# ---------------------------------------------------------------------------
# Sample expansion
# ---------------------------------------------------------------------------


def test_sample_range_expansion():
    spec = assay_spec_from_text("run assay\nfor samples S001-S004\n")
    assert spec.samples == ["S001", "S002", "S003", "S004"]


def test_sample_count_phrase():
    spec = assay_spec_from_text("run assay\n4 samples\n")
    assert len(spec.samples) == 4


def test_sample_range_longer():
    spec = assay_spec_from_text("run assay\nfor samples S003-S008\n")
    assert spec.samples == [f"S{n:03d}" for n in range(3, 9)]


def test_no_sample_phrase_gives_empty_list():
    spec = assay_spec_from_text("run assay\nadd 5 ul buffer to plate from reagents\n")
    assert spec.samples == []


# ---------------------------------------------------------------------------
# Transfer step parsing
# ---------------------------------------------------------------------------


def test_transfer_step_detected():
    spec = assay_spec_from_text(
        "my assay\nadd 18 ul mastermix to the pcr plate from reagents\n"
    )
    actions = [s["action"] for s in spec.steps]
    assert "transfer" in actions


def test_transfer_volume_parsed():
    spec = assay_spec_from_text(
        "my assay\nadd 18 ul mastermix to the pcr plate from reagents\n"
    )
    transfers = [s for s in spec.steps if s["action"] == "transfer"]
    assert transfers[0]["params"]["volume_ul"] == 18


def test_transfer_reagent_captured():
    spec = assay_spec_from_text(
        "my assay\nadd 18 ul mastermix to the pcr plate from reagents\n"
    )
    transfers = [s for s in spec.steps if s["action"] == "transfer"]
    assert transfers[0]["params"]["reagent"] == "mastermix"


def test_transfer_dest_captured():
    spec = assay_spec_from_text(
        "my assay\nadd 18 ul mastermix to the pcr plate from reagents\n"
    )
    transfers = [s for s in spec.steps if s["action"] == "transfer"]
    assert transfers[0]["params"]["dest"] == "pcr_plate"


def test_transfer_source_captured():
    spec = assay_spec_from_text(
        "my assay\nadd 18 ul mastermix to the pcr plate from reagents\n"
    )
    transfers = [s for s in spec.steps if s["action"] == "transfer"]
    assert transfers[0]["params"]["source"] == "reagents"


def test_dispense_synonym_also_parses():
    spec = assay_spec_from_text(
        "my assay\ndispense 2 ul template into the pcr plate from samples\n"
    )
    transfers = [s for s in spec.steps if s["action"] == "transfer"]
    assert len(transfers) == 1
    assert transfers[0]["params"]["volume_ul"] == 2
    assert transfers[0]["params"]["reagent"] == "template"


# ---------------------------------------------------------------------------
# Thermocycle step parsing
# ---------------------------------------------------------------------------


def test_thermocycle_step_detected():
    spec = assay_spec_from_text("my assay\nthermocycle 30 cycles at 95/55/72\n")
    actions = [s["action"] for s in spec.steps]
    assert "thermocycle" in actions


def test_thermocycle_cycles_parsed():
    spec = assay_spec_from_text("my assay\nthermocycle 30 cycles at 95/55/72\n")
    tc = next(s for s in spec.steps if s["action"] == "thermocycle")
    assert tc["params"]["cycles"] == 30


def test_thermocycle_temps_parsed():
    spec = assay_spec_from_text("my assay\nthermocycle 30 cycles at 95/55/72\n")
    tc = next(s for s in spec.steps if s["action"] == "thermocycle")
    assert tc["params"]["denature_c"] == 95
    assert tc["params"]["anneal_c"] == 55
    assert tc["params"]["extend_c"] == 72


def test_thermocycle_without_temps():
    """Cycles-only phrasing should still produce a thermocycle step."""
    spec = assay_spec_from_text("my assay\nrun 30 PCR cycles\n")
    tc = next((s for s in spec.steps if s["action"] == "thermocycle"), None)
    assert tc is not None
    assert tc["params"]["cycles"] == 30


# ---------------------------------------------------------------------------
# Microfluidic cleanup step
# ---------------------------------------------------------------------------


def test_cleanup_step_detected():
    spec = assay_spec_from_text(
        "my assay\nadd 5 ul buffer to pcr_plate from reagents\nclean up on the microfluidic\n"
    )
    actions = [s["action"] for s in spec.steps]
    assert "microfluidic_cleanup" in actions


# ---------------------------------------------------------------------------
# Labware inference
# ---------------------------------------------------------------------------


def test_labware_inferred_from_sources_and_dests():
    spec = assay_spec_from_text(
        "my assay\nadd 18 ul mastermix to pcr_plate from reagents\n"
    )
    lw_ids = {lw["id"] for lw in spec.labware}
    assert "pcr_plate" in lw_ids
    assert "reagents" in lw_ids


def test_labware_deduplicated():
    """Same labware id appearing in two transfer lines is listed only once."""
    text = (
        "my assay\n"
        "add 18 ul mastermix to pcr_plate from reagents\n"
        "dispense 2 ul template into pcr_plate from samples\n"
    )
    spec = assay_spec_from_text(text)
    lw_ids = [lw["id"] for lw in spec.labware]
    assert lw_ids.count("pcr_plate") == 1


# ---------------------------------------------------------------------------
# Full PCR description -> build_process integration
# ---------------------------------------------------------------------------


def test_pcr_description_build_process_succeeds():
    """The canonical PCR description must compile end-to-end without error."""
    spec = assay_spec_from_text(PCR_DESCRIPTION)
    process = build_process(spec)
    assert process is not None


def test_pcr_description_step_order():
    """Steps must appear in declaration order."""
    spec = assay_spec_from_text(PCR_DESCRIPTION)
    process = build_process(spec)
    actions = [op.action for op in process.topo_order()]
    # transfer, transfer, thermocycle, microfluidic_cleanup
    assert actions.index("thermocycle") > actions.index("transfer")
    assert actions.index("microfluidic_cleanup") > actions.index("thermocycle")


def test_pcr_description_sample_ids_propagated():
    spec = assay_spec_from_text(PCR_DESCRIPTION)
    process = build_process(spec)
    for op in process.operations:
        assert op.sample_ids == ["S001", "S002", "S003", "S004"]


def test_pcr_description_has_four_steps():
    spec = assay_spec_from_text(PCR_DESCRIPTION)
    process = build_process(spec)
    assert len(process.operations) == 4


def test_pcr_description_labware_in_process():
    spec = assay_spec_from_text(PCR_DESCRIPTION)
    process = build_process(spec)
    lw_ids = {lw.id for lw in process.labware}
    assert "pcr_plate" in lw_ids


# ---------------------------------------------------------------------------
# Edge cases / robustness
# ---------------------------------------------------------------------------


def test_empty_string_returns_valid_spec():
    spec = assay_spec_from_text("")
    assert isinstance(spec, AssaySpec)
    assert spec.steps == []


def test_unrecognized_lines_are_ignored():
    """Lines that don't match any pattern must not raise exceptions."""
    spec = assay_spec_from_text(
        "my assay\nxyzzy quux blorp 999\nblah blah blah\n"
    )
    assert isinstance(spec, AssaySpec)
    assert spec.steps == []


def test_whitespace_only_input():
    spec = assay_spec_from_text("   \n\n\t\n")
    assert isinstance(spec, AssaySpec)


def test_multiple_transfers_produce_multiple_steps():
    text = (
        "my assay\n"
        "add 18 ul mastermix to pcr_plate from reagents\n"
        "add 2 ul template to pcr_plate from samples\n"
    )
    spec = assay_spec_from_text(text)
    transfers = [s for s in spec.steps if s["action"] == "transfer"]
    assert len(transfers) == 2


def test_step_ids_are_unique():
    spec = assay_spec_from_text(PCR_DESCRIPTION)
    ids = [s["id"] for s in spec.steps]
    assert len(ids) == len(set(ids))
