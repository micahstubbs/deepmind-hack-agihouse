"""Tests for the instrument catalog (grounding layer 1)."""

from cellforge.catalog import (
    CATALOG,
    biorad_cfx,
    default_cell_instruments,
    hamilton_star,
    microfluidic_subcell,
    opentrons_flex,
    opentrons_ot2,
    transport_arm,
)
from cellforge.model import InstrumentKind


def test_opentrons_ot2_capabilities_and_compile_hints():
    ot2 = opentrons_ot2()
    assert ot2.kind is InstrumentKind.LIQUID_HANDLER
    cap = ot2.supports("transfer")
    assert cap is not None and cap.limits["max_volume_ul"] == 300
    # The compiler relies on these hints existing.
    assert "pipettes" in ot2.metadata
    assert ot2.metadata["labware"]["pcr_plate"] == "biorad_96_wellplate_200ul_pcr"


def test_flex_has_larger_volume_than_ot2():
    assert (
        opentrons_flex().supports("transfer").limits["max_volume_ul"]
        > opentrons_ot2().supports("transfer").limits["max_volume_ul"]
    )


def test_thermocycler_is_state_machine_with_auto_lid():
    tc = biorad_cfx()
    assert tc.kind is InstrumentKind.THERMOCYCLER
    assert tc.supports("thermocycle") is not None
    assert tc.metadata["auto_lid"] is True


def test_microfluidic_is_sealed_subcell():
    mf = microfluidic_subcell()
    assert mf.kind is InstrumentKind.MICROFLUIDIC
    assert mf.metadata["sealed"] is True
    assert mf.supports("microfluidic_cleanup") is not None


def test_transport_arm_moves():
    assert transport_arm().supports("move") is not None


def test_hamilton_is_modelled_like_opentrons_but_different_driver():
    star = hamilton_star()
    ot2 = opentrons_ot2()
    # Same paradigm + same action verb -> the IR is not Opentrons-shaped.
    assert star.kind is ot2.kind
    assert star.supports("transfer") is not None
    assert star.metadata["driver"] == "VENUS"


def test_default_cell_paradigms():
    # The demo cell covers both worked examples: the PCR/CRISPR path
    # (liquid handler + thermocycler + microfluidic + transport) and the M-102
    # Indirect ELISA path, which adds the incubator and plate reader.
    kinds = {i.kind for i in default_cell_instruments()}
    assert kinds == {
        InstrumentKind.LIQUID_HANDLER,
        InstrumentKind.THERMOCYCLER,
        InstrumentKind.MICROFLUIDIC,
        InstrumentKind.INCUBATOR,
        InstrumentKind.READER,
        InstrumentKind.TRANSPORT,
    }


def test_catalog_registry_keys_resolve():
    for key, factory in CATALOG.items():
        assert factory().id, key
