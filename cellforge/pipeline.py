"""Mock run pipeline: robots -> LIMS -> bioinformatics (design doc section 6).

Executes a feasible cell model and emits heterogeneous, timestamped logs across
the four layers the Diagnostician reconciles. A ``BreakSpec`` injects the kind
of break that actually hurts: a result that ran fine on the robot but never
landed correctly in LIMS -- the silent failure at the hand-off boundary.

Timestamps are deterministic (fixed base + accumulated durations) so runs and
tests are reproducible.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class LogEvent:
    ts: float                       # seconds since run start
    layer: str                      # cell | handoff | lims | bioinformatics
    source: str                     # scheduler | <instrument id> | lims | bioinformatics
    level: str                      # info | error
    code: str                       # OP_START | TX_TO_LIMS | LIMS_ACCEPT | ...
    message: str
    sample_id: str | None = None
    lims_id: str | None = None      # id a result actually landed under
    op_id: str | None = None


# The break kinds run_cell knows how to inject (plus "none" for no break).
VALID_BREAK_KINDS = ("silent_drop", "wrong_id", "lims_reject", "duplicate", "none")


@dataclass
class BreakSpec:
    """A deliberately injected failure for the demo."""

    kind: str                       # one of VALID_BREAK_KINDS
    sample_id: str = ""
    wrong_id: str = ""


def _samples(model) -> list[str]:
    for op in model.process.operations:
        if op.sample_ids:
            return list(op.sample_ids)
    return []


def run_cell(model, break_spec: BreakSpec | None = None) -> list[LogEvent]:
    """Execute the cell model and emit the full pipeline log stream."""
    events: list[LogEvent] = []
    t = 0.0
    samples = _samples(model)

    # --- Manifest event: record exactly how many samples this run produced -- #
    events.append(
        LogEvent(t, "cell", "scheduler", "info", "RUN_MANIFEST",
                 f"run manifest: {len(samples)} samples expected",
                 sample_id=None, lims_id=None,
                 op_id=None)
    )
    # Store the sample list as a comma-separated string in the message so the
    # Diagnostician can read back the authoritative set without re-deriving it.
    events[-1].message = (
        f"run manifest: {len(samples)} samples expected: {','.join(samples)}"
    )

    # --- Cell layer: scheduler + instrument/driver logs per operation ------ #
    for op in model.process.topo_order():
        inst = model.assigned_instrument(op.id)
        events.append(
            LogEvent(t, "cell", "scheduler", "info", "OP_START",
                     f"start {op.id} ({op.action}) on {inst.id}", op_id=op.id)
        )
        t += op.duration_s
        events.append(
            LogEvent(t, "cell", inst.id, "info", "OP_COMPLETE",
                     f"{inst.id} completed {op.id}", op_id=op.id)
        )

    # --- Hand-off -> LIMS -> bioinformatics, per sample -------------------- #
    for s in samples:
        bk = break_spec if (break_spec and break_spec.sample_id == s) else None

        if bk and bk.kind == "silent_drop":
            # The robot finished, but the result was never transmitted. Silence
            # is the bug: there is simply no TX_TO_LIMS event for this sample.
            continue

        lims_id = bk.wrong_id if (bk and bk.kind == "wrong_id") else s
        events.append(
            LogEvent(t, "handoff", inst.id, "info", "TX_TO_LIMS",
                     f"transmit result for {s} to LIMS as {lims_id}",
                     sample_id=s, lims_id=lims_id)
        )
        t += 1.0

        if bk and bk.kind == "lims_reject":
            events.append(
                LogEvent(t, "lims", "lims", "error", "LIMS_REJECT",
                         f"LIMS rejected record for {lims_id} (schema violation)",
                         sample_id=s, lims_id=lims_id)
            )
            continue

        events.append(
            LogEvent(t, "lims", "lims", "info", "LIMS_ACCEPT",
                     f"LIMS accepted record {lims_id}", sample_id=s, lims_id=lims_id)
        )
        events.append(
            LogEvent(t, "bioinformatics", "bioinformatics", "info", "BIO_RECEIVED",
                     f"bioinformatics ingested {lims_id}", sample_id=s, lims_id=lims_id)
        )

        if bk and bk.kind == "duplicate":
            # The result landed a second time (e.g. a retry without dedup).
            t += 0.1
            events.append(
                LogEvent(t, "handoff", inst.id, "info", "TX_TO_LIMS",
                         f"transmit result for {s} to LIMS as {lims_id} (duplicate)",
                         sample_id=s, lims_id=lims_id)
            )
            t += 1.0
            events.append(
                LogEvent(t, "lims", "lims", "info", "LIMS_ACCEPT",
                         f"LIMS accepted record {lims_id} (duplicate)",
                         sample_id=s, lims_id=lims_id)
            )
            events.append(
                LogEvent(t, "bioinformatics", "bioinformatics", "info", "BIO_RECEIVED",
                         f"bioinformatics ingested {lims_id} (duplicate)",
                         sample_id=s, lims_id=lims_id)
            )

    return events
