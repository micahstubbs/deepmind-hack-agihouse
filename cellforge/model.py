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


class CellError(Exception):
    """Raised when the cell model is asked for something inconsistent."""


class InstrumentKind(str, Enum):
    """Grouped by *interface paradigm*, not by vendor (design doc section 7)."""

    LIQUID_HANDLER = "liquid_handler"   # deck/coordinate world
    THERMOCYCLER = "thermocycler"       # state-machine world
    MICROFLUIDIC = "microfluidic"       # sealed plate-in/plate-out sub-cell
    TRANSPORT = "transport"             # arms, tracks, the humanoid fallback


@dataclass(frozen=True)
class Capability:
    """One thing an instrument can do, with the constraints that bound it.

    ``action`` is the verb an Operation requests (e.g. ``"transfer"``).
    ``limits`` carries machine-checkable bounds (e.g. ``{"max_volume_ul": 1000}``).
    """

    action: str
    limits: dict[str, float | int | str] = field(default_factory=dict)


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
