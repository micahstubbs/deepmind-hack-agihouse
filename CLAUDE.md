# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

AGI House × Google DeepMind hackathon project. Two cooperating pieces:

- **`cellforge/`** — a Python agent that **designs, configures, and diagnoses**
  heterogeneous lab-automation workcells, grounded against one *canonical cell
  model* (the IR). It runs end-to-end with **no physical lab hardware**. This is
  the substance; read `cellforge/README.md` for the full module map and the
  design doc it implements (`docs/plans/2026-05-30-lab-automation-cell-agent-design.md`).
- **`labspine/`** — a Vite + React 19 + Express (TypeScript) AI-Studio demo
  frontend. Visualizes a Diagnostician run; calls Gemini server-side for live
  root-cause narration with a deterministic offline fallback baked in.

A third surface, **`cellforge/web.py`**, is a small FastAPI app exposing the
demo as a Python HTTP API (`/api/health`, `/api/demo`) — contract in
`docs/api/labspine-demo-api.md`, tested by `tests/test_web_api_contract.py`.

## The central thesis (do not break this)

One **canonical cell model** is the spine; every module reads from and writes to
it. The agent edits *the model*, never hardware. The design is kept honest by
grounding layers, and the **only verifier is `opentrons_simulate`** — databases,
LLMs, and enrichment layers ground the *input* and decorate *narration* but
**never influence the design, the solver, the objective, or compilation**.

This boundary is enforced by tests, not comments. The Science-Skills biology
enrichment (`cellforge/science_skills.py`) is proven inert by an invariant test:
compiling a spec with vs. without an `AssayContext` must yield a **byte-identical
compiled Process** (`tests/test_science_skills.py`). Any new optional/decorative
layer over the verifier-grounded core must ship with the same kind of invariant
test. See `LESSONS.md`.

Data flow:

```
assay spec → Process DAG → solve (assign + transport + deck) →
  compile to a real Opentrons protocol → validate + repair loop → run →
  Diagnostician localizes a break across robots → LIMS → bioinformatics
```

## Commands

### cellforge (Python)

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"

.venv/bin/cellforge                      # full slice, default break (silent_drop:S003)
.venv/bin/cellforge --inject-break none  # clean run
.venv/bin/python -m pytest -q            # all tests (~312)
.venv/bin/python -m pytest -q tests/test_science_skills.py   # single file
.venv/bin/python -m pytest -q -k handoff                     # by keyword
```

Outputs land in `out/` (gitignored): `out/protocol.py` is genuine Opentrons API
v2 code; `out/report.md` is the run report.

Key CLI flags (full list in `cellforge/cli.py` / README):
`--from-text <desc.txt>` (NL → AssaySpec), `--hamilton` (compile vendor #2),
`--operator-dry-run` (Tier-3 fenced exec), `--graduate [N]` (trust-tier ledger),
`--opentrons-sim` (real simulator — needs `pip install -e ".[opentrons]"`),
`--enrich <UNIPROT_ACC>`, `--deepmind-smoke`.
Inject other breaks: `--inject-break wrong_id:S002:S020 | lims_reject:S001 | silent_drop:S003 | none`.

### labspine (TypeScript) — `cd labspine`

```bash
npm install
npm run dev      # tsx server.ts — Express + Vite middleware on :3000
npm run lint     # tsc --noEmit (this is the typecheck/lint)
npm run build    # vite build + esbuild bundle server → dist/
npm run start    # node dist/server.cjs (production)
```

Set `GEMINI_API_KEY` in `labspine/.env.local`. Without it the `/api/diagnose`
route returns a high-fidelity deterministic fallback (the app stays fully
functional offline) — see `labspine/server.ts`.

## Conventions specific to this repo

- **Beads:** issues live in `.beads/issues.jsonl`; use `br` (beads_rust), not
  legacy `bd`. `br` never auto-commits — `br sync --flush-only` to export. Use
  `bv --robot-*` for triage (section below).
- **Science Skills GA library** is vendored under `vendor/` (gitignored) and
  driven via `scripts/record_assay_context.py`, which writes
  `fixtures/science-skills/<ACC>/assay_context.json` (committed; raw provenance
  is gitignored, regenerable). Before running any GA skill script you MUST export
  `SCIENCE_SKILLS_USER_AGENT="<name>/<ver> (<contact>)"` or EBI/AlphaFold
  endpoints return HTTP 403. See `LESSONS.md` for the per-script CLI gotchas.
- **The worked example is NCI M-102 Indirect ELISA** (P04637 / p53), not CRISPR.
  Ainur Nygmet owns scientific correctness of the SOP (`COLLABORATORS.md`).
- The Opentrons backend is the only compiler implemented; Hamilton STAR exists in
  the catalog/`compilers/hamilton.py` purely to prove the IR is vendor-neutral.

### Using bv as an AI sidecar

bv is a graph-aware triage engine for Beads projects (.beads/issues.jsonl). Instead of parsing JSONL or hallucinating graph traversal, use robot flags for deterministic, dependency-aware outputs with precomputed metrics (PageRank, betweenness, critical path, cycles, HITS, eigenvector, k-core).

**⚠️ CRITICAL: Use ONLY `--robot-*` flags. Bare `bv` launches an interactive TUI that blocks your session.**

`bv --robot-triage` is your single entry point — returns `quick_ref`, ranked
`recommendations`, `quick_wins`, `blockers_to_clear`, `project_health`, and
copy-paste `commands` in one call. `bv --robot-next` gives just the top pick.

Other commands: `--robot-plan` (parallel tracks + `unblocks`), `--robot-priority`
(misalignment), `--robot-insights` (full graph metrics — check `status` flags;
Phase 1 instant, Phase 2 async 500ms timeout), `--robot-label-health|-flow|-attention`,
`--robot-history`, `--robot-diff --diff-since <ref>`, `--robot-burndown <sprint>`,
`--robot-forecast <id|all>`, `--robot-alerts`, `--robot-suggest`,
`--robot-graph [--graph-format=json|dot|mermaid]`, `--export-graph <file.html>`.

Scope/filter: `--label <l>`, `--as-of HEAD~30`, `--recipe actionable|high-impact`,
`--robot-triage-by-track|-by-label`.

jq examples:
```bash
bv --robot-triage  | jq '.recommendations[0]'
bv --robot-plan    | jq '.plan.summary.highest_impact'
bv --robot-insights | jq '.Cycles'    # circular deps — must fix
```

Use bv instead of parsing the JSONL — it computes PageRank, critical paths,
cycles, and parallel tracks deterministically.
