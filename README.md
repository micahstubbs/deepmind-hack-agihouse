# LabSpine

**An agent that designs, configures, and *diagnoses* a heterogeneous lab-automation workcell — end to end, with no physical lab hardware.**

You describe an assay in plain language. cellforge designs the cell, compiles a **real Opentrons protocol**, validates it against the **real Opentrons simulator**, repairs its own mistakes, and then reads the run logs back to tell you *exactly* where the pipeline broke.

> Built at the AGI House × Google DeepMind hackathon · Track: **AI for Science**

```
plain-language SOP
   → structured AssaySpec
   → solve (assign instruments · inject transport · lay out the deck)
   → compile a REAL Opentrons API v2 protocol
   → opentrons_simulate validates → the agent repairs any error
   → run → the Diagnostician localizes a break across robots → LIMS → bioinformatics
```

---

## Why it's different

- **One canonical cell model is the spine.** Topology, capabilities, and the assay process live in a single vendor-neutral IR. The agent edits *the model* — never the hardware — and every layer reads from the same source of truth.
- **The LLM proposes; the solver and simulator decide.** cellforge never asks a language model to *be* the constraint checker. It proposes a patch, then cheap-to-expensive grounding (catalog → constraint solver → real simulator) arbitrates. That's why the output is trustworthy.
- **It repairs itself.** When an 800 µL transfer exceeds the OT-2's range, the agent watches the failure and swaps in an Opentrons Flex — live.
- **The Diagnostician answers the question that actually hurts.** *"Bioinformatics is wrong — was it the robot, the hand-off, or LIMS?"* It follows each sample's identity across four log layers and pinpoints the exact break — including the silent ones (a result that ran fine but never landed in LIMS).
- **Trust is earned, not assumed.** A trust gradient (advisory → config generator → operator) widens the agent's write access only as its predictions keep matching reality.

## Grounded in real science

The worked example is **NCI SOP M-102 "Evaluation using Indirect ELISA"** — a real, citable Antibody Characterization Lab protocol, modeled down to the actual instruments it names (Boekel Jitterbug incubator, BioRad iMark reader). No toy assays.

And the science stays honest by construction: the **only** verifier is `opentrons_simulate`. Biology enrichment and LLM narration decorate the *input* and the *story* but provably never touch the design — enforced by an invariant test, not a comment.

## Quickstart

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"

.venv/bin/cellforge                  # full slice + the headline silent-failure break
.venv/bin/cellforge --inject-break none                                   # clean run
.venv/bin/cellforge --assay fixtures/assay_repair_demo.json --inject-break none   # watch the repair loop
.venv/bin/cellforge --hamilton       # compile the SAME model to a Hamilton STAR method (vendor #2)
```

Every run prints a deadlock-free schedule, advisory artifacts (deck diagram, bill of materials, throughput), and the Diagnostician's verdict. Outputs land in `out/`: `out/protocol.py` is genuine, runnable Opentrons code.

## The LabSpine frontend

`labspine/` is a Vite + React 19 + Express (TypeScript) app that visualizes a Diagnostician run with live, Gemini-powered root-cause narration — and a deterministic offline fallback so it stays fully functional without a key.

```bash
cd labspine && npm install && npm run dev   # http://localhost:3000
```

## What's in the box

| Piece | What it is |
|-------|------------|
| `cellforge/` | The Python agent — canonical cell model, solver/scheduler, Opentrons + Hamilton compilers, Diagnostician (~19 modules) |
| `labspine/` | The AI-Studio demo frontend (React + Express + Gemini) |
| `cellforge/web.py` | A small FastAPI app exposing the demo as an HTTP API |
| `fixtures/` | Worked-example assays, incl. the M-102 ELISA |
| `docs/plans/2026-05-30-lab-automation-cell-agent-design.md` | The full design |

**Real Opentrons Protocol API v2 + `opentrons_simulate` · a constraint solver we wrote · vendor-neutral compilers · 323 passing tests.**

## Learn more

- Design doc — [`docs/plans/2026-05-30-lab-automation-cell-agent-design.md`](docs/plans/2026-05-30-lab-automation-cell-agent-design.md)
- cellforge module map — [`cellforge/README.md`](cellforge/README.md)
- ELISA worked example — [`fixtures/assay_elisa_m102.json`](fixtures/assay_elisa_m102.json)

## License

GPL v3
