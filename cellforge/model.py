"""The canonical cell model (the IR).

Everything in cellforge reads from and writes to this vendor-neutral
intermediate representation. The LLM/agent edits *the model*, never hardware;
the model is what the grounding layers validate.

Three coupled graphs (design doc section 1):
  - Topology:    instruments as nodes + transport edges between them.
  - Capabilities: what each instrument can *do* (carried on Instrument).
  - Process:     the assay as a partially-ordered set of operations (a DAG).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class CellError(Exception):
    """Raised when the cell model is asked for something inconsistent."""


# ---------------------------------------------------------------------------
# Typed parameter schemas for Capability (grounding layer 1 enrichment)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ParamSpec:
    """Declares the expected type, unit, and bounds for one capability parameter.

    ``type`` is a string tag — ``"float"`` or ``"int"`` for numeric params.
    ``unit`` is informational (e.g. ``"ul"``, ``"degC"``).
    ``min`` / ``max`` are inclusive bounds; ``None`` means unbounded.
    ``required`` controls whether absence triggers a validation violation.
    """

    type: str                               # "float" | "int" | "str" | …
    unit: Optional[str] = None             # e.g. "ul", "degC", "g"
    min: Optional[float] = None            # inclusive lower bound
    max: Optional[float] = None            # inclusive upper bound
    required: bool = False


@dataclass(frozen=True)
class CapabilitySchema:
    """A mapping of parameter name -> ParamSpec for one Capability.

    Passed as the optional ``schema`` field on a Capability.  Instruments in
    the catalog can attach a schema without disturbing the existing ``limits``
    dict or ``action`` field.
    """

    params: dict[str, ParamSpec] = field(default_factory=dict)


class InstrumentKind(str, Enum):
    """Grouped by *interface paradigm*, not by vendor (design doc section 7)."""

    LIQUID_HANDLER = "liquid_handler"   # deck/coordinate world
    THERMOCYCLER = "thermocycler"       # state-machine world
    MICROFLUIDIC = "microfluidic"       # sealed plate-in/plate-out sub-cell OR continuous-flow rig
    INCUBATOR = "incubator"             # timed thermal/shaking holds (ELISA block + antibody binds)
    READER = "reader"                   # plate reader: absorbance/fluorescence readout (the assay result)
    TRANSPORT = "transport"             # arms, tracks
    HUMANOID = "humanoid"               # general-purpose, probabilistic fallback (design doc section 8)


# ---------------------------------------------------------------------------
# Continuous-flow microfluidics primitive (design doc section 7 promotion)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class FlowParams:
    """Parameters for a first-class continuous-flow microfluidic operation.

    Captures the semantics of a syringe/pressure-pump driven chip run as a
    structured, typed object rather than a free-form ``params`` dict.  An
    ``Operation`` with ``action="microfluidic_flow"`` should carry an instance
    of this class as the value of ``params["flow"]`` (optional helper — the
    solver and assay compiler also accept the raw dict form for backward compat
    with AssaySpec JSON).

    ``volume_dispensed_ul()`` derives total dispensed volume from flow rate and
    duration: ``flow_rate_ul_min × (duration_s / 60)``.

    Design doc section 7: promotes microfluidics from a sealed plate-in/plate-out
    sub-cell to a *first-class* continuous-flow primitive; the sealed sub-cell
    coexists for workflows that do not need to inspect the flow internals.
    """

    flow_rate_ul_min: float     # µL per minute
    duration_s: float           # total run time in seconds
    chip_id: str = ""           # chip/channel identifier (e.g. "chip_A1")
    channels: int = 1           # number of parallel flow channels

    def volume_dispensed_ul(self) -> float:
        """Total volume dispensed: flow_rate × (duration / 60)."""
        return self.flow_rate_ul_min * (self.duration_s / 60.0)


@dataclass(frozen=True)
class Capability:
    """One thing an instrument can do, with the constraints that bound it.

    ``action`` is the verb an Operation requests (e.g. ``"transfer"``).
    ``limits`` carries machine-checkable bounds (e.g. ``{"max_volume_ul": 1000}``).

    The optional ``schema`` attaches a typed :class:`CapabilitySchema` that
    enables :meth:`validate_params` to produce machine-readable diagnostics.
    Capabilities without a schema pass validation unconditionally (backward
    compatible — existing callers that only use ``limits`` are unaffected).
    """

    action: str
    limits: dict[str, float | int | str] = field(default_factory=dict)
    schema: Optional[CapabilitySchema] = field(default=None)

    def validate_params(self, params: dict) -> list[str]:
        """Validate *params* against this capability's schema.

        Returns a list of human-readable violation strings — one per problem.
        An empty list means the params are valid.

        Backward-compat guarantee: if no ``schema`` was attached, always
        returns ``[]`` regardless of what ``params`` contains.
        """
        if self.schema is None:
            return []

        violations: list[str] = []

        for name, spec in self.schema.params.items():
            value = params.get(name)

            # Missing required param
            if value is None:
                if spec.required:
                    violations.append(
                        f"'{name}' is required but was not provided"
                    )
                continue

            # Type check for numeric params
            if spec.type in ("float", "int"):
                if not isinstance(value, (int, float)):
                    violations.append(
                        f"'{name}' must be numeric ({spec.type})"
                        + (f" [{spec.unit}]" if spec.unit else "")
                        + f", got {type(value).__name__}"
                    )
                    continue  # skip range check if wrong type

            # Range bounds
            numeric_value = float(value) if isinstance(value, (int, float)) else None
            if numeric_value is not None:
                if spec.min is not None and numeric_value < spec.min:
                    violations.append(
                        f"'{name}' value {value}"
                        + (f" {spec.unit}" if spec.unit else "")
                        + f" is below minimum {spec.min}"
                        + (f" {spec.unit}" if spec.unit else "")
                    )
                elif spec.max is not None and numeric_value > spec.max:
                    violations.append(
                        f"'{name}' value {value}"
                        + (f" {spec.unit}" if spec.unit else "")
                        + f" exceeds maximum {spec.max}"
                        + (f" {spec.unit}" if spec.unit else "")
                    )

        return violations


@dataclass
class Labware:
    """A piece of labware that flows through the process."""

    id: str
    kind: str                      # plate | pcr_plate | tiprack | reservoir
    display_name: str = ""
    ot_load_name: str = ""         # Opentrons API load name; "" if not yet resolved
    wells: int = 96

    def __post_init__(self) -> None:
        if not self.display_name:
            self.display_name = self.id


@dataclass
class Instrument:
    """A node in the topology graph."""

    id: str
    kind: InstrumentKind
    vendor: str
    model: str
    capabilities: list[Capability] = field(default_factory=list)
    deck_slots: int = 0            # footprint, in liquid-handler deck slots
    unit_cost_usd: float = 0.0     # for the BOM / director view
    metadata: dict = field(default_factory=dict)  # vendor-specific compile hints

    def supports(self, action: str) -> Capability | None:
        for cap in self.capabilities:
            if cap.action == action:
                return cap
        return None


@dataclass
class Operation:
    """A node in the process graph.

    ``sample_ids`` is the identity thread the Diagnostician follows across
    robots -> LIMS -> bioinformatics (design doc section 6).
    """

    id: str
    action: str                    # must match some instrument Capability.action
    params: dict = field(default_factory=dict)
    inputs: list[str] = field(default_factory=list)    # labware ids consumed
    outputs: list[str] = field(default_factory=list)   # labware ids produced
    depends_on: list[str] = field(default_factory=list)
    duration_s: float = 0.0
    sample_ids: list[str] = field(default_factory=list)


@dataclass
class Process:
    """The assay: a DAG of operations over a set of labware."""

    operations: list[Operation] = field(default_factory=list)
    labware: list[Labware] = field(default_factory=list)

    def op(self, op_id: str) -> Operation:
        for o in self.operations:
            if o.id == op_id:
                return o
        raise CellError(f"unknown operation: {op_id}")

    def labware_by_id(self, lw_id: str) -> Labware:
        for lw in self.labware:
            if lw.id == lw_id:
                return lw
        raise CellError(f"unknown labware: {lw_id}")

    def topo_order(self) -> list[Operation]:
        """Topological sort. Raises CellError on a cycle or dangling dependency."""
        by_id = {o.id: o for o in self.operations}
        for o in self.operations:
            for dep in o.depends_on:
                if dep not in by_id:
                    raise CellError(f"operation {o.id} depends on unknown {dep}")

        visited: dict[str, int] = {}   # 0 = visiting, 1 = done
        order: list[Operation] = []

        def visit(node: Operation) -> None:
            state = visited.get(node.id)
            if state == 1:
                return
            if state == 0:
                raise CellError(f"dependency cycle detected at operation {node.id}")
            visited[node.id] = 0
            for dep in node.depends_on:
                visit(by_id[dep])
            visited[node.id] = 1
            order.append(node)

        for o in self.operations:
            visit(o)
        return order


@dataclass
class Topology:
    """Instruments + the transport edges that move labware between them."""

    instruments: dict[str, Instrument] = field(default_factory=dict)
    transport_edges: list[tuple[str, str]] = field(default_factory=list)

    def add(self, instrument: Instrument) -> Instrument:
        self.instruments[instrument.id] = instrument
        return instrument

    def instrument(self, inst_id: str) -> Instrument:
        try:
            return self.instruments[inst_id]
        except KeyError:
            raise CellError(f"unknown instrument: {inst_id}")

    def of_kind(self, kind: InstrumentKind) -> list[Instrument]:
        return [i for i in self.instruments.values() if i.kind == kind]


@dataclass
class CellModel:
    """The whole world the agent edits.

    ``assignments`` maps operation id -> instrument id (filled by the solver).
    ``deck_layout`` maps instrument id -> {deck slot -> labware id}.
    """

    topology: Topology = field(default_factory=Topology)
    process: Process = field(default_factory=Process)
    assignments: dict[str, str] = field(default_factory=dict)
    deck_layout: dict[str, dict[int, str]] = field(default_factory=dict)

    def assigned_instrument(self, op_id: str) -> Instrument:
        inst_id = self.assignments.get(op_id)
        if inst_id is None:
            raise CellError(f"operation {op_id} is not assigned to an instrument")
        return self.topology.instrument(inst_id)
