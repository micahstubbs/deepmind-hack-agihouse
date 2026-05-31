"""Assay -> Process graph (design doc section 9, step 1).

A bench scientist describes an assay in plain terms; the agent's LLM front-end
turns those words into a structured ``AssaySpec`` (JSON). This module is the
deterministic, testable core that compiles an ``AssaySpec`` into a Process DAG
of science operations.

Transport (``move``) operations are NOT added here -- the solver injects them
once it knows which instrument each step lands on.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from cellforge.model import CellError, Labware, Operation, Process

# Per-action duration estimates (seconds) used for the throughput artifact.
_TRANSFER_S_PER_WELL = 4.0
_MIX_S_PER_WELL = 3.0
_THERMOCYCLE_S_PER_CYCLE = 90.0
_MICROFLUIDIC_S_PER_SAMPLE = 6.0
# Continuous-flow fallback: 60 s when no explicit duration_s param is provided.
_MICROFLUIDIC_FLOW_DEFAULT_S = 60.0
# Incubation (ELISA block + antibody binds): the spec declares ``duration_min``.
_INCUBATE_S_PER_MIN = 60.0
# A plate read (e.g. A450 absorbance) is quick and fixed-cost.
_PLATE_READ_S = 30.0


@dataclass
class AssaySpec:
    """The structured description an LLM emits from a scientist's words."""

    name: str
    labware: list[dict] = field(default_factory=list)
    samples: list[str] = field(default_factory=list)
    steps: list[dict] = field(default_factory=list)
    # Optional Science-Skills biology enrichment (an ``AssayContext``). Purely
    # additive: the compile chain (``build_process`` -> solver -> compiler)
    # ignores it, so a present-or-absent context can NEVER change a design.
    context: object | None = None

    @classmethod
    def from_dict(cls, data: dict) -> "AssaySpec":
        missing = [k for k in ("name", "steps") if k not in data]
        if missing:
            raise CellError(f"assay spec missing required keys: {missing}")
        return cls(
            name=data["name"],
            labware=data.get("labware", []),
            samples=data.get("samples", []),
            steps=data["steps"],
        )


def _estimate_duration(action: str, params: dict, n_wells: int) -> float:
    if action == "transfer":
        return _TRANSFER_S_PER_WELL * n_wells
    if action == "mix":
        return _MIX_S_PER_WELL * n_wells
    if action == "thermocycle":
        return _THERMOCYCLE_S_PER_CYCLE * float(params.get("cycles", 1))
    if action == "microfluidic_cleanup":
        return _MICROFLUIDIC_S_PER_SAMPLE * max(n_wells, 1)
    if action == "microfluidic_flow":
        # Use the explicit duration_s param when provided; fall back to the
        # per-action default.  This allows the assay spec to declare the actual
        # chip-run time and have it propagate into the schedule unchanged.
        return float(params.get("duration_s", _MICROFLUIDIC_FLOW_DEFAULT_S))
    if action == "incubate":
        return _INCUBATE_S_PER_MIN * float(params.get("duration_min", 0))
    if action == "plate_read":
        return _PLATE_READ_S
    return 0.0


def build_process(spec: AssaySpec) -> Process:
    """Compile an AssaySpec into a Process DAG (science operations only)."""
    labware = [
        Labware(
            id=lw["id"],
            kind=lw.get("kind", "plate"),
            display_name=lw.get("display_name", ""),
            wells=lw.get("wells", 96),
        )
        for lw in spec.labware
    ]
    labware_ids = {lw.id for lw in labware}
    n_wells = max((lw.wells for lw in labware), default=96)
    if spec.samples:
        n_wells = len(spec.samples)

    operations: list[Operation] = []
    prev_id: str | None = None
    for i, step in enumerate(spec.steps):
        action = step.get("action")
        if not action:
            raise CellError(f"step {i} has no action")
        params = step.get("params", {})

        inputs = [v for k, v in params.items() if k in ("source", "input")]
        outputs = [v for k, v in params.items() if k in ("dest", "output")]
        for ref in inputs + outputs:
            if ref not in labware_ids:
                raise CellError(f"step {i} references unknown labware: {ref}")

        op = Operation(
            id=step.get("id", f"op{i + 1}"),
            action=action,
            params=params,
            inputs=inputs,
            outputs=outputs,
            depends_on=[prev_id] if prev_id else [],
            duration_s=_estimate_duration(action, params, n_wells),
            sample_ids=list(spec.samples),
        )
        operations.append(op)
        prev_id = op.id

    process = Process(operations=operations, labware=labware)
    process.topo_order()  # fail fast on a malformed graph
    return process
