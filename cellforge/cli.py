"""cellforge end-to-end CLI — the thin vertical slice (design doc section 9).

assay -> Process -> solve (assign + transport + deck) -> compile to a real
Opentrons protocol -> validate + repair -> run -> Diagnostician localizes an
injected break across robots -> LIMS -> bioinformatics.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from cellforge.artifacts import bom_table, deck_layout_diagram, throughput_summary
from cellforge.assay import AssaySpec
from cellforge.catalog import default_cell_instruments
from cellforge.compilers import compile_hamilton_protocol
from cellforge.diagnostician import diagnose
from cellforge.deepmind import (
    DeepMindClient,
    DeepMindConfigError,
    GeminiAPIError,
    load_deepmind_config,
)
from cellforge.graduation import TierLedger, record_from_objects
from cellforge.nl_frontend import assay_spec_from_text
from cellforge.operator import MockInstrumentBackend, Operator
from cellforge.perception import safety_check, verify_action
from cellforge.pipeline import VALID_BREAK_KINDS, BreakSpec, run_cell
from cellforge.repair import design_cell
from cellforge.science_skills import get_assay_context
from cellforge.solver import schedule
from cellforge.validate import validate

_DEFAULT_ASSAY = Path(__file__).resolve().parents[1] / "fixtures" / "assay_pcr_prep.json"


class CliError(Exception):
    """A user-facing CLI error (clean message, no traceback)."""


def _parse_break(spec: str) -> BreakSpec | None:
    if not spec or spec.lower() == "none":
        return None
    parts = spec.split(":")
    kind = parts[0]
    if kind not in VALID_BREAK_KINDS:
        raise CliError(
            f"unknown --inject-break kind '{kind}'. "
            f"Valid kinds: {', '.join(VALID_BREAK_KINDS)} "
            f"(format: kind:sample[:wrong_id])"
        )
    sample = parts[1] if len(parts) > 1 else ""
    wrong = parts[2] if len(parts) > 2 else ""
    if kind != "none" and not sample:
        raise CliError(f"--inject-break {kind} requires a sample id (e.g. {kind}:S003)")
    if kind == "wrong_id" and not wrong:
        raise CliError("--inject-break wrong_id requires a target id (e.g. wrong_id:S002:S020)")
    return BreakSpec(kind=kind, sample_id=sample, wrong_id=wrong)


def _hr(title: str) -> str:
    return f"\n{'=' * 70}\n{title}\n{'=' * 70}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cellforge", description=__doc__)
    parser.add_argument("--assay", type=Path, default=_DEFAULT_ASSAY,
                        help="path to an assay spec JSON file")
    parser.add_argument("--from-text", default=None, metavar="DESC",
                        help="describe the assay in plain language instead of --assay "
                             "(inline text, or a path to a .txt file)")
    parser.add_argument("--inject-break", default="silent_drop:S003",
                        help="break to inject: kind:sample[:wrong_id], or 'none'")
    parser.add_argument("--out", type=Path, default=Path("out"),
                        help="directory for the compiled protocol + report")
    parser.add_argument("--opentrons-sim", action="store_true",
                        help="run the real opentrons_simulate backend if installed")
    parser.add_argument("--hamilton", action="store_true",
                        help="also compile to a Hamilton STAR method (vendor #2 proof)")
    parser.add_argument("--operator-dry-run", action="store_true",
                        help="Tier-3 operator dry-run against a mock backend (safety fences "
                             "+ humanoid perception/safety grounding layer)")
    parser.add_argument("--graduate", type=int, nargs="?", const=11, default=0, metavar="N",
                        help="run N clean prediction-vs-reality cycles and show the trust tier "
                             "promote advisory->config->operator (then a disagreement demotes)")
    parser.add_argument("--deepmind-smoke", action="store_true",
                        help="verify the .env-backed DeepMind/Gemini API integration and exit")
    parser.add_argument("--enrich", default=None, metavar="UNIPROT_ACC",
                        help="ground the assay's antigen biology via the Science Skills GA "
                             "library (e.g. P04637 for p53): UniProt/InterPro/AlphaFold/PDB/"
                             "Europe PMC, read from committed fixtures, degrades to none")
    args = parser.parse_args(argv)
    try:
        if args.deepmind_smoke:
            return _deepmind_smoke()
        return _run(args)
    except CliError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


def _run(args) -> int:
    if args.from_text is not None:
        text = args.from_text
        candidate = Path(text)
        if candidate.exists() and candidate.is_file():
            text = candidate.read_text()
        spec = assay_spec_from_text(text)
        if not spec.steps:
            raise CliError(
                "could not parse any steps from the --from-text description; "
                "try phrasings like 'add 18 ul mastermix to the pcr plate' or "
                "'thermocycle 30 cycles'"
            )
    else:
        if not args.assay.exists():
            raise CliError(f"assay file not found: {args.assay}")
        try:
            spec = AssaySpec.from_dict(json.loads(args.assay.read_text()))
        except json.JSONDecodeError as exc:
            raise CliError(f"assay file is not valid JSON: {args.assay} ({exc})")

    # Optional Science-Skills enrichment: ground the antigen biology. Purely
    # additive — attaches context to the spec but never alters the design path.
    if args.enrich:
        ctx = get_assay_context(args.enrich)
        if ctx is None:
            print(f"note: no Science-Skills fixture for {args.enrich}; continuing "
                  f"without enrichment (run scripts/record_assay_context.py "
                  f"{args.enrich} to create one)", file=sys.stderr)
        else:
            spec.context = ctx
            print(f"note: enriched assay with Science Skills GA library "
                  f"({', '.join(ctx.skills_used)}) for {args.enrich}", file=sys.stderr)

    break_spec = _parse_break(args.inject_break)
    if break_spec and spec.samples and break_spec.sample_id not in spec.samples:
        print(
            f"warning: injected-break sample '{break_spec.sample_id}' is not in the "
            f"assay's samples {spec.samples}; the break will not fire",
            file=sys.stderr,
        )

    print(_hr(f"cellforge — designing a cell for: {spec.name}"))

    # 1-5. Design: solve + compile + validate + repair.
    result = design_cell(
        spec, default_cell_instruments(), run_opentrons_sim=args.opentrons_sim
    )
    print(f"\nDesign loop: {result.iterations} iteration(s), "
          f"feasible={result.feasible}")
    for entry in result.audit_log:
        errs = ", ".join(entry["errors"]) or "none"
        print(f"  iter {entry['iteration']}: instruments={entry['instruments']} "
              f"errors=[{errs}]")
    if result.repairs:
        print("\nRepairs applied by the agent:")
        for r in result.repairs:
            print(f"  - {r}")

    if not result.feasible:
        print("\nDesign is infeasible. Outstanding diagnostics:")
        for d in result.diagnostics:
            if d.is_error:
                print(f"  {d}")
        return 1

    model = result.model

    # Advisory artifacts (Tier 1).
    print(_hr("Advisory artifacts (Tier 1)"))
    print(deck_layout_diagram(model))
    print()
    print(bom_table(model))
    print()
    print(throughput_summary(model))

    # Resource-aware, deadlock-free schedule.
    print(_hr("Schedule (deadlock-free, resource-aware)"))
    sched = schedule(model)
    print(f"makespan: {sched.makespan / 60:.1f} min")
    print("per-instrument utilization:")
    for inst_id, util in sorted(sched.utilization.items()):
        print(f"  {inst_id:<14} {util * 100:5.1f}%")
    print("timeline:")
    for op_id, so in sorted(sched.ops.items(), key=lambda kv: (kv[1].start, kv[0])):
        print(f"  {so.start:7.1f}s -> {so.end:7.1f}s  {so.instrument_id:<14} {op_id}")

    # Tier 2: the compiled Opentrons protocol.
    print(_hr("Compiled Opentrons protocol (Tier 2)"))
    sim_note = next((d for d in result.diagnostics if d.code.startswith("SIM_")), None)
    if sim_note:
        print(f"[opentrons sim] {sim_note.message}\n")
    print(result.protocol_src)

    args.out.mkdir(parents=True, exist_ok=True)
    protocol_path = args.out / "protocol.py"
    protocol_path.write_text(result.protocol_src)

    # Vendor #2: the SAME cell model compiled to a Hamilton STAR method.
    if args.hamilton:
        print(_hr("Compiled Hamilton STAR method (vendor #2 — same model, different backend)"))
        hamilton_src = compile_hamilton_protocol(model)
        print(hamilton_src)
        (args.out / "method_hamilton.txt").write_text(hamilton_src)

    # Tier-3 operator dry-run (fenced execution) + humanoid perception/safety.
    if args.operator_dry_run:
        _operator_dry_run(model)

    # 6. Run + Diagnostician.
    print(_hr("Run -> robots -> LIMS -> bioinformatics"))
    if break_spec:
        print(f"(injected break: {break_spec.kind} on {break_spec.sample_id}"
              + (f" -> {break_spec.wrong_id}" if break_spec.wrong_id else "") + ")\n")
    events = run_cell(model, break_spec)
    report = diagnose(events, model)

    print("Per-sample reconciliation:")
    print(f"  {'sample':<8}{'cell':<7}{'handoff':<9}{'lims':<7}{'bioinf':<8}landed_as")
    for tr in report.traces:
        def mark(ok: bool) -> str:
            return "ok" if ok else "MISS"
        print(f"  {tr.sample_id:<8}{mark(tr.cell_ok):<7}{mark(tr.handoff_ok):<9}"
              f"{mark(tr.lims_ok):<7}{mark(tr.bioinformatics_ok):<8}{tr.landed_as or '-'}")

    if args.graduate:
        _graduate(model, spec, args.graduate)

    print(_hr("Diagnostician verdict"))
    print(report.summary)
    rec = getattr(report, "reconciliation", None)
    if rec:
        print(
            f"hand-off reconciliation: produced={rec.get('expected_count')} "
            f"landed_in_LIMS={rec.get('lims_count')} "
            f"reached_bioinformatics={rec.get('bio_count')}"
        )
    for f in report.findings:
        print(f"  {f}  [class={f.failure_class}]")
    for f in getattr(report, "run_level_findings", []):
        print(f"  {f}  [class={f.failure_class}]  (run-level)")

    # Write a markdown report.
    report_path = args.out / "report.md"
    report_path.write_text(_render_report(spec, result, report))
    print(f"\nWrote: {protocol_path}  and  {report_path}")
    return 0


def _deepmind_smoke() -> int:
    try:
        config = load_deepmind_config()
        client = DeepMindClient(config)
        text = client.generate_text(
            "Return exactly this token and no other text: cellforge-deepmind-ok"
        ).strip()
    except (DeepMindConfigError, GeminiAPIError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if "cellforge-deepmind-ok" not in text:
        print("error: Gemini API smoke check returned an unexpected response", file=sys.stderr)
        return 2

    print(f"DeepMind/Gemini API smoke check: ok ({config.model})")
    return 0


def _graduate(model, spec, n_cycles: int) -> None:
    """Run N clean (validate, run, diagnose) cycles to earn higher trust tiers,
    then one prediction-vs-reality disagreement to show demotion."""
    print(_hr("Tier graduation across runs (prediction vs reality)"))
    ledger = TierLedger()
    key = ("pcr_cell", "transfer")
    sample = spec.samples[0] if spec.samples else "S001"

    for i in range(1, n_cycles + 1):
        diags = validate(model)
        report = diagnose(run_cell(model, None), model)
        record_from_objects(ledger, key, diags, report)
        print(f"  cycle {i:2d}: agreement     -> tier={ledger.tier_for(key).name:<8} "
              f"streak={ledger.streak_for(key)}")

    # A clean prediction whose reality breaks (silent drop) -> disagreement -> demote.
    diags = validate(model)
    broken = diagnose(run_cell(model, BreakSpec("silent_drop", sample)), model)
    record_from_objects(ledger, key, diags, broken)
    print(f"  cycle {n_cycles + 1:2d}: DISAGREEMENT  -> tier={ledger.tier_for(key).name:<8} "
          f"streak={ledger.streak_for(key)}  (predicted ok, reality dropped {sample})")
    print(f"final trust tier for {key}: {ledger.tier_for(key).name}")


def _operator_dry_run(model) -> None:
    """Exercise the Tier-3 operator's safety fences + the humanoid grounding layer."""
    print(_hr("Tier-3 operator dry-run (fenced execution)"))
    # No confirm callback -> hazardous ops (e.g. reagent transfers) are blocked,
    # demonstrating the interlock. An operator would supply confirmation to proceed.
    record = Operator(MockInstrumentBackend()).run(model)
    status = getattr(record.status, "value", record.status)
    print(f"status: {status}")
    print(f"executed (passed safety fences): {[e['op_id'] for e in record.executed]}")
    if record.blocked:
        print("blocked by safety interlock (need operator confirmation):")
        for b in record.blocked:
            print(f"  {b['op_id']}: {b['reason']}")

    # 5th grounding layer: humanoid long-tail step needs perception + physical safety.
    print("\nHumanoid long-tail step — load plate into a human-only qPCR:")
    blocked = safety_check("load_qpcr", "move", human_in_workspace=True)
    msg = blocked[0].message if blocked else ""
    print(f"  human in workspace: {'BLOCKED' if any(d.is_error for d in blocked) else 'clear'}  ({msg})")
    clear = safety_check("load_qpcr", "move", human_in_workspace=False, sim_passed=True)
    print(f"  workspace clear + sim passed: "
          f"{'BLOCKED' if any(d.is_error for d in clear) else 'clear to proceed'}")
    good = verify_action(
        {"action": "pickup", "labware_id": "pcr_plate"},
        {"action": "pickup", "labware_id": "pcr_plate"},
    )
    bad = verify_action(
        {"action": "pickup", "labware_id": "pcr_plate"},
        {"action": "pickup", "labware_id": "plate_C3"},
    )
    print(f"  perception verify (correct pickup): {'OK' if good is None else good.message}")
    print(f"  perception verify (wrong pickup):   {bad.message if bad else 'OK'}")


def _render_report(spec, result, report) -> str:
    lines = [f"# cellforge run report — {spec.name}", ""]
    ctx = getattr(spec, "context", None)
    if ctx is not None:
        lines.append("## Assay biology (Science Skills enrichment)")
        lines.append("")
        lines += ctx.summary_lines()
        lines.append("")
    lines.append(f"- Feasible: {result.feasible}")
    lines.append(f"- Design iterations: {result.iterations}")
    if result.repairs:
        lines.append("- Repairs applied:")
        lines += [f"  - {r}" for r in result.repairs]
    lines.append("")
    lines.append("## Diagnostician")
    lines.append("")
    lines.append(report.summary)
    lines.append("")
    rec = getattr(report, "reconciliation", None)
    if rec:
        lines.append(
            f"- Hand-off reconciliation: produced {rec.get('expected_count')}, "
            f"landed in LIMS {rec.get('lims_count')}, "
            f"reached bioinformatics {rec.get('bio_count')}"
        )
    for f in report.findings:
        lines.append(f"- **{f.code}** ({f.failure_class}): {f.message}")
    for f in getattr(report, "run_level_findings", []):
        lines.append(f"- **{f.code}** ({f.failure_class}, run-level): {f.message}")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.exit(main())
