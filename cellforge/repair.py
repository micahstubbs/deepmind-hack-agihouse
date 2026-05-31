"""The propose -> validate -> repair loop (design doc section 2).

The agent proposes a design; the solver + validators are the arbiters of truth;
failures come back as structured Diagnostics that drive concrete repairs. The
loop is the "agent fixing its own design" moment (design doc section 9, step 5).

The LLM is the proposer in production; here the repair rules are deterministic
and testable so the loop's behaviour is reproducible.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from cellforge.assay import AssaySpec, build_process
from cellforge.catalog import opentrons_flex
from cellforge.compilers import compile_opentrons_protocol
from cellforge.diagnostics import Diagnostic
from cellforge.model import CellModel, Instrument, InstrumentKind, Topology
from cellforge.solver import solve
from cellforge.validate import validate


@dataclass
class DesignResult:
    feasible: bool
    model: CellModel
    protocol_src: str = ""
    repairs: list[str] = field(default_factory=list)
    diagnostics: list[Diagnostic] = field(default_factory=list)
    audit_log: list[dict] = field(default_factory=list)
    iterations: int = 0


def _has_kind_model(pool: list[Instrument], model_name: str) -> bool:
    return any(i.model == model_name for i in pool)


def _apply_repairs(
    errors: list[Diagnostic], spec: AssaySpec, pool: list[Instrument]
) -> list[str]:
    """Mutate spec/pool to address errors. Returns human-readable repair notes."""
    applied: list[str] = []
    for d in errors:
        is_volume_schema = (
            d.code == "SCHEMA_VIOLATION"
            and "volume_ul" in d.detail.get("violation", "")
            and "maximum" in d.detail.get("violation", "")
        )
        if d.code in ("VOLUME_EXCEEDS_CAPABILITY", "DECK_OVERFLOW") or is_volume_schema:
            if not _has_kind_model(pool, "Flex"):
                pool.append(opentrons_flex())
                applied.append(
                    "added Opentrons Flex (higher volume / larger deck) to the cell"
                )
        elif d.code == "NO_TIPRACK":
            if not any(lw.get("kind") == "tiprack" for lw in spec.labware):
                spec.labware.append({"id": "tips", "kind": "tiprack"})
                applied.append("added a tiprack to the liquid-handler deck")
    return applied


def design_cell(
    spec: AssaySpec,
    instruments: list[Instrument],
    *,
    max_iters: int = 5,
    run_opentrons_sim: bool = False,
) -> DesignResult:
    """Run the full propose -> validate -> repair loop to a feasible design."""
    pool = list(instruments)
    repairs: list[str] = []
    audit: list[dict] = []
    last_model = CellModel()
    last_diags: list[Diagnostic] = []

    for iteration in range(1, max_iters + 1):
        process = build_process(spec)
        topo = Topology()
        for inst in pool:
            topo.add(inst)

        result = solve(process, topo)
        diags = list(result.diagnostics)
        if result.feasible:
            diags += validate(result.model, run_opentrons_sim=run_opentrons_sim)

        errors = [d for d in diags if d.is_error]
        last_model, last_diags = result.model, diags
        audit.append(
            {
                "iteration": iteration,
                "instruments": [i.id for i in pool],
                "errors": [d.code for d in errors],
            }
        )

        if not errors:
            protocol_src = ""
            if topo.of_kind(InstrumentKind.LIQUID_HANDLER):
                protocol_src = compile_opentrons_protocol(result.model)
            return DesignResult(
                feasible=True,
                model=result.model,
                protocol_src=protocol_src,
                repairs=repairs,
                diagnostics=diags,
                audit_log=audit,
                iterations=iteration,
            )

        applied = _apply_repairs(errors, spec, pool)
        repairs.extend(applied)
        if not applied:
            break  # no repair rule fired -> we're stuck, report honestly

    return DesignResult(
        feasible=False,
        model=last_model,
        repairs=repairs,
        diagnostics=last_diags,
        audit_log=audit,
        iterations=len(audit),
    )
