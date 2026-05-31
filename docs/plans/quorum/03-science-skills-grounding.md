# 03 — Grounding & Verification (Workstream W3)

> **The un-gameable layer.** This is the doc that makes Quorum a *real* design-optimization
> system and not "an orchestration demo that happens to mention robots." Every claim the swarm
> makes about a workcell — *is this design valid? is it cheaper / faster / smaller?* — is
> adjudicated here, by **cellforge's catalog + constraint solver + `opentrons_simulate`**.
> These three are the **grounding** (real instrument facts, a feasible assignment/transport/deck
> layout) and the **verifier** (a real Opentrons simulator that either accepts a protocol or
> rejects it). Because the arbiter is a simulator and not a scorable benchmark number, **anti-gaming
> is free** — there is nothing for an agent to overfit or game (this is fix #3 from `BUILD-GOAL.md`,
> and it costs us nothing).
>
> **What changed from the ProteinGym draft.** This workstream used to be "Science Skills" — a
> `getFeatures()` fan-out over life-science databases that produced *features* for a regressor.
> In the converged **cellforge × AutoScientists** build (see `BUILD-GOAL.md`), W3 is **re-pointed**:
> the grounding/verifier is cellforge's solver + `opentrons_simulate`, the artifact is a runnable
> Opentrons protocol, and "Science Skills" survives only as an **optional enrichment layer** for the
> *biology of the assay* (pulling reagent / assay context), clearly secondary and never on the
> critical path.
>
> **Sibling docs:** authoritative contracts live in `00-architecture-and-contracts.md`. The
> orchestrator/blackboard that *calls* into this layer is `01-orchestrator-and-blackboard.md`. The
> Managed-Agent worker that runs cellforge's propose→validate→repair inside its sandbox is
> `02-managed-agent-worker.md`. The objective this layer scores and the search space it grounds are
> in `04-task-and-metric.md`. The compounding-vs-colliding contribution this verifier enables is in
> `05-concurrency-composition-contribution.md`. The viz is `06-faculty-viz-and-demo.md`. Reliability /
> replay is `07-reliability-replay-and-risks.md`.

---

## 0. TL;DR for the builder

You are building **one module, `grounding/`**, that exposes exactly two public functions to the
rest of the system — the **grounding** call and the **verifier** call:

```ts
// GROUNDING + VERIFIER CONTRACT (the W3 surface)
solveAndValidate(cellModel, catalog): Promise<GroundingResult>
//   = cellforge's solver (assign ops → capable instruments, inject transport 'move' ops,
//     lay out the Opentrons deck) THEN validate (cheap structural checks, then the REAL
//     opentrons_simulate). Returns feasibility, structured diagnostics, the objective inputs,
//     and (if feasible) a compiled runnable Opentrons protocol.

scoreObjective(cellModel): number
//   = the composite objective (BOM cost / throughput / deck footprint; LOWER = better).
//     Exact composite is defined in 04-task-and-metric.md; this module computes it from
//     signals already present in the cell model.
```

Everything else in this doc — the catalog adapter, the solver/validate wrapper, the
`opentrons_simulate` shim, the on-disk fixture cache, the optional Science-Skills enrichment —
exists to make those two calls **fast, deterministic, and offline-capable** so the live
"Faculty" demo (`06-faculty-viz-and-demo.md`) never depends on conference wifi *and* so 30
concurrent Managed-Agent workers don't each pay to re-run the simulator on identical designs.

**The single most important rule in this doc:** *`opentrons_simulate` is the arbiter, and it is
un-gameable — never replace it with a heuristic "looks feasible" check, and never let the objective
be computed for a design the verifier rejected.* Feasibility gates the objective. A design that does
not pass the simulator has no score. If you do nothing else from the de-risk section, cache the
verifier verdicts to disk and run the demo from cache.

---

## 1. Why this layer is the contribution-enabler (and not a wrapper)

The swarm's job is to find the **best valid heterogeneous workcell** — lowest BOM cost, highest
throughput, smallest deck footprint — among designs that actually run (`04-task-and-metric.md`).
"Actually run" is the load-bearing word, and it is **this layer's** word.

cellforge already gives us the un-gameable core, working today (per `BUILD-GOAL.md`):

- **A canonical cell-model IR** (`model.py`): `Topology` (instruments + transport edges),
  `Capabilities` (from a catalog), `Process` (an assay DAG of `Operation`s carrying `sample_ids`).
- **A real constraint solver** (`solver.py`): assigns each op to a *capable* instrument, injects
  transport `move` ops across the topology, and lays out the Opentrons deck.
- **A real validator** (`validate.py`): cheap structural checks first, then — if installed — the
  **real `opentrons_simulate`**, the free, hardware-free verifier that either accepts the protocol
  or rejects it.
- **Structured diagnostics** (`diagnostics.py`): every failure is a typed record `{ code, message,
  FailureClass, opId?, instrumentId? }` — **not a stack trace**. This is what makes a diagnosis
  machine-actionable and what the orchestrator's bandit allocates against (`01`, `04`).
- **A real compiler** (`compilers/opentrons.py`): a feasible IR compiles to a runnable **Opentrons
  Python protocol** — the artifact you could actually run.
- **The catalog** (`catalog.py`): Opentrons OT-2 / Flex, Bio-Rad CFX thermocycler, a sealed
  microfluidic sub-cell, the PreciseFlex transport arm; Hamilton STAR modelled as "vendor #2".

**This is the grounding *and* the verifier.** It is not a UI flourish and not a scorable benchmark
— it is a simulator. That distinction is the whole anti-gaming story (§4).

> **Honesty, stated up front (per `BUILD-GOAL.md`).** cellforge **today** is
> constraint-satisfaction to *one feasible* design — it is **not** a metric optimizer. The
> convergence *adds* the objective (this doc + `04`), the swarm (`01`/`02`), and the composition
> fix (`05`). **Never claim cellforge "already optimizes."** W3's job is to expose cellforge's
> existing feasibility verdict *and* compute the new objective on top of it — and to be brutally
> clear that the objective only exists for designs the verifier already accepted.

> **Where the old "cold-start grounding" claim went.** In the ProteinGym draft, W3 fixed
> AutoScientists' cold-start by handing agents biological priors. In Quorum, the cold-start fix is
> structural: the solver's **deterministic repair rules** (add an Opentrons Flex on
> `VOLUME_EXCEEDS_CAPABILITY` / `DECK_OVERFLOW`; add a tiprack on `NO_TIPRACK`) give every proposer a
> grounded starting trajectory toward feasibility, and the bandit (`01`) replaces the *fixed* rule
> set with principled allocation. So "grounding fixes cold-start" is still true — it's just that the
> grounding is the solver, not a database.

---

## 2. Where this sits in the system (the seam)

```
                 ┌─────────────────────────────────────────────┐
                 │  Orchestrator (Gemini 3.5 Flash control)     │  01-orchestrator-and-blackboard.md
                 │  builds dispatch input:                      │
                 │    { assaySpec, champion (cell model),       │
                 │      proposal, catalog }   ◄── this object   │
                 └───────────────┬─────────────────────────────┘
                                 │ dispatch
                                 ▼
                 ┌─────────────────────────────────────────────┐
                 │  Managed-Agent Worker (isolated sandbox)     │  02-managed-agent-worker.md
                 │  runs cellforge: propose → solve → validate  │
                 │    → repair → (loop to FEASIBILITY) → compile│
                 │  computes objective from the resulting model │
                 │  returns ExperimentResult{ ..., objective,   │
                 │    feasible, simPassed, modelDiff, artifact } │
                 └───────────────┬─────────────────────────────┘
                                 │ solveAndValidate / scoreObjective
                                 ▼
   ┌──────────────────────────────────────────────────────────────────────────┐
   │  ★ THIS DOC — grounding/ ★   (the un-gameable arbiter)                     │
   │                                                                            │
   │  solveAndValidate(cellModel, catalog)                                      │
   │    1. cache.get(designHash) ──hit──► return GroundingResult (no sim)       │
   │    2. miss → solver.assign+transport+deck → validate(cheap → REAL          │
   │              opentrons_simulate) → compile (if feasible) → diagnostics     │
   │    3. cache.put(designHash, result) → return                              │
   │                                                                            │
   │  scoreObjective(cellModel) → composite (cost/throughput/footprint; LOWER↓) │
   │                                                                            │
   │   grounding:  catalog (instrument facts) · solver (feasible assign/move/   │
   │               deck) · opentrons_simulate (REAL arbiter) · diagnostics      │
   │   cache:      fixtures/grounding/<designHash>.json                         │
   └──────────────────────────────────────────────────────────────────────────┘

   ┌──────────────────────────────────────────────────────────────────────────┐
   │  (OPTIONAL) science-skills/ enrichment  — assay biology only, secondary   │
   │  getAssayContext(assayId) → reagent / protocol-biology notes (cached)     │
   │  NOT on the critical path; absence never blocks a design or the demo      │
   └──────────────────────────────────────────────────────────────────────────┘
```

**Contract boundaries you must not cross:**

- The **agent sandbox has NO function-calling / structured-output / MCP** (`02`). The worker runs
  **cellforge itself** in-sandbox (propose→solve→validate→repair→compile) and writes its results to
  files; the orchestrator parses them into a typed `ExperimentResult`. The grounding/verifier code in
  this doc is the *same cellforge* — it runs in the worker's sandbox process, and (for the
  orchestrator-side cache and the demo's deterministic replay) is also wrapped by the record/replay
  harness in `07`.
- **`opentrons_simulate` is the single source of `simPassed`.** Nothing else may set it true. The
  cheap structural checks can *short-circuit to infeasible*, but they can never *grant* feasibility —
  only the real simulator can. (See §4 for why this is what makes the result un-gameable.)
- **The objective is gated by feasibility.** `scoreObjective` is only meaningful for a model whose
  `GroundingResult.feasible === true && simPassed === true`. The worker never reports an `objective`
  for an infeasible design (it reports `outcome:'FAILED'` instead — see the contract in §3).

---

## 3. The contracts this layer touches (conform exactly to `00`)

> **Reframe note.** `00-architecture-and-contracts.md` is authoritative. The contracts below are
> the **converged Quorum** shapes from `BUILD-GOAL.md`'s contracts reframe. The copy of `00`
> currently on disk still shows the *old* ProteinGym shapes (`metric`, `getFeatures`,
> `Event.type:'train_start'`, `dimension:string`). Those are stale; this doc conforms to the
> reframed contracts and the divergence is logged in **§12 seamFlags** so `00` and the
> not-yet-repointed siblings (`02`, `04`) get fixed there *first*.

### 3.1 What W3 produces — `GroundingResult` (this module's emitted shape)

This is the concrete output of `solveAndValidate`. It is the structured verdict the worker turns
into an `ExperimentResult`, and the inputs `scoreObjective` reads.

```ts
// grounding/types.ts
export interface GroundingResult {
  designHash: string;        // content hash of the (post-solve) cell model — the cache key
  source: 'live' | 'replay'; // provenance for the demo + receipts
  evaluatedAt: string;       // ISO timestamp (or fixture record time in replay)

  feasible: boolean;         // passed solver assignment + structural validate
  simPassed: boolean;        // passed the REAL opentrons_simulate — the un-gameable bit
                             //   (simPassed === true REQUIRES feasible === true)

  diagnostics: Diagnostic[]; // structured, NOT stack traces (cellforge diagnostics.py)
  repairIterations: number;  // how many deterministic repairs the solver applied to reach FEASIBILITY

  // objective inputs — present whenever the post-solve model exists (even if sim later rejects);
  // the composite (04) is only REPORTED for a design that also has simPassed === true.
  objectiveInputs: ObjectiveInputs;

  protocolRef?: string;      // pointer to out/protocol.py (real Opentrons) — present iff simPassed
  deckRef?: string;          // pointer to the deck-layout diagram — present iff feasible
  bomRef?: string;           // pointer to the BOM (bill of materials) — present iff feasible
}

export interface Diagnostic {
  code: string;              // e.g. 'VOLUME_EXCEEDS_CAPABILITY' | 'DECK_OVERFLOW' | 'NO_TIPRACK'
  message: string;
  failureClass: string;      // cellforge FailureClass (the bucket the bandit allocates against)
  opId?: string;             // the offending Operation id, if localized
  instrumentId?: string;     // the offending Instrument id, if localized
}

export interface ObjectiveInputs {
  bomCostUsd: number;        // Σ Instrument.unit_cost_usd over the topology
  throughputS: number;       // assay makespan from Σ/critical-path Operation.duration_s
  deckSlots: number;         // total deck_slots footprint of the layout
  instrumentCount: number;   // distinct instruments in the topology (tie-break / context)
}
```

### 3.2 What the orchestrator/worker carry — the reframed shared types (from `00` / `BUILD-GOAL.md`)

W3 does not own these, but everything it emits flows into them, so they are reproduced for
implementation convenience. **Champion is a cell model now, and the score is `objective`, not
`metric`.**

```ts
// Champion — the current best VALID workcell design
type Champion = {
  id: string;
  version: number;            // int; bumped on every promote (KEEP)
  cellModelRef: string;       // pointer to the champion's cell-model IR
  objective: number;          // composite of cost/throughput/footprint; LOWER = better (04 defines it)
  feasible: boolean;          // passed solver + opentrons_simulate
};

// QueueItem — a proposed move along ONE design dimension
type QueueItem = {
  id: string;
  proposal: string;           // the design move to try (from Gemini)
  dimension: 'instrument' | 'assignment' | 'layout' | 'repair' | 'consolidation';
  claimedBy?: string;
  baseVersion?: number;       // int; pinned at CLAIM to Champion.version
  status: 'pending' | 'claimed' | 'done';
};

// ExperimentResult — what one worker returns after running cellforge on the patch
type ExperimentResult = {
  expId: string;
  agentId: string;
  baseVersion: number;        // int; the Champion.version this design was built against
  proposal: string;
  objective: number;          // composite objective of the resulting design (lower = better)
  feasible: boolean;          // solver + structural validate passed
  simPassed: boolean;         // opentrons_simulate passed (the un-gameable verifier)
  outcome: 'KEEP' | 'DISCARD' | 'STRANDED' | 'FAILED';  // FAILED = infeasible OR sim rejected
  modelDiff: string;          // the design patch (field-addressable cell-model diff) for rebase (05)
  artifactRef: string;        // pointer to out/ (protocol.py + deck + BOM + diagnostics)
  ts: number;
};

// Event — append-only; the viz consumes ONLY this
type Event = {
  type: 'spawn' | 'claim' | 'design' | 'validate' | 'result'
      | 'promote' | 'strand' | 'rebase';
  agentId: string;
  expId?: string;
  objective?: number;         // present on 'validate'/'result'/'promote' (and 'rebase' if re-scored)
  version?: number;           // int; the relevant Champion.version
  mode: 'baseline' | 'composed';
  ts: number;
};
```

**How W3's verdict maps onto `outcome` (assigned by the ORCHESTRATOR in `00` step 7, not by W3):**

- `simPassed === false` (or `feasible === false`) → `outcome:'FAILED'`. **An infeasible or
  sim-rejected design is `FAILED`, never a weak-but-valid `DISCARD`.** This is the contract's
  `FAILED = infeasible or opentrons_simulate rejected`.
- `feasible && simPassed && objective` improves on the live champion (and base is current) →
  candidate for `KEEP`/promote.
- `feasible && simPassed` but the objective does **not** beat the live champion → `DISCARD`.
- A valid (`simPassed`) candidate that *would* improve but was built on a **stale base**
  (`baseVersion != Champion.version`) is where `baseline` (→ `STRANDED`) and `composed`
  (→ rebase + re-`solveAndValidate`) diverge (see `05`).

**`Event` mapping for W3's two phases (matches `00`'s step-to-event mapping):**
- `design` ← the worker begins applying the proposal + running solver (replaces the old
  `train_start`).
- `validate` ← the worker runs `opentrons_simulate` (carries `objective` once the post-solve model
  exists). The orchestrator emits `result` once the parsed `ExperimentResult` is in hand.

---

## 4. Why anti-gaming is FREE here (fix #3, at zero cost)

This is the single most important conceptual section in the doc. In the ProteinGym draft, the
metric was a Spearman number against a held-out split — a *scorable benchmark*, and scorable
benchmarks invite gaming (overfit the split, leak the labels, tune to the metric rather than the
biology). Defending against that took an entire honesty apparatus.

**In Quorum there is nothing to game, because the arbiter is a simulator, not a number.**

- The verifier is **`opentrons_simulate`** — the same simulator the real Opentrons stack uses to
  check a protocol before it runs on hardware. A design either compiles to a protocol the simulator
  accepts, or it does not. There is no partial-credit surface to overfit.
- The objective (cost / throughput / footprint) is computed from **physical facts already in the
  model**: `Instrument.unit_cost_usd` (catalog), `Operation.duration_s`, `deck_slots`. You cannot
  "tune" a $/throughput/slot number into existence — lowering it *requires* a genuinely cheaper /
  faster / tighter design, and that design **still has to pass the simulator**. Feasibility gates
  the objective (§2), so you cannot trade validity for a better score.
- The diagnostics are **structured failure classes**, not free-form text the agent could talk its
  way around. A `DECK_OVERFLOW` is a `DECK_OVERFLOW`; the only way to clear it is to actually fit the
  deck.

So **fix #3 ("anti-gaming verification") is satisfied for free** — we did not have to build a
gaming-resistant scorer, harden a benchmark, or audit for leakage. The thing that grounds the swarm
*is* the thing that can't be gamed. The honest framing for the demo: *"the verifier is a real
simulator, not a leaderboard — the headline can't be juiced."*

> **One caveat we state plainly.** `opentrons_simulate` verifies the **Opentrons-expressible** parts
> of the cell (deck layout, labware, tip handling, liquid moves). Non-Opentrons instruments in the
> heterogeneous cell (the Bio-Rad CFX thermocycler, the sealed microfluidic sub-cell, the PreciseFlex
> arm, the Hamilton "vendor #2") are grounded by the **catalog + solver capability checks**, not by
> the Opentrons simulator. We do not overclaim that `opentrons_simulate` validates the whole
> heterogeneous cell — it validates the Opentrons substrate, and the solver validates the
> cross-vendor assignment/transport. Both are real; neither is a number you can game.

---

## 5. The catalog — instrument facts (the grounding's ground truth)

The catalog is cellforge's `catalog.py`: the source of every instrument's **capabilities** and the
scalar facts the objective reads. W3 wraps it behind a thin adapter so the cache, the solver, and
`scoreObjective` all read the same numbers.

```ts
// grounding/catalog.ts
export interface InstrumentSpec {
  id: string;                 // catalog id, e.g. 'opentrons_flex' | 'biorad_cfx' | 'preciseflex'
  vendor: string;             // 'Opentrons' | 'Bio-Rad' | 'Hamilton'(=vendor #2) | ...
  capabilities: string[];     // capability tokens an Operation can require (the assignment key)
  unitCostUsd: number;        // Instrument.unit_cost_usd — BOM cost contribution
  deckSlots: number;          // deck_slots footprint contribution
  isOpentrons: boolean;       // gates whether opentrons_simulate covers it (see §4 caveat)
}
export function loadCatalog(): InstrumentSpec[];        // from cellforge catalog.py
export function capableOf(op: Operation, cat: InstrumentSpec[]): InstrumentSpec[]; // assignment helper
```

The catalog members we model (per `BUILD-GOAL.md`): **Opentrons OT-2 / Flex**, **Bio-Rad CFX
thermocycler**, a **sealed microfluidic sub-cell**, the **PreciseFlex transport arm**, and **Hamilton
STAR as "vendor #2"**. The objective signals (`unit_cost_usd`, `duration_s`, `deck_slots`,
`#repair_iterations`) are **already present in the model** — W3 reads them, it does not invent them.

---

## 6. `solveAndValidate` — the solver + validator wrapper (the verifier)

This is cellforge's loop (`repair.py design_cell`), exposed as the W3 grounding/verifier call.

```ts
// grounding/solve-validate.ts
export async function solveAndValidate(
  cellModel: CellModel,             // the IR (post-proposal patch)
  catalog: InstrumentSpec[],
  opts?: { mode?: 'live' | 'replay' },
): Promise<GroundingResult>;
```

**The loop it runs (the converged grounding pipeline):**

1. **Solve** (`solver.py`): assign each `Operation` to a *capable* instrument (via `capableOf`),
   inject transport `move` ops along the topology's edges, and lay out the Opentrons deck.
2. **Validate** (`validate.py`): run the **cheap structural checks first** (capability satisfied,
   deck fits, tipracks present, sample identity continuous). These can fail fast to `feasible:false`
   with structured diagnostics — but they **cannot grant** `simPassed`.
3. **Real verify** (`opentrons_simulate`): if installed, run the *actual* Opentrons simulator on the
   compiled protocol. This sets `simPassed`. (If `opentrons_simulate` is **not installed**, see the
   hardware-free / degrade note in §9 — we do not fake it; we mark the result and lean on replay
   fixtures for the demo.)
4. **Repair** (deterministic rules, the cellforge baseline): on `VOLUME_EXCEEDS_CAPABILITY` /
   `DECK_OVERFLOW` add an Opentrons Flex; on `NO_TIPRACK` add a tiprack. Loop back to **solve** until
   **FEASIBILITY** (or a max-iteration cap). Count `repairIterations`.
   > In Quorum, the *fixed* repair rules are what the bandit in `01` generalizes (fix #2, "principled
   > allocation"). W3 still exposes the deterministic baseline so a worker can reach feasibility on
   > its own; `01` decides *which* dimension to explore next by value, not by a hardcoded rule.
5. **Compile** (`compilers/opentrons.py`): a feasible IR compiles to a runnable **Opentrons Python
   protocol** at `out/protocol.py`. Set `protocolRef`, `deckRef`, `bomRef`.
6. **Diagnose** (`diagnostics.py`): every failure encountered is a structured `Diagnostic`
   (`{ code, message, failureClass, opId?, instrumentId? }`) — **never a stack trace**.

`solveAndValidate` returns a `GroundingResult` (§3.1) with `feasible`, `simPassed`, the structured
`diagnostics`, `repairIterations`, the `objectiveInputs`, and (iff feasible/sim-passed) the
artifact refs.

---

## 7. `scoreObjective` — the composite (this module computes, `04` defines)

```ts
// grounding/objective.ts
/** Pure function — no I/O. Reads ObjectiveInputs off a solved model; returns the composite. */
export function scoreObjective(inputs: ObjectiveInputs): number;   // LOWER = better
```

The **exact composite formula** (how cost, throughput, and footprint are normalized and weighted
into one number where **lower is better**) is **owned by `04-task-and-metric.md`** — W3 imports it
so there is one definition everywhere. W3's contribution is to (a) extract `ObjectiveInputs` from a
solved cell model and (b) compute the composite, **only for designs the verifier accepted**.

- **BOM cost** = Σ `Instrument.unit_cost_usd` over the topology (cheaper is better).
- **Throughput** = derived from `Operation.duration_s` (the assay makespan / critical path; faster
  is better).
- **Deck footprint** = total `deck_slots` of the layout (smaller is better).
- **`repairIterations`** is available as a secondary signal (a design that needed fewer repairs is
  "closer to clean"); whether it enters the headline composite is `04`'s call.

> **Feasibility gate (restated because it is the integrity rule).** `scoreObjective` must never be
> called on, or reported for, a design whose `GroundingResult.simPassed !== true`. The worker emits
> `outcome:'FAILED'` for such designs (§3.2). A lower objective on an invalid design is meaningless
> and is exactly the kind of "win for the wrong reason" the simulator gate forecloses.

---

## 8. The composition example this layer must support (the money shot)

`05-concurrency-composition-contribution.md` runs the canonical composition example end-to-end;
W3 is what makes it **provable by the simulator**:

> **Agent A** swaps in a **cheaper instrument** (dimension `instrument`); **Agent B** improves the
> **deck layout** (dimension `layout`). In **`baseline`**, one clobbers the other — only one
> improvement survives. In **`composed`** (the fix), B's layout patch is **rebased onto A's cheaper
> champion** and **re-run through `solveAndValidate`** before promotion, so **both compound**: the
> champion ends up **cheaper *and* tighter**, and — critically — **`opentrons_simulate` still passes
> on the composed design.** The compounding is not asserted; it is *verified by the simulator* on the
> rebased model.

For this to work, W3 guarantees:
- `solveAndValidate` is **idempotent and deterministic** for a given `(cellModel, catalog)` — the
  same design always yields the same `feasible`/`simPassed`/`objective` (so a rebase re-eval is
  comparable to the original).
- The post-rebase model is hashed and re-verified through the **same** `solveAndValidate` path — the
  composed promotion is gated by a **real** simulator pass on the **rebased** design, never by
  assuming "A-cheaper + B-layout" composes by construction. (If the rebase doesn't simulate clean,
  it's honestly `DISCARD`ed — `05` owns that branch; W3 just verifies.)

---

## 9. Caching, hardware-free, determinism (the de-risk that wins the demo)

### 9.1 Cache design (`grounding/cache.ts`)
- **On-disk, JSON, keyed by `designHash`** (a content hash of the post-solve cell model). Path:
  `fixtures/grounding/<designHash>.json`. `solveAndValidate`:
  1. `cache.get(designHash)` → hit → return the recorded `GroundingResult` (`source:'replay'`).
     **No solver run, no `opentrons_simulate`.**
  2. Miss + `mode==='live'` → run the full §6 loop, `cache.put`, return (`source:'live'`).
  3. Miss + `mode==='replay'` → **throw** a clear, actionable error ("no fixture for
     `<designHash>`; run `npm run grounding:record` while the simulator is installed"). Replay must
     never silently invent a verdict.
- Include a `schemaVersion`; on mismatch, ignore + re-evaluate (live) or warn (replay).
- **Why the cache matters under concurrency:** 30 Managed-Agent workers will frequently propose
  *overlapping or identical* designs (the search space is discrete and they share a champion).
  Content-addressing by `designHash` means the simulator runs **once per distinct design**, not once
  per worker — which is what keeps `W` workers from `W×` simulator cost.

### 9.2 Hardware-free is a first-class reliability win
cellforge runs **hardware-free**: `opentrons_simulate` is a **real, free verifier** that needs no
robot. This is a major de-risk vs. the ProteinGym draft's reliance on flaky external databases —
our verifier is a local process, not a rate-limited HTTP service. There is **no network egress** in
the grounding path at all (the catalog is local; the simulator is local). The only environmental
dependency is whether `opentrons_simulate` is **installed**:
- **Installed (preferred):** real verdicts; record fixtures from these.
- **Not installed:** `solveAndValidate` sets `simPassed` from the cheapest available proxy **only to
  mark the result as unverified** (`source` flagged; never reported as a real pass), and the demo
  runs from **committed replay fixtures** recorded earlier on a machine where it *was* installed. We
  state this honestly: the demo's verdicts are real simulator outputs, pre-recorded.

### 9.3 The recorder script (`scripts/record-grounding.ts`, wired as `npm run grounding:record`)
Run **once, with `opentrons_simulate` installed**, before the event (and again when the schema or
the demo design set changes):
```
npm run grounding:record -- --designs out/champion_trajectory/*.json
```
- Forces `mode:'live'`, runs the full solver + `opentrons_simulate` loop for each design on the
  demo's champion trajectory (and the baseline-vs-composed branch designs), writes
  `fixtures/grounding/<designHash>.json`.
- Prints a coverage report: which designs were feasible, which passed the simulator, the objective
  for each, byte sizes. **Commit the fixtures to git** (they're small) so any clone/replay run is
  reproducible — and so a teammate's `git clean` can't wipe live-only verdicts (a real hazard noted
  in the repo's `CLAUDE.md`).
- Ties into the broader record/replay harness in `07` — grounding verdicts are one input class
  alongside recorded Gemini calls and recorded Managed-Agent dispatches.

### 9.4 Why this is the load-bearing de-risk
With committed `fixtures/grounding/*` + replay mode, **the live Faculty demo (`06`) runs entirely
from disk** — the champion objective drops (cheaper/faster/smaller), promotions fire, the
baseline-vs-composed split-screen plays, and the `out/protocol.py` artifact opens — with **zero
external dependency and no robot**. Live mode stays available to *prove it's a real simulator on
demand* (install `opentrons_simulate`, flip one env var), but the demo never *needs* it.

---

## 10. (OPTIONAL) Science Skills — secondary enrichment for assay biology

Science Skills is **no longer the core of W3** — it is an **optional enrichment layer**, clearly
secondary, that pulls **biology context for the assay** (e.g. reagent / protocol notes, what a step
is *for*). It is **not** the grounding and **not** the verifier; the catalog + solver +
`opentrons_simulate` are. Absence of this layer must **never** block a design, a promotion, or the
demo.

```ts
// science-skills/index.ts  (OPTIONAL — secondary)
export function getAssayContext(assayId: string): Promise<AssayContext | null>;
export interface AssayContext {
  assayId: string;
  reagents?: { name: string; note?: string }[];   // human-readable enrichment
  protocolNotes?: string[];                        // what the assay's steps accomplish, biologically
  source: 'live' | 'replay';
}
```

Where it adds value (all cosmetic / explanatory, none load-bearing):
- Annotating the demo's assay DAG with *why* a step exists ("this is a PCR cleanup before the
  thermocycler step"), so the Faculty narration reads as real biology rather than abstract ops.
- Enriching the Diagnostician's report (act 2 — robots → LIMS → bioinformatics) with reagent/assay
  context where a break is localized.

Rules (mirroring the old caching discipline, but now for a non-critical layer):
- **Cached to disk, keyed by `assayId`**, committed as fixtures; replay-first for the demo.
- **Degrade silently to `null`.** No key, no network, no fixture → return `null`; the design and the
  objective are entirely unaffected. This layer is *enrichment*, and its failure mode is "slightly
  less narration," never "the swarm stops."
- If a database needs a key (the original Science-Skills databases were a mix of keyless + keyed),
  treat absence as a feature-set reduction, never a crash — but since this is now secondary, the
  pragmatic default for the hackathon is **fixture-only / skip** unless time allows live wiring.

> **Honesty note.** We do *not* present Science Skills as the thing that makes Quorum work. The
> headline is the simulator-grounded design swarm. Science Skills is a "nice, real biology context"
> garnish — we say so, and we never let a missing garnish look like a failure.

---

## 11. Module / file layout

```
grounding/                     # ★ the core W3 surface (the un-gameable arbiter)
  index.ts                     // public: solveAndValidate(), scoreObjective()
  types.ts                     // GroundingResult, Diagnostic, ObjectiveInputs (§3.1)
  catalog.ts                   // loadCatalog(), capableOf() — wraps cellforge catalog.py (§5)
  solve-validate.ts            // solver + validate + opentrons_simulate + repair loop (§6)
  objective.ts                 // scoreObjective() — composite per 04 (§7)
  cache.ts                     // on-disk verdict cache keyed by designHash (§9.1)
  opentrons-sim.ts             // thin shim over opentrons_simulate (install-detect, run) (§9.2)
science-skills/                # OPTIONAL secondary enrichment (assay biology only)
  index.ts                     // getAssayContext(assayId) — degrades to null (§10)
  cache.ts                     // on-disk cache keyed by assayId
fixtures/
  grounding/
    <designHash>.json          // committed simulator/solver verdicts (§9.3)
  science-skills/
    <assayId>.json             // committed (optional) enrichment
scripts/
  record-grounding.ts          // npm run grounding:record (§9.3)
```

> **Language note.** cellforge is a **Python** package (`model.py`, `solver.py`, `validate.py`,
> `repair.py`, `diagnostics.py`, `catalog.py`, `compilers/opentrons.py`). The orchestrator/viz are
> **Node/TypeScript** (per `00`'s stack). W3 therefore has two faces: (a) the **in-sandbox** path —
> the worker runs cellforge's Python directly (`02` ships `worker_train.py`'s cellforge equivalent
> into the sandbox); (b) the **orchestrator-side** path — a thin TS surface (`grounding/`) that
> shells out to / mirrors cellforge for the shared verdict cache and for record/replay. The TS shapes
> in this doc (`GroundingResult`, `ObjectiveInputs`) are the **serialization contract** between the
> two faces — cellforge writes them, the orchestrator reads them. Keep one source of truth for the
> composite (`04`) and the diagnostics codes (cellforge `diagnostics.py`).

---

## 12. Build steps (ordered, solo, ~36 h budget)

**Phase A — skeleton & contract lock (≈45 min)**
1. Scaffold `grounding/` per §11. Define `types.ts` (`GroundingResult`, `Diagnostic`,
   `ObjectiveInputs`) exactly as §3.1. Stub `solveAndValidate` returning a hand-written
   `fixtures/grounding/<designHash>.json` for the seed champion so **downstream W1/W2 can integrate
   against the real shape immediately** (unblocks `01`/`02` early — highest-leverage first move).
2. Implement `cache.ts` (read/write/replay-throw) and `scoreObjective` (pure). Unit-test
   `scoreObjective` against fixed `ObjectiveInputs`.

**Phase B — real grounding loop (≈3 h)**
3. `catalog.ts` — load cellforge's catalog (Opentrons OT-2/Flex, Bio-Rad CFX, microfluidic sub-cell,
   PreciseFlex, Hamilton "vendor #2"); `capableOf` assignment helper.
4. `solve-validate.ts` — wire solver (assign + transport `move` ops + deck layout) → cheap structural
   validate → repair loop (deterministic rules) → compile. Emit structured `Diagnostic`s, count
   `repairIterations`.
5. `opentrons-sim.ts` — detect + run the **real `opentrons_simulate`**; set `simPassed` from it (and
   ONLY it). Handle "not installed" by marking unverified + leaning on fixtures (§9.2).
6. Run `grounding:record` on the seed champion + a few hand-made designs → real committed fixtures.
   **At this point feasibility + the simulator gate are real and cached.**

**Phase C — objective + composition support (≈2 h)**
7. Finish `scoreObjective` against `04`'s exact composite; assert it is **only** reported for
   `simPassed` designs.
8. Confirm `solveAndValidate` is deterministic/idempotent for a fixed design (record twice → identical
   verdict) so `05`'s rebase re-eval is comparable. Record the **baseline-vs-composed branch designs**
   (the A-cheaper / B-layout example, §8) so the split-screen replays.

**Phase D — enrichment + integration & hardening (≈1.5 h)**
9. (Optional, time-permitting) `science-skills/getAssayContext` with fixture-only enrichment;
   verify it degrades to `null` with zero effect on any design or score.
10. Confirm the worker (`02`) turns a `GroundingResult` into an `ExperimentResult` with `objective`,
    `feasible`, `simPassed`, `modelDiff`, `artifactRef`; confirm `outcome:'FAILED'` fires for an
    infeasible/sim-rejected design.
11. Flip to `mode:'replay'`, kill wifi *and* uninstall `opentrons_simulate`, run the full Faculty
    demo from fixtures. Nothing in the grounding path may touch the network or require the simulator
    in replay.

---

## 13. Acceptance criteria

**Functional**
- [ ] `solveAndValidate(cellModel, catalog)` returns a `GroundingResult` conforming **exactly** to
      §3.1, with structured `diagnostics` (never a stack trace).
- [ ] For a feasible, sim-passing design, `protocolRef` points at a **real runnable Opentrons
      protocol** (`out/protocol.py`), and `deckRef`/`bomRef` are present.
- [ ] `scoreObjective(inputs)` is pure (no I/O), returns the `04` composite (LOWER = better), and is
      **never** reported for a design with `simPassed !== true`.
- [ ] A design that fails `opentrons_simulate` yields `feasible/simPassed:false` and maps to
      `outcome:'FAILED'` — never to a weak `DISCARD`.

**Anti-gaming integrity (the point of this doc)**
- [ ] `simPassed` is set **only** by the real `opentrons_simulate` (verified by a test that the cheap
      structural checks can flip it to false but can never set it true).
- [ ] The objective is computed strictly from catalog/model facts (`unit_cost_usd`, `duration_s`,
      `deck_slots`) — no tunable knob can lower it without a genuinely better, still-feasible design.

**Composition support**
- [ ] `solveAndValidate` is deterministic/idempotent: recording the same design twice yields
      byte-identical `feasible`/`simPassed`/`objective` (so `05`'s rebase re-eval is comparable).
- [ ] The A-cheaper / B-layout composed example (§8) is recorded such that the rebased design's
      `simPassed === true` and its objective beats both single-improvement champions.

**De-risk / offline / hardware-free (the ones that matter in the room)**
- [ ] `fixtures/grounding/<designHash>.json` for the demo trajectory exist, are **committed to git**,
      and carry `schemaVersion`.
- [ ] With network disabled **and `opentrons_simulate` uninstalled** and `mode:'replay'`, the full
      demo runs from fixtures (no socket opened, no simulator required — verify).
- [ ] In `mode:'replay'`, a missing fixture **throws a clear, actionable error** (never silently
      returns a verdict or hangs).

**Enrichment posture (Science Skills is secondary)**
- [ ] Removing / failing `science-skills/getAssayContext` (returns `null`) has **zero** effect on any
      design, objective, promotion, or the demo — only narration is reduced.

**Contract hygiene**
- [ ] `GroundingResult`/`ObjectiveInputs` serialize cleanly between cellforge (Python) and the
      orchestrator (TS); `objective`/`feasible`/`simPassed`/`modelDiff` on `ExperimentResult` and the
      `design`/`validate` event types match `00-architecture-and-contracts.md`. Any divergence is
      reconciled in `00` first, not invented here (see §12 seamFlags / **§14**).

---

## 14. Honesty & scope guardrails (read before demoing)

- **cellforge is feasibility today; we add optimization.** Say it plainly: cellforge reaches *one
  feasible* design; Quorum adds the **objective** (cheapest/fastest/smallest among valid designs),
  the **swarm**, and the **composition fix**. Never narrate cellforge as "already optimizing."
- **The composition effect size is MEASURED, not asserted.** `05` measures whether `composed` beats
  `baseline` (champion objective trajectory and `stranded_rate(W)`). If the gap is small, the honest
  floor stands: **the first true-concurrency characterization of an agent-design swarm**, on a real
  simulator. We never claim "we beat Harvard."
- **Anti-gaming is free, and we frame it as free.** The verifier is a real simulator, not a
  leaderboard — there is nothing to overfit. We don't dress this up as a clever defense we built; we
  point out that the grounding *is* the un-gameable arbiter.
- **`opentrons_simulate` validates the Opentrons substrate, not the whole heterogeneous cell.** The
  catalog + solver ground the non-Opentrons instruments (Bio-Rad, microfluidic, PreciseFlex,
  Hamilton). We don't overclaim simulator coverage (§4 caveat).
- **No time/speed framing.** The value is **parallel-design scaling** (compounding vs colliding) + an
  **un-gameable real-simulator verifier** + a **runnable artifact** (`out/protocol.py`). Never
  "hours into minutes" or "faster than a human." Keep all narration on grounding + compounding
  (`05`), per `BUILD-GOAL.md`'s framing rules.
- **Science Skills is a garnish.** Real biology context, optional, never load-bearing. Its absence is
  "less narration," never "a failure."

---

## 15. Open seams to reconcile with sibling docs

1. **Stale `00` on disk.** The committed `00-architecture-and-contracts.md` still shows the ProteinGym
   contracts (`metric`, `getFeatures`, `Event.type:'train_start'`, `dimension:string`). This doc
   conforms to the **converged** contracts from `BUILD-GOAL.md`. `00` must be re-pointed (Champion =
   cell model + `objective`; `ExperimentResult` adds `objective`/`feasible`/`simPassed`/`modelDiff`;
   Event adds `design`/`validate`; `dimension` enum; dispatch input
   `{ assaySpec, champion, proposal, catalog }`; grounding/verifier replaces `getFeatures`) **first**,
   then `02`/`04` follow. Logged in seamFlags.
2. **Exact objective composite** (how cost/throughput/footprint normalize + weight into one
   LOWER-is-better number; whether `repairIterations` enters it) → owned by and locked with
   `04-task-and-metric.md`. W3 imports it; it does not define it.
3. **`dimension` enum ↔ diagnostics / repair families** → lock with `01-orchestrator-and-blackboard.md`
   and `04`. The bandit allocates over `'instrument' | 'assignment' | 'layout' | 'repair' |
   'consolidation'`; W3's structured `Diagnostic.failureClass` is what those map onto.
4. **`modelDiff` / artifact re-applyability for rebase** → confirm with `02` and `05`: the design patch
   and `out/` artifact must carry enough (post-solve model + applied proposal) for `05` to rebase onto
   the current champion and for W3 to **re-`solveAndValidate`** the rebased design.
5. **`opentrons_simulate` install posture in the room** → align with `07-reliability-replay-and-risks.md`:
   committed `fixtures/grounding/*` are the fallback; live simulator is the on-demand "prove it's real"
   switch. Decide whether the P0 real run (`02` §8) is recorded with the simulator installed.
6. **`getAssayContext` provenance in receipts/viz** (if used at all) → align with `06` and `07`;
   recommend fixture-only and treat as cosmetic.
