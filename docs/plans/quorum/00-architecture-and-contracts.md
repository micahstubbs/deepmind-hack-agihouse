# 00 — Architecture & Contracts (Source of Truth)

> **This document is authoritative.** Every other doc in the series conforms to the
> names, shapes, and seams defined here. If a sibling doc disagrees with this file,
> this file wins and the sibling is wrong — fix the sibling, not this. When you change
> a contract, change it *here first*, then propagate.
>
> **What this build is.** **Quorum = cellforge × AutoScientists, converged.** cellforge is
> the team's real, working single-agent system that repairs *one* lab-automation design to
> *one feasible* workcell over a canonical cell-model IR. AutoScientists is the shared-state
> swarm. Quorum turns cellforge's one repair trajectory into a **swarm of design agents** that
> concurrently explore the space of *valid* heterogeneous workcells and converge on the **best**
> one, grounded by cellforge's solver + `opentrons_simulate` as an **un-gameable verifier**, and
> emitting a runnable Opentrons protocol. The pure-AutoScientists/ProteinGym framing this file
> used to carry has been **re-pointed** onto that convergence; `BUILD-GOAL.md` is the anchor.
>
> Sibling docs (parallel-buildable; each owns one slice and imports these contracts):
> - `MASTERPLAN.md` — pitch, scope, schedule, two-act demo narrative, success criteria
> - `00-architecture-and-contracts.md` — **this file**: system shape + all seams
> - `01-orchestrator-and-blackboard.md` — control loop, blackboard store, claim/promote/strand/rebase logic
> - `02-managed-agent-worker.md` — Managed-Agent dispatch, stdout/file parsing, worker protocol (runs cellforge propose→validate→repair)
> - `03-science-skills-grounding.md` — the **grounding/verifier** seam: cellforge catalog + solver + `opentrons_simulate` (Science Skills = optional biology enrichment)
> - `04-task-and-metric.md` — the assay + the **objective** composite (cost/throughput/footprint), the design search space, the in-process `solve`/`validate`/`score` API
> - `05-concurrency-composition-contribution.md` — baseline-vs-composed experiment + instruments + the rebase algorithm
> - `06-faculty-viz-and-demo.md` — the live "Faculty" view (Act 1 swarm) + the Diagnostician (Act 2), both consuming the event stream
> - `07-reliability-replay-and-risks.md` — record/replay harness, failure modes, risk register

---

## 1. What we are building (one paragraph)

A **swarm of design agents** — each a **Google Managed Agent** running in an isolated Linux
sandbox via the **Interactions API** (pinned `Api-Revision: 2026-05-20`) — concurrently explores
the space of *valid heterogeneous lab-automation workcells* and **converges on the best one**
(lowest BOM cost, highest throughput, smallest deck footprint). Each agent runs **cellforge's
real loop** in its sandbox — propose a design patch → **solve** (assign each operation to a
capable instrument, inject transport `move` ops, lay out the Opentrons deck) → **validate**
(cheap structural checks, then the **real `opentrons_simulate`** when the `opentrons` package is
present) → **repair** (deterministic rules drive concrete fixes) — over the canonical
**`CellModel` IR** (`model.py`: `Topology` of instruments + transport edges, `Capabilities` from a
catalog, a `Process` DAG of `Operation`s carrying `sample_ids`). The grounding *is* the verifier:
the **catalog + solver + `opentrons_simulate`** are an **un-gameable** arbiter — there is no
scorable benchmark to overfit, only a real simulator that accepts or rejects a compiled protocol.
We reimplement a faithful-minimal **AutoScientists-style swarm** (Gao, Fang, Zitnik —
*AutoScientists: Self-Organizing Agent Teams for Long-Running Scientific Experimentation*, arXiv
**2605.28655v1**, CC BY 4.0, [code](https://github.com/mims-harvard/AutoScientists)) over its
shared-state design — champion cell model `p*`, experiment log `ℒ`, forum `ℱ`, per-team queues
`Qₖ` — and run it at **true concurrency**, which their published evaluation did not (they pinned
one GPU and ran sequentially). We then **fix the composition gap**: when concurrent workers build a
design improvement on a champion that has since advanced, AutoScientists either **clobbers** the
champion or **strands** the worker's result, so adding agents stops paying off. Our
**rebase/compose** step re-applies a stale-base winner's design patch onto the *current* champion
cell model and **re-runs solver + validate** before promotion, so concurrent improvements
**compound** instead of colliding. The artifact is a real `out/protocol.py` (Opentrons) + deck
diagram + BOM; a second act runs the **Diagnostician**, which reads the run's logs and localizes a
deliberately injected break across robots → LIMS → bioinformatics.

The technical contribution is two real improvements, both *measured, not asserted*:

1. **Composition fix** — `composed` mode rebases stale-base winners onto the current champion and
   re-validates so improvements stack; we characterize it head-to-head against `baseline` (clobber)
   across concurrency `W`.
2. **Optimization + swarm over cellforge's grounding** — cellforge today is **constraint
   satisfaction to one feasible design; it is not a metric optimizer.** Quorum adds the
   **objective** (cheapest/fastest/smallest among *valid* designs), the parallel proposers (cheap
   **Gemini 3.5 Flash**, with a strong model only for hard repairs/critique), and the live swarm —
   all on top of cellforge's solver + `opentrons_simulate`, which makes the verification
   **un-gameable for free**.

**Honesty floor (binding in every doc).**
- cellforge **= feasibility today**; the convergence **adds** optimization + the swarm + the
  composition fix. **Never claim cellforge "already optimizes" — it does not.**
- If the composition effect size turns out small, the result is still **the first true-concurrency
  characterization of an agent-design swarm** — itself a contribution. We never claim "we beat
  Harvard," and we never claim the fix works before the instruments in
  `05-concurrency-composition-contribution.md` show it.
- Anti-gaming is **free**: `opentrons_simulate` (and the solver's structural diagnostics) are the
  arbiter, so there is nothing to game.

> **Framing discipline (applies to all docs).** The value proposition is *parallel-design
> scaling* (compounding vs colliding), *an un-gameable real-simulator verifier*, and *a runnable
> artifact* — plus *an honest first concurrency characterization*. Do **not** use any "hours into
> minutes" / "compress hours" / time-savings framing anywhere.

---

## 2. Component diagram (text)

```
                         ┌──────────────────────────────────────────────────┐
                         │                  NEXT.JS VIZ                       │
                         │  "Faculty" live view  (doc 06)                     │
                         │  ACT 1 — swarm design:                             │
                         │   - champion objective improving (cost ↓ / thr ↑)  │
                         │   - promotions / strands / rebases firing          │
                         │   - split screen: baseline (red strands)           │
                         │                  vs composed (rebase + stack)      │
                         │  ACT 2 — Diagnostician: robots→LIMS→bioinformatics  │
                         └───────────────▲──────────────────────────────────┘
                                         │  reads ONLY the append-only Event[]
                                         │  (HTTP GET /events  or  SSE)
   ┌─────────────────────────────────────┼──────────────────────────────────────────────┐
   │  NODE / TYPESCRIPT ORCHESTRATOR  (doc 01)                                            │
   │                                                                                      │
   │   ┌────────────────┐     ┌───────────────────┐     ┌──────────────────────────┐     │
   │   │  BLACKBOARD     │◄───►│  CONTROL LOOP      │────►│  EVENT LOG (append-only) │     │
   │   │  (JSON store)   │     │  - propose         │     │  Event[]  (§5.4)         │     │
   │   │  - Champion     │     │  - claim           │     └──────────────────────────┘     │
   │   │   (cell model)  │     │  - dispatch        │                                       │
   │   │  - QueueItem[]  │     │  - on result:      │     ┌──────────────────────────┐     │
   │   │  - ExperimentRe-│     │     KEEP/DISCARD   │────►│  GEMINI 3.5 FLASH        │     │
   │   │    sult[]       │     │     STRAND/promote │     │  (Gemini API)            │     │
   │   └────────────────┘     │     REBASE (composed)    │  control logic + JSON:   │     │
   │                          │  - mode: baseline /      │  design patches,         │     │
   │                          │          composed        │  dimension tagging,      │     │
   │                          └─────────┬──────────┘     │  patch-rebase reconcile, │     │
   │                                    │                 │  critique (+ strong model │    │
   │                                    │                 │  only for HARD repairs)  │     │
   │                                    │ dispatch(input) -> ExperimentResult              │
   └────────────────────────────────────┼─────────────────────────────────────────────────┘
                                        │
              ┌─────────────────────────┼─────────────────────────┐   (W workers, concurrent)
              ▼                         ▼                         ▼
   ┌────────────────────┐   ┌────────────────────┐   ┌────────────────────┐
   │ MANAGED-AGENT       │   │ MANAGED-AGENT       │   │ MANAGED-AGENT       │
   │ WORKER #1  (doc 02) │   │ WORKER #2           │   │ WORKER #W           │
   │ Interactions API    │   │ Interactions API    │   │ Interactions API    │
   │ Api-Revision        │   │ 2026-05-20          │   │ 2026-05-20          │
   │ 2026-05-20          │   │                     │   │                     │
   │ isolated Linux box  │   │ isolated Linux box  │   │ isolated Linux box  │
   │ runs CELLFORGE:     │   │ runs CELLFORGE      │   │ runs CELLFORGE      │
   │  propose→solve→     │   │  on the design patch│   │  on the design patch│
   │  validate→repair    │   │                     │   │                     │
   │ NO function-calling │   │ NO structured-out   │   │ NO MCP              │
   │ -> writes stdout +  │   │ -> writes stdout +  │   │ -> writes stdout +  │
   │    result files     │   │    result files     │   │    result files     │
   └─────────┬──────────┘   └─────────┬──────────┘   └─────────┬──────────┘
             │ solve + validate(model, run_opentrons_sim=True)  │
             ▼                         ▼                         ▼
   ┌──────────────────────────────────────────────────────────────────────────┐
   │  GROUNDING = THE VERIFIER  (doc 03)                                        │
   │  cellforge.catalog  +  cellforge.solver  +  opentrons_simulate            │
   │   - catalog: OT-2 / Flex / Bio-Rad CFX / sealed microfluidic / PreciseFlex │
   │              arm  (Hamilton STAR = "vendor #2")                            │
   │   - solver:  assignment + transport injection + deck layout; structured    │
   │              Diagnostic{code, message, FailureClass, op_id, instrument_id}  │
   │   - opentrons_simulate: the REAL, FREE verifier on the compiled protocol   │
   │  (un-gameable: a Diagnostic is structured, NOT a stack trace; sim accepts   │
   │   or rejects — nothing to overfit)                                          │
   │  [optional] Science Skills enrichment for the assay's biology — NOT core    │
   └──────────────────────────────────────────────────────────────────────────┘

   ┌──────────────────────────────────────────────────────────────────────────┐
   │  TASK + OBJECTIVE  (doc 04): the assay (AssaySpec); the composite          │
   │  objective over BOM cost (Instrument.unit_cost_usd) / throughput           │
   │  (Operation.duration_s) / footprint (deck_slots); LOWER = better;          │
   │  design search space + dimensions; the in-process solve/validate/score API │
   └──────────────────────────────────────────────────────────────────────────┘

   ┌──────────────────────────────────────────────────────────────────────────┐
   │  RECORD / REPLAY HARNESS  (doc 07): every Gemini call + every Managed-     │
   │  Agent dispatch is recorded; replay drives the demo deterministically with  │
   │  zero network. cellforge itself runs HARDWARE-FREE (opentrons_simulate is a │
   │  real, free, in-process verifier) — a major reliability win.                │
   └──────────────────────────────────────────────────────────────────────────┘
```

**Read the diagram as four trust boundaries:**

1. **Orchestrator ↔ Gemini** — all *control logic* (what design patch to propose, which
   `dimension`, how to rebase a patch onto the current champion, how to critique) lives here,
   because **the Managed Agent has no function-calling / structured output**. Gemini is the brain;
   the agent is the hands that run cellforge. A **strong model** is invoked *only* for hard repairs/
   critique (cost-effectiveness fix #4); cheap Gemini 3.5 Flash drives the many proposers. See
   `01-orchestrator-and-blackboard.md`.
2. **Orchestrator ↔ Managed-Agent worker** — a `dispatch(input) -> ExperimentResult` boundary.
   The agent runs **cellforge's propose→solve→validate→repair** in its sandbox and writes
   **stdout + files**; the orchestrator **parses** them into a typed `ExperimentResult`. No
   structured channel exists inside the agent. See `02-managed-agent-worker.md`.
3. **Worker ↔ Grounding/Verifier** — the only legal way a design becomes trustworthy is by passing
   cellforge's `solve()` + `validate(model, run_opentrons_sim=True)`; `opentrons_simulate` is the
   un-gameable arbiter and the source of `simPassed`. Science Skills is **optional** enrichment, not
   on this path. See `03-science-skills-grounding.md`.
4. **Everything ↔ Record/Replay** — every external call (Gemini, Managed-Agent dispatch) crosses a
   recorded seam, so the demo runs offline and deterministically. cellforge's solver +
   `opentrons_simulate` are deterministic and in-process, so the design pipeline replays exactly.
   See `07-reliability-replay-and-risks.md`.

---

## 3. End-to-end sequence of ONE design experiment

This is the canonical lifecycle: **claim → propose patch → solve → validate(sim) → objective →
promote/strand/rebase.** Every doc that touches the loop conforms to these exact steps and outcome
names.

```
ACTORS:  CONTROL LOOP (orch)  |  GEMINI 3.5 FLASH (+strong model on hard repairs)  |  MANAGED-AGENT WORKER (runs cellforge)  |  GROUNDING/VERIFIER (solver + opentrons_simulate)  |  BLACKBOARD  |  EVENT LOG

 1. PROPOSE
    orch ──► Gemini: "given Champion v=K (cell model, objective O) and the design search space,
                      propose the next design patch"
    Gemini ──► orch: { proposal, dimension }   // free-text design patch + dimension tag
                                                // dimension ∈ {instrument, assignment, layout, repair, consolidation}
    orch: BLACKBOARD.queue.push(QueueItem{ status:'pending', baseVersion: undefined })
    orch: EVENT_LOG.append(Event{ type:'spawn', agentId, mode })

 2. CLAIM
    orch: pick a 'pending' QueueItem, set status='claimed', claimedBy=agentId,
          baseVersion = Champion.version            // <-- pin the base cell model the worker designs against
    orch: EVENT_LOG.append(Event{ type:'claim', agentId, version: baseVersion, mode })

 3. DISPATCH
    orch ──► WORKER.dispatch({ assaySpec, champion, proposal, catalog })
             // champion carries cellModelRef so the worker starts from base K's cell model;
             // catalog is the instrument catalog the patch may draw from

 4. DESIGN  (the worker runs cellforge in its sandbox)
    orch: EVENT_LOG.append(Event{ type:'design', agentId, expId, version: baseVersion, mode })
    WORKER: applies `proposal` as a patch on champion.cellModelRef, then runs cellforge:
              solve(process, topology)  -> assign ops to capable instruments,
                                           inject transport 'move' ops, lay out the deck
              validate(model, run_opentrons_sim=True) -> structural checks, then the REAL
                                           opentrons_simulate on the compiled protocol
              repair (deterministic rules) on any error Diagnostics, looping toward feasibility
            // diagnostics are structured: Diagnostic{code, message, FailureClass, op_id, instrument_id}
    WORKER: writes stdout + result files (the ONLY channel — no structured return inside agent),
            including the resulting cell model, its feasibility, simPassed, and the
            objective signals (BOM cost, throughput, footprint, # repair iterations)

 5. VALIDATE  (the un-gameable gate — runs inside cellforge in step 4; orch records the verdict)
    orch: EVENT_LOG.append(Event{ type:'validate', agentId, expId, version: baseVersion, mode })
             // feasible = solver clean AND opentrons_simulate accepted the compiled protocol
             // simPassed mirrors opentrons_simulate's accept/reject specifically

 6. RESULT  (orchestrator parses worker stdout/files -> typed ExperimentResult)
    WORKER ──► orch: ExperimentResult{ expId, agentId, baseVersion:K, proposal, objective,
                                       feasible, simPassed,
                                       outcome:(filled by orch in step 7),
                                       modelDiff, artifactRef, ts }
             // objective = the composite computed from the resulting model (doc 04; LOWER = better)
    orch: EVENT_LOG.append(Event{ type:'result', agentId, expId, objective, version: baseVersion, mode })

 7. DECIDE  (outcome assignment — the heart of baseline vs composed)
    Let cur = BLACKBOARD.Champion (may have advanced past version K while the worker designed).

    (a) FAILED:   worker crashed/timed out, OR the design is INFEASIBLE (solver error left
                  after repair), OR opentrons_simulate REJECTED the protocol (simPassed === false)
                  -> outcome='FAILED'; no promotion; (replay path may retry; see doc 07)

    (b) feasible AND objective is NOT better than cur.objective (candidate is not an improvement
        over the CURRENT champion; remember LOWER objective = better)
                  -> outcome='DISCARD'

    (c) feasible AND objective better than cur.objective AND baseVersion == cur.version
        (won on the current base)
                  -> PROMOTE directly:
                     cur := Champion{ version: cur.version+1, cellModelRef:<new>, objective, feasible:true }
                     outcome='KEEP'
                     EVENT_LOG.append(Event{ type:'promote', agentId, expId, objective, version: cur.version, mode })

    (d) feasible AND objective better than cur.objective AND baseVersion != cur.version
        (an IMPROVEMENT on a STALE base — the only place baseline and composed diverge)

        ── mode === 'baseline'  (current AutoScientists behavior):
              compare the candidate's objective to the CURRENT champion in ABSOLUTE terms (it was
              measured against an old base cell model):
                - still better than cur.objective AND we accept the clobber per baseline rule
                  -> REPLACE (clobber): cur := the candidate; outcome='KEEP'
                - the canonical failure: a stale-base KEEP that LOSES to the advanced champion is
                  recorded outcome='STRANDED' (the parallel work is discarded)
              -> EVENT_LOG.append(Event{ type:'strand', agentId, expId, objective, version: cur.version, mode:'baseline' })

        ── mode === 'composed'  (THE FIX):
              REBASE: re-apply this proposal's design patch onto cur.cellModelRef, then
              RE-RUN solver + validate (incl. opentrons_simulate) on the rebased cell model:
                EVENT_LOG.append(Event{ type:'rebase', agentId, expId, version: cur.version, mode:'composed' })
                (modelʹ, feasibleʹ, simPassedʹ) := solve+validate(rebased patch on cur.cellModelRef)
                objectiveʹ := score(modelʹ)
                if feasibleʹ AND simPassedʹ AND objectiveʹ better than cur.objective:
                    cur := Champion{ version: cur.version+1, cellModelRef:<rebased>, objective: objectiveʹ, feasible:true }
                    outcome='KEEP'
                    EVENT_LOG.append(Event{ type:'promote', agentId, expId, objective: objectiveʹ, version: cur.version, mode:'composed' })
                else:
                    outcome='DISCARD'   // rebase didn't compose (infeasible, sim-rejected, or no gain);
                                        // honestly recorded, not hidden

 8. PERSIST
    orch: BLACKBOARD.results.push(ExperimentResult{ ...with final outcome })
    orch: QueueItem.status='done'
    orch: loop back to PROPOSE for the next free worker.
```

**The composition example to use everywhere.** Agent **A** swaps in a **cheaper instrument**
(e.g. replaces a `microfluidic` sub-cell with an `ot2` path, lowering BOM cost); agent **B**
improves the **deck layout** (tighter footprint / fewer slots). They design concurrently off the
same base. In `baseline`, whichever lands second clobbers the first or is stranded — you get
cheaper *or* tighter, not both. In `composed`, B's layout patch is **rebased** onto A's now-cheaper
champion and **re-validated through `opentrons_simulate`**, so **both compound** — cheaper *and*
tighter — and the simulator *proves* the combined design still runs. This single example threads
through docs 05 (measurement) and 06 (the split-screen money shot).

**Why this sequence is the whole project.** Step 7(d) is the *only* place `baseline` and `composed`
diverge, and it is exactly where AutoScientists leaves value on the floor. The `STRANDED` outcome
(baseline) and the `rebase → re-validate → promote` path (composed) are what the Faculty view
renders side-by-side in `06-faculty-viz-and-demo.md`, and what the instruments in
`05-concurrency-composition-contribution.md` measure. Everything else is plumbing in service of
that one fork — plus Act 2's Diagnostician, which consumes the same run.

---

## 4. Stack & environment (binding)

| Layer | Choice | Notes |
|---|---|---|
| Orchestrator | **Node / TypeScript** | Owns blackboard, control loop, event log, dispatch, the in-process rebase. Doc 01. |
| Control LLM | **Gemini 3.5 Flash** (Gemini API) | All control logic + JSON: design patches, `dimension` tagging, patch-rebase reconcile, critique. Fast + cheap = fits a many-step concurrent loop. A **stronger model** is used **only for hard repairs/critique** (cost-effectiveness fix). Doc 01. |
| Design agents | **Google Managed Agents** (Interactions API) | Isolated Linux sandbox per agent; each runs **cellforge** (propose→solve→validate→repair). **Pin `Api-Revision: 2026-05-20`.** **No function-calling, no structured output, no MCP inside the agent** — orchestrator parses stdout/files. Doc 02. |
| Grounding / Verifier | **cellforge catalog + solver + `opentrons_simulate`** | The un-gameable arbiter (§5.5). Runs hardware-free. Science Skills is **optional** biology enrichment, not on the critical path. Doc 03. |
| Task / Objective | **AssaySpec + composite objective** | BOM cost / throughput / footprint, LOWER = better; the design search space + dimensions; the in-process `solve`/`validate`/`score` API. Doc 04. |
| Viz | **Next.js** | The "Faculty" live view (Act 1) + Diagnostician (Act 2). Consumes the append-only `Event[]` **only**. Doc 06. |
| Determinism | **Record/Replay harness** | Wraps the network seams (Gemini, Managed-Agent dispatch). cellforge's solver + `opentrons_simulate` are deterministic/in-process. Demo runs offline. Doc 07. |

**Hard environment rules (do not drift):**

- **`Api-Revision: 2026-05-20`** is pinned on *every* Interactions API request. A revision mismatch
  is a likely silent-break source; doc 07 treats an unexpected revision as a first-class failure.
- The Managed Agent is **not** asked for JSON and is **not** given tools/function schemas. Anything
  that looks like "the agent returned structured data" is the **orchestrator parsing stdout/files**
  — keep that mental model everywhere. (cellforge's *own* output is structured — `CellModel`,
  `Diagnostic`, the objective signals — but the agent serializes it to stdout/files; the
  orchestrator re-parses.)
- Gemini is the **only** structured-output surface in the control plane. If you need JSON, it comes
  from Gemini, validated against the shapes in §5 before it touches the blackboard.
- **`opentrons_simulate` is the verifier of record.** `feasible`/`simPassed` are set from cellforge's
  `solve()` + `validate(model, run_opentrons_sim=True)` — never from the agent's say-so. If the
  `opentrons` package is unavailable in an environment, `validate` degrades to structural-only and
  emits a `SIM_BACKEND_UNAVAILABLE` info diagnostic; doc 07 owns ensuring the verifier is present
  for any run whose results feed the instruments.

---

## 5. The contracts (field-level source of truth)

All types are JSON-serializable. TypeScript shapes below are normative. Every doc imports these
names verbatim — **do not invent alternatives, do not rename fields.** A single shared module
(suggested: `src/contracts.ts`) should export exactly these.

> **Sign convention (load-bearing).** `objective` is a **composite of cost/throughput/footprint
> where LOWER = better** (doc 04 defines the exact composite). Wherever a doc says "better," it
> means a *lower* objective. Keep all comparisons consistent with this; do not flip the sign in any
> sibling.

### 5.1 Blackboard — `Champion`

```ts
type Champion = {
  id: string;             // stable identity of the champion lineage (not the version)
  version: number;        // int, monotonically increasing; bumped on every promote (KEEP)
  cellModelRef: string;   // pointer to the champion's CellModel artifact (path or content hash)
  objective: number;      // composite of cost/throughput/footprint (doc 04); LOWER = better
  feasible: boolean;      // true once this cell model passed solver + opentrons_simulate
};
```

Field notes:
- **`version`** is the pin used by `QueueItem.baseVersion`. Step 7 compares
  `ExperimentResult.baseVersion` to `Champion.version` to detect a *stale base*. This is the
  comparison the whole composition fix hinges on — keep it an integer, bump by exactly 1 on promote.
- **`cellModelRef`** points to the champion's `CellModel` (the IR from `model.py`: `Topology` +
  `Process` + `assignments` + `deck_layout`). It is passed into `dispatch` via the `champion` field
  so a worker starts from the current base. In `composed` rebase (7d), the proposal's patch is
  re-applied onto **this** `cellModelRef` and re-validated.
- **`objective`** is always "current champion objective" — the bar a candidate must beat (be *lower*
  than) in step 7(b). Initialized from a seed/bootstrap run (doc 04 defines the seed cell model).
  **There is no published target line** (no Kermut/Spearman equivalent) — the cellforge grounding
  has nothing to game; the only reference is the champion's own trajectory.
- **`feasible`** records that the lineage's current champion passed the verifier. A champion is, by
  construction, always feasible — only feasible candidates are ever promoted (step 7c/7d).

### 5.2 Blackboard — `QueueItem`

```ts
type QueueItem = {
  id: string;
  proposal: string;        // the design patch to try, in natural language / pseudo-diff (from Gemini, §3 step 1)
  dimension: 'instrument' | 'assignment' | 'layout' | 'repair' | 'consolidation';
  claimedBy?: string;      // agentId once claimed; undefined while pending
  baseVersion?: number;    // int; set at CLAIM to Champion.version (the pinned base) — undefined until claimed
  status: 'pending' | 'claimed' | 'done';
};
```

Field notes:
- **`baseVersion` is set at CLAIM, not at propose.** Until a worker claims it, the item is not yet
  pinned to a base. At claim, `baseVersion := Champion.version` (step 2). This pinned value flows
  into the resulting `ExperimentResult.baseVersion` **unchanged** (see N10 below) — the agent's own
  file value is sanity-only and is overridden by the dispatch-stamped value.
- **`dimension`** is the **design search axis** this patch explores, and it is the unit a principled
  allocator (a bandit over dimensions — fix #2, replacing cellforge's fixed repair rules) reasons
  over. The five values map to the cell-model IR:
  - `'instrument'` — change the instrument set (swap/add/remove a catalog instrument, e.g. OT-2 ↔
    Flex ↔ Hamilton STAR ↔ microfluidic sub-cell). Drives BOM cost.
  - `'assignment'` — change which instrument runs which `Operation` (the solver's `assignments`).
  - `'layout'` — change the deck layout / tiprack placement (`deck_layout`). Drives footprint.
  - `'repair'` — apply a structural repair in the spirit of cellforge's deterministic rules
    (add a Flex on `VOLUME_EXCEEDS_CAPABILITY`/`DECK_OVERFLOW`; add a tiprack on `NO_TIPRACK`).
  - `'consolidation'` — merge/consolidate redundant instruments or steps to cut cost/footprint
    (the optimization move cellforge does **not** do today).

  Doc 04 enumerates the concrete patch grammar per dimension; doc 01 uses `dimension` for proposal
  diversity so concurrent workers don't all chase the same idea.
- **`status`** transitions are strictly `pending → claimed → done`. There is no "running" state on
  the QueueItem; "designing" is an *event* (`design`), not a queue status.

### 5.3 Worker output — `ExperimentResult`

```ts
type ExperimentResult = {
  expId: string;
  agentId: string;
  baseVersion: number;     // int; the Champion.version this experiment designed against (from the claim)
  proposal: string;        // echoes the QueueItem.proposal that was run
  objective: number;       // the composite objective the worker measured for this candidate cell model (LOWER = better)
  feasible: boolean;       // solver clean AND opentrons_simulate accepted (the un-gameable gate)
  simPassed: boolean;      // opentrons_simulate's accept/reject specifically (a subset of `feasible`)
  outcome: 'KEEP' | 'DISCARD' | 'STRANDED' | 'FAILED';
  modelDiff: string;       // the patch/diff from the base cell model to the candidate cell model
  artifactRef: string;     // pointer to the worker's output bundle (stdout + files + out/protocol.py the orch parsed)
  ts: number;              // epoch ms when the result was recorded
};
```

Field notes — **`outcome` is assigned by the ORCHESTRATOR in step 7**, not by the agent (the agent
can't return structured outcomes). Exact semantics:
- **`KEEP`** — a *feasible* candidate beat the current champion (lower objective) and was promoted.
  In `baseline` this is a same-base win (7c) or an accepted clobber; in `composed` it may be a
  *rebased + re-validated* win (7d).
- **`DISCARD`** — a feasible candidate did not beat the current champion (7b), **or** a `composed`
  rebase failed to compose (infeasible after rebase, sim-rejected, or no objective gain). Honest: we
  record it, we don't hide it.
- **`STRANDED`** — *baseline-only.* A stale-base (`baseVersion != Champion.version`) KEEP that lost
  to the advanced champion: real design work, wasted by collision. This outcome is the phenomenon
  `stranded_rate(W)` counts (§6).
- **`FAILED`** — worker crashed/timed out, **or** the candidate is **infeasible** (solver error left
  after repair), **or** `opentrons_simulate` **rejected** the protocol (`simPassed === false`).
  Distinct from `DISCARD` (which is a *valid, feasible* negative result). Replay/retry policy in
  doc 07.
- **`feasible` vs `simPassed`.** `simPassed` is specifically `opentrons_simulate`'s verdict on the
  compiled `out/protocol.py`. `feasible` is the conjunction: structural solver diagnostics clean
  **and** `simPassed`. A candidate can be structurally clean yet `simPassed === false` (the real
  simulator caught something the cheap checks didn't) — that is `FAILED`, not `DISCARD`. This split
  is exactly what makes the verifier un-gameable: the worker cannot self-certify past the simulator.
- **`baseVersion` must equal the value pinned at claim.** If a worker's parsed result lacks a base
  version, the orchestrator supplies the claimed one — the agent is never trusted to report it (it
  has no structured channel). See N10.
- **`modelDiff`** is the patch from the base champion `CellModel` to the candidate. It is what the
  `composed` rebase re-applies onto the *current* champion (step 7d); doc 05 owns the
  rebase/re-apply algorithm.

### 5.4 Event stream — `Event` (append-only; the viz consumes ONLY this)

```ts
type Event = {
  type: 'spawn' | 'claim' | 'design' | 'validate' | 'result' | 'promote' | 'strand' | 'rebase';
  agentId: string;
  expId?: number | string; // present from 'design' onward; ties events to one experiment
  objective?: number;      // present on 'result' and 'promote' (and 'rebase' if a re-eval objective is known)
  version?: number;        // int; the relevant Champion.version (base at claim/design/validate; new at promote)
  mode: 'baseline' | 'composed';
  ts: number;              // epoch ms; events are append-only and ordered by ts
};
```

> **Seam resolution C1 (`expId` primitive type).** The CONTRACTS block declares `expId` on
> `ExperimentResult` as a `string`; `Event.expId` is kept **permissive** (`number | string`) for the
> viz. The **canonical experiment identity is the `string` `ExperimentResult.expId`**, and all
> *producers* (docs 01, 02, 05) emit that **string** value on events. The siblings that type
> `Event.expId?: string` (the narrow producer form) are correct to do so. **Doc 06 (viz) must NOT
> assume numeric ordering of `expId` — it orders strictly by `ts`.** Flagged in seamFlags.

Field notes:
- **The viz reads nothing but `Event[]`.** No direct blackboard access from the Next.js app. This is
  the single integration seam for doc 06 and keeps the live view decoupled from the control loop.
  Transport is GET `/events` (poll) or SSE; **doc 01 is the sole emitter** (see C2), doc 06
  consumes.
- **Append-only + ordered by `ts`.** Never mutate a past event. The Faculty timeline, promotions,
  strands, and rebases are all *derived by folding this log*.
- **`mode`** is on every event so the split-screen (baseline vs composed) is a pure filter:
  `events.filter(e => e.mode === 'baseline')` vs `'composed'`. This is the money-shot mechanism —
  same code path, two modes, two columns.
- **`version` semantics (seam N9).** On `claim` / `design` / `validate` / `strand` / `rebase`,
  `version` = the **base** champion version the experiment is pinned to. On `promote`, `version` =
  the **new** champion version. Doc 01 must always populate `version` on `promote` so doc 06 never
  has to guess. (`rebase` carries `version = champion.version` = the target base it rebases onto.)
- Event-by-step mapping (matches §3 exactly): `spawn`←propose, `claim`←claim, `design`←design,
  `validate`←validate, `result`←result, `promote`←KEEP promotion, `strand`←baseline stranded KEEP,
  `rebase`←composed rebase attempt (followed by `promote` if it composes, else nothing further for
  that exp beyond the already-emitted `result`).

### 5.5 Grounding / Verifier — the cellforge contract (replaces the old `getFeatures`)

The grounding **is** the verifier. There is no `getFeatures()` on the critical path. A worker turns
a candidate cell model into a trustworthy (feasible, scored, runnable) result via cellforge's own
in-process API:

```ts
// Conceptual TS surface of cellforge's Python API (doc 03 owns the exact bindings).
// All three are deterministic and run hardware-free.

type Diagnostic = {
  code: string;            // e.g. "VOLUME_EXCEEDS_CAPABILITY", "DECK_OVERFLOW", "NO_TIPRACK",
                           //      "NO_CAPABLE_INSTRUMENT", "NO_TRANSPORT", "SIM_PROTOCOL_ERROR", "SIM_OK"
  message: string;         // human-readable — NOT a stack trace
  severity: 'error' | 'warning' | 'info';
  failureClass: 'config' | 'design_flaw' | 'transient' | 'science' | 'agent_self';
  opId?: string;           // localizes to a Process Operation
  instrumentId?: string;   // localizes to a Topology Instrument
  detail?: Record<string, unknown>;
};

// 1. SOLVE: assign each op to a capable instrument, inject transport 'move' ops, lay out the deck.
solve(process, topology): { model: CellModel; diagnostics: Diagnostic[]; feasible: boolean };

// 2. VALIDATE: cheap structural checks first; the REAL opentrons_simulate only when clean + asked.
validate(model, { runOpentronsSim: true }): Diagnostic[];  // SIM_OK | SIM_PROTOCOL_ERROR | SIM_BACKEND_UNAVAILABLE

// 3. SCORE: the composite objective (cost/throughput/footprint) over a solved+validated model.
score(model): number;     // LOWER = better (doc 04 owns the exact composite)
```

Field notes:
- **The catalog is the instrument ground truth** (`catalog.py`): Opentrons **OT-2** / **Flex**,
  Bio-Rad **CFX** thermocycler, a **sealed microfluidic** sub-cell, a **PreciseFlex** transport arm;
  **Hamilton STAR** is modelled as **"vendor #2"** (proof the IR is not Opentrons-shaped). The
  objective signals live directly on these catalog objects: `Instrument.unit_cost_usd` (BOM cost),
  `Operation.duration_s` (throughput), `Instrument.deck_slots` (footprint); `# repair iterations`
  is a fourth signal from the repair loop. Doc 04 combines them into `score()`.
- **Diagnostics are structured, never stack traces** (`diagnostics.py`): `code`, `message`,
  `FailureClass`, `op_id`/`instrument_id`. The deterministic repair rules act on `code`
  (Flex on `VOLUME_EXCEEDS_CAPABILITY`/`DECK_OVERFLOW`; tiprack on `NO_TIPRACK`). This is what lets a
  worker *repair its own design* and what lets the Diagnostician *route by failure class*.
- **`opentrons_simulate` is the un-gameable arbiter.** `validate(model, runOpentronsSim=true)`
  compiles the model to a real Opentrons protocol and runs the actual simulator (when the
  `opentrons` package is importable). It returns `SIM_OK` or a `SIM_PROTOCOL_ERROR` Diagnostic —
  there is no score to overfit. `feasible`/`simPassed` on `ExperimentResult` come from here.
- **The artifact** is the compiled `out/protocol.py` (real Opentrons), plus a deck diagram + BOM (and
  Act 2's Diagnostician report). It is emitted from the champion's `cellModelRef` via the Opentrons
  compiler.
- **Science Skills is OPTIONAL.** It may enrich the *assay's biology* (reagents, timing priors) but
  is **not** the grounding or the verifier and is **not** on the dispatch critical path. Doc 03
  documents it as optional enrichment so no sibling treats it as required.

### 5.6 Orchestrator ↔ Worker — dispatch

```ts
// orchestrator -> worker
type DispatchInput = {
  assaySpec: unknown;    // the assay spec (doc 04 owns the AssaySpec shape: name, labware, samples, steps)
  champion: Champion;    // current base: carries cellModelRef so the worker starts from it
  proposal: string;      // the design patch to apply on champion.cellModelRef (from the claimed QueueItem)
  catalog: unknown;      // the instrument catalog the patch may draw from (doc 03 owns the shape)
};

// worker -> orchestrator
//   returns: ExperimentResult   (§5.3)
function dispatch(input: DispatchInput): Promise<ExperimentResult>;
```

Field notes:
- The dispatch **input** is `{ assaySpec, champion, proposal, catalog }` and the worker **return** is
  `ExperimentResult`. Those names are normative; `DispatchInput` is just the type alias for that
  object — do not rename its fields.
- **`dispatch` hides the Managed-Agent mechanics.** Internally (doc 02) it: opens an Interactions API
  session (`Api-Revision: 2026-05-20`), seeds the sandbox from `champion.cellModelRef`, instructs the
  agent (plain prompt, no tools) to apply `proposal` and run **cellforge** (propose→`solve`→
  `validate(run_opentrons_sim=True)`→repair), then **parses** the resulting stdout/files into the
  typed `ExperimentResult` (objective from `score()`, `feasible`/`simPassed` from the verifier,
  `modelDiff`, `artifactRef`). The `outcome` field comes back from `dispatch` unset/placeholder and
  is **finalized by the control loop in step 7** — `dispatch` does not decide promotion.
- **The `composed` rebase does NOT re-dispatch (seam N11).** When step 7(d) rebases, it runs
  **in the orchestrator process** against cellforge's in-process `solve`/`validate`/`score`
  (doc 04's `applyOp`/`evaluate`-style API, doc 05's `rebaseAndRevalidate`), **not** by spinning up
  another Managed-Agent sandbox. This keeps the demo fast/synchronous and replay-deterministic.
  Doc 01 must call doc 05's rebase routine, not re-enter `dispatch`.

### 5.7 Modes (normative restatement)

- **`baseline`** = current AutoScientists behavior. On a KEEP, compare the feasible candidate's
  objective to the current champion in **absolute** terms; if better (lower), **REPLACE (clobber)**.
  A KEEP whose `baseVersion != Champion.version` that loses to the advanced champion is recorded
  `outcome:'STRANDED'`. *Parallelism leaks here.*
- **`composed`** = THE FIX. On a KEEP whose `baseVersion != Champion.version`, **REBASE** the
  proposal's design patch onto the *current* champion cell model and **RE-RUN solver + validate
  (incl. `opentrons_simulate`)** before promotion, so improvements compound. If the rebased
  candidate is feasible, sim-passed, and beats the current champion → promote (`KEEP`); else
  `DISCARD` (honestly recorded).

These two strings are the *only* control switch in the system. Same dispatch, same workers, same
blackboard, same un-gameable verifier — `mode` changes one branch in step 7(d). Doc 05 runs both
and measures the difference; doc 06 renders both side-by-side.

> **Decision-fork ownership (seam C3).** The outcome fork in step 7 has **one owner**:
> `05`'s `resolveResult` (in `src/composition/resolve.ts`) is the single pure function that decides
> `KEEP`/`DISCARD`/`STRANDED`/`FAILED` and drives the rebase. `01`'s decision module is a **thin
> adapter** that calls `resolveResult` and applies the result through the Blackboard (the single
> writer); any promotion gate (`PROMOTE_EPSILON` / borderline-band recheck) `01` defines is
> *injected into* `resolveResult`, not a second decision engine. Do not implement the fork twice.

---

## 6. Instruments (what we measure — owned by doc 05)

Defined here so every doc names them identically; **computed and interpreted** in
`05-concurrency-composition-contribution.md`.

```ts
// fraction of experiments that ended STRANDED at concurrency W
stranded_rate(W) = strandedExperiments / totalExperiments     // at concurrency W

// champion.objective trajectory over experiments at concurrency W,
// produced for BOTH modes and swept over a range of W
accumulation(W)  = [ champion.objective after exp_1, after exp_2, ... ]  // baseline vs composed, per W
```

- **`stranded_rate(W)`** — derived by folding the `Event[]` (count `strand` vs `result` per mode) or
  from `ExperimentResult.outcome === 'STRANDED'` counts. Expected to *rise* with `W` in `baseline`
  (more workers → more stale-base collisions) and stay ~0 in `composed`.
- **`accumulation(W)`** — the champion-objective trajectory (LOWER = better; the headline plot is
  `composed` driving the objective **down** faster than `baseline` as `W` grows). There is **no
  external reference line** to climb — cellforge's grounding has nothing to game; the comparison is
  composed-vs-baseline and against the seed champion. **Measured, never asserted.** If the gap is
  small, the honest result stands: the first true-concurrency characterization of an agent-design
  swarm.

---

## 7. File / module layout (so parallel building is collision-free)

Suggested layout; each module maps to one doc and imports the shared contracts. Adjust paths in your
own doc if needed, but **keep the seam boundaries**. The Python under `cellforge/` is the **real,
existing** code (`model.py`, `solver.py`, `validate.py`, `repair.py`, `catalog.py`, `assay.py`,
`compilers/opentrons.py`, `diagnostician.py`, `pipeline.py`, `diagnostics.py`) — the swarm wraps it,
it is not rewritten.

```
/                                  # repo root (this doc series lives here)
  00-architecture-and-contracts.md # this file (source of truth)
  MASTERPLAN.md                    # doc — pitch/scope/schedule
  01-..07-*.md                     # docs — one slice each
  BUILD-GOAL.md                    # anchor — the Quorum convergence brief

  cellforge/                       # THE REAL, EXISTING cellforge (grounding + verifier + Diagnostician)
    model.py                       #   the CellModel IR (Topology / Process / Capabilities)
    catalog.py                     #   OT-2 / Flex / CFX / microfluidic / arm / Hamilton STAR
    assay.py                       #   AssaySpec -> Process DAG
    solver.py                      #   assignment + transport injection + deck layout -> Diagnostics
    validate.py                    #   structural checks + REAL opentrons_simulate
    repair.py                      #   deterministic propose->validate->repair loop (design_cell)
    compilers/opentrons.py         #   CellModel -> runnable Opentrons protocol (the artifact)
    diagnostics.py                 #   Diagnostic{code,message,FailureClass,op_id,instrument_id}
    diagnostician.py + pipeline.py #   Act 2: localize an injected break across cell->LIMS->bioinformatics

  src/
    contracts.ts                   # §5 types, EXACTLY — single import for everyone
    orchestrator/                  # doc 01
      blackboard.ts                #   Champion / QueueItem[] / ExperimentResult[] store (single writer)
      control-loop.ts              #   propose/claim/dispatch/decide(step 7 via 05.resolveResult)/promote/strand
      events.ts                    #   append-only Event[] + GET /events | SSE emitter (SOLE emitter)
      gemini.ts                    #   Gemini 3.5 Flash: design patch, dimension, critique (+strong model on hard repairs)
    worker/                        # doc 02
      dispatch.ts                  #   DispatchInput -> ExperimentResult (Interactions API, Api-Revision 2026-05-20)
      parse.ts                     #   stdout/file -> typed result (NO structured channel in agent; baseVersion from dispatch)
    grounding/                     # doc 03  (the verifier bindings; Science Skills optional enrichment lives here too)
      cellforge-bridge.ts          #   TS <-> cellforge solve/validate(run_opentrons_sim)/score + catalog
    task/                          # doc 04
      assay.ts                     #   AssaySpec, the objective composite (cost/throughput/footprint), search space + dimensions, seed
      ops.ts                       #   applyOp / evaluate(score) — in-process, field-addressable (used by the rebase)
    experiment/                    # doc 05
      resolve.ts                   #   resolveResult: THE outcome fork (KEEP/DISCARD/STRANDED/FAILED) — single owner
      rebase.ts                    #   rebaseAndRevalidate: re-apply modelDiff onto current champion + re-run solver+validate (in-process)
      sweep.ts                     #   run baseline vs composed across W; emit instruments
      instruments.ts               #   stranded_rate(W), accumulation(W)
    replay/                        # doc 07
      record-replay.ts             #   wraps gemini.ts + dispatch.ts seams (cellforge is deterministic/in-process)

  web/                             # doc 06 — Next.js "Faculty" viz (Act 1) + Diagnostician panel (Act 2)
    app/...                        #   consumes ONLY Event[] (GET /events | SSE)

  out/                             # the artifact
    protocol.py                    #   real Opentrons protocol compiled from the champion CellModel
    deck.svg | bom.json            #   deck diagram + BOM
    diagnosis.json                 #   Act 2 Diagnostician report

  fixtures/                        # doc 07 — recorded cassettes for offline/deterministic demo
    gemini/*.json
    agents/*.json
```

**Seam ownership map (who may change what):**

| Seam | Type(s) | Owner doc | Consumers |
|---|---|---|---|
| Blackboard state | `Champion`, `QueueItem`, `ExperimentResult` | 01 | 02 (produces results), 05 (reads + owns the fork), 07 (replays) |
| Event stream | `Event` | 01 (sole emitter) | **06 only** consumes |
| Dispatch | `DispatchInput`, `dispatch()` → `ExperimentResult` | 02 | 01 (calls it) |
| Grounding / Verifier | `solve`/`validate`/`score` + `Diagnostic` + catalog | 03 (bridge) / 04 (`score`, search space) | 02 (runs cellforge), 05 (rebase re-validates) |
| Task / objective | `assaySpec`, the composite, `dimension` values, `applyOp`/`evaluate`, seed | 04 | 01 (proposals), 02 (designing), 05 (rebase) |
| Decision fork | `resolveResult` (KEEP/DISCARD/STRANDED/FAILED) + rebase | 05 | 01 (thin adapter calls it) |
| Instruments | `stranded_rate`, `accumulation` | 05 | 06 (plots), MASTERPLAN (claims) |
| Replay | recorded cassettes | 07 | wraps 01/02 network seams |

If you need to change a shape, you are touching **this** file and the owner doc — coordinate there,
then everyone re-imports `src/contracts.ts`.

---

## 8. Conformance statement (read this before you build)

1. **This document is the single source of truth for all seams.** Every other doc (`MASTERPLAN.md`,
   `01`–`07`) conforms to the names, field shapes, event types, modes, and outcomes defined here.
   Where a sibling doc elaborates (e.g. doc 03 the verifier bindings, doc 04 the objective composite
   + search space, doc 06 the viz transport + Act 2), it **extends without contradicting** §5. A
   contradiction is a bug in the sibling.
2. **Use the exact identifiers.** `Champion`, `QueueItem`, `ExperimentResult`, `Event`, `dispatch`,
   `solve`/`validate`/`score`, the field names (`objective`, `feasible`, `simPassed`, `cellModelRef`,
   `modelDiff`, `baseVersion`, …), the outcome strings (`KEEP`/`DISCARD`/`STRANDED`/`FAILED`), the
   event types (`spawn`/`claim`/`design`/`validate`/`result`/`promote`/`strand`/`rebase`), the
   dimensions (`instrument`/`assignment`/`layout`/`repair`/`consolidation`), and the modes
   (`baseline`/`composed`) are fixed. Do **not** invent synonyms. (Note the renames from the old
   ProteinGym framing: `metric`→`objective`, `train_start`→`design`, new `validate` event, new
   `feasible`/`simPassed`/`modelDiff` fields, `getFeatures`→cellforge `solve`/`validate`/`score`.)
3. **Honesty is a contract too.** cellforge is **feasibility today**, not a metric optimizer — no
   doc claims otherwise. No doc claims the composition fix works before doc 05's instruments show it;
   no doc uses time-compression framing; the worst-case result is named explicitly as "the first
   true-concurrency characterization of an agent-design swarm." Anti-gaming is **free** because
   `opentrons_simulate` is the arbiter — say so, don't dress it up.
4. **The objective sign is LOWER = better, everywhere.** Cost/throughput/footprint compose into one
   scalar (doc 04); "improvement" always means a *lower* `objective`. Do not flip the sign.
5. **The verifier is un-gameable and is the gate.** `feasible`/`simPassed` come only from cellforge's
   `solve()` + `validate(run_opentrons_sim=True)` — never from the agent's self-report. A
   sim-rejected design is `FAILED`, not `DISCARD`.
6. **Determinism is mandatory for the demo.** Every network seam (Gemini, Managed-Agent dispatch) is
   recorded and replayable per doc 07; cellforge's solver + `opentrons_simulate` are deterministic
   and in-process. A live run and a replay run produce the same `Event[]`, so the Faculty view is
   identical either way. cellforge running **hardware-free** is a major reliability win — lean on it.
7. **When in doubt, point here.** If two builders disagree about a shape mid-build, the answer is
   whatever §5 says. If §5 is silent, add it to §5 (and to `src/contracts.ts`) *first*, then build
   against it.
