# cellforge

An agent that **designs, configures, and diagnoses** heterogeneous
lab-automation workcells — grounded against a canonical cell model.

This is the thin vertical slice from
[`docs/plans/2026-05-30-lab-automation-cell-agent-design.md`](../docs/plans/2026-05-30-lab-automation-cell-agent-design.md).
It runs end-to-end **without physical lab hardware**.

## What it does

```
assay spec  →  Process DAG  →  solve (assign + transport + deck)  →
  compile to a real Opentrons protocol  →  validate + repair loop  →
  run  →  Diagnostician localizes a break across robots → LIMS → bioinformatics
```

One **canonical cell model** (the IR) is the spine; everything reads from and
writes to it. The agent edits *the model*, never hardware, and four grounding
layers keep it honest: catalog, solver, simulation, human gates.

## Run it

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"

# Full slice with the headline break injected (a silent hand-off drop):
.venv/bin/cellforge

# Watch the repair loop add an Opentrons Flex for an 800 µl transfer:
.venv/bin/cellforge --assay fixtures/assay_repair_demo.json --inject-break none

# Clean run, no break:
.venv/bin/cellforge --inject-break none

# Use the REAL Opentrons simulator (optional — install the heavy backend first):
.venv/bin/pip install -e ".[opentrons]"
.venv/bin/cellforge --opentrons-sim
```

### Next-phase features in the CLI

```bash
cellforge --from-text fixtures/assay_pcr_prep.txt   # NL assay description -> AssaySpec
cellforge --hamilton                                # also compile to a Hamilton STAR method (vendor #2)
cellforge --operator-dry-run                        # Tier-3 fenced execution + humanoid perception/safety
cellforge --graduate                                # trust tier promote advisory->config->operator across runs
```

Every run also prints a deadlock-free **schedule** (makespan + per-instrument
utilization) and the hand-off **reconciliation** (produced / landed-in-LIMS /
reached-bioinformatics) in the Diagnostician section.

Outputs a compiled `out/protocol.py` (genuine Opentrons API v2 code) and
`out/report.md`.

## Inject other breaks

```bash
cellforge --inject-break wrong_id:S002:S020   # result lands under the wrong sample ID
cellforge --inject-break lims_reject:S001     # LIMS rejects the record
cellforge --inject-break silent_drop:S003     # ran fine, never reached LIMS (default)
cellforge --inject-break none                 # clean run
```

## Module map

| Module | Design doc | Role |
|--------|-----------|------|
| `model.py` | §1 | Canonical cell model IR (topology · capabilities · process) |
| `catalog.py` | §7 | Structured instrument catalog (grounding layer 1) |
| `assay.py` | §9.1 | Assay spec → Process DAG |
| `solver.py` | §2 | Assignment, transport injection, deck layout (grounding layer 2) |
| `compilers/opentrons.py` | §3, §9.4 | Cell model → real Opentrons protocol (Tier 2) |
| `validate.py` | §2 | Structural + optional `opentrons_simulate` (grounding layer 3) |
| `repair.py` | §2 | propose → validate → repair loop |
| `pipeline.py` | §6 | Mock run: robots → LIMS → bioinformatics, injectable break |
| `diagnostician.py` | §4–6 | Reconcile the timeline, localize the break |
| `artifacts.py` | §1 | Advisory views: deck diagram, BOM, throughput (Tier 1) |
| `cli.py` | §9 | End-to-end driver |
| `compilers/hamilton.py` | §3 | Hamilton STAR backend — proves the IR is vendor-neutral (one model, two backends) |
| `nl_frontend.py` | §9.1 | Plain-language assay description → `AssaySpec` (LLM-replaceable heuristic) |
| `operator.py` | §3 | Tier-3 operator with safety fences (validation gate, interlocks, stop, rollback) |
| `graduation.py` | §3 | Tier-graduation ledger: prediction-vs-reality promotion/demotion |
| `log_mining.py` | §5 | Mine historical run logs for recurring failure signatures (Diagnostician bootstrap) |
| `perception.py` | §8 | 5th grounding layer for the humanoid: vision verification + physical-safety interlocks |

The model (`model.py`) also carries `CapabilitySchema`/`ParamSpec` (typed per-instrument
capability validation), a `FlowParams` continuous-flow microfluidic primitive, and a
`HUMANOID` instrument kind. The solver (`solver.py`) adds a deadlock-free, resource-aware
`schedule()`. The Diagnostician (`diagnostician.py`) adds run-level count/duplicate/orphan
reconciliation at the hand-off boundary.

## Tests

```bash
.venv/bin/python -m pytest -q
```

## Deliberately out of the first slice

Physical hardware; the humanoid (narrated as a future node); continuous-flow
microfluidics modelling (sealed plate-in/plate-out sub-cell only); and full
multi-vendor compilers (Hamilton STAR is modelled in the catalog as the
"vendor #2" proof that the IR is not Opentrons-shaped, but only the Opentrons
backend is implemented).
