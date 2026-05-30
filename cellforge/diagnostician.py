"""The Diagnostician (design doc sections 4-6).

Ingests the full pipeline log stream, reconciles each sample's identity across
robots -> LIMS -> bioinformatics, and answers the sharp question: when
bioinformatics is wrong, *was it the robot, the hand-off, or LIMS?*

It reasons against the cell model (so it knows what *should* have happened) and
routes each finding by failure class.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from cellforge.diagnostics import Diagnostic, FailureClass
from cellforge.pipeline import LogEvent

_LAYER_ORDER = ["cell", "handoff", "lims", "bioinformatics"]


@dataclass
class SampleTrace:
    """How far one sample got, and where it ended up."""

    sample_id: str
    cell_ok: bool = False
    handoff_ok: bool = False
    lims_ok: bool = False
    bioinformatics_ok: bool = False
    landed_as: str | None = None    # id it actually landed under downstream

    @property
    def reached(self) -> str:
        """The furthest layer this sample's *correct* identity reached."""
        last = "none"
        if self.cell_ok:
            last = "cell"
        if self.handoff_ok:
            last = "handoff"
        if self.lims_ok:
            last = "lims"
        if self.bioinformatics_ok:
            last = "bioinformatics"
        return last


@dataclass
class DiagnosisReport:
    timeline: list[LogEvent]
    traces: list[SampleTrace]
    findings: list[Diagnostic] = field(default_factory=list)
    summary: str = ""
    # Additive: run-level count reconciliation across the three pipeline stages.
    # Keys: expected_count, lims_count, bio_count.
    reconciliation: dict = field(default_factory=dict)
    # Additive: run-level boundary findings (count mismatch, duplicates, orphans).
    # These complement per-sample `findings`; kept separate so existing code that
    # iterates `findings` by sample_id is not broken.
    run_level_findings: list[Diagnostic] = field(default_factory=list)

    @property
    def healthy(self) -> bool:
        return not (
            any(f.is_error for f in self.findings)
            or any(f.is_error for f in self.run_level_findings)
        )


def _expected_samples(model) -> list[str]:
    for op in model.process.operations:
        if op.sample_ids:
            return list(op.sample_ids)
    return []


def diagnose(events: list[LogEvent], model) -> DiagnosisReport:
    """Reconcile the timeline against the model and localize any break."""
    timeline = sorted(events, key=lambda e: (e.ts, _LAYER_ORDER.index(e.layer) if e.layer in _LAYER_ORDER else 9))
    expected = _expected_samples(model)
    expected_set = set(expected)

    cell_failed = {e.op_id for e in events if e.layer == "cell" and e.level == "error"}
    tx = {e.sample_id: e for e in events if e.code == "TX_TO_LIMS"}
    lims_accept_ids = {e.lims_id for e in events if e.code == "LIMS_ACCEPT"}
    lims_reject_samples = {e.sample_id for e in events if e.code == "LIMS_REJECT"}
    bio_ids = {e.lims_id for e in events if e.code == "BIO_RECEIVED"}

    # --- Run-level counts for reconciliation -------------------------------- #
    # Count unique lims_ids that were accepted (deduplicated).
    lims_accepted_unique = {e.lims_id for e in events if e.code == "LIMS_ACCEPT"}
    bio_received_unique = {e.lims_id for e in events if e.code == "BIO_RECEIVED"}

    reconciliation = {
        "expected_count": len(expected),
        "lims_count": len(lims_accepted_unique),
        "bio_count": len(bio_received_unique),
    }

    traces: list[SampleTrace] = []
    findings: list[Diagnostic] = []

    # --- Per-sample trace + per-sample findings ----------------------------- #
    for s in expected:
        tr = SampleTrace(sample_id=s)
        # Cell: the science ran without an instrument error.
        tr.cell_ok = not cell_failed
        # Hand-off: a transmission event exists for this sample.
        tx_evt = tx.get(s)
        tr.handoff_ok = tx_evt is not None
        tr.landed_as = tx_evt.lims_id if tx_evt else None
        # LIMS: accepted under the *correct* identity.
        tr.lims_ok = s in lims_accept_ids
        # Bioinformatics: arrived under the *correct* identity.
        tr.bioinformatics_ok = s in bio_ids
        traces.append(tr)

        if tr.bioinformatics_ok:
            continue  # this sample is fine end-to-end

        # Localize the break at the first layer that lost the correct identity.
        if not tr.cell_ok:
            findings.append(Diagnostic(
                code="CELL_FAILURE",
                message=f"sample {s}: an instrument errored during the run; result never produced",
                failure_class=FailureClass.TRANSIENT,
                detail={"sample_id": s, "layer": "cell"},
            ))
        elif not tr.handoff_ok:
            findings.append(Diagnostic(
                code="HANDOFF_SILENT_DROP",
                message=(
                    f"sample {s}: ran fine on the robot but no result was ever "
                    f"transmitted to LIMS -- a silent drop at the hand-off boundary"
                ),
                failure_class=FailureClass.DESIGN_FLAW,
                detail={"sample_id": s, "layer": "handoff"},
            ))
        elif tr.landed_as is not None and tr.landed_as != s:
            findings.append(Diagnostic(
                code="HANDOFF_WRONG_ID",
                message=(
                    f"sample {s}: result transmitted under the wrong sample ID "
                    f"'{tr.landed_as}' -- LIMS/bioinformatics are misattributed"
                ),
                failure_class=FailureClass.CONFIG,
                detail={"sample_id": s, "landed_as": tr.landed_as, "layer": "handoff"},
            ))
        elif s in lims_reject_samples:
            findings.append(Diagnostic(
                code="LIMS_REJECT",
                message=f"sample {s}: LIMS rejected the record (schema/ID problem)",
                failure_class=FailureClass.CONFIG,
                detail={"sample_id": s, "layer": "lims"},
            ))
        else:
            findings.append(Diagnostic(
                code="BIO_MISSING",
                message=f"sample {s}: accepted by LIMS but missing downstream in bioinformatics",
                failure_class=FailureClass.DESIGN_FLAW,
                detail={"sample_id": s, "layer": "bioinformatics"},
            ))

    # --- Run-level findings (separate list so per-sample findings list is
    #     unchanged and existing tests that iterate by sample_id keep passing) #
    from collections import Counter
    run_level_findings: list[Diagnostic] = []

    # Count mismatch: fewer unique LIMS-accepted ids than expected samples.
    if reconciliation["lims_count"] < reconciliation["expected_count"]:
        run_level_findings.append(Diagnostic(
            code="HANDOFF_COUNT_MISMATCH",
            message=(
                f"run-level count mismatch: expected {reconciliation['expected_count']} samples "
                f"to land in LIMS, but only {reconciliation['lims_count']} unique record(s) accepted"
            ),
            failure_class=FailureClass.DESIGN_FLAW,
            detail={
                "expected": reconciliation["expected_count"],
                "lims_received": reconciliation["lims_count"],
                "layer": "handoff",
            },
        ))

    # Duplicate detection: same lims_id appears more than once in BIO_RECEIVED.
    bio_id_counts = Counter(
        e.lims_id for e in events if e.code == "BIO_RECEIVED" and e.lims_id is not None
    )
    for lims_id, count in sorted(bio_id_counts.items()):  # sorted for determinism
        if count > 1:
            run_level_findings.append(Diagnostic(
                code="HANDOFF_DUPLICATE",
                message=(
                    f"lims_id '{lims_id}' arrived {count} times in bioinformatics -- "
                    f"a duplicate landing at the hand-off boundary"
                ),
                failure_class=FailureClass.DESIGN_FLAW,
                detail={"lims_id": lims_id, "count": count, "layer": "handoff"},
            ))

    # Orphan detection: an id in LIMS/bio that is not an expected sample.
    all_landed_ids = lims_accepted_unique | bio_received_unique
    orphan_ids = all_landed_ids - expected_set
    for orphan_id in sorted(orphan_ids):  # sorted for deterministic output
        run_level_findings.append(Diagnostic(
            code="LIMS_ORPHAN",
            message=(
                f"id '{orphan_id}' appears in LIMS/bioinformatics but does not "
                f"correspond to any expected sample -- likely the landing site of a "
                f"wrong-id transmission"
            ),
            failure_class=FailureClass.CONFIG,
            detail={"orphan_id": orphan_id, "layer": "lims"},
        ))

    summary = _summarize(expected, traces, findings)
    return DiagnosisReport(
        timeline=timeline,
        traces=traces,
        findings=findings,
        summary=summary,
        reconciliation=reconciliation,
        run_level_findings=run_level_findings,
    )


def _summarize(expected: list[str], traces: list[SampleTrace], findings: list[Diagnostic]) -> str:
    ok = sum(1 for t in traces if t.bioinformatics_ok)
    if not findings:
        return f"All {len(expected)} samples reconciled cleanly: robot -> LIMS -> bioinformatics."
    layers = {f.detail.get("layer") for f in findings}
    where = ", ".join(sorted(l for l in layers if l))
    return (
        f"{ok}/{len(expected)} samples complete. "
        f"{len(findings)} break(s) localized to: {where}. "
        f"Answer to 'robot, hand-off, or LIMS?': {where}."
    )
