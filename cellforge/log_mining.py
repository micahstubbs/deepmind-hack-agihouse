"""Historical-log backlog mining (design doc section 5).

Turns a corpus of past run logs into recurring failure signatures and suggested
corrections — the bootstrap that gives the Diagnostician real failure patterns
before it touches a live cell.

Failure detection is purely event-driven (no model required):

1. **Error-level events** — any LogEvent with level == "error" is a direct
   failure signal.  The signature key is (code, layer, source) so failures from
   different instruments or layers are tracked independently.

2. **Silent-drop absence pattern** — a sample whose sample_id appears in a
   cell-layer OP_COMPLETE event but never in any TX_TO_LIMS event in the same
   run.  This mirrors the HANDOFF_SILENT_DROP diagnostic but is detected without
   a model by following the sample ID through the event stream.

Both patterns map onto existing FailureClass values so their routing suggestions
are consistent with what the Diagnostician already emits.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from cellforge.diagnostics import FailureClass
from cellforge.pipeline import LogEvent

# ---------------------------------------------------------------------------
# Public data shapes
# ---------------------------------------------------------------------------

@dataclass
class FailureSignature:
    """Aggregated recurring failure pattern across historical runs.

    Key is (code, layer, source) — distinguishes errors from different
    instruments even when the failure code is the same.
    """

    code: str                  # failure / event code (e.g. "CELL_FAILURE")
    layer: str                 # pipeline layer where it occurred
    source: str                # instrument / service that emitted the event
    failure_class: str         # FailureClass constant
    count: int                 # total occurrences across all runs
    runs_affected: int         # distinct runs that contained this signature
    frequency: float           # runs_affected / total_runs
    routing_suggestion: str    # concrete corrective action

    @property
    def impact(self) -> int:
        """Ranking key: occurrences times runs spread."""
        return self.count * self.runs_affected


@dataclass
class FailureReport:
    """Output of mine_failures."""

    total_runs: int
    signatures: list[FailureSignature] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Routing table — maps FailureClass to a suggestion template
# ---------------------------------------------------------------------------

_ROUTING: dict[str, str] = {
    FailureClass.TRANSIENT: (
        "Rising transient rate on instrument {source}: add or update a "
        "catalog reliability correction for this instrument."
    ),
    FailureClass.DESIGN_FLAW: (
        "Recurring design-flaw at layer {layer}: add a new constraint to the "
        "cell model so the solver never generates this configuration again."
    ),
    FailureClass.CONFIG: (
        "Recurring config error at {layer} (source: {source}): fix the "
        "Tier-2 compiler / mapping that produces the malformed output."
    ),
    FailureClass.SCIENCE: (
        "Recurring science error at layer {layer}: review reagent/timing "
        "parameters for source {source}."
    ),
    FailureClass.AGENT_SELF: (
        "Recurring agent-self error at layer {layer}: add a guardrail to the "
        "agent's own propose/validate/repair loop."
    ),
}

_FALLBACK_ROUTING = (
    "Recurring failure at layer {layer} (source: {source}): investigate and "
    "apply a targeted correction."
)

# ---------------------------------------------------------------------------
# Internal: classify a (code, layer, source) triple into a FailureClass
# ---------------------------------------------------------------------------

# The cell layer maps to transient (instrument faults, retry/catalog fix).
# Handoff absence (SILENT_DROP) and bioinformatics missing are design flaws.
# LIMS-layer errors are config / compiler issues.
_CODE_TO_CLASS: dict[str, str] = {
    "CELL_FAILURE": FailureClass.TRANSIENT,
    "SILENT_DROP": FailureClass.DESIGN_FLAW,
    "HANDOFF_SILENT_DROP": FailureClass.DESIGN_FLAW,
    "HANDOFF_WRONG_ID": FailureClass.CONFIG,
    "LIMS_REJECT": FailureClass.CONFIG,
    "BIO_MISSING": FailureClass.DESIGN_FLAW,
}

_LAYER_TO_CLASS: dict[str, str] = {
    "cell": FailureClass.TRANSIENT,
    "handoff": FailureClass.DESIGN_FLAW,
    "lims": FailureClass.CONFIG,
    "bioinformatics": FailureClass.DESIGN_FLAW,
}


def _failure_class(code: str, layer: str) -> str:
    if code in _CODE_TO_CLASS:
        return _CODE_TO_CLASS[code]
    return _LAYER_TO_CLASS.get(layer, FailureClass.DESIGN_FLAW)


def _routing_suggestion(failure_class: str, code: str, layer: str, source: str) -> str:
    template = _ROUTING.get(failure_class, _FALLBACK_ROUTING)
    return template.format(code=code, layer=layer, source=source)


# ---------------------------------------------------------------------------
# Detection helpers
# ---------------------------------------------------------------------------

# Key type used throughout: (code, layer, source)
_Key = tuple[str, str, str]


def _error_keys_in_run(events: list[LogEvent]) -> list[_Key]:
    """Extract (code, layer, source) for every error-level event in a run."""
    return [
        (e.code, e.layer, e.source)
        for e in events
        if e.level == "error"
    ]


def _silent_drop_keys_in_run(events: list[LogEvent]) -> list[_Key]:
    """Detect samples that completed on the cell but never appeared in TX_TO_LIMS.

    Returns one key per silent-drop sample: ("SILENT_DROP", "handoff", <source>)
    where <source> is the instrument that emitted the last OP_COMPLETE for that
    sample (i.e. the one that 'should have' handed it off).
    """
    # Map sample_id -> source for every cell-layer OP_COMPLETE event.
    cell_complete: dict[str, str] = {}
    for e in events:
        if e.layer == "cell" and e.code == "OP_COMPLETE" and e.sample_id is not None:
            cell_complete[e.sample_id] = e.source

    # Collect sample_ids that *did* appear in TX_TO_LIMS.
    transmitted: set[str] = {
        e.sample_id
        for e in events
        if e.code == "TX_TO_LIMS" and e.sample_id is not None
    }

    keys: list[_Key] = []
    for sample_id, source in cell_complete.items():
        if sample_id not in transmitted:
            keys.append(("SILENT_DROP", "handoff", source))
    return keys


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def mine_failures(
    runs: list[list[LogEvent]],
    *,
    top_n: int = 20,
) -> FailureReport:
    """Mine a corpus of historical run logs for recurring failure signatures.

    Parameters
    ----------
    runs:
        A list of runs; each run is a list of LogEvent objects as returned by
        ``pipeline.run_cell``.
    top_n:
        Maximum number of signatures to return, ranked by impact
        (count * runs_affected) descending.

    Returns
    -------
    FailureReport
        Contains ``total_runs`` and ``signatures`` (list of FailureSignature
        sorted by impact descending).
    """
    total_runs = len(runs)

    if total_runs == 0:
        return FailureReport(total_runs=0, signatures=[])

    # Accumulators keyed by (code, layer, source).
    counts: dict[_Key, int] = defaultdict(int)
    run_sets: dict[_Key, set[int]] = defaultdict(set)

    for run_idx, events in enumerate(runs):
        # 1. Error-level events.
        for key in _error_keys_in_run(events):
            counts[key] += 1
            run_sets[key].add(run_idx)

        # 2. Silent-drop absence patterns.
        for key in _silent_drop_keys_in_run(events):
            counts[key] += 1
            run_sets[key].add(run_idx)

    if not counts:
        return FailureReport(total_runs=total_runs, signatures=[])

    # Build FailureSignature objects.
    signatures: list[FailureSignature] = []
    for (code, layer, source), count in counts.items():
        runs_affected = len(run_sets[(code, layer, source)])
        freq = runs_affected / total_runs
        fc = _failure_class(code, layer)
        suggestion = _routing_suggestion(fc, code, layer, source)
        signatures.append(FailureSignature(
            code=code,
            layer=layer,
            source=source,
            failure_class=fc,
            count=count,
            runs_affected=runs_affected,
            frequency=freq,
            routing_suggestion=suggestion,
        ))

    # Rank by impact (count * runs_affected) descending, then trim to top_n.
    signatures.sort(key=lambda s: s.impact, reverse=True)
    signatures = signatures[:top_n]

    return FailureReport(total_runs=total_runs, signatures=signatures)
