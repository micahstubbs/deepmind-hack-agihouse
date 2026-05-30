# 04 — Task & Objective (Workstream W4)

**Track 3 — AI for Science** · AGI House × Google DeepMind hackathon · solo, ~36h.
**Build = Quorum (cellforge × AutoScientists, converged).** See `BUILD-GOAL.md` (anchor).

This doc owns **the design task**: what the swarm is actually optimizing, the assay it loads,
the exact **objective** function it minimizes, the **hard feasibility gate** that makes the
objective un-gameable, and the **search space** the agents move through. It is the "what
counts as a *better workcell*" layer. Everything else in the system — the orchestrator
(`01-orchestrator-and-blackboard.md`), the Managed-Agent worker (`02-managed-agent-worker.md`),
the science-skills/grounding layer (`03-science-skills-grounding.md`) — exists to produce a
single number this doc defines: an **objective** (a composite of BOM cost / throughput / deck
footprint, **LOWER = better**) over **valid** heterogeneous workcells, where "valid" means the
candidate passed **cellforge's solver + `opentrons_simulate`**.

> **Honesty contract (applies here especially).** cellforge **today** is constraint
> satisfaction to **one feasible** design — it is **not** a metric optimizer. Quorum *adds*
> the optimizer: an objective, a swarm that searches valid designs, and the composition fix.
> Never write that cellforge "already optimizes." This doc defines the objective the
> convergence introduces, and it is designed to be **real (computed from the actual cell
> model), monotone-improvable, and gated by a real simulator** so that `objective:number` on
> the `Champion` is a meaningful, auditable signal — not a toy. Anti-gaming is **free**:
> `opentrons_simulate` is the arbiter, and you cannot fake a cheaper/faster/tighter design
> that the simulator rejects. Worst case, the swarm never finds a design below the seed
> objective and we still deliver "the first true-concurrency characterization of an
> agent-**design** swarm on a real simulator." That is the floor, and the floor is a
> contribution.
>
> **No time-compression framing anywhere.** The value prop is **parallel-design scaling**
> (improvements compounding vs colliding) + an **un-gameable real-simulator verifier** + a
> **runnable artifact**. Every axis in this doc is **experiment count** (a scaling axis),
> never wall-clock.

Authoritative contract source: `00-architecture-and-contracts.md`. This doc conforms to the
**reframed** Quorum contracts (champion = cell model; `objective`; solver + `opentrons_simulate`
verifier; `feasible`/`simPassed`; modes `baseline`/`composed`; the reframed `Event` shape). The
in-repo `00` is mid-re-point from the old ProteinGym framing; every place this doc depends on a
field the current `00` still spells the old way (`metric`→`objective`, `codeRef`→`cellModelRef`,
`getFeatures`→solver/verifier) is listed in **§11 seam flags** for the integration pass.

---

## 1. What the task is, in one paragraph

We **design a valid laboratory-automation workcell for a given assay**. An *assay* is a DAG of
**Operations** (carrying `sample_ids`) — e.g. a PCR-prep or a repair-demo run — expressed in
cellforge's canonical **CellModel IR** (`model.py`: `Topology` = instruments + transport edges;
`Capabilities` drawn from a catalog; `Process` = the assay DAG). The agent proposes a patch to
the cell model; cellforge's **solver** (`solver.py`) assigns each Operation to a *capable*
instrument, injects transport `move` Operations across the topology edges, and lays out the
**Opentrons deck**; cellforge's **validator** (`validate.py`) runs cheap structural checks and
then the **real `opentrons_simulate`** (a free, hardware-free verifier) if installed. A design
that survives both is **feasible**. Among feasible designs, we score an **objective** —
a composite of **BOM cost** (Σ `Instrument.unit_cost_usd`), **throughput** (from
`Operation.duration_s`), and **deck footprint** (Σ `deck_slots`) — and the swarm searches for
the design that **minimizes** it. The artifact is a **runnable Opentrons Python protocol**
(`compilers/opentrons.py`) plus a deck diagram, BOM, and (act 2) the Diagnostician report.

Why this task and not a scored benchmark: the objective is a **single scalar over valid
designs**, and validity is decided by a **real simulator**, so "better" is unambiguous *and*
un-gameable. That is exactly what a champion/challenger swarm needs — see §6.

---

## 2. The assay (the data / input)

### 2.1 Source of truth — repo fixtures

The task input is an **assay spec**: a cell-model / process description the solver turns into a
workcell. We ship the assay specs as **frozen repo fixtures** so every run is deterministic and
offline-capable (critical for record/replay — `07-reliability-replay-and-risks.md`):

| fixture | what it is | role |
|---|---|---|
| `fixtures/assay_repair_demo.json` | the repair-demo assay (the one cellforge's `design_cell` repair loop is exercised on; triggers VOLUME_EXCEEDS_CAPABILITY / DECK_OVERFLOW / NO_TIPRACK style diagnostics) | **default** assay for the head-to-head sweep + Diagnostician act 2 |
| `fixtures/assay_pcr_prep.json` | a PCR-prep assay (thermocycler + liquid-handling pipeline) | second assay; proves the objective + search space are assay-agnostic |

Each fixture is an **assay**, *not* a finished workcell: it names the Operations, their
`sample_ids`, and the capabilities each Operation requires. The instruments, assignment,
transport `move` ops, and deck layout are **what the solver + the swarm fill in** — i.e. the
fixture defines the *problem*, the search space (§5) defines the *moves*, and `opentrons_simulate`
defines *validity*.

### 2.2 The catalog (the menu of instruments the swarm draws from)

cellforge's **catalog** (`catalog.py`) is the set of instruments a design may use. It is part of
the task input (passed on dispatch as `catalog`, see §7.1) and is the source of the
cost/throughput/footprint signals the objective reads:

| catalog instrument | modelled as | objective-relevant fields |
|---|---|---|
| Opentrons **OT-2** | liquid handler | `unit_cost_usd`, `deck_slots`, per-op `duration_s` |
| Opentrons **Flex** | liquid handler (higher capability/volume; added by repair on VOLUME_EXCEEDS_CAPABILITY/DECK_OVERFLOW) | `unit_cost_usd`, `deck_slots`, `duration_s` |
| **Bio-Rad CFX** | thermocycler | `unit_cost_usd`, `deck_slots`, `duration_s` |
| sealed **microfluidic sub-cell** | sealed sub-cell | `unit_cost_usd`, `deck_slots`, `duration_s` |
| **PreciseFlex** transport arm | transport (services the topology `move` ops) | `unit_cost_usd`, `deck_slots`, `duration_s` |
| **Hamilton STAR** | modelled as **vendor #2** liquid handler | `unit_cost_usd`, `deck_slots`, `duration_s` |

The "vendor #2" Hamilton entry is what makes **heterogeneous** workcells possible (the swarm can
swap a vendor-#1 instrument for a cheaper/faster vendor-#2 one — the canonical composition
example, §5.5).

### 2.3 Local layout

The worker does **not** fetch anything over the network at experiment time. W4 ships the assay
fixtures + the catalog frozen in the repo:

```
fixtures/
  assay_repair_demo.json     # default assay (repair-loop + Diagnostician)
  assay_pcr_prep.json        # second assay (thermocycler pipeline)
  catalog.snapshot.json      # frozen snapshot of catalog.py instruments (cost/slots/durations)
  meta.json                  # { assays:[...], catalogRev, objectiveWeights, seed }
```

> `catalog.snapshot.json` is a frozen dump of `catalog.py` so the displayed BOM/footprint
> numbers and the live `objective` agree, and so replay is exact even if `catalog.py` changes.
> `meta.json.objectiveWeights` pins the exact composite weights (§4.2) — the on-screen objective
> and the data always agree.

### 2.4 Prep / sanity script (W4 deliverable)

`scripts/prep_task.ts` (or `.py`, builder's choice — keep it out of the orchestrator process):
1. Load each assay fixture; assert every Operation's required capability is satisfiable by **at
   least one** catalog instrument (catches an unsolvable assay early).
2. Snapshot `catalog.py` → `catalog.snapshot.json`; assert every catalog instrument has finite
   `unit_cost_usd`, `deck_slots ≥ 0`, and a positive `duration_s` for the ops it can run.
3. Run the **seed solve** for each assay (§5.4) and assert it reaches **FEASIBILITY** (passes
   solver; passes `opentrons_simulate` if installed) — the seed champion must be a real feasible
   design, not a stub.
4. Print, per assay: # Operations, seed BOM cost, seed throughput, seed deck-slot count, and seed
   # repair iterations — paste into the changelog for provenance.

**Acceptance for §2:** both fixtures load; every required capability is catalog-satisfiable; the
seed solve reaches FEASIBILITY for each assay; `catalog.snapshot.json` has finite cost/slots/
durations for all instruments.

---

## 3. The verifier we gate on (solver + `opentrons_simulate`) — replaces "the baseline we climb"

There is **no Spearman, no Kermut, no ProteinGym** here. The old framing's "published number to
climb" is replaced by a **hard feasibility gate**: a candidate workcell only earns an `objective`
if it is **valid**, and validity is decided by cellforge's own pipeline — the **un-gameable
verifier**.

### 3.1 The two-stage gate (from cellforge, verbatim semantics)

1. **Solver (`solver.py`).** Assign each Operation to a *capable* instrument (per the catalog
   `Capabilities`); inject transport `move` Operations along the `Topology` edges; lay out the
   Opentrons deck. A candidate that cannot be assigned/laid-out fails here with a **structured
   diagnostic** (`diagnostics.py`: `code`, `message`, `FailureClass`, op/instrument id — **not** a
   stack trace).
2. **Validator (`validate.py`).** Cheap structural checks first (deck capacity, tiprack presence,
   capability coverage), then — if installed — the **real `opentrons_simulate`**, which actually
   simulates the compiled protocol. This is the **un-gameable** step: a design that *looks*
   cheaper/faster/tighter but doesn't actually run is **rejected**.

A design that passes **both** is `feasible: true` and `simPassed: true` (the latter true only
when `opentrons_simulate` actually ran and accepted; see §4.3 for the "simulator-not-installed"
honesty rule). Only then is its `objective` recorded.

### 3.2 Why this is the anti-gaming guarantee (fix #3, FREE)

cellforge's diagnostics are **structured failure classes**, and `opentrons_simulate` is a real
verifier the agent has **no way to fool**: there is no scalar to over-fit, no held-out label to
leak, no benchmark to memorize. The objective only *exists* for designs the simulator accepts, so
"minimize cost/throughput/footprint" can never be won by a degenerate design — the floor of every
objective is **a protocol that actually runs**. This is the single biggest honesty win of the
convergence and it costs us nothing to claim, because it is the literal behavior of the gate.

### 3.3 We do **not** re-implement Opentrons

`opentrons_simulate` is a free, hardware-free, third-party verifier — we **call** it, we do not
re-implement it. Quorum runs **hardware-free**: no robots in the room, the simulator *is* the
ground truth. (Reliability win — see `07-reliability-replay-and-risks.md`.)

---

## 4. The objective (exact function) — replaces Spearman

The single scored quantity is the **objective**: a composite of **BOM cost / throughput / deck
footprint**, defined so that **LOWER = better**, computed **only for feasible designs**.

### 4.1 The three signals (already present in the cell model)

All three are read directly off the solved cell model — no new instrumentation:

| signal | definition | source field |
|---|---|---|
| **BOM cost** `C` | Σ over instruments in the solved topology of `unit_cost_usd` | `Instrument.unit_cost_usd` |
| **Throughput / makespan** `T` | total run time of the assay DAG (critical-path / sum of op durations incl. injected `move` ops) | `Operation.duration_s` |
| **Deck footprint** `F` | Σ `deck_slots` consumed across the laid-out deck(s) | `Instrument.deck_slots` (deck layout) |

> `T` is the assay's **makespan in seconds** (we minimize run time of the design, computed from
> the solved DAG's durations). It is **not** a wall-clock measurement of our system and carries
> **no** time-compression claim — it is a property *of the designed workcell*, an axis of design
> quality exactly like cost and footprint.

A fourth signal — **# repair iterations** the solver/repair loop needed to reach feasibility
(from cellforge's deterministic repair: add Flex on VOLUME_EXCEEDS_CAPABILITY/DECK_OVERFLOW, add
tiprack on NO_TIPRACK) — is recorded for diagnostics/allocation but is **not** part of the scored
objective by default (it would conflate "hard to make feasible" with "bad design"). It is carried
on the result for the bandit/allocation in `01`/`05` and the viz.

### 4.2 Definition (the composite — `src/task/objective.ts`)

The composite is a **weighted, normalized sum** (lower = better). One implementation, used
everywhere, no per-agent variation. Weights live in `meta.json.objectiveWeights` so the on-screen
number and the data agree.

```ts
// src/task/objective.ts
export type ObjectiveWeights = { cost: number; throughput: number; footprint: number }; // from meta.json
export type DesignSignals    = { costUsd: number; makespanS: number; deckSlots: number };

/**
 * Composite design objective. LOWER = better. Computed ONLY for feasible designs.
 * Each signal is normalized against the SEED design's signals (meta.json) so the three
 * units (USD / seconds / slots) are commensurable and the seed objective ≈ 1.0 by construction.
 */
export function objective(s: DesignSignals, seed: DesignSignals, w: ObjectiveWeights): number {
  const denom = w.cost + w.throughput + w.footprint;
  return (
    w.cost       * (s.costUsd   / seed.costUsd)   +
    w.throughput * (s.makespanS / seed.makespanS) +
    w.footprint  * (s.deckSlots / seed.deckSlots)
  ) / denom;
}
```

- **Normalization against the seed** makes the three signals commensurable and makes the **seed
  champion's objective ≈ 1.0**, so the climb (a *drop* below 1.0) is immediately legible on the
  viz. `seed` signals are frozen in `meta.json` at prep time (§2.4).
- **Default weights** (pin in `meta.json`, state on-screen): `{cost: 0.5, throughput: 0.3,
  footprint: 0.2}` — cost-dominant, the most defensible "cheapest valid workcell" story. The
  weights are a **displayed, pinned choice**, not a hidden knob; changing them changes the
  ranking and we say which weights are shown (mirrors the old doc's "say which scheme is shown"
  discipline).
- This is the `objective:number` carried on `Champion`, on each `ExperimentResult`, and on every
  `result`/`promote` `Event` in the stream (§7.3). **Lower replaces higher** everywhere the old
  doc said "higher is better."

> **Single-objective discipline.** We collapse cost/throughput/footprint into **one** scalar (not
> a Pareto front) so `promote`/`strand`/`rebase` decisions stay a clean scalar comparison — the
> swarm needs a total order. A Pareto/lexicographic variant is an explicit stretch (§9); v1 ships
> the weighted composite.

### 4.3 Evaluation protocol (locked)

- **Feasibility gate first, always.** Compute `objective` **iff** the candidate is `feasible`
  (passed solver + validator). An infeasible candidate has **no** objective and returns
  `outcome:'FAILED'` (per the reframed `ExperimentResult`; `FAILED` = infeasible **or**
  `opentrons_simulate` rejected). A failed design must never silently score a number and look
  like a weak-but-valid result.
- **`simPassed` honesty.** `simPassed: true` **only** when the real `opentrons_simulate` actually
  ran and accepted. If the simulator is **not installed** in an environment, the validator falls
  back to structural checks only; that candidate may be `feasible` (structurally) but `simPassed:
  false`, and the demo/run **states which mode it is in**. The recorded P0/corpus runs
  (`07-…`) are captured **with** `opentrons_simulate` present so the demo's headline rests on the
  real verifier. (Seam flag: the current `00` `ExperimentResult` has no `simPassed`/`feasible`
  fields — §11.)
- **Same assay + same catalog across arms.** The default head-to-head sweep fixes the assay
  (`assay_repair_demo.json`) and the catalog snapshot across baseline vs composed and across all
  concurrency `W` — otherwise `accumulation(W)` is not measuring what we claim.
- **Determinism.** Solver + objective are deterministic given (assay, catalog, design patch).
  `opentrons_simulate` is deterministic for a fixed protocol. Frozen fixtures + a fixed catalog
  snapshot ⇒ record/replay reproduces a run exactly (§7.4, `07-…`).

### 4.4 Objective acceptance (W4 deliverable — `src/task/objective.test.ts`)

- **Seed identity:** `objective(seedSignals, seedSignals, weights) === 1.0` (the seed normalizes
  to 1.0 exactly).
- **Monotone in each signal:** halving `costUsd` (others fixed) strictly lowers the objective;
  same for `makespanS` and `deckSlots`. A strictly-dominated design (cheaper, faster, tighter)
  scores strictly lower.
- **Composition sanity (the headline example, §5.5):** a design that is *both* cheaper (vendor-#2
  swap) *and* tighter (better layout) scores **lower than either single improvement alone** —
  this is the property the composition fix must produce on the composed arm.
- **Feasibility gate:** an infeasible candidate yields **no** objective and `outcome:'FAILED'`;
  asserted by a test that feeds a deliberately broken patch (e.g. a deck overflow the repair is
  disabled for) and checks `feasible === false`, objective unset.
- **Weight wiring:** changing `objectiveWeights` in `meta.json` changes the ranking of two fixed
  designs in the expected direction (cost-heavy weights prefer the cheaper one).

---

## 5. The search space (what the agents optimize)

This is the heart of W4: it defines *what a `proposal` can change*. The orchestrator (`01`)
generates `QueueItem.proposal`s tagged with a `dimension`; the worker (`02`) realizes a proposal
into a **solved, validated cell model** and an `ExperimentResult`. W4 owns the **menu** those
proposals draw from. The menu is deliberately small, discrete, and high-signal so a 36h swarm
makes visible progress and so improvements are **composable** (the whole point of `composed`
mode).

### 5.1 The unit of search is a patch to the CellModel IR

We do **not** invent a new model — we search over **cellforge's canonical cell model**. A
`proposal` is a **patch** to the cell model that cellforge's `design_cell` loop (propose → solve
→ validate → repair) can apply. A design is a small, field-addressable object:

```
{ instruments: [...catalog instrument ids...],   // which instruments are in the topology
  assignment:  { opId -> instrumentId },           // op→instrument mapping (else solver auto-assigns)
  layout:      { instrumentId -> deckSlot(s) },    // deck placement (else solver auto-lays-out)
  repair:      'deterministic' | 'off' | {...},    // repair strategy / which rules are enabled
  consolidation: [ ...merge/reuse decisions... ] } // reuse one instrument across ops vs add another
```

Keeping the design field-addressable is what lets `05`'s **rebase** re-apply a stale-base
winner's patch onto the current champion (rebase = a field-level re-apply + re-solve + re-validate).

### 5.2 The five proposal dimensions

Every `proposal` targets exactly one `dimension`, matching the reframed `QueueItem.dimension`
enum: **`'instrument' | 'assignment' | 'layout' | 'repair' | 'consolidation'`**. This keeps
diffs orthogonal, which is what makes concurrent diffs rebase cleanly.

| `dimension` | what the proposal changes | example `proposal` text | objective lever |
|---|---|---|---|
| `instrument` | swap/add/remove a catalog instrument | "swap OT-2 → Hamilton STAR (vendor #2, cheaper)"; "use Flex instead of two OT-2s" | **cost**, footprint |
| `assignment` | re-assign which instrument runs an op | "move thermocycle ops onto the existing CFX"; "assign liquid-handling to the Flex" | throughput, cost |
| `layout` | change the deck layout | "pack labware into 2 deck slots"; "co-locate tipracks to free a slot" | **footprint**, throughput |
| `repair` | change the repair strategy | "enable add-Flex on DECK_OVERFLOW"; "disable auto-tiprack, hand-place" | feasibility, cost, # iters |
| `consolidation` | merge/reuse instruments across ops | "reuse one OT-2 for prep+dispense instead of two"; "collapse the microfluidic sub-cell" | **cost**, footprint |

These map 1:1 onto the patch fields in §5.1. The solver fills any field the proposal leaves
unspecified (e.g. an `instrument` proposal lets the solver re-do assignment + layout), and the
**validator + `opentrons_simulate` decide whether the move is legal** — so an aggressive cost cut
that breaks the deck is caught and the candidate `FAILED`s (anti-gaming, §3.2).

### 5.3 What each dimension reads (the grounding contract)

The grounding here is **cellforge's catalog + solver + `opentrons_simulate`** — *not* a
`getFeatures()` database call. This is the contract that replaces the old "Science Skills
features" surface:

- `instrument` / `consolidation` read **catalog** (`unit_cost_usd`, `deck_slots`, `duration_s`,
  `Capabilities`) to know what's swappable and what it costs.
- `assignment` reads catalog **`Capabilities`** (an op can only go on a capable instrument) — an
  illegal assignment is a structured diagnostic, not a silent bad score.
- `layout` reads the **deck model** (slot count, labware footprint).
- `repair` reads cellforge's **deterministic repair rules** and the **structured diagnostics**
  (`FailureClass`) the validator emits.
- Every dimension's legality is ultimately decided by **solver + `opentrons_simulate`**.

> **Science Skills are OPTIONAL enrichment, not the core.** `03-science-skills-grounding.md` may
> enrich the *assay's biology* (e.g. annotate what a sample is, cite a protocol) for the
> narration/`proposal` rationale — but the **core grounding/verifier is the simulator**, and the
> objective never depends on a database call. (Seam flag: the current `00` still routes grounding
> through `getFeatures()`; reframed `00` routes it through solver/`opentrons_simulate` — §11.)

`featuresUsed` on `ExperimentResult` is **re-pointed**: for Quorum it records the **catalog
instruments / capabilities the design actually used** (provenance: which vendors/instruments the
champion's win stands on), not database keys. The viz reads it to show "this cheaper champion
swapped in vendor #2 and dropped the microfluidic sub-cell." (Seam flag §11: `02`'s parser
currently validates `featuresUsed ⊆ {alphafold,…,openalex}`; for Quorum the allowed set becomes
catalog instrument/capability ids.)

### 5.4 Seed design (the starting champion, version 0)

The initial `Champion` (version `0`, `cellModelRef` = `seed`) is the **first feasible design**
cellforge's `design_cell` reaches for the assay — i.e. the output of running propose → solve →
validate → **deterministic repair to FEASIBILITY**. This is cellforge's *actual* behavior today
(constraint satisfaction to one feasible design), so the seed is **honest and real**: it is a
workcell that genuinely runs, but is **not yet optimized** (likely over-provisioned — e.g. it
added a Flex and a tiprack to get feasible). Its `objective` normalizes to **1.0** (§4.2), so
there is real headroom for the swarm to drop below 1.0 by swapping in cheaper vendor-#2
instruments, tightening the deck, and consolidating. `cellModelRef` on the `Champion` points at
the serialized seed cell model.

> This is exactly the cellforge→Quorum story made concrete: **cellforge produces the seed (one
> feasible design); Quorum's swarm + objective + composition turn that single feasible design
> into a *minimized* one.**

### 5.5 Why this space composes (the link to the contribution)

The dimensions are orthogonal **by construction**: swapping an instrument (`instrument`),
re-laying-out the deck (`layout`), and consolidating (`consolidation`) are independent edits to
disjoint fields of the design object (§5.1). So when two workers improve on the same `baseVersion`
concurrently, their patches usually touch **disjoint fields** — precisely the condition under
which `05`'s **rebase** can re-apply a stale-base winner's patch onto the new champion and have it
**still help after re-solve + re-validate**.

**The canonical composition example, used everywhere in the series:**

> **Agent A** swaps in a cheaper instrument (`instrument`: OT-2 → Hamilton STAR vendor #2 →
> champion cost drops). **Agent B**, on the same base, improves the deck layout (`layout`: pack
> labware into fewer slots → footprint drops). In **`baseline`** mode, whichever returns second
> either clobbers the first (one improvement lost) or is stranded (its work wasted) — so adding
> agents stops paying off. In **`composed`** mode, B's layout patch is **rebased onto A's cheaper
> champion** and **re-run through solver + `opentrons_simulate`**; if it still validates, **both
> compound** — the champion is now *cheaper AND tighter*, and the simulator **proves** it runs.

That "both compound, provable by the simulator" is the money shot the viz animates (`06`) and the
instruments measure (`05`). W4 guarantees the design object is **small and field-addressable** so
the rebase is a field-level re-apply; W5 owns the merge semantics and conflict policy; the
**re-solve + re-validate** on rebase is W4's `evaluate()` (§7.1).

**Acceptance for §5:** a `proposal` of **each** of the five dimensions can be applied to the seed
champion and produces a **solved + validated** cell model with a finite `objective` (or an honest
`FAILED` if the simulator rejects it); the design object round-trips through JSON; `featuresUsed`
reflects exactly the catalog instruments/capabilities used; the §5.5 A+B patches, applied in
sequence, yield a champion with objective **below** either applied alone.

---

## 6. Why this is a clean optimization task for a swarm

A champion/challenger swarm needs the scored quantity to behave like a coordinate on a design
landscape. Workcell design + the composite objective + the simulator gate satisfies every
requirement:

1. **Single scalar, monotone "better."** One `objective`; **down** is unambiguously better. No
   multi-objective Pareto bookkeeping to muddy `promote`/`strand` decisions (v1 composite).
2. **Un-gameable validity, for free.** `opentrons_simulate` is the arbiter — there is **no**
   benchmark to game, no label to leak. The objective only exists for designs that *actually
   run*. (This **replaces** "a published number to beat"; the gate is stronger than a leaderboard.)
3. **Real headroom from the seed.** §5.4's seed is feasible-but-over-provisioned (objective ≡
   1.0), so swap/layout/consolidate moves have room to *show* on the trajectory.
4. **Objective is robust.** Normalized composite; a worker need not chase exotic gains — dropping
   any one of cost/throughput/footprint while staying feasible lowers it. Fewer ways to "win" for
   the wrong reason (and the wrong-reason wins are simulator-rejected anyway).
5. **Fast experiments.** Solve + validate (+ a real but quick `opentrons_simulate`) per candidate
   ⇒ many experiments in 36h ⇒ trajectories long enough to see baseline-vs-composed **separate**.
6. **Deterministic + offline + hardware-free.** Frozen assay/catalog fixtures + deterministic
   solver + a free local simulator ⇒ record/replay (`07-…`) reproduces a run exactly, so the live
   demo can't be sabotaged by network, hardware, or nondeterminism. **No robots in the room.**
7. **Squarely Track 3.** It is real lab-automation design grounded in a real instrument catalog
   and a real Opentrons simulator, emitting a protocol you could actually run — not a generic ML
   toy dressed as science.

---

## 7. How W4 plugs into the rest of the system

### 7.1 To the worker (`02-managed-agent-worker.md`)

W4 exports `src/task/` as the worker's design substrate. The worker's job (per `02`) is: take the
dispatch input `{ assaySpec, champion (cell model), proposal, catalog }`, apply the `proposal`
patch to `champion.cellModelRef`, run cellforge **propose → solve → validate → repair**, compute
the `objective` from the resulting model, set `feasible`/`simPassed` from the validator, and
return one `ExperimentResult`. W4 owns everything from "design patch" → "objective + feasibility";
W2 owns the Managed-Agent sandboxing, stdout/file parsing, and the `ExperimentResult` envelope.

```ts
// src/task/index.ts (W4 public surface consumed by W2 / W5)
export interface AssaySpec {                 // -> dispatch input.assaySpec
  assayId: 'assay_repair_demo' | 'assay_pcr_prep';
  catalogRev: string;                        // pins catalog.snapshot.json
  objectiveName: 'composite';                // the §4 composite
  seed: number;                              // default from meta.json
}
export function loadAssay(spec: AssaySpec): CellModel;        // the frozen fixture (§2.3)
export function loadCatalog(spec: AssaySpec): Catalog;        // frozen catalog snapshot (§2.2)

/** Apply a proposal patch to a cell model → a new (unsolved) cell model. Field-addressable. */
export function applyOp(model: CellModel, proposal: Proposal): CellModel;

/**
 * THE design pipeline + gate. Runs cellforge propose→solve→validate→repair on `model`,
 * computes the objective from the solved model, and returns the feasibility verdict.
 * In replay (07), `evaluate` is served from the recorded cache keyed by the design hash.
 */
export function evaluate(model: CellModel, spec: AssaySpec): {
  objective: number;            // composite; only meaningful when feasible (else undefined/NaN)
  feasible: boolean;            // passed solver + validator
  simPassed: boolean;           // real opentrons_simulate ran AND accepted
  signals: DesignSignals;       // { costUsd, makespanS, deckSlots } — for the viz/audit
  instrumentsUsed: string[];    // catalog ids actually in the solved topology → featuresUsed
  repairIters: number;          // # repair iterations to feasibility (diagnostics/allocation)
  artifactRef: string;          // out/protocol.py + deck diagram + BOM (§7.4)
  outcome: 'KEEP' | 'FAILED';   // KEEP = candidate w/ objective; FAILED = infeasible/sim-rejected
};
```

> **Managed-Agent boundary reminder (from `00`/`02`).** The agent has **no
> function-calling/structured-output/MCP**. It runs cellforge code in its sandbox and writes
> **stdout + files**; the W2 wrapper runs W4's `evaluate` and parses the result into the typed
> `ExperimentResult`. The deterministic solve/objective/sim-gate lives in **our** code, not in the
> agent — which is also what makes the number (and the feasibility verdict) trustworthy. The
> worker emits `outcome` ∈ `{KEEP, FAILED}` only; `01`/`05` re-label to
> `KEEP/DISCARD/STRANDED/FAILED` against the live champion.

### 7.2 To the grounding layer (`03-science-skills-grounding.md`)

W4 consumes the **catalog + solver + `opentrons_simulate`** as its grounding/verifier — that is
the core, and it lives in W4's `evaluate()`. `03` is **optional enrichment** for the assay's
biology (sample/protocol annotation that grounds an agent's *rationale*, surfaced in
`ExperimentResult.proposal`/notes), **not** a numeric input to the objective and **not** on the
feasibility path. If `03` exposes any signal, it must be insulated so a `03` miss/timeout never
changes `feasible`/`objective`.

### 7.3 To the orchestrator/blackboard (`01`) and concurrency (`05`)

- W4 provides `objective:number`; `01` stores it on `Champion.objective` and in each
  `ExperimentResult`, and emits it on every `result`/`promote` `Event`. **Lower is better** — the
  promote/strand comparisons in `01`/`05` use `<` where the old ProteinGym docs used `>`. (Seam
  flag §11: the reframed `Champion`/`ExperimentResult` carry `objective`/`feasible`/`simPassed`;
  the current in-repo `00`/`01`/`02` still say `metric` and compare with `>`.)
- W4 guarantees the **design object is small and field-addressable** so `05`'s `rebase` step
  (composed mode) can patch a stale-base diff onto the current champion and **re-run `evaluate()`
  (re-solve + re-validate)**. W4 owns `applyOp` + `evaluate`; W4 does **not** decide
  promote/strand/rebase policy — that is `01` (blackboard transitions) and `05` (composition).
- W4 exposes the **`dimension` enum** (`'instrument'|'assignment'|'layout'|'repair'|
  'consolidation'`) that `01` tags proposals with and spreads workers across.

### 7.4 To the viz/demo (`06`) and reliability (`07`)

- `06` draws the `objective` trajectory (descending below the seed's 1.0 line; **no 0.747 line**
  — that was ProteinGym) and the split-screen money shot (baseline clobber/strand vs composed
  rebase). `featuresUsed` (catalog instruments) powers the "which vendors/instruments the win
  stands on" overlay. **Act 2** consumes the Diagnostician report (`diagnostician.py` +
  `pipeline.py`): logs across cell → handoff → LIMS → bioinformatics, sample-identity tracking,
  and localization of the injected break (`silent_drop` / `wrong_id` / `lims_reject`).
- **The artifact** is `out/protocol.py` (a real Opentrons protocol from `compilers/opentrons.py`)
  + a deck diagram + a BOM + the Diagnostician report. `artifactRef` on the result points here.
- `07` record/replay snapshots `(design hash → objective, feasible, simPassed, signals,
  instrumentsUsed, outcome, artifactRef)` so the demo replays a real run deterministically even if
  Managed Agents are flaky live. Because §2/§4/§5 are frozen + deterministic and the simulator is
  local, replay is exact. The recorded corpus is captured **with `opentrons_simulate` installed**
  so the headline rests on the real verifier.

---

## 8. Build order & acceptance (W4 only, ~half a day on the critical path)

1. **`scripts/prep_task.ts`** → frozen `fixtures/*` + `catalog.snapshot.json` (§2.4). *Accept:*
   both assays load; every required capability is catalog-satisfiable; the **seed solve reaches
   FEASIBILITY** for each assay.
2. **`src/task/objective.ts` + tests** (§4). *Accept:* seed identity `=== 1.0`; monotone in each
   of cost/throughput/footprint; infeasible → no objective + `FAILED`; weight wiring flips ranking.
3. **`loadAssay` + `loadCatalog`** (§2.3, §7.1). *Accept:* both assays + the catalog snapshot load
   into the cell-model / catalog shapes cellforge expects.
4. **`applyOp` + `evaluate`** (§5, §7.1). *Accept:* seed design solves + validates (and
   `simPassed` when `opentrons_simulate` is installed); one proposal **per dimension** applies and
   changes the objective (or honestly `FAILED`s); design object JSON round-trips.
5. **Seed champion (version 0)** wired so `01` can load it as the initial `Champion` with
   `cellModelRef` + seed `objective` (= 1.0) set. *Accept:* `Champion` validates against the
   reframed `00` shape (`id`, `version`, `cellModelRef`, `objective`, `feasible`).
6. **One end-to-end smoke:** the §5.5 example — apply A (`instrument`: vendor-#2 swap) then B
   (`layout`) on a fixed seed → champion objective **strictly below either alone**, both `feasible`
   + `simPassed`. *Accept:* objective strictly decreases and both designs pass the simulator —
   the first hard evidence for the §1 honesty contract that the convergence's optimization is real.

**Definition of done for W4:** given an assay, a catalog, a champion cell model, and a `proposal`,
the system deterministically returns an `objective` + `feasible`/`simPassed` + `instrumentsUsed` +
a runnable `out/protocol.py`, offline, hardware-free, reproducibly, with the seed at objective 1.0
and the search space reaching **below** it. Whether the swarm finds the *minimum*, and whether
`composed` beats `baseline`, are results measured in `05`, not promises made here.

---

## 9. Out of scope (v1) / explicit stretches

- **Pareto / lexicographic multi-objective.** v1 ships the single weighted composite (§4.2) for a
  clean total order; a Pareto front (cost-vs-throughput-vs-footprint) is a stretch and would
  complicate `promote`/`strand`.
- **# repair iterations in the scored objective.** Recorded and used for allocation, but not in
  the default composite (it conflates "hard to make feasible" with "bad design"). Folding it in is
  a stretch.
- **Re-implementing Opentrons / running real hardware.** `opentrons_simulate` is the verifier; we
  call it, never re-implement it, and never require a robot. Hardware execution is out of scope by
  design (the artifact is *runnable*, but we don't run it on metal in the demo).
- **A third assay.** The objective + search space are assay-agnostic (`AssaySpec.assayId`), but v1
  ships **only** the two repo fixtures to keep the demo legible. A third assay is a post-demo
  generalization claim, not a v1 deliverable.
- **Non-default objective weights in the headline.** We compute the composite under one pinned
  weight set and display it; alternative weightings are an audit/appendix, not the head-to-head.
- **Deep Science-Skills biology grounding.** `03` enrichment of assay biology is optional and off
  the feasibility/objective path in v1.

---

## 10. References (real)

- **cellforge** — the team's working build (verified from code): canonical CellModel IR
  (`model.py`); `solver.py` (assign ops → capable instruments, inject transport `move` ops, deck
  layout); `validate.py` (structural checks + real `opentrons_simulate`); deterministic
  `repair.py`/`design_cell`; structured `diagnostics.py`; `catalog.py` (Opentrons OT-2/Flex,
  Bio-Rad CFX, sealed microfluidic sub-cell, PreciseFlex transport arm, Hamilton STAR as vendor
  #2); `compilers/opentrons.py` (IR → runnable Opentrons protocol); `diagnostician.py` +
  `pipeline.py` (cell → handoff → LIMS → bioinformatics break localization).
- **Opentrons `opentrons_simulate`** — the free, hardware-free protocol simulator cellforge uses
  as the un-gameable verifier (the Opentrons Python Protocol API toolchain).
- **AutoScientists** — Gao, Fang, Zitnik, *Self-Organizing Agent Teams for Long-Running Scientific
  Experimentation* (arXiv 2605.28655v1) — the shared-state swarm (`p*`, `ℒ`, `ℱ`, `Qₖ`) Quorum
  runs at true concurrency and extends with the composition fix.
- **BUILD-GOAL.md** — the Quorum anchor (cellforge × AutoScientists convergence) this series
  re-points onto.

> **Numbers discipline:** every figure displayed in the demo (seed BOM cost, seed footprint, the
> objective weights, # Operations) is pinned in `fixtures/meta.json` + `catalog.snapshot.json` at
> prep time and cited from there, so the on-screen claim and the data agree. The objective is
> always shown **relative to the seed (1.0)** with the displayed weights stated, and the
> feasibility verdict is always `opentrons_simulate`'s — never asserted.

---

## 11. Seam flags (cross-doc dependencies to resolve in integration)

W4 conforms to the **reframed Quorum contracts** (champion = cell model; `objective`; solver +
`opentrons_simulate` verifier). The in-repo `00`–`07` are mid-re-point from ProteinGym, so these
seams must be reconciled in the integration pass — **`00` is authoritative; fix the siblings to
match once `00` is re-pointed.**

1. **`Champion`/`ExperimentResult` field re-point (W4 ↔ `00` ↔ `01` ↔ `02` ↔ `05`).** This doc
   uses `objective` (not `metric`), `cellModelRef` (not `codeRef`), and adds `feasible` +
   `simPassed`. The current `00`/`01`/`02` still spell these `metric`/`codeRef`/`baseFeaturesRef`
   with no feasibility fields. Re-point `00` first, then propagate. **Highest-risk seam.**
2. **Comparison direction flips to LOWER = better (W4 ↔ `01` ↔ `05`).** Promote/strand/rebase use
   `candidate.objective < champion.objective`. The current `01`/`05` truth tables compare with
   `>` (higher Spearman). Every `>` in the resolve logic becomes `<` for Quorum.
3. **Grounding/verifier replaces `getFeatures()` (W4 ↔ `00` ↔ `03` ↔ `02`).** The core grounding
   is the **catalog + solver + `opentrons_simulate`** inside W4's `evaluate()`, **not** a
   `getFeatures(entityId)` database call. `03` becomes optional biology enrichment. The dispatch
   input becomes `{ assaySpec, champion, proposal, catalog }` (not
   `{ taskSpec, champion, proposal, scienceSkills }`). Reconcile the dispatch shape in `00`/`02`.
4. **`featuresUsed` vocabulary re-point (W4 ↔ `02` ↔ `06`).** For Quorum, `featuresUsed` records
   **catalog instrument/capability ids** (provenance of which vendors the champion uses), not
   `{alphafold,uniprot,interpro,clinvar,alphagenome,openalex}`. `02`'s parser must validate
   against the catalog id set; `06`'s "which databases the win stands on" overlay becomes "which
   vendors/instruments the win stands on."
5. **`dimension` enum (W4 ↔ `01` ↔ `00`).** Quorum dimensions are
   `'instrument'|'assignment'|'layout'|'repair'|'consolidation'`. The current docs reference
   feature/model/hyperparam dimensions. `01`'s proposal generator + `00`'s `QueueItem.dimension`
   must adopt the new enum. Note the reframe also introduces a `'consolidation'` dimension used by
   the composition/`rebase` story.
6. **`Event` shape re-point (W4 ↔ `00` ↔ `01`/`05` ↔ `06`).** The reframed `Event` adds
   `type:'design'|'validate'` and keeps `spawn|claim|result|promote|strand|rebase`, with
   `objective?` (not `metric?`). The current in-repo `00`/`02`/`05` use `train_start` and
   `metric?`. Reconcile event types + the metric→objective field name; W4 emits `objective` on
   `result`/`promote`. (Map: cellforge solve = `design`, validate/sim = `validate`.)
7. **`evaluate()` is the rebase re-eval (W4 ↔ `05`).** `05`'s `rebaseAndRetrain` must call W4's
   `evaluate()` (re-solve + re-validate the rebased patch) on the **same assay + catalog snapshot**
   so the rebased objective is directly comparable, and must serve from the replay cache offline.
   The artifact `out/protocol.py` must carry enough of the solved design for a rebase to re-apply
   the patch (the `05`↔`02` `artifactRef` schema seam, now keyed on the cell model).
8. **`simPassed` honesty + simulator availability (W4 ↔ `07`).** `simPassed:true` requires the
   real `opentrons_simulate`. The recorded P0/corpus runs (`07`) must be captured **with** the
   simulator installed so the headline rests on it; environments without it run structural-only
   and must say so on-screen. `07`'s cache key is the **design hash**, not a `(yPred,yTrue)` pair.
