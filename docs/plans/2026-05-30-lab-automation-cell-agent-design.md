# Lab Automation Cell Agent — High-Level Design

**Date:** 2026-05-30
**Status:** Brainstormed design, validated section-by-section. Ready to build.

## One-line pitch

One agent, one canonical cell model. The agent designs and configures a
heterogeneous lab-automation workcell end-to-end, grounds every design against
real constraints, and reads the logs back to tell you exactly where the
pipeline broke.

---

## Scope decisions (settled during brainstorming)

| Dimension | Decision |
|-----------|----------|
| Lifecycle coverage | **End-to-end** — science request → runnable, configured cell |
| Ecosystem | **Vendor-agnostic / heterogeneous** — mixed-vendor cells |
| Autonomy | **Tiered** — advisory → config generator → operator |
| Grounding | **Layered** — catalog + constraint solver + simulation + human gates |
| Primary user | **Spans all three** — engineer, bench scientist, director, over one model |
| Microfluidics | **Sealed sub-cell** — plate-in / plate-out black box, not a first-class flow primitive (for now) |
| Reference liquid handler | **Opentrons (OT-2/Flex)** first; Hamilton STAR as vendor #2 |
| Humanoid | **Exploratory** — designed in as a node, not committed to the first demo |

---

## 1. The spine: one canonical cell model

Everything hangs off a single, vendor-neutral **cell model** — a structured
intermediate representation (IR) every layer reads from and writes to. Three
coupled graphs:

- **Topology** — instruments as nodes (liquid handler, reader, incubator, arm,
  hotel) with positions, footprints, reachable transfer points, and transport
  edges (which arm/track moves labware A→B).
- **Capabilities** — what each instrument can *do* (operations, accepted
  labware, throughput, consumables, I/O), populated from the catalog rather
  than recalled by the LLM.
- **Process** — the assay as a partially-ordered set of operations with timing
  constraints, labware lifecycles, and resource needs.

The IR is the contract between the grounding layers. The catalog populates
capabilities; the solver consumes topology+process and emits a valid
placement/schedule; the simulator replays that schedule against physics and
timing; human gates review diffs to the model. **The LLM never edits hardware —
it edits the model, and the model is what gets validated.**

Multi-persona falls out for free: bench scientist edits Process, automation
engineer edits Topology/Capabilities, director queries derived metrics
(throughput, cost, footprint). Three views, one source of truth.

## 2. The agent loop: propose → validate → repair

The LLM is the *proposer*, never the authority.

1. **Propose** — emit a structured *patch* to the cell model (a diff, not prose).
2. **Validate (cheap → expensive)** — catalog lookups first, then constraint
   solver (feasible placement + deadlock-free schedule?), then simulator (do
   reach, collisions, timing hold under execution?). Fail fast at the cheapest
   layer that catches it.
3. **Repair** — failures return as structured, machine-readable diagnostics
   ("arm R1 cannot reach transfer point T7"; "incubator capacity 4 < concurrent
   demand 6"), not stack traces. The agent reads the diagnostic and proposes a
   corrective patch. Loop.
4. **Gate** — when green, the change stages for the human gate of the current
   trust tier.

Principle: **the agent navigates the constraint space; it is not the constraint
checker.** Good at hypothesis generation and interpreting failures; unreliable
at guaranteeing collision-freedom. Let the solver/simulator be the arbiters.
Every proposal, verdict, and repair is logged — the loop is debuggable and the
diagnostics are the audit trail the human gate reviews.

## 3. The trust gradient: advisory → config → operator

Not three products — the same loop with progressively wider write-access and
heavier gates.

- **Tier 1 — Advisory.** Produces human-facing artifacts from a validated model:
  layout diagram, BOM, throughput/capacity analysis, integration plan, risk
  notes. Write target: documents. Blast radius: zero.
- **Tier 2 — Config generator.** Compiles the model *outward* into
  machine-consumable artifacts: scheduler-importable config, labware/method
  definitions, driver/capability mappings, validation scripts. Owns a
  vendor-neutral model → vendor-specific **compiler** per ecosystem — this is
  where vendor-agnosticism pays rent: one model, many backends. Write target:
  files a human imports. Blast radius: contained.
- **Tier 3 — Operator.** Connects to the live scheduler/instruments, applies
  config, runs *dry/test* workflows, reads back real errors, iterates. Write
  target: hardware state. Fenced: simulation must pass first, every action
  reversible-or-confirmed, hard interlocks for reagents/biohazard/motion near
  humans, always-available stop.

**Promotion is gated by demonstrated agreement between prediction and reality** —
the simulator said X, the dry run confirmed X. Disagreement demotes. Trust is
per-cell and per-capability, not global.

## 4. The Diagnostician: an agent that reads the logs

A running cell is a firehose of heterogeneous logs. When a run stalls or fails,
the Diagnostician reconstructs the timeline a human would otherwise grep
together by hand. It is more than "LLM reads a log file":

- **It reasons against the same cell model** — turning `R1 ERR 0x4F at T7` into
  "the transport arm faulted reaching the reader's load point while the reader
  was still busy from the prior plate."
- **It builds a unified timeline** — heterogeneous logs normalized into one
  event stream keyed to the model's operations.
- **It distinguishes failure classes** — config / transient hardware /
  design-flaw / science / agent-self-error — each routes differently.

It ingests **all** log sources — cell run logs, integration/bring-up logs, the
agent's own propose/validate/repair traces, and the historical backlog — and
treats **error events/codes as first-class evidence**, not noise.

The Diagnostician is the **reality signal the trust gradient needs**: its
verdicts measure whether the simulator's prediction matched what the logs show,
and so they promote or demote tiers. Design-flaw findings feed *back* into the
cell model as new constraints; rising "transient" rates become catalog
corrections (an instrument's real reliability ≠ its spec sheet).

## 5. Closing the loop: errors as the steering signal

Grounding stops bad designs going *out*; the Diagnostician lets real errors flow
*back in* to correct all four grounding layers. Each error class feeds a
different layer:

- *Config* error → fix the Tier-2 compiler/mapping.
- *Design-flaw* error → new constraint in the cell model (solver never proposes
  it again).
- *Transient* fault → retry policy; rising rate → catalog reliability
  correction.
- *Agent-self-error* → a guardrail on the agent's own loop.
- *Bring-up* error → integration playbook entry.

The historical backlog is the **bootstrap**: mining logs from cells running
today gives the agent real failure signatures before it touches a live cell.

## 6. The real pipeline: robots → LIMS → bioinformatics

The cell is the **head of a data pipeline**, not a closed island:

```
instruments (the cell)  →  LIMS  →  bioinformatics
```

The pain that hurts today: the symptom (bioinformatics missing/garbage data) is
far from the cause (an instrument faulted, a result never reached LIMS, or LIMS
rejected a malformed record). The Diagnostician's sharpest job is to
**localize the break across the whole chain** by reconciling one timeline across
four layers, following the **sample's identity** as the thread:

- **Cell layer** — instrument/scheduler/driver logs + error codes.
- **Hand-off layer** — did each result/sample actually transmit to LIMS? Silent
  failures live here (ran fine, record never landed, or landed under the wrong
  sample ID). **Highest-value boundary to instrument.**
- **LIMS layer** — accepted, rejected, or mangled? ID mismatches, schema
  violations, orphaned records.
- **Bioinformatics layer** — is downstream input complete and correctly keyed
  back to what the robots did?

First sharp question the agent answers: *"bioinformatics is wrong — was it the
robot, the hand-off, or LIMS?"*

## 7. Instrument taxonomy (the catalog), grouped by behavior

Instruments differ by **interface paradigm**, not just vendor — and that is the
heterogeneity the IR must absorb.

- **Liquid handlers (deck/coordinate world).** Opentrons OT-2/Flex (reference),
  Hamilton STAR/STARlet/Vantage, Tecan Fluent/EVO, Beckman Biomek i-series,
  Agilent Bravo, Eppendorf epMotion, Formulatrix. Shared model: deck of labware
  positions, coordinate system, channels/heads, aspirate/dispense/move methods.
  Mostly deterministic. Very different to drive (VENUS vs. Python API), same to
  model — the argument for the neutral IR.
- **Thermocyclers (state-machine world).** Bio-Rad CFX, Thermo
  ProFlex/QuantStudio (qPCR), Eppendorf Mastercycler, Roche LightCycler. Stateful:
  load → close lid → run thermal protocol (ramps/holds/cycles) → open → unload.
  Needs lid state, thermal state, "busy N minutes running protocol P." Auto-lid
  vs. manual-lid decides whether an arm/humanoid is required.
- **Microfluidics (continuous-flow world).** 10x Chromium, Standard BioTools
  (Fluidigm), Dolomite, syringe/pressure-pump rigs. **Wrapped as a sealed
  sub-cell** exposing plate-like inputs/outputs, so the rest of the cell stays
  plate-centric and we defer the continuous-flow primitive.
- **Transport + ancillary.** Robotic arms (PreciseFlex, Stäubli, UR cobots),
  plate hotels, sealers/peelers, centrifuges, readers, incubators — plus the
  humanoid as universal fallback mover.

## 8. The humanoid as a general-purpose instrument (exploratory)

A humanoid is the answer to the long tail that vendor-agnostic integration never
fully solves: it operates human-designed instruments (physical lids,
touchscreens, freezers) *as a human would*, so you don't need a driver for
everything. In the model it is **just another node**, but a peculiar one:

- **Capabilities: enormous but soft** — almost anything, but each capability is
  probabilistic, so its catalog entry is a distribution, not a spec line.
- **The solver treats it as the flexible resource** — fixed instruments get
  high-throughput deterministic work; the humanoid absorbs long-tail steps and
  glues islands of automation together.
- **Grounding gets a fifth layer: perception + physical safety** — simulation is
  mandatory, vision-based verification ("did it pick up plate B7?") becomes a
  grounding signal, and Tier-3 interlocks/stop are non-negotiable (it shares
  space with humans).

The agent speaks three dialects over one model: scheduler/driver to the fixed
cell, logs→LIMS→bioinformatics to the data pipeline, task-level commands +
perception feedback to the humanoid.

---

## Architecture at a glance

```
                    ┌─────────────────────────┐
                    │   CANONICAL CELL MODEL   │  ← the spine
                    │ topology·capabilities·process │
                    └────────────┬────────────┘
        proposes patches ↓       │       ↑ corrects (errors flow back in)
   ┌──────────────────────────┐  │  ┌───────────────────────────────┐
   │  THE AGENT (proposer)    │  │  │  THE DIAGNOSTICIAN             │
   │  propose→validate→repair │  │  │  reads ALL logs + errors,      │
   └──────────────────────────┘  │  │  localizes breaks across:      │
        validated against ↓      │  │  robots → LIMS → bioinformatics │
   catalog · solver · sim · gates│  └───────────────────────────────┘
        compiles outward ↓
   Tier1 advisory → Tier2 config → Tier3 operator
        (+ 5th grounding layer + humanoid node for the long tail)
```

Two halves point opposite ways: **grounding** stops bad designs going *out*; the
**Diagnostician** lets real errors flow *back in*. The trust gradient is just how
wide the agent's write-access opens as prediction keeps matching reality.

---

## BUILD DIRECTIVE — the thin vertical slice to build

Build the smallest end-to-end path that lights up the whole architecture and
runs **without physical lab hardware**. Opentrons is the chosen reference
precisely because every grounding layer is free: real Python protocol API (the
IR's first compile target) and `opentrons_simulate` (a real simulator that
validates protocols and emits structured errors).

1. **Bench scientist describes an assay** in plain terms → agent builds the
   **Process** graph. **Example SOP for the demo: NCI M-102 Indirect ELISA**
   (the plain-language standard operating procedure the bench scientist types
   in). ELISA replaces the earlier provisional CRISPR example — see the **SOP
   Decision Record** below (issues `od4`/`s4o`) for the rationale and the
   end-to-end mapping. **Ainur Nygmet is the team's domain expert** and owns
   getting the SOP scientifically right.
2. **Catalog** holds: Opentrons OT-2/Flex (full capability model), one
   thermocycler (state-machine model), one **sealed microfluidic sub-cell**
   (plate-in/plate-out black box), and a transport step.
3. **Solver** assigns each step to an instrument and lays out the Opentrons deck.
4. **Compile** IR → real Opentrons Python protocol *(Tier 2 made visible)*.
5. **Validate** with `opentrons_simulate` → structured errors → **repair loop**
   *(the live "agent fixing its own design" moment)*.
6. **"Run"** emits logs → **Diagnostician** reconciles the timeline across
   cell → (mock) LIMS → bioinformatics and **localizes a deliberately injected
   break** (e.g. a result that ran fine but never landed in LIMS under the right
   sample ID).
7. **Advisory artifacts** fall out for free: deck layout diagram, BOM, throughput
   estimate — the director/engineer/scientist views.

**Out of the first slice:** physical hardware, the humanoid (narrate it as a
future node — "this manual step would go to the humanoid"), continuous-flow
microfluidics modeling (sealed sub-cell only), and full multi-vendor compilers
(Hamilton STAR is the "vendor #2" proof slide, not slice-1 code).

**What this proves:** one neutral model, a real compiler, a real simulator
catching real errors, an agent repairing itself, and a Diagnostician pinpointing
a pipeline break — the full story, runnable.

---

## SOP Decision Record — ELISA over CRISPR (od4 / s4o)

**Date:** 2026-05-30 · **Decision:** Adopt **NCI M-102 Indirect ELISA** as the
worked-example SOP, replacing the provisional CRISPR workflow. **Status:**
decided; gap-closure tracked in `iyq`. **Domain sign-off:** Ainur Nygmet (assay
scientific correctness) still to confirm.

### Why ELISA

- **Real, citable grounding.** M-102 is a public NCI CPTAC Antibody
  Characterization Lab SOP (`docs/reference/sop-m102-elisa-and-equivalents.md`,
  fixtures cached under `docs/reference/sops/`). The demo story "real wet-lab SOP
  → runnable cell" lands harder with a SOP a director can look up than with a
  hand-authored CRISPR workflow.
- **Plate-based and liquid-handler-native.** 96-well plate, transfer/mix/wash
  throughout — the operations the Opentrons compile target represents best.
- **The new ops map to real named equipment.** The two action types ELISA needs
  but the slice lacks both correspond to instruments named in the actual M-102
  SOP, so adding them *strengthens* the multi-instrument topology + transport
  story rather than padding it:
  - `incubate` (timed hold / shake) → Boekel Jitterbug shaker-incubator.
  - `plate_read` (A450 absorbance) → BioRad iMark microplate reader.
  - (`wash` is modeled as repeated `transfer` of wash buffer; optionally the
    BioRad Immunowash washer as a distinct instrument.)

### End-to-end mapping through the slice

Verified against the code (`nl_frontend` → `assay.build_process` → `solver` →
`compilers/opentrons` → `opentrons_simulate` → `diagnostician`):

| M-102 step | Slice action | Status |
|---|---|---|
| coat antigen (10 µg/ml) | `transfer` | supported |
| block (PBST-BSA) | `incubate` | **add** |
| 5 antibody dilutions ×2 | `transfer` / `mix` | supported |
| antibody incubation | `incubate` | **add** |
| wash ×3 | `transfer` (wash buffer) | supported |
| GAM-HRP secondary (1:7500) | `transfer` | supported |
| secondary incubation | `incubate` | **add** |
| wash ×3 | `transfer` | supported |
| TMB substrate | `transfer` | supported |
| H₂SO₄ stop | `transfer` | supported |
| read A450 | `plate_read` | **add** |

The slice today supports `transfer`, `mix`, `thermocycle`,
`microfluidic_cleanup`, `microfluidic_flow`, and solver-injected `move`. It has
**no `incubate` and no `plate_read`/absorbance action** — `nl_frontend` silently
drops both phrasings today. These are the only two gaps; everything else flows
end-to-end unchanged.

### Required follow-up (scope handed to `iyq`)

1. Add an **`incubate`** action: `nl_frontend` parse (`incubate <N> min [at <T>]
   [shaking]`), an `AssaySpec`/`Operation` mapping with a duration estimate, a
   capability + instrument (shaker-incubator) in the catalog, and solver
   assignment. Not a liquid-handler op → not emitted by the Opentrons compiler
   (handled like `thermocycle`).
2. Add a **`plate_read`** action: `nl_frontend` parse (`read absorbance at
   <N> nm`), `AssaySpec`/`Operation` mapping, a plate-reader capability +
   instrument, solver assignment. The readout is the assay's actual result — it
   must produce the value the Diagnostician reconciles cell → LIMS →
   bioinformatics, so the injected pipeline break should sit on the A450 result.
3. Encode M-102 as the `AssaySpec` fixture and run the full vertical slice.
4. Update `COLLABORATORS.md` (Ainur Nygmet: domain expert for the ELISA SOP, not
   only CRISPR).

### Why not CRISPR

CRISPR maps through the slice *today* with zero new action types (`transfer` +
`thermocycle` + `microfluidic_cleanup` already exercise three instrument kinds +
transport injection). The trade is grounding: it is a hand-authored workflow, not
a single citable public SOP. The two-action cost of ELISA is bounded and buys a
materially stronger demo narrative, so we pay it.
