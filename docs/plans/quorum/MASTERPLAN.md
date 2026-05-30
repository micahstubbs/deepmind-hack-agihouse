# MASTERPLAN — Quorum: a concurrent workcell-design swarm on Google Managed Agents

> **This is the spine/index.** It is intentionally short and high-signal. Every claim, type, and build step is expanded in the sibling docs listed in the [workstream map](#4-workstream-map). When this file and a sibling disagree on a contract, **`00-architecture-and-contracts.md` wins.** The product anchor — what we are building and why it is honest — is **`BUILD-GOAL.md`**.

> **Build = cellforge × AutoScientists, converged.** Working name **Quorum**. cellforge is the team's real, working single-agent lab-automation designer (canonical `CellModel` IR; catalog + solver + the real `opentrons_simulate` as verifier; deterministic repair; a runnable Opentrons protocol; the Diagnostician). AutoScientists is the shared-state swarm we layer on top. Quorum turns one agent that repairs **one** design to *feasibility* into a **swarm** that explores many *valid* designs and **converges on the best** — and adds the composition fix AutoScientists never exercised at true concurrency.

---

## 1. The build in one paragraph

A **swarm of design agents** — each a **Google Managed Agent** running in its own isolated Linux sandbox via the **Interactions API** (pin `Api-Revision: 2026-05-20`) — concurrently explores the space of **valid heterogeneous lab-automation workcells** and converges on the best one: **lowest BOM cost, highest throughput, smallest deck footprint**. Each agent runs cellforge's real loop — **propose a patch → solve** (assign each assay Operation to a capable instrument, inject transport `move` ops, lay out the Opentrons deck) **→ validate** (cheap structural checks, then the **real `opentrons_simulate`**) **→ repair** — and the **solver + `opentrons_simulate` are the grounding and the un-gameable verifier**: there is no scorable benchmark to game, only a simulator that either accepts a deck or rejects it. The agents have **no function-calling, structured-output, or MCP** inside the sandbox, so all control logic lives in a **Gemini 3.5 Flash** orchestrator that parses each agent's stdout/files and arbitrates a shared **Blackboard** (champion cell model `p*`, the experiment log, the forum, per-team queues). We reimplement a **faithful-minimal AutoScientists-style swarm** (Gao, Fang, Zitnik — arXiv **2605.28655v1**) but run it at **true concurrency** — which their own evaluation never did (they pinned one GPU and ran sequentially) — and **fix the composition gap**: when the champion advances while a worker designed against the old base, the worker's improvement gets **STRANDED** or **clobbers** another, so adding agents stops paying off. Our **REBASE/COMPOSE** step re-applies a stale-base winner's design patch onto the **current champion cell model and re-runs the solver + `opentrons_simulate`** before promotion, so concurrent improvements **compound instead of colliding**. The output is a **runnable Opentrons Python protocol** (`out/protocol.py`) plus a deck diagram, a BOM, and the Diagnostician report. A live **Faculty** viz shows baseline vs composed head-to-head.

---

## 2. The honest value prop

> **Read this before writing any copy.** Banned framing: anything about "hours → minutes," "compress hours," or time/speed savings. That is not the contribution and we never claim it. The value prop is **parallel-design scaling** (compounding vs colliding) on an **un-gameable real-simulator verifier**, producing a **runnable artifact**.

Be honest about the baseline: **cellforge today is constraint-satisfaction to ONE feasible design — it is NOT a metric optimizer.** The convergence is what *adds* optimization + the swarm + composition. Never claim cellforge "already optimizes."

Three real things, each **measured not asserted**:

1. **Parallel-design scaling.** As we add workers `W`, does the champion's **objective improve faster and further** under **composed** mode than under **baseline**? We sweep `W` and plot `accumulation(W)` (the champion `objective` trajectory). The win is **compounding vs colliding** improvements, not doing the same work quicker.
2. **An un-gameable verifier + a real artifact.** Grounding is cellforge's catalog + solver + the real `opentrons_simulate` — a free, hardware-free verifier. Anti-gaming is **free**: the simulator is the arbiter, so a candidate either passes or it doesn't; there is no proxy metric to exploit. The artifact is a protocol you could actually run. (Science Skills is *optional* enrichment for the assay's biology, not the core.)
3. **An honest first concurrency characterization.** AutoScientists was only ever evaluated sequentially. Even if our REBASE/COMPOSE fix shows a *small* effect, **the worst case is still a real result**: the first measurement of `stranded_rate(W)` and concurrent `accumulation(W)` for this class of agent-design swarm.

**What we will NOT say:** "we beat Harvard," or that cellforge already optimizes, or that the composition fix works *before* it is measured. The composition effect size is an experimental output (see `05-concurrency-composition-contribution.md` and `07-reliability-replay-and-risks.md`), reported with whatever number we actually get.

**The composition example we use everywhere:** agent **A** swaps in a cheaper instrument; agent **B** improves the deck layout. **Baseline** lets one clobber the other (one promotes, the other strands). **Composed** rebases B's layout patch onto A's cheaper champion cell model and **re-runs the solver + `opentrons_simulate`**, so **both compound** — the workcell ends up *cheaper AND tighter*, and the simulator proves it still runs.

---

## 3. Architecture at a glance (text diagram)

Two acts. **Act 1** = the design swarm (below). **Act 2** = the Diagnostician reads the run's logs and localizes a deliberately injected break across robots → LIMS → bioinformatics (see `06-faculty-viz-and-demo.md`).

```
                         ┌────────────────────────────────────────────┐
                         │   ORCHESTRATOR  (Node/TS, Gemini 3.5 Flash) │
                         │   control logic + ALL JSON parsing          │
                         │   modes: 'baseline' | 'composed'            │
                         └───────────────┬───────────────┬────────────┘
            dispatch:                    │               │            append-only
   { assaySpec, champion(cell            │               │            Event{ type, agentId,
     model), proposal, catalog }         ▼               ▼              expId?, objective?, version?,
                          ┌──────────────────────────┐  ┌──────────────  mode, ts }
                          │   BLACKBOARD (JSON)       │  │  EVENT STREAM ──────────────┐
                          │   Champion{ id, version,  │  │  (the ONLY thing the viz    │
                          │     cellModelRef,         │  │   consumes)                 │
                          │     objective, feasible } │  └──────────────┬──────────────┘
                          │   QueueItem{...}          │                 │
                          │   ExperimentResult{...}   │                 ▼
                          └──────────────┬────────────┘        ┌─────────────────────┐
                                         │                      │  FACULTY VIZ        │
   ┌──────────────┐  ┌──────────────┐  ┌─┴────────────┐         │  (Next.js)          │
   │ Managed Agent│  │ Managed Agent│  │ Managed Agent│  ...    │  champion objective │
   │  designer 1  │  │  designer 2  │  │  designer W  │         │  improving (cost/   │
   │ (Linux sbx,  │  │ (Linux sbx,  │  │ (Linux sbx,  │         │  throughput/deck);  │
   │  Interactions│  │  Interactions│  │  Interactions│         │  promote/strand/    │
   │  API; NO fn- │  │  API; NO fn- │  │  API; NO fn- │         │  rebase live;       │
   │  call/SO/MCP)│  │  call/SO/MCP)│  │  call/SO/MCP)│         │  baseline▕composed  │
   └──────┬───────┘  └──────┬───────┘  └──────┬───────┘         │  split-screen       │
          │ each worker returns ExperimentResult                └─────────────────────┘
          ▼ (stdout/files parsed by orchestrator)
   ┌─────────────────────────────────────────────────────────────────────────┐
   │  GROUNDING / UN-GAMEABLE VERIFIER  (cellforge — replaces getFeatures)     │
   │   catalog (OT-2/Flex, Bio-Rad CFX, microfluidic sub-cell, PreciseFlex,    │
   │            Hamilton STAR as "vendor #2")                                  │
   │   solver  (assign ops → capable instruments; inject 'move'; deck layout)  │
   │   opentrons_simulate  (the REAL, free verifier; pass/fail, no gaming)     │
   │   structured diagnostics (code, message, FailureClass, op/instrument id)  │
   └─────────────────────────────────────────────────────────────────────────┘

   ARTIFACT:  out/protocol.py (real Opentrons) + deck diagram + BOM
              + the Diagnostician report  (ACT 2)

   RECORD/REPLAY harness wraps Interactions API + Gemini + (optional) Science
   Skills so the whole swarm runs deterministically for the demo (see 07).
   cellforge itself runs HARDWARE-FREE — a major reliability win.
```

Authoritative type/field/event definitions live in **`00-architecture-and-contracts.md`**. Do not invent alternative names — use `Champion` (a **cell model**, objective LOWER = better, `feasible` once it passes solver + `opentrons_simulate`), `QueueItem`, `ExperimentResult`, `Event`, modes `'baseline'`/`'composed'`, outcomes `KEEP`/`DISCARD`/`STRANDED`/`FAILED`, the `dimension` enum `'instrument'|'assignment'|'layout'|'repair'|'consolidation'`, and event types `spawn`/`claim`/`design`/`validate`/`result`/`promote`/`strand`/`rebase` exactly.

---

## 4. Workstream map

Each row is one sibling doc = one buildable workstream. "Start now?" = can begin against the contracts in `00` without waiting on another doc's code. Anchor for all of them: **`BUILD-GOAL.md`**.

| Doc filename | Workstream | Depends on | Start now? |
|---|---|---|---|
| `00-architecture-and-contracts.md` | Authoritative contracts: `Champion` (cell model) / `QueueItem` / `ExperimentResult` / `Event` shapes, modes, dispatch `{ assaySpec, champion, proposal, catalog }`, repo layout, env/secrets | — (root of truth) | **Yes — do first** |
| `01-orchestrator-and-blackboard.md` | Node/TS orchestrator, Gemini 3.5 Flash control loop, Blackboard store, dispatch + event append, baseline-vs-composed promotion logic (rebase patch onto champion cell model → re-run solver) | `00` | Yes (against `00`) |
| `02-managed-agent-worker.md` | Managed Agent worker over Interactions API (`Api-Revision 2026-05-20`); runs cellforge propose→solve→validate→repair on the patch; stdout/file protocol the orchestrator parses into `ExperimentResult` (objective + `feasible` + `simPassed`); NO fn-call/SO/MCP | `00`, `04` | Yes (against `00`) |
| `03-science-skills-grounding.md` | **Core grounding = cellforge catalog + solver + `opentrons_simulate`** (the un-gameable verifier) + structured diagnostics. Science Skills = **optional** assay-biology enrichment, not the verifier | `00`, `04` | Yes (against `00`) |
| `04-task-and-metric.md` | The assay spec + `CellModel` IR (Topology / Capabilities / Process DAG); the **composite `objective`** (BOM cost + throughput + deck footprint, **LOWER = better**) defined exactly here; `feasible` definition; search space + the `dimension` enum; seed design | `00` | Yes (against `00`) |
| `05-concurrency-composition-contribution.md` | The REBASE/COMPOSE fix; `stranded_rate(W)` + `accumulation(W)` instruments; head-to-head baseline-vs-composed experiment design + effect-size reporting | `00`, `01`, `04` | Partial (design now, run after `01`+`04`) |
| `06-faculty-viz-and-demo.md` | Next.js Faculty view consuming **only** the Event stream; **Act 1** split-screen baseline▕composed money shot; **Act 2** Diagnostician localizing the injected break (robots→LIMS→bioinformatics); live demo script | `00`, `01` | Partial (UI now, wire after `01`) |
| `07-reliability-replay-and-risks.md` | Record/replay harness (Interactions API + Gemini + optional Science Skills), determinism, hardware-free reliability, failure modes, the honest-results contingency | `00`, `01`, `02`, `03` | Partial (harness now, full after deps) |

**Critical path:** `00` → `04` (IR + objective + dimensions) → `01` + `02` (+ `03` grounding/verifier in parallel) → `05` measurement → `06` demo. `07` (record/replay) is built **alongside** `02`/`03` so the demo is never live-API-dependent. cellforge runs hardware-free, so the verifier itself needs no special replay.

---

## 5. The 36h timeline at a glance

| Block | Hours | Goal | Primary docs |
|---|---|---|---|
| **A. Contracts + skeleton** | 0–4 | `00` frozen; repo scaffolded; Blackboard + Event types compile; `CellModel` IR + `objective` + `dimension` enum settled; Gemini + Interactions API "hello" round-trips recorded | `00`, `04`, `01`, `02` |
| **B. One worker, end-to-end** | 4–12 | A single Managed Agent runs cellforge propose→solve→validate→repair on one proposal, `opentrons_simulate` passes, worker returns a valid `ExperimentResult` (objective + `feasible` + `simPassed`); orchestrator promotes the champion cell model once | `02`, `03`, `04` |
| **C. Swarm + baseline mode** | 12–20 | N concurrent workers, claim/dispatch loop, `'baseline'` clobber/STRAND logic, events streaming; `stranded_rate(W)` observable | `01`, `05` |
| **D. Composed mode (the fix)** | 20–26 | REBASE/COMPOSE on stale-base KEEP: re-apply the design patch onto the current champion cell model, **re-run solver + `opentrons_simulate`**; `'composed'` promotion; both modes runnable on identical seed | `05`, `01` |
| **E. Faculty viz + money shot** | 26–32 | Next.js split-screen baseline▕composed; champion objective improving (cost/throughput/deck), promote/strand/rebase animating from the Event stream | `06` |
| **F. Replay + measure + harden + Act 2** | 32–36 | Record/replay locks a deterministic demo run; `accumulation(W)` swept and plotted; honest numbers captured; the Diagnostician (Act 2) localizes the injected break (`silent_drop`/`wrong_id`/`lims_reject`); risk fallbacks verified | `07`, `05`, `06` |

> Solo / small team. Each block ends with a demoable artifact, so **stopping early still yields a story.** The record/replay harness (`07`) is the insurance that the 36h demo never depends on a live API at judging time; cellforge's hardware-free verifier removes the lab from the critical path entirely.

---

## 6. The two-act demo (Faculty)

**Act 1 — the swarm designs in parallel:**

1. **30 live Managed-Agent designers work concurrently**, each running cellforge's solve→validate→repair against the real `opentrons_simulate` — the champion **objective improving** (BOM cost / throughput / deck footprint), **promotions firing** live, every promoted champion a workcell the simulator accepted.
2. **Split-screen money shot:** same seed, **baseline** (left) vs **composed** (right).
3. On the **left**, stale-base winners go **STRANDED in red** — parallel design work thrown away (`stranded_rate(W)` rising as workers are added).
4. On the **right**, the same winners **REBASE** onto the current champion cell model, **re-run the solver + simulator**, and **stack** — `accumulation(W)` improves faster as workers grow. Concrete beat: A's *cheaper instrument* and B's *tighter deck layout* **compound** instead of colliding. *The live swarm on Managed Agents IS the contribution.*

**Act 2 — the Diagnostician:**

5. The champion design is "run" (mock) and emits logs across **cell → handoff → LIMS → bioinformatics**; a break is deliberately injected (`silent_drop` / `wrong_id` / `lims_reject`). The **Diagnostician** follows each sample's identity, **localizes the break** to the exact op/instrument with a **structured diagnostic** (code, message, `FailureClass`, op/instrument id) — not a stack trace. The artifact bundle is `out/protocol.py` + deck diagram + BOM + the Diagnostician report.

Full script + fallbacks: `06-faculty-viz-and-demo.md`.

---

## 7. Top 3 risks + de-risk

| # | Risk | De-risk |
|---|---|---|
| 1 | **Live API flakiness / quota at judging** (Interactions API `2026-05-20`, Gemini) brings the swarm down on stage. | **Record/replay harness** (`07`) captures a full deterministic run; the Faculty viz replays from the recorded Event stream. The verifier itself (`opentrons_simulate`) is **hardware-free and local**, so the lab is never on the critical path. Judging never touches a live endpoint unless we choose to. |
| 2 | **The composition effect is small or noisy** — REBASE/COMPOSE doesn't visibly compound, so the "fix" looks weak. | Reframe to the **honest floor**: we still ship the **first true-concurrency characterization** (`stranded_rate(W)`, `accumulation(W)`) of an AutoScientists-style design swarm. Report measured effect with CIs over seeds; pick the demo seed honestly within that distribution (`05`, `07`). Never assert the win pre-measurement, and never claim cellforge already optimizes. |
| 3 | **No-fn-call/no-SO agents emit unparseable output**, so the orchestrator can't build `ExperimentResult`. | The worker emits cellforge's **structured diagnostics** (code/message/FailureClass/op-id) plus a strict, **tiny stdout/file contract** (`02`); the orchestrator validates and emits `FAILED` (not a crash) on malformed output or a `opentrons_simulate` reject; Gemini 3.5 Flash does tolerant re-parse; record fixtures of good/bad outputs early in Block A. |

---

## 8. Judge & collaborator framing (honest)

- **For the judges (wow + real use of the new stack):** the wow is a **live swarm of Google Managed Agents** designing **real, heterogeneous lab-automation workcells**, verified by a **real simulator you cannot game**, emitting a **protocol you could actually run** — with a visible, defensible **systems contribution** (concurrent composition via REBASE/COMPOSE) shown head-to-head, plus an **Act 2 Diagnostician** that localizes a real failure across robots → LIMS → bioinformatics. The "new stack" (Interactions API isolated sandboxes + Gemini 3.5 Flash control plane + cellforge's solver/`opentrons_simulate` grounding) is **load-bearing**, not decorative: the no-fn-call constraint is *why* the orchestrator exists, and the simulator is *why* anti-gaming is free.
- **For an AI-for-science collaborator:** this is **more than a wrapper** — it composes a team's real, working single-agent designer (cellforge: IR + solver + simulator + Diagnostician, hardware-free) with a faithful-minimal reimplementation of a published swarm (Zitnik, arXiv 2605.28655) taken to **true concurrency it was never evaluated at**, with a concrete fix for its **composition gap** (rebase concurrent design improvements so they compound) and **cost-effectiveness** (cheap Gemini 3.5 Flash proposers; a strong model only for hard repairs/critique). cellforge gives feasibility today; the convergence adds optimization + swarm + composition. Every claim is measured, and the worst case is still a publishable first characterization.

---

### Where everything is

- Product anchor (goal, what's true vs. new, the four fixes) → `BUILD-GOAL.md`
- Contracts & repo layout → `00-architecture-and-contracts.md`
- Orchestrator / Blackboard / promotion modes (rebase onto champion cell model → re-run solver) → `01-orchestrator-and-blackboard.md`
- Managed Agent worker / Interactions API / cellforge solve-validate-repair / stdout protocol → `02-managed-agent-worker.md`
- Grounding & un-gameable verifier (catalog + solver + `opentrons_simulate`); optional Science-Skills enrichment → `03-science-skills-grounding.md`
- Assay spec / `CellModel` IR / composite `objective` (cost + throughput + footprint, LOWER=better) / `dimension` enum → `04-task-and-metric.md`
- REBASE/COMPOSE fix + `stranded_rate` / `accumulation` instruments → `05-concurrency-composition-contribution.md`
- Faculty viz + two-act demo script (swarm + Diagnostician) → `06-faculty-viz-and-demo.md`
- Record/replay + hardware-free reliability + risks + honest-results contingency → `07-reliability-replay-and-risks.md`
