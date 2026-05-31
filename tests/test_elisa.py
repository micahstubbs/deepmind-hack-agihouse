"""End-to-end coverage for the M-102 Indirect ELISA worked example (iyq / 7f9).

ELISA is the chosen worked-example SOP (see the SOP Decision Record in
docs/plans/2026-05-30-lab-automation-cell-agent-design.md). Encoding it required
two new action types the slice previously lacked:

  - ``incubate``    -> a shaker-incubator (Boekel Jitterbug), InstrumentKind.INCUBATOR
  - ``plate_read``  -> a microplate reader (BioRad iMark),    InstrumentKind.READER

These tests pin the contract: the fixture flows end-to-end (build -> solve ->
validate -> compile -> run -> diagnose), the two new actions land on the two new
instruments, the Opentrons compiler correctly ignores both (they are not
liquid-handler ops), and the A450 readout is the result whose hand-off the
Diagnostician reconciles across cell -> LIMS -> bioinformatics.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from cellforge.assay import AssaySpec, _estimate_duration, build_process
from cellforge.catalog import (
    CATALOG,
    biorad_imark,
    boekel_jitterbug,
    default_cell_instruments,
    thermofisher_incubator,
)
from cellforge.compilers import compile_opentrons_protocol
from cellforge.diagnostician import diagnose
from cellforge.model import InstrumentKind
from cellforge.nl_frontend import assay_spec_from_text
from cellforge.pipeline import BreakSpec, run_cell
from cellforge.repair import design_cell
from cellforge.validate import validate

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "assay_elisa_m102.json"


@pytest.fixture
def spec() -> AssaySpec:
    return AssaySpec.from_dict(json.loads(FIXTURE.read_text()))


@pytest.fixture
def model(spec):
    result = design_cell(spec, default_cell_instruments())
    assert result.feasible, [str(d) for d in result.diagnostics if d.is_error]
    return result.model


# --- Fixture shape --------------------------------------------------------- #


def test_fixture_loads_and_builds(spec):
    process = build_process(spec)
    actions = {op.action for op in process.operations}
    assert "transfer" in actions
    assert "incubate" in actions
    assert "plate_read" in actions
    # The assay must end on the A450 read — that is the assay's actual result.
    assert process.operations[-1].action == "plate_read"


def test_plate_read_carries_wavelength(spec):
    process = build_process(spec)
    reads = [op for op in process.operations if op.action == "plate_read"]
    assert reads, "ELISA must have a plate_read step"
    assert reads[0].params.get("wavelength_nm") == 450


# --- Duration estimates ---------------------------------------------------- #


def test_incubate_duration_scales_with_minutes():
    # 60 s per minute of incubation.
    assert _estimate_duration("incubate", {"duration_min": 60}, 8) == 60 * 60.0
    assert _estimate_duration("incubate", {"duration_min": 0}, 8) == 0.0


def test_plate_read_has_a_positive_fixed_duration():
    d = _estimate_duration("plate_read", {"wavelength_nm": 450}, 8)
    assert d > 0


# --- New instrument kinds + catalog ---------------------------------------- #


def test_new_instrument_kinds_exist():
    assert InstrumentKind.INCUBATOR.value == "incubator"
    assert InstrumentKind.READER.value == "reader"


def test_incubator_instrument_supports_incubate():
    inst = boekel_jitterbug()
    assert inst.kind is InstrumentKind.INCUBATOR
    assert inst.supports("incubate") is not None


def test_reader_instrument_supports_plate_read():
    inst = biorad_imark()
    assert inst.kind is InstrumentKind.READER
    assert inst.supports("plate_read") is not None


def test_new_instruments_registered_and_in_default_cell():
    assert "thermofisher_incubator" in CATALOG
    assert "boekel_jitterbug" in CATALOG
    assert "biorad_imark" in CATALOG
    kinds = {i.kind for i in default_cell_instruments()}
    assert InstrumentKind.INCUBATOR in kinds
    assert InstrumentKind.READER in kinds


def test_default_cell_incubator_is_thermofisher():
    # Domain-expert direction (GitHub issue #2): the demo cell incubates on a
    # ThermoFisher device, not the SOP-named Boekel Jitterbug.
    incubators = [
        i for i in default_cell_instruments() if i.kind is InstrumentKind.INCUBATOR
    ]
    assert incubators, "the demo cell must have an incubator"
    assert all("Thermo Fisher" in i.vendor for i in incubators)
    assert thermofisher_incubator().kind is InstrumentKind.INCUBATOR


# --- Incubation temp/time coherence (regression for the cold-coat bug) ----- #


def test_incubation_steps_are_temperature_time_coherent(spec):
    """No incubate step may pair a cold temperature with a short hold.

    M-102 §6.2.7 forks the antigen coat between a *warm* path (1 h @ 37 °C,
    shaking) and a *cold* path (16–24 h @ 4–8 °C, static) — two different
    incubators. The original fixture mixed them (60 min @ 4 °C), which is
    biologically incoherent: 4 °C needs an overnight hold. The demo takes the
    single-incubator warm path, so every cold hold (if any) must be long.
    """
    process = build_process(spec)
    COLD_MAX_C = 15.0          # below this is "fridge", not a 37 °C bind
    MIN_COLD_HOLD_MIN = 600.0  # a cold hold is overnight, never minutes
    for op in process.operations:
        if op.action != "incubate":
            continue
        temp_c = op.params.get("temp_c")
        duration_min = op.params.get("duration_min")
        if temp_c is not None and temp_c <= COLD_MAX_C:
            assert duration_min is not None and duration_min >= MIN_COLD_HOLD_MIN, (
                f"incubate {op.id!r} is incoherent: {temp_c} °C for "
                f"{duration_min} min (cold needs an overnight hold)"
            )


def test_elisa_binds_run_warm(spec):
    # The coat/block/primary/secondary binds are the 37 °C warm path.
    process = build_process(spec)
    binds = [
        op
        for op in process.operations
        if op.action == "incubate" and op.id != "develop"
    ]
    assert binds
    assert all(op.params.get("temp_c") == 37 for op in binds)


# --- Solver assignment ----------------------------------------------------- #


def test_incubate_assigns_to_incubator_and_read_to_reader(model):
    for op in model.process.operations:
        inst = model.topology.instrument(model.assignments[op.id])
        if op.action == "incubate":
            assert inst.kind is InstrumentKind.INCUBATOR
        elif op.action == "plate_read":
            assert inst.kind is InstrumentKind.READER


def test_elisa_validates_clean(model):
    diags = validate(model)
    errors = [d for d in diags if d.is_error]
    assert not errors, [str(d) for d in errors]


# --- Opentrons compiler ignores the non-liquid-handler ops ----------------- #


def test_opentrons_protocol_excludes_incubate_and_read(model):
    src = compile_opentrons_protocol(model)
    assert "protocol.load_labware" in src        # it still compiles the transfers
    assert ".transfer(" in src
    # incubate / plate_read are not liquid-handler ops -> never emitted as commands.
    assert "incubate" not in src
    assert "plate_read" not in src


# --- Run + Diagnostician --------------------------------------------------- #


def test_clean_run_reconciles_every_sample(spec, model):
    report = diagnose(run_cell(model, None), model)
    assert not report.findings, [str(f) for f in report.findings]
    assert not report.run_level_findings, [str(f) for f in report.run_level_findings]
    # Every produced sample reached bioinformatics under its own identity.
    rec = report.reconciliation
    assert rec["expected_count"] == len(spec.samples)
    assert rec["lims_count"] == len(spec.samples)
    assert rec["bio_count"] == len(spec.samples)


def test_injected_break_on_readout_is_localized(spec, model):
    # The A450 result for one sample runs fine but never lands in LIMS.
    dropped = spec.samples[2]
    report = diagnose(run_cell(model, BreakSpec("silent_drop", dropped)), model)
    assert report.findings, "the silent drop should produce a per-sample finding"
    assert any(dropped in str(f) for f in report.findings + report.run_level_findings)
    assert report.reconciliation["lims_count"] == len(spec.samples) - 1


# --- NL front-end parses the two new phrasings ----------------------------- #


def test_nl_frontend_parses_incubate_and_read():
    text = (
        "Indirect ELISA\n"
        "for samples S001-S004\n"
        "add 50 ul coating_antigen to the plate from the reagents\n"
        "incubate 60 min at 37\n"
        "read absorbance at 450 nm\n"
    )
    spec = assay_spec_from_text(text)
    actions = [s["action"] for s in spec.steps]
    assert "incubate" in actions
    assert "plate_read" in actions
    read_step = next(s for s in spec.steps if s["action"] == "plate_read")
    assert read_step["params"].get("wavelength_nm") == 450
    inc_step = next(s for s in spec.steps if s["action"] == "incubate")
    assert inc_step["params"].get("duration_min") == 60


def test_nl_read_does_not_false_match_on_plain_a():
    # "read barcode 42" must NOT become a plate_read at 42 nm — the bare 'a'
    # alternative is anchored to digits so only "A<wavelength>" counts.
    spec = assay_spec_from_text("Demo\nread barcode 42 before starting\n")
    assert all(s["action"] != "plate_read" for s in spec.steps)


def test_nl_read_short_form_a450():
    spec = assay_spec_from_text("Demo\nread A450\n")
    reads = [s for s in spec.steps if s["action"] == "plate_read"]
    assert reads and reads[0]["params"]["wavelength_nm"] == 450


def test_nl_read_captures_full_wavelength_not_truncated():
    # A 4-digit wavelength is captured whole (faithful out-of-range value),
    # not truncated to 3 digits.
    spec = assay_spec_from_text("Demo\nread absorbance at 1000 nm\n")
    reads = [s for s in spec.steps if s["action"] == "plate_read"]
    assert reads and reads[0]["params"]["wavelength_nm"] == 1000


def test_nl_incubate_temperature_before_duration():
    # Order-independent: "at 37 ... for 60 min" must parse both fields.
    spec = assay_spec_from_text("Demo\nincubate at 37 for 60 min\n")
    incs = [s for s in spec.steps if s["action"] == "incubate"]
    assert incs, "temp-first incubate phrasing must still parse"
    assert incs[0]["params"]["duration_min"] == 60
    assert incs[0]["params"]["temp_c"] == 37
