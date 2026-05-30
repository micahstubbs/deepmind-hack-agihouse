"""The structured instrument catalog (grounding layer 1).

The agent *retrieves* instrument facts from here rather than recalling them, so
capabilities, footprints, throughput, and vendor-specific compile hints are
ground truth. Grouped by interface paradigm (design doc section 7).

The first slice ships Opentrons (the reference liquid handler), a thermocycler,
a sealed microfluidic sub-cell, and a transport arm. Hamilton STAR is included
as the "vendor #2" proof that the IR is not Opentrons-shaped.
"""

from __future__ import annotations

from cellforge.model import Capability, Instrument, InstrumentKind

# --- Liquid handlers (deck/coordinate world) ------------------------------- #


def opentrons_ot2() -> Instrument:
    """Opentrons OT-2 — the reference liquid handler.

    metadata.pipettes drives the Opentrons protocol compiler; metadata.labware
    maps cellforge labware kinds to Opentrons API load names.
    """
    return Instrument(
        id="ot2",
        kind=InstrumentKind.LIQUID_HANDLER,
        vendor="Opentrons",
        model="OT-2",
        capabilities=[
            Capability("transfer", {"max_volume_ul": 300, "min_volume_ul": 1}),
            Capability("mix", {"max_volume_ul": 300}),
        ],
        deck_slots=11,
        unit_cost_usd=10_000.0,
        metadata={
            "api_level": "2.15",
            "robot": "OT-2",
            "deck_slots": list(range(1, 12)),  # OT-2 slots 1..11
            "pipettes": {
                "right": "p300_single_gen2",
                "left": "p20_single_gen2",
            },
            "tiprack_load_name": {
                "p300_single_gen2": "opentrons_96_tiprack_300ul",
                "p20_single_gen2": "opentrons_96_tiprack_20ul",
            },
            "labware": {
                "pcr_plate": "biorad_96_wellplate_200ul_pcr",
                "plate": "corning_96_wellplate_360ul_flat",
                "reservoir": "nest_12_reservoir_15ml",
            },
        },
    )


def opentrons_flex() -> Instrument:
    """Opentrons Flex — larger deck, higher-volume pipettes."""
    inst = opentrons_ot2()
    inst.id = "flex"
    inst.model = "Flex"
    inst.deck_slots = 12
    inst.capabilities = [
        Capability("transfer", {"max_volume_ul": 1000, "min_volume_ul": 1}),
        Capability("mix", {"max_volume_ul": 1000}),
    ]
    inst.metadata = {**inst.metadata, "robot": "Flex", "api_level": "2.18"}
    return inst


def hamilton_star() -> Instrument:
    """Hamilton STAR — vendor #2. Modelled the same; compiled differently."""
    return Instrument(
        id="hamilton_star",
        kind=InstrumentKind.LIQUID_HANDLER,
        vendor="Hamilton",
        model="STAR",
        capabilities=[
            Capability("transfer", {"max_volume_ul": 1000, "min_volume_ul": 1}),
            Capability("mix", {"max_volume_ul": 1000}),
        ],
        deck_slots=30,
        unit_cost_usd=120_000.0,
        metadata={"driver": "VENUS"},
    )


# --- Thermocyclers (state-machine world) ----------------------------------- #


def biorad_cfx() -> Instrument:
    """Bio-Rad CFX qPCR thermocycler. Auto-lid => no arm needed to open it."""
    return Instrument(
        id="thermocycler",
        kind=InstrumentKind.THERMOCYCLER,
        vendor="Bio-Rad",
        model="CFX96",
        capabilities=[
            Capability("thermocycle", {"max_cycles": 99, "min_temp_c": 4, "max_temp_c": 100}),
        ],
        deck_slots=0,
        unit_cost_usd=35_000.0,
        metadata={"auto_lid": True, "block": "96-well"},
    )


# --- Microfluidics (sealed plate-in / plate-out sub-cell) ------------------ #


def microfluidic_subcell() -> Instrument:
    """A microfluidic rig wrapped as a sealed sub-cell.

    The rest of the cell stays plate-centric; this exposes plate-like I/O and
    hides the continuous-flow internals (design doc section 7 decision).
    """
    return Instrument(
        id="microfluidic",
        kind=InstrumentKind.MICROFLUIDIC,
        vendor="Standard BioTools",
        model="sealed-subcell",
        capabilities=[
            Capability("microfluidic_cleanup", {"max_samples": 96}),
        ],
        deck_slots=0,
        unit_cost_usd=80_000.0,
        metadata={"sealed": True, "interface": "plate_in_plate_out"},
    )


# --- Transport + ancillary ------------------------------------------------- #


def transport_arm() -> Instrument:
    """A robotic arm that moves plates between instruments."""
    return Instrument(
        id="arm",
        kind=InstrumentKind.TRANSPORT,
        vendor="PreciseFlex",
        model="PF400",
        capabilities=[Capability("move", {"max_payload_g": 1200})],
        deck_slots=0,
        unit_cost_usd=45_000.0,
        metadata={},
    )


def default_cell_instruments() -> list[Instrument]:
    """The instruments present in the first-slice demo cell."""
    return [
        opentrons_ot2(),
        biorad_cfx(),
        microfluidic_subcell(),
        transport_arm(),
    ]


# Registry for lookups by catalog key.
CATALOG = {
    "opentrons_ot2": opentrons_ot2,
    "opentrons_flex": opentrons_flex,
    "hamilton_star": hamilton_star,
    "biorad_cfx": biorad_cfx,
    "microfluidic_subcell": microfluidic_subcell,
    "transport_arm": transport_arm,
}
