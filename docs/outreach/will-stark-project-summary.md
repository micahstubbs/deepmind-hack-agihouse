# Email — project summary + presentation content (to Will Stark)

**From:** Micah Stubbs <hello@labspine.ai>
**Reply-To:** hi@micah.fyi
**To:** Will Stark <RECIPIENT_TBD>
**Subject:** cellforge / LabSpine — project summary + presentation content

---

Hi Will,

Here's a tight summary of what we've built plus ready-to-use content for the
presentation. Everything below is true to the current repo
(`micahstubbs/deepmind-hack-agihouse`).

## Elevator pitch

**cellforge is an agent that designs, configures, and diagnoses a heterogeneous
lab-automation workcell end-to-end — and then reads the logs back to tell you
exactly where the pipeline broke.** One canonical cell model is the spine; the
agent edits the *model*, never the hardware, and the design is kept honest by
real grounding — including a genuine Opentrons protocol run through the real
`opentrons_simulate`. It runs with **no physical lab hardware**.

Track: **AI for Science** (Track 3).

## The problem

Lab automation is a zoo of mixed-vendor instruments (liquid handlers,
thermocyclers, readers, incubators, arms) each driven differently, feeding a
fragile pipeline: **robots → LIMS → bioinformatics**. The pain that hurts is a
*silent* failure — a result that ran fine on the robot but never landed in LIMS,
or landed under the wrong sample ID — and the symptom (bad/missing downstream
data) shows up far from the cause. Today a human greps four log sources by hand
to localize it.

## What we built (the architecture — 4 ideas)

1. **One canonical cell model (the IR).** Three coupled graphs — topology
   (instruments + transport), capabilities (from a structured catalog, not LLM
   recall), and process (the assay as a DAG). Every layer reads/writes this one
   model. Multi-persona falls out for free: bench scientist edits Process,
   engineer edits Topology, director queries derived metrics.
2. **Propose → validate → repair.** The LLM proposes a *patch* to the model;
   cheap checks first (catalog), then the constraint **solver** (assignment +
   transport injection + deck layout + a deadlock-free schedule), then the
   **real Opentrons simulator**. Failures come back as structured diagnostics the
   agent repairs — we can show it auto-adding an Opentrons Flex when an 800 µL
   transfer exceeds the OT-2's range.
3. **Trust gradient: advisory → config → operator.** Same loop, progressively
   wider write access and heavier gates. Tier 1 emits docs (deck diagram, BOM,
   throughput); Tier 2 compiles the neutral model *outward* to a real
   vendor-specific protocol; Tier 3 is fenced live operation. Promotion is earned
   by prediction matching reality.
4. **The Diagnostician.** Reconciles one timeline across robots → LIMS →
   bioinformatics, following the **sample's identity** as the thread, and
   localizes a break to the exact layer — answering *"bioinformatics is wrong —
   was it the robot, the hand-off, or LIMS?"*

**Guardrail that makes the science credible:** the *only* verifier is
`opentrons_simulate`. LLMs and the biology-enrichment layer ground the input and
decorate the narration but **never** influence the design, solver, or
compilation — and that's enforced by an invariant test (compiling with vs.
without enrichment yields a byte-identical Process), not by a comment.

## The worked example

**NCI SOP M-102 "Evaluation using Indirect ELISA"** — a real, citable Antibody
Characterization Lab SOP. The bench scientist describes it in plain language; we
compile it through the whole slice. We even modeled the two new operations
(`incubate`, `plate_read`) on the actual equipment the SOP names (Boekel
Jitterbug incubator, BioRad iMark reader). (Domain sign-off from Ainur is
in-flight as GitHub issue #2.)

## The demo (what's on screen)

```
plain-language SOP
  → structured AssaySpec
  → solver assigns instruments, injects transport moves, lays out the deck
  → compiles a REAL Opentrons API v2 protocol (out/protocol.py)
  → opentrons_simulate validates it; the agent repairs any error
  → "run" emits logs; the Diagnostician localizes a deliberately injected
     silent hand-off drop (e.g. sample S003 ran fine but never reached LIMS)
```

Plus advisory artifacts for free: ASCII deck layout, bill of materials,
throughput/makespan, per-instrument utilization. The **LabSpine** frontend
(Vite + React 19 + Express, Gemini server-side) visualizes a Diagnostician run
with live root-cause narration and a deterministic offline fallback.

One-liners to run it live:
```bash
.venv/bin/cellforge                                   # full slice, headline break
.venv/bin/cellforge --assay fixtures/assay_repair_demo.json --inject-break none  # repair loop
.venv/bin/cellforge --hamilton                        # same model, Hamilton STAR (vendor #2)
```

## Suggested slide outline

1. **Title** — cellforge / LabSpine: an agent that designs and debugs a lab cell.
2. **The problem** — mixed-vendor cells + the silent failure in robots→LIMS→bio.
3. **The idea** — one canonical cell model; the agent edits the model, not hardware.
4. **Grounding** — propose→validate→repair; only verifier is opentrons_simulate.
5. **Live demo** — SOP → protocol → simulate → repair → Diagnostician localizes the break.
6. **Trust gradient** — advisory → config → operator, earned by prediction=reality.
7. **Why it's real** — real NCI ELISA SOP, real Opentrons protocol, real simulator, 318 passing tests.
8. **Vendor-neutral** — same model compiles to Opentrons *and* Hamilton.
9. **Vision** — every cell becomes self-documenting and self-diagnosing.

## Talking points / differentiators

- We don't ask an LLM to *be* the constraint checker — it proposes, the
  solver/simulator arbitrate. That's why the output is trustworthy.
- The compiled protocol is genuine, runnable Opentrons code, validated by the
  real simulator — not a mock.
- The Diagnostician is the reality signal: its verdicts are what promote/demote
  trust tiers.
- Grounded in a real, citable NCI SOP — not a toy assay.

## Tech stack

Python (cellforge agent, ~19 modules, 318 tests) · real Opentrons Protocol API v2
+ `opentrons_simulate` · a constraint solver/scheduler we wrote · FastAPI
(`cellforge/web.py`) · LabSpine frontend: Vite + React 19 + Express (TypeScript)
with server-side Gemini narration + offline fallback · Science Skills GA
biology enrichment (provably inert over the verifier-grounded core).

## Links

- Repo: https://github.com/micahstubbs/deepmind-hack-agihouse (private)
- Design doc: `docs/plans/2026-05-30-lab-automation-cell-agent-design.md`
- cellforge module map: `cellforge/README.md`

Happy to walk through any of this or tailor slides — just reply (goes to
hi@micah.fyi).

— Micah
