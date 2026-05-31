"""The structured instrument catalog (grounding layer 1).

The agent *retrieves* instrument facts from here rather than recalling them, so
capabilities, footprints, throughput, and vendor-specific compile hints are
ground truth. Grouped by interface paradigm (design doc section 7).

The first slice ships Opentrons (the reference liquid handler), a thermocycler,
a sealed microfluidic sub-cell, and a transport arm. Hamilton STAR is included
as the "vendor #2" proof that the IR is not Opentrons-shaped.
"""

from __future__ import annotations

from cellforge.model import (
    Capability,
    CapabilitySchema,
    Instrument,
    InstrumentKind,
    ParamSpec,
)


# ---------------------------------------------------------------------------
# Reusable schema helpers
# ---------------------------------------------------------------------------


def _transfer_schema(min_ul: float, max_ul: float) -> CapabilitySchema:
    """Typed parameter schema for a liquid-handler ``transfer`` capability."""
    return CapabilitySchema(
        params={
            "volume_ul": ParamSpec(
                type="float",
                unit="ul",
                min=min_ul,
                max=max_ul,
                required=True,
            ),
        }
    )


def _mix_schema(max_ul: float) -> CapabilitySchema:
    """Typed parameter schema for a liquid-handler ``mix`` capability."""
    return CapabilitySchema(
        params={
            "volume_ul": ParamSpec(
                type="float",
                unit="ul",
                min=1.0,
                max=max_ul,
                required=False,
            ),
            "mix_cycles": ParamSpec(
                type="int",
                min=1,
                max=50,
                required=False,
            ),
        }
    )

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
            Capability(
                "transfer",
                {"max_volume_ul": 300, "min_volume_ul": 1},
                schema=_transfer_schema(min_ul=1.0, max_ul=300.0),
            ),
            Capability(
                "mix",
                {"max_volume_ul": 300},
                schema=_mix_schema(max_ul=300.0),
            ),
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
        Capability(
            "transfer",
            {"max_volume_ul": 1000, "min_volume_ul": 1},
            schema=_transfer_schema(min_ul=1.0, max_ul=1000.0),
        ),
        Capability(
            "mix",
            {"max_volume_ul": 1000},
            schema=_mix_schema(max_ul=1000.0),
        ),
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
            Capability(
                "transfer",
                {"max_volume_ul": 1000, "min_volume_ul": 1},
                schema=_transfer_schema(min_ul=1.0, max_ul=1000.0),
            ),
            Capability(
                "mix",
                {"max_volume_ul": 1000},
                schema=_mix_schema(max_ul=1000.0),
            ),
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
            Capability(
                "thermocycle",
                {"max_cycles": 99, "min_temp_c": 4, "max_temp_c": 100},
                schema=CapabilitySchema(
                    params={
                        "cycles": ParamSpec(
                            type="int",
                            min=1,
                            max=99,
                            required=True,
                        ),
                        "temp_c": ParamSpec(
                            type="float",
                            unit="degC",
                            min=4.0,
                            max=100.0,
                            required=False,
                        ),
                    }
                ),
            ),
        ],
        deck_slots=0,
        unit_cost_usd=35_000.0,
        metadata={"auto_lid": True, "block": "96-well"},
    )


# --- Microfluidics (sealed sub-cell AND first-class continuous-flow rig) --- #


def _flow_schema() -> CapabilitySchema:
    """Typed parameter schema for a continuous-flow ``microfluidic_flow`` capability."""
    return CapabilitySchema(
        params={
            "flow_rate_ul_min": ParamSpec(
                type="float",
                unit="ul/min",
                min=0.1,        # practically: at least 0.1 µL/min
                max=10_000.0,   # syringe/pressure rig upper bound
                required=True,
            ),
            "duration_s": ParamSpec(
                type="float",
                unit="s",
                min=1.0,        # must run for at least 1 second
                required=True,
            ),
            "chip_id": ParamSpec(
                type="str",
                required=False,
            ),
            "channels": ParamSpec(
                type="int",
                min=1,
                max=64,
                required=False,
            ),
        }
    )


def microfluidic_flow_rig() -> Instrument:
    """A continuous-flow microfluidic rig — a first-class primitive in the IR.

    Unlike ``microfluidic_subcell()``, this instrument is NOT a sealed black box;
    it exposes ``microfluidic_flow`` as a named capability with a typed schema
    for flow_rate_ul_min, duration_s, chip_id, and channels.  The solver assigns
    operations with action="microfluidic_flow" here.

    Representative hardware: Dolomite Mitos Pressure Pump, Elveflow OB1,
    syringe-pump rigs.

    Design doc section 7: promoted from the deferred "continuous-flow primitive"
    to a first-class IR node.  The sealed sub-cell coexists for workflows that
    only need plate-in / plate-out semantics.
    """
    return Instrument(
        id="flow_rig",
        kind=InstrumentKind.MICROFLUIDIC,
        vendor="Dolomite",
        model="Mitos-P-Pump",
        capabilities=[
            Capability(
                "microfluidic_flow",
                {
                    "max_flow_rate_ul_min": 10_000.0,
                    "min_flow_rate_ul_min": 0.1,
                    "max_channels": 8,
                },
                schema=_flow_schema(),
            ),
        ],
        deck_slots=0,
        unit_cost_usd=25_000.0,
        metadata={
            "sealed": False,        # explicitly NOT a sealed sub-cell
            "interface": "continuous_flow",
            "chip_formats": ["microfluidic_chip", "droplet_chip"],
        },
    )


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
            Capability(
                "microfluidic_cleanup",
                {"max_samples": 96},
                schema=CapabilitySchema(
                    params={
                        "sample_count": ParamSpec(
                            type="int",
                            min=1,
                            max=96,
                            required=False,
                        ),
                    }
                ),
            ),
        ],
        deck_slots=0,
        unit_cost_usd=80_000.0,
        metadata={"sealed": True, "interface": "plate_in_plate_out"},
    )


# --- Incubators + readers (ELISA-grounding ancillary) ---------------------- #


def _incubate_capability() -> Capability:
    """The shared ``incubate`` capability for any shaker-incubator node.

    A heated, optionally-shaken hold for a 96-well plate: 4–60 °C, up to 24 h.
    """
    return Capability(
        "incubate",
        {"max_temp_c": 60, "min_temp_c": 4, "max_duration_min": 1440},
        schema=CapabilitySchema(
            params={
                "duration_min": ParamSpec(
                    type="float",
                    unit="min",
                    min=0.0,
                    max=1440.0,
                    required=True,
                ),
                "temp_c": ParamSpec(
                    type="float",
                    unit="degC",
                    min=4.0,
                    max=60.0,
                    required=False,
                ),
            }
        ),
    )


def thermofisher_incubator() -> Instrument:
    """Thermo Scientific Cytomat 2C450-Shaker — the default ``incubate`` node.

    Chosen over the SOP-named Boekel Jitterbug (§8.1.3) on direction from the
    assay domain expert (GitHub issue #2: "We need thermofisher incubator or
    just use Automata workflow"): an automation-grade heated shaker-incubator
    built to integrate into a robotic workcell, which is the cellforge story.
    The M-102 binds run at 37 °C with shaking; the cold-overnight coat
    alternative (4–8 °C, 16–24 h, §6.2.7) would need a *separate* cold-storage
    instrument, so the demo takes the single-incubator warm path (1 h @ 37 °C
    coat). See docs/reference/m102-incubation-times.md.
    """
    return Instrument(
        id="incubator",
        kind=InstrumentKind.INCUBATOR,
        vendor="Thermo Fisher Scientific",
        model="Cytomat 2C450-Shaker",
        capabilities=[_incubate_capability()],
        deck_slots=0,
        unit_cost_usd=18_000.0,
        metadata={"shaking": True, "max_rpm": 1000, "block": "96-well", "automation_ready": True},
    )


def boekel_jitterbug() -> Instrument:
    """Boekel Jitterbug shaker-incubator — the SOP-named ``incubate`` instrument.

    Real equipment named in NCI SOP M-102 (Indirect ELISA, §8.1.3): the block
    and antibody-binding steps are timed holds, optionally shaken.  Retained as
    a catalog alternative; the demo cell defaults to :func:`thermofisher_incubator`
    per domain-expert direction (see that function's docstring).
    """
    return Instrument(
        id="incubator",
        kind=InstrumentKind.INCUBATOR,
        vendor="Boekel",
        model="Jitterbug",
        capabilities=[_incubate_capability()],
        deck_slots=0,
        unit_cost_usd=3_500.0,
        metadata={"shaking": True, "block": "96-well"},
    )


def biorad_imark() -> Instrument:
    """BioRad iMark microplate reader — the ``plate_read`` instrument.

    Real equipment named in NCI SOP M-102 (§8.1.1): the assay's actual result
    is the A450 absorbance read.  Modelled as a READER node; the readout value
    is what the hand-off layer transmits to LIMS, so the Diagnostician's
    cell -> LIMS -> bioinformatics reconciliation is reconciling *this result*.
    """
    return Instrument(
        id="reader",
        kind=InstrumentKind.READER,
        vendor="Bio-Rad",
        model="iMark",
        capabilities=[
            Capability(
                "plate_read",
                {"min_wavelength_nm": 400, "max_wavelength_nm": 750},
                schema=CapabilitySchema(
                    params={
                        "wavelength_nm": ParamSpec(
                            type="int",
                            unit="nm",
                            min=400,
                            max=750,
                            required=True,
                        ),
                    }
                ),
            ),
        ],
        deck_slots=0,
        unit_cost_usd=8_000.0,
        metadata={"readout": "absorbance", "channels": "single"},
    )


# --- Transport + ancillary ------------------------------------------------- #


def transport_arm() -> Instrument:
    """A robotic arm that moves plates between instruments."""
    return Instrument(
        id="arm",
        kind=InstrumentKind.TRANSPORT,
        vendor="PreciseFlex",
        model="PF400",
        capabilities=[
            Capability(
                "move",
                {"max_payload_g": 1200},
                schema=CapabilitySchema(
                    params={
                        "payload_g": ParamSpec(
                            type="float",
                            unit="g",
                            min=0.0,
                            max=1200.0,
                            required=False,
                        ),
                    }
                ),
            ),
        ],
        deck_slots=0,
        unit_cost_usd=45_000.0,
        metadata={},
    )


# --- Humanoid (general-purpose, probabilistic fallback) -------------------- #


def _humanoid_move_schema() -> CapabilitySchema:
    """Typed parameter schema for the humanoid's ``move`` capability."""
    return CapabilitySchema(
        params={
            "payload_g": ParamSpec(
                type="float",
                unit="g",
                min=0.0,
                max=5000.0,   # typical lab labware + contents upper bound
                required=False,
            ),
        }
    )


def _humanoid_transfer_schema() -> CapabilitySchema:
    """Typed parameter schema for the humanoid's ``transfer`` capability.

    Volume bounds are intentionally wide: a humanoid uses manual pipettes
    (1 µL – 5000 µL range covers all common manual pipettes).
    """
    return CapabilitySchema(
        params={
            "volume_ul": ParamSpec(
                type="float",
                unit="ul",
                min=1.0,
                max=5000.0,
                required=False,
            ),
        }
    )


def humanoid() -> Instrument:
    """A humanoid robot / cobotic operator — the general-purpose fallback node.

    Design doc section 8: the humanoid absorbs the long tail of steps that
    vendor-specific automation never fully solves (physical lids, touchscreens,
    freezers, ad-hoc transfers).  In the cell model it is *just another node*,
    but peculiar:

    - **Capabilities: enormous but soft** — almost any action is possible, but
      each is probabilistic.  ``success_probability`` in ``limits`` encodes the
      expected per-action success rate; values are less than 1.0 for every
      action.  The solver treats the humanoid as the *flexible resource* and
      assigns deterministic work to fixed instruments first.
    - **Tier-3 interlocks mandatory** — the humanoid shares workspace with
      humans, so ``tier3_interlock_required`` is True.  The orchestrator MUST
      call :func:`cellforge.perception.safety_check` and
      :func:`cellforge.perception.mandatory_simulation_check` before issuing
      any motion command.
    - **5th grounding layer** — vision-based perception verification and
      physical-safety interlocks are enforced by :mod:`cellforge.perception`.

    Probabilistic success rates (representative values, not specs):
      - ``move``            0.97  (plate grasps usually succeed, but not always)
      - ``transfer``        0.92  (manual pipetting has higher variance)
      - ``open_lid``        0.98  (simple mechanical; high but not certain)
      - ``press_button``    0.99  (near-deterministic; still logged)
      - ``load_instrument`` 0.95  (alignment-sensitive)
    """
    return Instrument(
        id="humanoid",
        kind=InstrumentKind.HUMANOID,
        vendor="Universal Robots / Figure AI",   # representative cobot / humanoid vendors
        model="UR20 / Figure-02",
        capabilities=[
            Capability(
                "move",
                {
                    "max_payload_g": 5000.0,
                    "success_probability": 0.97,
                },
                schema=_humanoid_move_schema(),
            ),
            Capability(
                "transfer",
                {
                    "max_volume_ul": 5000.0,
                    "min_volume_ul": 1.0,
                    "success_probability": 0.92,
                },
                schema=_humanoid_transfer_schema(),
            ),
            Capability(
                "open_lid",
                {
                    "success_probability": 0.98,
                },
            ),
            Capability(
                "press_button",
                {
                    "success_probability": 0.99,
                },
            ),
            Capability(
                "load_instrument",
                {
                    "success_probability": 0.95,
                },
            ),
        ],
        deck_slots=0,       # humanoid is not mounted on a liquid-handler deck
        unit_cost_usd=75_000.0,
        metadata={
            # Section 8 flags — read by the orchestrator and grounding layer 5.
            "probabilistic": True,
            "simulation_mandatory": True,
            "tier3_interlock_required": True,
            # Operational notes for the compiler / runtime.
            "operates_human_designed_instruments": True,
            "long_tail_fallback": True,
        },
    )


def default_cell_instruments() -> list[Instrument]:
    """The instruments present in the demo cell.

    Covers both worked examples: the liquid handler + thermocycler +
    microfluidic sub-cell + transport arm exercise the PCR/CRISPR path, and the
    incubator + plate reader add what the M-102 Indirect ELISA worked example
    needs (block/antibody incubations and the A450 readout).  Instruments not
    used by a given assay simply never get assignments and never appear in its
    BOM.
    """
    return [
        opentrons_ot2(),
        biorad_cfx(),
        microfluidic_subcell(),
        thermofisher_incubator(),
        biorad_imark(),
        transport_arm(),
    ]


# Registry for lookups by catalog key.
CATALOG = {
    "opentrons_ot2": opentrons_ot2,
    "opentrons_flex": opentrons_flex,
    "hamilton_star": hamilton_star,
    "biorad_cfx": biorad_cfx,
    "microfluidic_subcell": microfluidic_subcell,
    "microfluidic_flow_rig": microfluidic_flow_rig,
    "thermofisher_incubator": thermofisher_incubator,
    "boekel_jitterbug": boekel_jitterbug,
    "biorad_imark": biorad_imark,
    "transport_arm": transport_arm,
    "humanoid": humanoid,
}
