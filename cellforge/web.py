"""HTTP API for the public LabSpine demo."""

from __future__ import annotations

from dataclasses import asdict
import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from cellforge.assay import AssaySpec
from cellforge.catalog import default_cell_instruments
from cellforge.diagnostician import diagnose
from cellforge.pipeline import BreakSpec, run_cell
from cellforge.repair import design_cell


APP_VERSION = "0.1.0"
DEFAULT_ASSAY = Path(__file__).resolve().parents[1] / "fixtures" / "assay_pcr_prep.json"

SCENARIOS: dict[str, BreakSpec | None] = {
    "silent_drop": BreakSpec("silent_drop", "S003"),
    "wrong_id": BreakSpec("wrong_id", "S002", "S020"),
    "lims_reject": BreakSpec("lims_reject", "S001"),
    "clean": None,
}


class DemoRequest(BaseModel):
    scenario: str


app = FastAPI(title="LabSpine Demo API", version=APP_VERSION)


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "service": "labspine", "version": APP_VERSION}


@app.post("/api/demo")
def run_demo(request: DemoRequest):
    if request.scenario not in SCENARIOS:
        return JSONResponse({"error": "unsupported scenario"}, status_code=400)

    spec = AssaySpec.from_dict(json.loads(DEFAULT_ASSAY.read_text()))
    result = design_cell(spec, default_cell_instruments(), run_opentrons_sim=False)
    if not result.feasible:
        return JSONResponse(
            {
                "error": "design infeasible",
                "diagnostics": [str(d) for d in result.diagnostics if d.is_error],
            },
            status_code=500,
        )

    report = diagnose(run_cell(result.model, SCENARIOS[request.scenario]), result.model)
    findings = report.findings + getattr(report, "run_level_findings", [])

    return {
        "scenario": request.scenario,
        "summary": report.summary,
        "finding_class": findings[0].failure_class if findings else "none",
        "samples": [
            {
                "sample_id": trace.sample_id,
                "cell_ok": trace.cell_ok,
                "handoff_ok": trace.handoff_ok,
                "lims_ok": trace.lims_ok,
                "bioinformatics_ok": trace.bioinformatics_ok,
                "landed_as": trace.landed_as,
            }
            for trace in report.traces
        ],
        "findings": [asdict(finding) for finding in findings],
        "artifacts": {
            "protocol": result.protocol_src,
            "report_markdown": _render_report_markdown(report),
        },
    }


def _render_report_markdown(report) -> str:
    lines = ["# LabSpine demo report", "", report.summary, ""]
    for finding in report.findings:
        lines.append(f"- **{finding.code}** ({finding.failure_class}): {finding.message}")
    for finding in getattr(report, "run_level_findings", []):
        lines.append(f"- **{finding.code}** ({finding.failure_class}): {finding.message}")
    return "\n".join(lines) + "\n"
