# 05 — Concurrency, Composition, and the Contribution

**Workstream W5 — THE CONTRIBUTION.**
This is the doc that defines *why Quorum is more than a wrapper on cellforge*. Everything else in the series exists to make this measurable. Read it alongside:

- [`00-architecture-and-contracts.md`](./00-architecture-and-contracts.md) — authoritative type/event shapes (this doc conforms to it; never invents alternatives).
- [`01-orchestrator-and-blackboard.md`](./01-orchestrator-and-blackboard.md) — the orchestrator loop and Blackboard store (champion cell model `p*`, log `ℒ`, forum `ℱ`, team queues `Qₖ`) that this doc's modes plug into.
- [`02-managed-agent-worker.md`](./02-managed-agent-worker.md) — the Managed-Agent design worker that runs cellforge's propose→solve→validate→repair loop and produces the `ExperimentResult` this doc consumes.
- [`03-science-skills-grounding.md`](./03-science-skills-grounding.md) — the **catalog + solver + `opentrons_simulate`** grounding/verifier, plus *optional* Science-Skills assay enrichment.
- [`04-task-and-metric.md`](./04-task-and-metric.md) — the assay-design task, the **composite `objective`** (BOM cost / throughput / deck footprint; **lower = better**), and the `cellModelRef` / `modelDiff` model this doc rebases.
- [`06-faculty-viz-and-demo.md`](./06-faculty-viz-and-demo.md) — the "Faculty" viz (30 live sandboxes) that consumes **only** the `Event` stream this doc emits, plus Act 2's Diagnostician.
- [`07-reliability-replay-and-risks.md`](./07-reliability-replay-and-risks.md) — the record/replay harness this doc is de-risked by; cellforge runs **hardware-free**, which is a major reliability win.

---

## 1. The contribution, stated precisely

Quorum is **cellforge × AutoScientists, converged.** cellforge today is a **single** agent that runs `design_cell` — propose a patch → solve (assign each op to a capable instrument, inject transport `move` ops, lay out the Opentrons deck) → validate (cheap structural checks, then the **real `opentrons_simulate`** if installed) → repair (deterministic rules) → loop **to feasibility**, then compile the IR to a runnable Opentrons protocol. **cellforge is constraint-satisfaction to ONE feasible design — it is NOT a metric optimizer.** We say this in every doc.

The convergence turns that one trajectory into a **swarm** of design agents — each a **Google Managed Agent** — that concurrently explores the space of *valid* heterogeneous workcells and converges on the **best** one (lowest BOM cost / highest throughput / smallest deck footprint), grounded the whole way by cellforge's solver + `opentrons_simulate` as an **un-gameable verifier**, emitting a runnable `out/protocol.py`. On top of the AutoScientists shared-state design we make **two** concrete improvements, **both measured, neither asserted**:

1. **True concurrency + composition (this doc).** AutoScientists' own evaluation pinned a single GPU and ran experiments **sequentially**. We run the swarm at **true concurrency** (`W` Managed-Agent designers exploring at once) and add the mechanism their design lacks: a **rebase/compose** step that re-applies a stale-base winner's **design patch** onto the *current* champion cell model — and **re-runs the solver + `opentrons_simulate`** — before promotion, so concurrent improvements **compound** instead of colliding.

2. **Optimization + grounded verification (specified across [`03`](./03-science-skills-grounding.md)/[`04`](./04-task-and-metric.md), measured against this doc's instruments).** The convergence adds the `objective` cellforge never had (cheapest/fastest/smallest among *valid* designs) and makes the solver + `opentrons_simulate` the arbiter. Anti-gaming is therefore **free**: there is no scorable benchmark to game — a design either passes the simulator or it does not. This doc's instruments (`stranded_rate`, `accumulation`) are mode-agnostic, so the same harness quantifies the lift.

**The honest claim.** We do **not** claim "we beat Harvard." We do **not** claim cellforge "already optimizes" — it doesn't; we add that. We claim:

> The composition fix is **measured** head-to-head against the unmodified clobber/strand behavior, swept over concurrency `W`. The effect size is whatever the numbers say.

**The floor.** If the composed mode shows **no** advantage in our run window, the project is still **the first true-concurrency characterization of an agent-design swarm** — a result the AutoScientists paper does not have, on a **real simulator** rather than a gameable benchmark. That floor is non-negotiable and is what makes the build de-risked (see §9, §10).

### 1.1 The composition gap, concretely

The swarm advances a single **champion cell model** on a shared Blackboard (AutoScientists' `p*`). With `W > 1` workers, a worker claims the champion at `version = v`, runs cellforge's propose→solve→validate→repair loop on a design patch for a while, and returns. Meanwhile the champion may have advanced to `v+k`. In the unmodified system the worker's candidate is compared to the *current* champion **in absolute terms**:

- If the candidate's absolute `objective` beats `champion.objective` (lower is better), it **clobbers** the champion — silently throwing away the `k` design improvements that landed while it ran.
- If it loses in absolute terms, it is **discarded** — even though it was a *real* improvement over its own base `v`. That improvement is **stranded**: never composed, never recovered.

Either way, **parallelism yields diminishing returns**: adding workers raises the stranded rate without raising the champion trajectory proportionally. That is the gap the AutoScientists evaluation never exercised because it ran sequentially. Our `'composed'` mode closes it by treating a worker's result as a **design patch over its base version** — re-applied to the current champion cell model and **re-verified by the solver + `opentrons_simulate`** — not an absolute replacement (§3).

---

## 2. The two modes (exact contract)

Both modes are selected by `mode: 'baseline' | 'composed'` (see [`00`](./00-architecture-and-contracts.md) MODES). The mode is set **once per run** and stamped on every `Event` and `ExperimentResult` so the viz and the metrics can separate the two arms. The orchestrator ([`01`](./01-orchestrator-and-blackboard.md)) calls exactly one function — `resolveResult(result, blackboard, mode)` — at the moment a worker returns; that function is the entire behavioral difference between the two modes.

> **`objective` direction (binding, from [`04`](./04-task-and-metric.md)).** `objective` is a composite of BOM cost / throughput / deck footprint where **LOWER = better**. So "beats the champion" means **`objective < champion.objective`** everywhere in this doc. `04` owns the exact composite (and the sign convention that turns "higher throughput" into a lower composite). Every comparison below uses `<`.

### 2.1 `'baseline'` — current AutoScientists behavior (clobber / strand)

On a worker returning an `ExperimentResult` the worker proposes as `KEEP` (i.e., the candidate is **feasible** — passed solver + `opentrons_simulate` — and improved its **own** base `v`):

```
if result.objective < champion.objective:
    PROMOTE  (clobber): champion := { ...candidate, version: champion.version + 1 }
    final outcome := 'KEEP'
    emit Event 'promote'
else if result.baseVersion != champion.version:
    DISCARD as STRANDED: a real win over its base, lost because the base moved
    final outcome := 'STRANDED'
    emit Event 'strand'
else:
    DISCARD: lost on its own current base, nothing salvageable
    final outcome := 'DISCARD'
    (no rebase/strand/promote event; 'result' event already fired)
```

Key point: **baseline never rebases.** A `KEEP` whose `baseVersion != champion.version` that loses in absolute terms is recorded `outcome: 'STRANDED'`. This is the behavior we are characterizing and improving on — not a strawman; it is the literal semantics of "compare candidate to current champion, replace if its objective is better."

### 2.2 `'composed'` — THE FIX (rebase / re-solve / re-validate)

Same trigger (worker returned a feasible `KEEP` over its own base). The difference is the stale-base branch:

```
if result.baseVersion == champion.version:
    # nothing moved under us — same decision as baseline
    if result.objective < champion.objective: PROMOTE; outcome := 'KEEP'; emit 'promote'
    else: DISCARD; outcome := 'DISCARD'
else:
    # base moved while we designed → REBASE instead of strand
    emit Event 'rebase'
    rebased := rebaseAndRevalidate(result, champion)   # §3 — re-apply patch, re-solve, re-simulate
    if rebased.feasible AND rebased.objective < champion.objective:
        PROMOTE: champion := { ...rebased.candidate, version: champion.version + 1 }
        outcome := 'KEEP'; emit 'promote'
    else:
        DISCARD: rebase didn't help / didn't pass the simulator on the new base
        outcome := 'DISCARD'   # NOT 'STRANDED' — we tried to compose
```

So in `'composed'` mode the `'STRANDED'` outcome is **structurally unreachable** for a `KEEP` (every stale-base winner is rebased). A composed run that records zero strands is therefore the *signature* of the fix working; comparing that against the baseline arm's stranded count is the headline of `stranded_rate(W)` (§5).

> **The verifier is the gate, not a score.** Promotion in composed mode requires **`rebased.feasible`** — i.e. the rebased cell model passed the solver and `opentrons_simulate`. A rebase that *lowers* the objective but no longer simulates is **not** promoted (it's a `DISCARD`). This is what makes the contribution un-gameable: you cannot win by emitting a cheaper-but-infeasible design; the real simulator vetoes it.

> **Outcome bookkeeping.** `outcome` on the persisted `ExperimentResult` is the **final** disposition after `resolveResult`, taken from the exact enum in [`00`](./00-architecture-and-contracts.md): `'KEEP' | 'DISCARD' | 'STRANDED' | 'FAILED'`. `'FAILED'` means **infeasible or `opentrons_simulate` rejected** (or a sandbox/run error) — it is owned by the worker ([`02`](./02-managed-agent-worker.md)) and short-circuits `resolveResult` (no promote/rebase/strand; emit `'result'` with the failed outcome and move on). This doc never produces `'FAILED'`; it only routes the three success-path outcomes (`KEEP`/`DISCARD`/`STRANDED`).

---

## 3. The rebase-and-revalidate step (the heart of `'composed'`)

`rebaseAndRevalidate(staleResult, champion)` re-applies a stale-base winner's **design patch** onto the **current** champion cell model, **re-runs cellforge's solver and `opentrons_simulate`**, and returns a candidate to compare against `champion.objective`.

### 3.1 What "the patch" is

The diff model is defined by [`04-task-and-metric.md`](./04-task-and-metric.md) and surfaced on the Blackboard via two refs that travel on every `Champion` and every `proposal`:

- `cellModelRef` — pointer to the cell-model IR variant the experiment produced (a content-addressed file/dir in the artifact store; see [`07`](./07-reliability-replay-and-risks.md) for the store). The IR is the canonical `model.py` shape: **Topology** (instruments + transport edges) + **Capabilities** (from the catalog) + **Process** (the assay DAG of Operations carrying `sample_ids`).
- `modelDiff` — the concrete patch the candidate applied **on top of** its base (the change the worker made before solve/validate).

A worker's `ExperimentResult.proposal` carries the `dimension` it modified plus the concrete change. The **patch** is: *"the transformation from `cellModelRef@v` to this candidate, expressed in the `dimension`."* In practice (hackathon scope) a patch is one of a small, enumerated set of **composable cell-model operations** the search space defines in [`04`](./04-task-and-metric.md), one per `dimension` ([`00`](./00-architecture-and-contracts.md) QueueItem `dimension: 'instrument'|'assignment'|'layout'|'repair'|'consolidation'`):

- **`instrument`** — `add_instrument(catalogId)` / `swap_instrument(oldId, catalogId)` / `remove_instrument(id)`: a Topology op. `catalogId` is drawn from cellforge's catalog (Opentrons OT-2 / Flex, Bio-Rad CFX thermocycler, sealed microfluidic sub-cell, PreciseFlex transport arm, Hamilton STAR as "vendor #2"). This is the op that lets agent A "swap in a cheaper instrument."
- **`assignment`** — `assign_op(opId, instrumentId)`: re-binds an Operation in the Process to a *capable* instrument (the solver's core job), which can change BOM/throughput/transport.
- **`layout`** — `set_deck_slot(instrumentId, slot)` / `relayout()`: a deck-placement op (the Opentrons deck the solver lays out). This is the op that lets agent B "improve the deck layout."
- **`repair`** — `apply_repair(diagnosticCode)`: one of cellforge's deterministic repairs surfaced as a proposable move (e.g. *add an Opentrons Flex* on `VOLUME_EXCEEDS_CAPABILITY` / `DECK_OVERFLOW`, *add a tiprack* on `NO_TIPRACK`).
- **`consolidation`** — `merge_instruments(...)` / `drop_redundant(...)`: removes slack a concurrent improvement left behind (e.g. two agents each added an instrument that one can now cover) to lower cost/footprint.

These ops **commute** with champion advancement in the common case (different dimensions touch different instruments / deck slots / ops), which is exactly why rebase is usually a *re-apply + re-solve*, not a *merge conflict*.

### 3.2 The algorithm

```ts
function rebaseAndRevalidate(stale: ExperimentResult, champion: Champion): {
  candidate: { cellModelRef: string; objective: number; feasible: boolean };
} {
  // 1. Extract the patch the stale winner applied to ITS base (champion@stale.baseVersion).
  const patch = parsePatch(stale.modelDiff, stale.proposal);   // → {dimension, target, value}

  // 2. Detect conflict against the current champion cell model.
  //    Conflict = the patch's target instrument/slot/op was ALSO changed between
  //    stale.baseVersion and champion.version (overlapping dimension on the IR).
  if (conflicts(patch, champion)) {
    // Cheap structural merge first; if it doesn't resolve, fall back to re-deriving the
    // patch semantically (see §3.3). A true unresolved conflict returns null → caller
    // treats as DISCARD (NOT strand — we attempted to compose).
    const merged = tryMerge(patch, champion);
    if (!merged) return DISCARD_SENTINEL;
    patch = merged;
  }

  // 3. Re-apply the patch onto the CURRENT champion's cell model → a new IR.
  const rebasedIR = applyPatch(champion.cellModelRef, patch);

  // 4. RE-SOLVE: assign each op to a capable instrument, inject transport 'move' ops,
  //    re-lay-out the deck. (cellforge solver.py, owned by 04.)
  const solved = solve(rebasedIR);                              // 04.solve()

  // 5. RE-VALIDATE: cheap structural checks, then the REAL opentrons_simulate.
  //    feasible iff it passes; objective computed from the solved model
  //    (BOM cost via Instrument.unit_cost_usd, throughput via Operation.duration_s,
  //     footprint via deck_slots, plus #repair-iterations). (validate.py + 04.objective.)
  const { feasible, objective } = validate(solved);            // 04.validate()/04.objective()
  const candidateRef = persist(solved);                        // content-addressed IR ref

  return { candidate: { cellModelRef: candidateRef, objective, feasible } };
}
```

**Where the re-solve runs (de-risk decision).** Re-applying a single enumerated patch to the current champion, re-running the solver, and re-running `opentrons_simulate` is a *cheap, deterministic, hardware-free* operation (cellforge runs **without robots** — `opentrons_simulate` is a real, free verifier). So `rebaseAndRevalidate` runs **in the orchestrator process** against the task harness from [`04`](./04-task-and-metric.md) (`applyPatch`, `solve`, `validate`, `objective`). This is deliberate:

- It keeps the fix **fast and synchronous** at promotion time (no second Managed-Agent sandbox round-trip), so the champion's cost/throughput trajectory advances visibly during the demo.
- It keeps the fix **honest and reproducible**: the rebase re-uses the exact same solver + `opentrons_simulate` path as the original worker run, so the rebased objective is directly comparable and the feasibility verdict is the *same un-gameable verifier*.
- In replay mode ([`07`](./07-reliability-replay-and-risks.md)) `solve()`/`validate()` are served from the recorded result cache keyed by `cellModelRef` (and the recorded `opentrons_simulate` verdict), so rebase is fully deterministic offline.

> **Why not have the worker rebase?** Because the worker ([`02`](./02-managed-agent-worker.md)) is a Managed Agent with **no function-calling/structured-output** and no view of the live champion — it only knows the `champion` snapshot it was dispatched with. Composition is fundamentally an **orchestrator** concern: only the orchestrator sees the current champion cell model at the moment of return. Keeping rebase in the orchestrator is what makes this an architectural fix, not a prompt trick.

### 3.3 Conflict handling (kept honest, kept small)

Three tiers, in order:

1. **No overlap (common):** the patch's target instrument / deck slot / op is untouched by the champion's advance. Re-apply verbatim, re-solve, re-simulate. ~Most rebases.
2. **Resolvable overlap:** both changed the *same* target but the patch is idempotent/commutative under re-derivation (e.g., both added the same instrument → the champion already has it → the rebase is a no-op and the candidate equals the champion; record `DISCARD`, no harm). Or it's a deck-slot set that the solver can simply re-lay-out around — re-derive from the dimension and let `solve()` reconcile placement.
3. **Unresolved conflict:** the patch cannot be meaningfully re-applied (e.g., it re-assigned an op to an instrument the champion has since removed, or it relayouts a slot the champion now occupies with something incompatible). Return `DISCARD_SENTINEL` → final outcome `'DISCARD'`. **Critically, this is still not `'STRANDED'`** — the point of `'composed'` is that we *attempted* composition; a discard-after-rebase is an honest "the merge didn't compose / didn't simulate," not a stranded improvement.

We log the conflict tier on the `'rebase'` event's adjacent `ExperimentResult.proposal` audit field (free-text) for the demo narration, but the **typed** `Event`/`ExperimentResult` shapes never change.

---

## 4. How both modes produce the Event stream

The viz ([`06`](./06-faculty-viz-and-demo.md)) consumes **only** the append-only `Event` stream. Every event carries `mode` so the split-screen (baseline arm vs composed arm) is a pure filter. The exact `Event` shape (from [`00`](./00-architecture-and-contracts.md)):

```ts
Event = {
  type: 'spawn'|'claim'|'design'|'validate'|'result'|'promote'|'strand'|'rebase',
  agentId: string,
  expId?: string,
  objective?: number,   // composite cost/throughput/footprint, LOWER = better
  version?: number,     // int — the relevant Champion.version
  mode: 'baseline'|'composed',
  ts: number
}
```

### 4.1 Emission map (this doc owns `result`, `promote`, `strand`, `rebase`)

The orchestrator ([`01`](./01-orchestrator-and-blackboard.md)) emits `spawn`/`claim`/`design`/`validate` around dispatch (claim → worker designs → solver+simulator validates). **W5's `resolveResult` owns the back half** and emits exactly these, in this order, per returned experiment:

| Situation | Events emitted (in order) | `outcome` on persisted `ExperimentResult` |
|---|---|---|
| Worker returns (any) | `result` `{objective, version: result.baseVersion, expId}` | (worker-proposed; refined below) |
| Promote (fresh base, wins) | `result` → `promote` `{objective, version: newVersion}` | `KEEP` |
| Promote (clobber, baseline, stale base wins absolute) | `result` → `promote` `{objective, version: newVersion}` | `KEEP` |
| Stale base, **baseline**, loses | `result` → `strand` `{objective, version: result.baseVersion}` | `STRANDED` |
| Stale base, **composed**, rebase feasible + wins | `result` → `rebase` `{version: champion.version}` → `promote` `{objective: rebasedObjective, version: newVersion}` | `KEEP` |
| Stale base, **composed**, rebase loses / infeasible / conflicts | `result` → `rebase` `{version: champion.version}` | `DISCARD` |
| Lost on own fresh base (either mode) | `result` | `DISCARD` |
| Worker infeasible / `opentrons_simulate` rejected / errored | `result` `{outcome FAILED}` | `FAILED` |

This table is the **single source of truth** for what the viz will animate. The money-shot follows directly from it:

- **Baseline arm:** `strand` events fire as `W` grows → the viz draws those workers' nodes **red / stranded**, and the champion's cost/throughput line plateaus.
- **Composed arm:** `rebase` events fire where baseline would have stranded → the viz draws the worker's patch **re-stacking onto the champion cell model**, the solver+simulator re-verifying, immediately followed by `promote` → the champion line **keeps improving** (cost dropping / throughput rising → composite `objective` falling).

### 4.2 The `promote` event carries the improving objective

`promote.objective` is always the **newly promoted champion's** `objective` (post-rebase-and-revalidate in composed mode, the candidate's absolute objective in baseline clobber). So the viz's "champion objective improving" line is literally `events.filter(e => e.type==='promote').map(e => e.objective)` per `mode` (a **descending** curve, since lower is better). No separate metric channel is needed — see [`06`](./06-faculty-viz-and-demo.md) §accumulation-plot. (`06` may decompose the composite back into cost / throughput / footprint sub-traces for the demo; the promotion `objective` is the canonical scalar.)

### 4.3 Append-only discipline

`resolveResult` **appends** events and **never mutates** prior ones (replay safety, [`07`](./07-reliability-replay-and-risks.md)). The champion mutation on the Blackboard is a separate concern owned by [`01`](./01-orchestrator-and-blackboard.md)'s store; `resolveResult` returns the new champion (or `null` for no-promote) and the orchestrator commits it. This keeps W5 a **pure function of `(result, championSnapshot, mode)`** → `(events[], newChampion?)`, which is what makes it unit-testable (§8) and replay-deterministic.

---

## 5. The two instruments

Both instruments are computed **offline from the recorded `Event` stream + `ExperimentResult` log** (so they work identically live and in replay). They are defined exactly as in [`00`](./00-architecture-and-contracts.md) INSTRUMENTS.

### 5.1 `stranded_rate(W)`

```
stranded_rate(W) = strandedExperiments / totalExperiments   at concurrency W
```

- `strandedExperiments` = count of `ExperimentResult` with `outcome === 'STRANDED'` in that run.
- `totalExperiments` = count of all `ExperimentResult` with a non-`FAILED` outcome in that run (KEEP + DISCARD + STRANDED). We exclude `FAILED` so worker/sandbox flakiness and simulator rejections don't pollute the composition signal; this exclusion is stated in the demo.

**Expected shape (hypothesis, to be measured):** for `'baseline'`, `stranded_rate` **rises** with `W` (more workers racing the champion cell model → more stale-base losers). For `'composed'`, `stranded_rate(W) ≈ 0` for all `W` by construction (strand is unreachable on a `KEEP`). The **gap between the two curves** is the cleanest single number for "the fix is doing something." We report it as a table and a small line chart.

> Honesty note: `stranded_rate('composed') ≈ 0` is **definitional**, not an achievement on its own — it just says "we never strand." The *achievement* is whether killing strands **also** improves the champion design, which is what `accumulation(W)` measures. We always present the two together so the definitional zero is never oversold.

### 5.2 `accumulation(W)`

```
accumulation(W) = champion.objective trajectory over experiments at concurrency W
                  (baseline vs composed, swept over W)
```

- The trajectory is the ordered sequence of `promote.objective` values (the champion's composite cost/throughput/footprint after each promotion), indexed by **experiment count** (x-axis = number of completed experiments, not wall-clock — this is a *scaling* characterization, never a speed one; see Framing §7). Because lower is better, a winning trajectory **descends** faster.
- Swept over `W ∈ {1, 2, 4, 8}` (and as high as the sandbox budget allows — the demo targets **30** live sandboxes; see §6.3), for each `mode`.

**Expected shape (hypothesis, to be measured):** at `W = 1`, baseline and composed should be ~identical (no concurrency → nothing to strand → nothing to rebase; this is a **sanity check** — if they diverge at `W=1` we have a bug). As `W` grows, the composed champion trajectory should reach a **lower objective for the same number of experiments** because stranded design improvements are recovered and **compounded**. The **headline plot** is: for fixed large `W`, composed champion `objective` vs experiment-count falling **below** baseline's plateauing curve.

### 5.3 The two together = the contribution figure

The contribution is one figure (drawn by [`06`](./06-faculty-viz-and-demo.md)) with two panels:

1. `stranded_rate(W)` — baseline rising, composed flat at zero.
2. `accumulation(W)` for the largest swept `W` — composed objective falling below baseline.

If panel 2 shows a real gap, we have improvement #1. If it shows none, panel 1 + the sweep still constitute **the first concurrency characterization** (§9). Either way the figure is honest and the demo has a defined punchline.

### 5.4 The composition example we use everywhere

The canonical, demo-able instance of compounding (use this exact story in slides, narration, and the viz caption):

- **Agent A** explores `dimension: 'instrument'` and **swaps in a cheaper instrument** (e.g. replaces a higher-cost liquid handler with a unit whose `unit_cost_usd` is lower but still *capable* of the assigned ops). A's design solves and **passes `opentrons_simulate`**; it lowers BOM cost. A promotes → champion advances to `v+1`.
- **Agent B**, dispatched on base `v`, explores `dimension: 'layout'` and **improves the deck layout** (tighter packing → fewer `deck_slots` → smaller footprint, possibly faster transport). B's design also solves and passes the simulator on base `v`.
- **Baseline:** B returns on a stale base. Its absolute objective is compared to the *now-cheaper* champion `v+1`. Either B **clobbers** A (throwing away A's cheaper instrument) **or** B is **stranded** (throwing away B's tighter layout). One improvement is lost. Parallelism leaked.
- **Composed (THE FIX):** B is **rebased** — B's layout patch is re-applied onto A's cheaper champion cell model, then the solver re-assigns ops and `opentrons_simulate` re-verifies. The result is **both cheaper AND tighter**, and it is **provable by the simulator** (it actually runs). Both improvements compound; the champion objective falls further than either alone.

This is the head-to-head the split-screen renders and the `accumulation(W)` gap quantifies: *the same two agents, one mode strands/clobbers, the other compounds — and the simulator certifies the composed result is real.*

---

## 6. Head-to-head experiment design

### 6.1 What we hold fixed across arms (so the only variable is the mode)

To make the comparison fair, **everything except `mode` is identical** between the baseline and composed arms of a given `W`:

- Same **assay task + objective** ([`04`](./04-task-and-metric.md)): the same `assaySpec`, the same composite `objective` (cost/throughput/footprint, lower = better) computed by the same `solve()`/`validate()` path. Champion seed cell model is the same starting design.
- Same **proposal stream / search space**: the orchestrator's proposal generator (**Gemini 3.5 Flash**, [`01`](./01-orchestrator-and-blackboard.md)) is **seeded deterministically** so both arms see the *same sequence of patches across the same dimensions in the same order*. This is the single most important fairness control — without it, the arms explore different design spaces and the comparison is meaningless.
- Same **catalog** ([`03`](./03-science-skills-grounding.md) grounding): both arms draw instruments from the identical cellforge catalog (OT-2/Flex, Bio-Rad CFX, microfluidic sub-cell, PreciseFlex, Hamilton STAR), so cost/capability data is byte-identical.
- Same **worker model + sandbox config** ([`02`](./02-managed-agent-worker.md)): same Managed-Agent revision (`Api-Revision: 2026-05-20`), same prompt template, same per-experiment compute budget, same `opentrons_simulate` version.
- Same **concurrency `W`** and same **total experiment budget** `E` (we run until `E` experiments complete, not until wall-clock).

The **only** difference is the `resolveResult` branch (clobber/strand vs rebase-and-revalidate). This is what lets us attribute any `accumulation` gap to composition specifically.

### 6.2 The sweep

For each `W ∈ {1, 2, 4, 8}` (extend upward toward the 30-sandbox demo target as budget allows):

```
for W in [1, 2, 4, 8]:
    for mode in ['baseline', 'composed']:
        seed RNG := FIXED_SEED          # identical proposal/dimension stream per (W, mode)
        run swarm at concurrency W, mode, until E experiments complete
        record: full Event stream + ExperimentResult log → runs/{mode}-W{W}.jsonl
compute stranded_rate(W) and accumulation(W) for every (mode, W)
emit contribution figure
```

`E` (total experiments per run) is sized so each run finishes inside the demo/budget window — see [`07`](./07-reliability-replay-and-risks.md) for the recorded-run budget. Default target: `E = 24` experiments per run (enough promotions to show a descending objective trajectory; tune in §10 acceptance).

> **Replicates (if budget allows).** Because Managed-Agent worker results have stochasticity, a single run per `(mode, W)` is anecdote, not measurement. If sandbox budget permits, run `R = 3` replicates per cell with seeds `{S, S+1, S+2}` and report mean ± spread on both instruments. If budget does **not** permit live replicates, we still get rigor: the **recorded** runs ([`07`](./07-reliability-replay-and-risks.md)) are replayed deterministically, and we generate the sweep from a recorded corpus that *does* have replicates (recorded once, replayed many times for the demo). This is the primary de-risk for the contribution figure. cellforge being **hardware-free** (the verifier is `opentrons_simulate`, free and local) is what makes recording the corpus cheap.

### 6.3 Concurrency `W` is real, not simulated

`W` is the number of **live Managed-Agent sandboxes designing simultaneously** (the orchestrator dispatches `W` `QueueItem`s with `status: 'claimed'` before awaiting any return). The demo runs **30** such sandboxes designing in parallel. This is the thing AutoScientists never did. The orchestrator's claim/dispatch loop is owned by [`01`](./01-orchestrator-and-blackboard.md); W5 only requires that `result.baseVersion` faithfully records *which champion cell-model version the worker actually designed on* — that field is the entire basis of strand/rebase detection, so [`01`](./01-orchestrator-and-blackboard.md) must stamp `baseVersion` at **claim** time (the version the worker is dispatched with), and the worker must echo it back unchanged in its `ExperimentResult` ([`02`](./02-managed-agent-worker.md)).

> **Contract dependency (flag):** the integrity of every number in this doc rests on `baseVersion` being stamped at claim and round-tripped untouched. See seamFlags.

---

## 7. Honest framing (binding on this doc and the demo)

These are **rules**, not vibes:

1. **No time-compression language, anywhere.** The value prop is **parallel-design scaling** — concurrent design improvements *compounding* vs *colliding* — plus an **un-gameable real-simulator verifier** and a **runnable artifact** (`out/protocol.py`). We **never** say "hours into minutes," "compress hours," "saves time," or frame any axis as wall-clock speedup. Every x-axis is **experiment count** (a scaling axis), never time. (If a reviewer asks "isn't this just faster?" the answer is: "no — same number of experiments; the question is whether their *results compound or collide*.")

2. **Effect size is measured, never asserted.** No slide, label, or narration states the composition advantage as a fact before §10's acceptance run produces it. Copy is written as "we measure whether…" until numbers exist, then swapped for the measured delta. The `accumulation` gap is reported as the actual `objective` difference (e.g. Δ BOM cost / Δ throughput / Δ deck slots), with the sweep that produced it.

3. **cellforge today = feasibility, not optimization.** Every doc states plainly: cellforge runs `design_cell` to **one feasible** design via deterministic repair; it is **not** a metric optimizer. The convergence is what adds the `objective`, the swarm, and the composition fix. We never imply cellforge "already optimizes."

4. **Anti-gaming is free.** The solver + `opentrons_simulate` are the arbiters; there is **no scorable benchmark to game**. A design either passes the real simulator or it does not. We say this rather than claiming a clever anti-gaming mechanism — the un-gameability is structural.

5. **The floor is stated out loud.** The demo explicitly says: *"Worst case, this is the first true-concurrency run of an agent-design swarm — a characterization their evaluation doesn't have — on a real simulator, not a gameable benchmark."* We never hide behind the floor, but we never let the audience think the fix is load-bearing for the project's validity.

6. **We never claim "we beat Harvard."** We claim a measured comparison of two resolution policies on a faithful-minimal AutoScientists reimplementation, re-pointed onto cellforge's real cell-model IR + solver + `opentrons_simulate`, plus the optimization/grounding the convergence adds.

7. **The science/hardware stays real.** Real cell-model IR (Topology/Capabilities/Process), real catalog instruments (OT-2/Flex, Bio-Rad CFX, microfluidic sub-cell, PreciseFlex, Hamilton STAR), the **real `opentrons_simulate`**, **structured diagnostics** (code, message, FailureClass, op/instrument id — *not* stack traces), and a runnable Opentrons protocol. No invented metrics, no fabricated catalog fields.

---

## 8. Module / file layout (implementation-ready)

W5 is a small, pure, well-tested TypeScript module inside the Node/TypeScript orchestrator. It depends only on the shared contract types ([`00`](./00-architecture-and-contracts.md)) and the task harness ([`04`](./04-task-and-metric.md): the cellforge solver/validate/objective bridge).

```
src/
  contracts/
    types.ts                 # OWNED BY 00 — Champion, QueueItem, ExperimentResult, Event, modes
  composition/               # ← THIS DOC (W5)
    resolve.ts               # resolveResult(result, championSnapshot, mode) → { events, newChampion? }
    rebase.ts                # rebaseAndRevalidate(stale, champion) + parsePatch/conflicts/tryMerge/applyPatch
    instruments.ts           # strandedRate(runLog), accumulation(runLog) over Event+ExperimentResult
    sweep.ts                 # runSweep(Ws, modes, E, seed) → writes runs/{mode}-W{W}.jsonl, builds figure data
    __tests__/
      resolve.spec.ts        # the truth table in §4.1, both modes, every branch
      rebase.spec.ts         # no-overlap / resolvable / unresolved-conflict tiers (§3.3) + feasibility gate
      instruments.spec.ts    # stranded_rate & accumulation on hand-built fixtures
  orchestrator/              # OWNED BY 01 — calls resolve.ts at return time, emits spawn/claim/design/validate
  task/                      # OWNED BY 04 — solve(), validate(), objective(), applyPatch(), the cellforge bridge
  skills/                    # OWNED BY 03 — catalog + solver + opentrons_simulate grounding (optional assay enrichment)
runs/                        # recorded Event+result logs per (mode, W) — consumed by 06 viz & 07 replay
```

### 8.1 Public interface of `composition/resolve.ts` (the one entry point)

```ts
import type { Champion, ExperimentResult, Event } from '../contracts/types';

export type ResolveOutput = {
  events: Event[];              // appended in order (§4.1) — viz consumes these
  newChampion?: Champion;       // present iff a promotion occurred; orchestrator commits it
  finalOutcome: ExperimentResult['outcome'];  // KEEP | DISCARD | STRANDED | FAILED
};

/**
 * Pure function. The ENTIRE behavioral difference between baseline & composed lives here.
 * - Reads the champion SNAPSHOT (not the live store) for determinism.
 * - In 'composed', calls rebaseAndRevalidate (rebase.ts) for stale-base KEEPs:
 *     re-apply patch → re-solve → re-run opentrons_simulate → promote only if feasible & better.
 * - Emits events per the truth table in §4.1; never mutates input.
 */
export function resolveResult(
  result: ExperimentResult,
  champion: Champion,
  mode: 'baseline' | 'composed',
): ResolveOutput;
```

### 8.2 `composition/instruments.ts`

```ts
export function strandedRate(runLog: ExperimentResult[]): number;                  // §5.1
export function accumulation(events: Event[]): { x: number; objective: number }[]; // §5.2 (x = experiment index)
// helpers to load runs/{mode}-W{W}.jsonl and group by mode for the §5.3 figure
```

### 8.3 `composition/sweep.ts`

Orchestrates §6.2. In **live** mode it drives the real orchestrator ([`01`](./01-orchestrator-and-blackboard.md)) per `(W, mode)`; in **replay** mode it reads recorded `runs/*.jsonl` ([`07`](./07-reliability-replay-and-risks.md)) and recomputes instruments. The figure data it emits is exactly what [`06`](./06-faculty-viz-and-demo.md) renders. The replay path is the one that runs during the live demo.

---

## 9. The floor result (what we ship even if the fix shows no lift)

If, after the sweep, `accumulation('composed', W)` is statistically indistinguishable from `accumulation('baseline', W)`:

- We still have **`stranded_rate(W)` for baseline as a function of `W`** — a previously-unmeasured property of this swarm class. AutoScientists ran sequentially; **nobody has reported how strand rate scales with concurrency** for an agent-design swarm. That curve alone is a real result.
- We still have a **working true-concurrency design swarm** on **Google Managed Agents** (30 live sandboxes), grounded in cellforge's solver + the real `opentrons_simulate`, emitting a **runnable Opentrons protocol** — the live swarm itself is the contribution the brief calls out.
- We still have the **optimization + un-gameable verification** the convergence adds ([`03`](./03-science-skills-grounding.md)/[`04`](./04-task-and-metric.md)): cellforge went from one feasible design to a swarm that *optimizes* `objective` against a real simulator. That is independent of the composition result.
- We still have **Act 2**: the Diagnostician localizing an injected break (`silent_drop` / `wrong_id` / `lims_reject`) across robots → handoff → LIMS → bioinformatics, following each sample's identity — a second, independent demo payload.

So the project has **two** independent shots at a measured improvement (composition, optimization) on top of a **guaranteed** characterization result, plus a self-contained diagnostics act. This is the structural reason the build is de-risked: there is no single point of failure that turns the project into "just a wrapper."

---

## 10. Build steps

Ordered for a solo builder, each step independently demoable, replay-fallback at every stage.

1. **Types first (depend on [`00`](./00-architecture-and-contracts.md)).** Import `Champion`, `QueueItem`, `ExperimentResult`, `Event` and the mode/outcome literals from `contracts/types.ts`. Do **not** redefine any of them here. *(If `00` isn't merged yet, stub the types from the reframed contract block — Champion `{id, version, cellModelRef, objective, feasible}`; Event `{type, agentId, expId?, objective?, version?, mode, ts}` — and reconcile on merge; flag any drift.)*
2. **`resolve.ts` baseline branch.** Implement clobber/strand using `objective < champion.objective`. Unit-test against the §4.1 truth table rows for `mode: 'baseline'`. No orchestrator needed — drive it with hand-built `ExperimentResult` + `Champion` fixtures.
3. **`instruments.ts`.** Implement `strandedRate` + `accumulation` over a hand-built `runs/*.jsonl` fixture (no live swarm). Verify the §5 expected shapes on synthetic data (e.g., a fixture with 3 strands / 24 experiments → `0.125`; accumulation is a **descending** objective series).
4. **`rebase.ts` happy path (no-overlap, §3.3 tier 1).** `parsePatch` → `applyPatch` → `solve` → `validate`/`objective` (from [`04`](./04-task-and-metric.md); use its replay result-cache so this needs no robots — `opentrons_simulate` is free/local anyway). Unit-test that a stale-base patch re-applied to a fresh champion yields a **feasible** candidate with a comparable objective.
5. **`resolve.ts` composed branch.** Wire `rebaseAndRevalidate` into the stale-base path; confirm `'STRANDED'` is unreachable for a composed `KEEP`, and that promotion requires `rebased.feasible`. Unit-test the composed rows of the §4.1 table, including rebase-feasible-wins→promote and rebase-infeasible/loses→discard.
6. **Conflict tiers (§3.3 tiers 2–3).** Add `conflicts`/`tryMerge`; test the resolvable no-op case (champion already has the instrument) and the unresolved→`DISCARD` (not strand) case (re-assign to a removed instrument).
7. **`sweep.ts` in replay mode.** Drive the whole §6.2 loop over **recorded** runs ([`07`](./07-reliability-replay-and-risks.md)); produce the §5.3 figure data. **This is the demo-critical path — build and harden it before any live integration.**
8. **Live integration.** Hook `resolveResult` into the orchestrator's return handler ([`01`](./01-orchestrator-and-blackboard.md)); confirm `baseVersion` is stamped at claim and round-trips ([`02`](./02-managed-agent-worker.md)). Run a small live `W=2` sweep, record it, then replay it.
9. **Record the corpus.** Run the full sweep (toward the 30-sandbox demo target, with replicates if budget allows) **once**, live, and commit `runs/*.jsonl`. From here the demo runs from the recording — no live dependency on stage. (Cheap because the verifier is `opentrons_simulate`, not hardware.)
10. **Wire the figure to [`06`](./06-faculty-viz-and-demo.md).** Hand the figure data to the Faculty viz; verify the split-screen money shot (baseline strands red vs composed rebases/re-validates/stacks → champion objective falling) animates purely from the `mode`-tagged `Event` stream. Confirm Act 2 (Diagnostician) reads the same run's logs.

---

## 11. Acceptance criteria

W5 is "done" when **all** of these hold:

- [ ] **Contract conformance.** `resolve.ts`/`instruments.ts`/`sweep.ts` import every type from `contracts/types.ts` ([`00`](./00-architecture-and-contracts.md)); no local redefinitions of `Champion`/`QueueItem`/`ExperimentResult`/`Event`/modes/outcomes. `grep` for the literal type names finds them imported, not declared, in `composition/`. All objective comparisons use `<` (lower = better) and promotion checks `feasible`.
- [ ] **Truth-table coverage.** `resolve.spec.ts` exercises **every** row of the §4.1 table for both modes; each asserts the exact event sequence (types + `mode` + the right `objective`/`version`) and the exact `finalOutcome`.
- [ ] **`STRANDED` unreachable in composed.** A property test: over random stale-base `KEEP` inputs in `mode: 'composed'`, `finalOutcome` is **never** `'STRANDED'` (it is `'KEEP'` or `'DISCARD'`).
- [ ] **Feasibility gate enforced.** A test where the rebased candidate has a *lower* objective but is **infeasible** (`opentrons_simulate` rejects) → `finalOutcome` is `'DISCARD'`, **not** `'KEEP'`. (The simulator vetoes a cheaper-but-broken design.)
- [ ] **`W=1` sanity.** In the sweep, `accumulation('baseline', 1)` and `accumulation('composed', 1)` are **identical** (no concurrency → no strand/rebase). A divergence here fails acceptance (it means a non-concurrency bug leaked into the resolution policy).
- [ ] **Instruments correct on fixtures.** `strandedRate` and `accumulation` return the hand-computed values on the synthetic `runs/*.jsonl` fixtures (e.g., the `3/24 = 0.125` case; a descending objective trajectory).
- [ ] **Sweep produces the figure.** `sweep.ts` (replay mode) emits `stranded_rate(W)` for `W ∈ {1,2,4,8}` and `accumulation(W)` per mode, and writes the two-panel figure data [`06`](./06-faculty-viz-and-demo.md) consumes — **with zero live dependencies** (runs from `runs/*.jsonl`).
- [ ] **Event stream is the only viz input.** The §5.3 figure and the split-screen are reconstructable purely from the recorded `Event` stream + `ExperimentResult` log; nothing reads live orchestrator state.
- [ ] **Composition example is real.** The §5.4 story (cheaper instrument + better layout → compound, provable by the simulator) is reproducible from a recorded run: a `rebase`→`promote` pair where the promoted cell model has **both** the cheaper instrument (lower BOM cost) **and** the tighter layout (fewer deck slots), and it **passes `opentrons_simulate`**.
- [ ] **Honesty gate.** No artifact (code comment, label, slide copy, narration) states the composition effect size before the §10.9 recorded corpus exists; the floor sentence (§9) is present in the demo script; cellforge is described as **feasibility today, not optimization**; **no time-compression phrasing** appears anywhere (grep the demo copy for "hour", "minute", "faster", "compress" → must be clean or only in a *rebuttal* context).
- [ ] **Measured delta reported.** Once the corpus is recorded, the demo reports the **actual** `accumulation` gap (the `objective` difference at the largest `W`, decomposed into Δ cost / Δ throughput / Δ deck-slots) and the baseline `stranded_rate(W)` curve — as numbers from `runs/*.jsonl`, not placeholders.

---

## 12. Cross-doc seam summary (for the integration pass)

- **[`00`](./00-architecture-and-contracts.md):** owns all types this doc routes; this doc must not drift from the reframed `outcome`/`Event`/mode literals (Champion = cell model with `objective`/`feasible`; Event types `spawn`/`claim`/`design`/`validate`/`result`/`promote`/`strand`/`rebase`).
- **[`01`](./01-orchestrator-and-blackboard.md):** must stamp `baseVersion` at **claim** time and call `resolveResult` at return time, committing the returned `newChampion`. Emits `spawn`/`claim`/`design`/`validate`; W5 emits `result`/`promote`/`strand`/`rebase`.
- **[`02`](./02-managed-agent-worker.md):** runs cellforge's propose→solve→validate→repair on the patch and must round-trip `baseVersion` unchanged; owns the `'FAILED'` outcome (infeasible / `opentrons_simulate` rejected / sandbox error). Everything in W5 assumes `baseVersion` and `simPassed`/`feasible` are trustworthy.
- **[`03`](./03-science-skills-grounding.md):** provides the **catalog + solver + `opentrons_simulate`** grounding/verifier (the un-gameable arbiter `parsePatch`/`rebase` rely on); optional Science-Skills assay enrichment is *not* core. The `dimension` vocabulary (`instrument`/`assignment`/`layout`/`repair`/`consolidation`) that `parsePatch` reads is shared with [`04`](./04-task-and-metric.md).
- **[`04`](./04-task-and-metric.md):** owns `solve()`, `validate()`, `objective()`, `applyPatch()`, the cellforge bridge, and the patch/search-space the rebase re-applies. Rebase fairness depends on re-using its exact solver + `opentrons_simulate` path and result cache. **Owns the exact composite `objective` (cost/throughput/footprint, lower = better) and its sign convention.**
- **[`06`](./06-faculty-viz-and-demo.md):** consumes only the `mode`-tagged `Event` stream + the §5.3 figure data; the money shot animates the `strand` vs `rebase`→`promote` divergence (champion objective falling). Act 2 (Diagnostician) reads the same run's logs.
- **[`07`](./07-reliability-replay-and-risks.md):** provides the record/replay harness and result cache (recorded `solve`/`validate`/`opentrons_simulate` verdicts keyed by `cellModelRef`) that make `sweep.ts` deterministic offline — the demo-critical de-risk for the entire contribution figure. cellforge running **hardware-free** is the reliability win that makes recording the corpus cheap.
