# INTEGRATION — Dependency Graph, Seam Check, Track Assignment (CONVERGED Quorum)

> Cross-doc integration pass over `BUILD-GOAL.md` + `MASTERPLAN.md` + `00`–`07`, **re-run for the
> converged `cellforge × AutoScientists` build (working name Quorum).** `00-architecture-and-contracts.md`
> is authoritative; every conflict below is resolved in its favor. Read this before splitting the work.
>
> **What changed since the prior integration pass.** The earlier INTEGRATION.md was written against the
> pre-reframe **ProteinGym/AutoScientists** docs (champion = a model with a `metric`, `getFeatures`
> grounding, Spearman/Kermut target, `train_start` event, `featuresUsed` enum, `entityId`). The `00`–`07`
> docs have now been **re-pointed onto cellforge**: champion = a **cell model** with an `objective`
> (cost/throughput/footprint, **LOWER = better**); grounding/verifier = cellforge's **catalog + solver +
> `opentrons_simulate`**; the artifact = a runnable `out/protocol.py`; a new **Act 2 Diagnostician**.
> The old seams (C1 expId, C2 gate, C3 decide-step owner, C4 event emitter, N9 mode strings, N10
> baseVersion) **still apply** and are re-checked here; the science-side seams (A7 entityId, A8
> featuresUsed) are **gone** and replaced by cellforge-specific ones (the task-API naming triad,
> `ExperimentResult.dimension`, the diagnostics vocabulary).

> **cellforge is a REAL, EXISTING asset — not a stub.** Verified on disk at
> `deepmind-hack-agihouse/cellforge/`: `model.py` (the `CellModel`/`Topology`/`Process`/`Instrument` IR,
> with `Instrument.deck_slots` + `Instrument.unit_cost_usd` + `Operation.duration_s` already present),
> `catalog.py` (OT-2, Flex, Hamilton STAR=vendor #2, Bio-Rad CFX, microfluidic sub-cell, PreciseFlex arm),
> `solver.py` (`solve(process, topology) -> SolveResult`), `validate.py`
> (`validate(model, *, run_opentrons_sim=False) -> list[Diagnostic]`, plus `opentrons_available()` and
> `validate_opentrons_simulation()`), `repair.py` (`design_cell(...) -> DesignResult` — the
> propose→solve→validate→repair loop), `diagnostics.py` (`Diagnostic` + `FailureClass`),
> `compilers/opentrons.py` (IR → runnable protocol), `pipeline.py` (`run_cell(model, break_spec) ->
> [LogEvent]`, with `BreakSpec`), `diagnostician.py` (`diagnose(events, model) -> DiagnosisReport`, with
> `SampleTrace`). A full `tests/` suite and `fixtures/assay_repair_demo.json` + `fixtures/assay_pcr_prep.json`
> exist. **Critically, cellforge has NO `score`/`objective` function** — confirming the honesty floor:
> cellforge is feasibility-only today; the composite `objective` is genuinely net-new and W4 owns it.
> The swarm **wraps** cellforge; it does not rewrite it. This is the single biggest de-risk in the build.

---

## 1. DEPENDENCY GRAPH / BUILD ORDER

### 1.1 The one true root
`00-architecture-and-contracts.md` → `src/contracts.ts` is the root of everything. It is small, fully
specified (the converged `Champion`/`QueueItem`/`ExperimentResult`/`Event`/`DispatchInput` block in
§5), and **must be committed first**. Until `contracts.ts` exists on disk and is committed, no other
workstream can import a stable type, and the team repo's `CLAUDE.md` commit-integrity rule forbids
importing uncommitted files. **First commit of the whole project = `00`'s §5 types verbatim as
`src/contracts.ts`** (champion = cell model with `cellModelRef`/`objective`/`feasible`; the new
`design`/`validate` event types; `feasible`/`simPassed`/`modelDiff`; the `dimension` enum
`instrument|assignment|layout|repair|consolidation`; modes `baseline|composed`).

### 1.2 The second root that already exists — cellforge (Python)
Unlike `contracts.ts`, the **grounding/verifier root is already on disk**. `cellforge/` is a working
Python package the **worker runs in its sandbox** (`02`) and that the **orchestrator-side bridge** (`03`)
and **task harness** (`04`) call in-process for the rebase re-eval (`05`). No one rebuilds it. The W-tracks
consume it through three thin TS surfaces:
- `03` `grounding/cellforge-bridge.ts` — `solveAndValidate` / `scoreObjective` over the catalog + solver + `opentrons_simulate`.
- `04` `src/task/` — `loadAssay`/`loadCatalog`/`applyOp`/`evaluate` + the `objective()` composite (the part cellforge lacks).
- `02` `sandbox/worker_design.py` — the thin Python entrypoint that drives `design_cell` and serializes results to files.

> **The implication for build order:** the hard scientific risk that used to live in "train a model and
> hit Spearman parity" is **gone**. cellforge already produces a feasible seed design and a real
> simulator verdict. The new hard part is purely additive and small: define the `objective` composite
> (W4) and wrap `design_cell` for the sandbox (W2). Both are hours, not the critical-path bottleneck the
> old build had.

### 1.3 What can start immediately, in parallel (all only need `00`)
These five have **no code dependency on each other** — each owns a disjoint module directory and imports
only `contracts.ts`:

| Workstream | Doc | Owns dir | Blocks on |
|---|---|---|---|
| W1 Orchestrator | `01` | `src/orchestrator/` | `00` only (uses a **fake `DispatchFn`** until W2 lands — `01` §13 step 4) |
| W2 Worker | `02` | `src/worker/` + `sandbox/` | `00` only; **cellforge already on disk** so `worker_design.py` runs locally day 1 (`02` §9 step 2); builds **replay transport first** (steps 1–4 need zero Google API) |
| W3 Grounding/Verifier | `03` | `grounding/` (+ optional `science-skills/`) | `00` only (ships a **hand-written `fixtures/grounding/<seed>.json`** first to unblock W1/W2 — `03` §12 Phase A.1) |
| W4 Task & Objective | `04` | `src/task/` + `fixtures/` | `00` only (pure functions over frozen assay+catalog fixtures; **half-day critical path** — `04` §8). Both assay fixtures **already exist**. |
| W7 Replay harness | `07` | `src/harness/` + `recordings/` | `00` only for the boundary/bus interfaces; **records** what 01/02/03 produce. Wraps **B3 verifier first** (offline, free, no creds — `07` §9 A-block). |

The critical insight from `02` §9, `03` §12, `06` §10, `07` §9: **each of W2, W3, W6, W7 deliberately
builds a fake/stub/replay-first path FIRST**, specifically so the others don't block on it. This is the
spine of the parallelism — honor it. (W7 wrapping the **verifier** first is new and cheap: it's offline,
so it needs no Google account to start recording real verdicts.)

### 1.4 What is partially-blocked (design now, wire later)
| Workstream | Doc | Design-now slice | Blocked slice (needs…) |
|---|---|---|---|
| W5 Composition | `05` | `resolve.ts` baseline branch + `instruments.ts` on hand-built `runs/*.jsonl` fixtures (`05` §10 steps 1–3) — needs only `00` | `rebase.ts` real re-solve/re-validate needs **W4**'s `applyOp`/`evaluate` + cellforge; live integration needs **W1**; corpus needs **W1+W2** |
| W6 Faculty viz | `06` | Whole UI on a **synthetic `dev.jsonl`** (`06` §10 steps 1–6) — needs only `00`'s `Event` shape; both Act-1 swarm and Act-2 Diagnostician panel build on synthetic data | real `demo.jsonl` + `demo.protocol.py` + `demo.diagnosis.json` swap (step 8) needs **W5+W7**; live SSE (step 10) needs **W1** |

W5 and W6 are **never on the blocking end of the critical path** — both reach a demoable artifact on
synthetic data and only swap in real data at the end.

### 1.5 Critical path (the actual serial spine)
```
00 contracts.ts  (FIRST COMMIT, everyone waits ~1h)        cellforge/  (ALREADY ON DISK — no wait)
      │                                                            │
      ├──────────────┬──────────────┬──────────────┬──────────────┤
      ▼              ▼              ▼              ▼              ▼
  W1 (01)        W2 (02)        W3 (03)        W4 (04)        W7 (07)
  fake worker    cellforge      stub grounding pure task      bus + boundary
                 local + replay  fixture       (objective!)   (verifier 1st)
      │              │              │              │              │
      │              └─ real worker needs ─────────┘ (W2 wraps W4.evaluate / cellforge design_cell)
      ▼
  W5 resolve+instruments (needs 00) ── rebase needs W4.applyOp+evaluate (in-process, NO re-dispatch) ──┐
      │                                                                                                 ▼
      ▼                                                                                          record corpus
  W1 sweep driver ──────────────────────────────────────────────────────────► (W1+W2+W4+W5 live once)
      │                                                                                                 │
      ▼                                                                                                 ▼
  W6 viz (synthetic now) ──────────── swap real demo.jsonl + protocol.py + diagnosis.json ◄────────────┘ (from W7 recording)
```

**Longest real chain:** `00` → `04` (`objective` + `applyOp` + `evaluate`) → `W2` real worker (wraps
`design_cell`) → first live single-worker run (a validated `out/protocol.py`) → `W5` rebase against
`04.evaluate` (in-process) → `W1` records both-modes corpus → `W6` swaps `demo.jsonl`. Everything else
fans off this. The Act-2 Diagnostician (`pipeline.run_cell` + `diagnostician.diagnose`) is a **parallel
side-branch** — it doesn't gate Act 1 and can be recorded last (E-block).

### 1.6 Block-by-block (maps to MASTERPLAN §5 / W7 §9)
- **A (0–4h):** commit `contracts.ts`; scaffold all module dirs to `tsc`-green stubs; W7 wraps the
  **verifier** and records a `solve+opentrons_simulate` verdict on the seed (no creds needed); W3
  hand-writes the seed grounding fixture; W4 freezes the catalog snapshot + writes the `objective`
  composite. *Gate: everything compiles; nothing imports an uncommitted file; one real simulator verdict
  is recorded.*
- **B (4–12h):** W4 `objective`/`applyOp`/`evaluate` done (the additive scientific dependency — small,
  because cellforge already solves/validates); W2 `worker_design.py` runs `design_cell` **locally** +
  replay transport; W1 blackboard + decision on the fake worker. *Gate: one fake end-to-end promote; one
  real local cellforge run produces a feasible `protocol.py`.*
- **C (12–20h):** W1 dispatcher+loop+sweep at real `W`; W5 baseline strand logic + instruments; W2 live
  Interactions client. *Gate: `stranded_rate(W)` observable.*
- **D (20–26h):** W5 composed/rebase wired to `04.evaluate` (in-process); W1 records both-modes-same-seed
  corpus. *Gate: split-screen data exists; composed `objective` < baseline.*
- **E (26–32h):** W6 chart + A/B money shot on the recorded corpus; record Act 2 (`run_cell` with a
  `BreakSpec` → `diagnose`) into the same `events.jsonl` + `artifact/diagnostician.json`.
- **F (32–36h):** W7 L2 equality test (re-run the real verifier, assert verdict==recording) + `preflight.sh`
  + `faculty.mp4`; set `DEMO_CLAIM_MODE` from the real final objective vs seed; freeze the demo `runId`.

---

## 2. SEAM-CONSISTENCY CHECK

I read all nine docs against `00` §5 (the converged contract block). Alignment is high — every doc
re-quotes the converged contract. Findings below: **C = genuine conflict to fix; A = ambiguity `00`
itself flags; N = a naming/threading seam to lock at integration.** The four pre-coding locks are
**C3, C4, A8, N11** (same IDs as before, but now in cellforge terms).

### [C1] `ExperimentResult.expId` / `Event.expId` primitive type — INCONSISTENT (unchanged from before)
- `00` §5.3: `ExperimentResult.expId: string`. `00` §5.4 + the explicit seam note: `Event.expId?:
  number | string` (permissive), *"the canonical experiment identity is the string
  `ExperimentResult.expId`; producers SHOULD emit the same string value."*
- `01` §2, `02` §3, `05` §4, `06` §2: all type `Event.expId?: string` (the narrow producer form).
- **Resolved per `00`:** canonical value is a **`string`**; producers (01, 02, 05) emit the string; the
  only consumer of the wider type is **W6**, which `00` §5.4 binds: **`06` orders by `ts`, never by
  `expId`.** `06` §2.2 already does this. Action: leave producers emitting `string`; keep W6 ordering by
  `ts`; never rely on `expId` arithmetic.

### [C2] The promotion **gate** (`passesGate`/`PROMOTE_EPSILON`/`BORDERLINE_BAND`) is missing from `00`/`05`
- `00` §3(c/d) and `05` §2.1/§2.2 compare candidate vs champion with a **bare `<`** (LOWER = better).
- `01` §7/§8 interposes `passesGate` (`current - candidate >= PROMOTE_EPSILON`, default eps from config),
  `isBorderline`, and a second-seed `reconfirm` that **also** re-checks `feasible && simPassed` — a
  noise-aware gate `00`/`05` do not mention.
- **Not a true conflict** — all agree on the decision tree — **but the gate must not live in two places.**
  Per `00` §8.7 ("if §5 is silent, add it to §5 first"), the noise-aware gate is an extension `01` owns;
  it must be **injected into `05`'s `resolveResult`** (see C3) so both modes use the identical gate.
  Otherwise the two arms could diverge for a reason other than composition, breaking `05`'s "only `mode`
  differs" fairness claim. **Action: lift `passesGate`/`PROMOTE_EPSILON`/`BORDERLINE_BAND` into a shared
  util (`01` `gate.ts`) and inject it into `05` `resolveResult`; both the `baseline` clobber check and the
  `composed` post-rebase check call it.** Note the new wrinkle vs the old build: the gate is now
  **feasibility-hard** — `feasible && simPassed` is a precondition checked *before* the numeric compare,
  in BOTH modes and after a rebase (`01` §8, `05` §2.2). `05` §2 must use `passesGate(objective,
  champion.objective)`, not raw `<`. Flagged.

### [C3] WHO owns `resolveResult` / the decide step — `01` and `05` both implement it — **HIGH**
- `01` §7 defines `applyResult(r, champion, mode): Decision` in `src/orchestrator/decision.ts`, with a
  full algorithm (fresh/stale fork, gate, strand vs rebase).
- `05` §8.1 defines `resolveResult(result, champion, mode): ResolveOutput` in `src/composition/resolve.ts`
  and calls it *"the ENTIRE behavioral difference between baseline & composed."*
- `00` §5.7 explicitly resolves this: **"The outcome fork in step 7 has one owner: `05`'s `resolveResult`
  … `01`'s decision module is a thin adapter that calls `resolveResult` … any promotion gate `01` defines
  is injected into `resolveResult`, not a second decision engine. Do not implement the fork twice."**
- **Resolution (binding):** **`05.resolveResult` in `src/composition/resolve.ts` is the SOLE owner** of
  the `KEEP`/`DISCARD`/`STRANDED`/`FAILED` fork and drives the rebase. `01`'s `applyResult`/`decision.ts`
  becomes a **thin adapter** that (a) injects `01`'s gate util (C2) into `resolveResult`, (b) calls it,
  and (c) applies the returned `newChampion?` + `events[]` through the Blackboard (the single writer).
  **Action: do NOT ship `applyResult` as a second decision engine — rename/reduce it to an adapter that
  calls `resolveResult`.** Highest-value seam to settle before either is coded. (Note: `01` §7's algorithm
  is a fine *spec* of what `resolveResult` must do — keep it as the reference, implement it once in `05`.)

### [C4] WHO emits `result` / `design` / `validate` — `01` and `02` overlap — **HIGH**
- `01` §5 table: `result` emitted by `blackboard.recordResult`; `design`/`validate` by the dispatcher.
- `02` §3 + §5: "W2 emits `design`, `validate`, and `result`" and the live transport calls
  `ctx.emit(buildEvent('design'…))`, `ctx.emit(buildEvent('validate'…))`, `ctx.emit(buildEvent('result'…))`.
- **Conflict:** both the worker (`02`) and the orchestrator (`01`) appear to emit `design`/`validate`/
  `result`. Double-emission would double-count `experimentCount` in `06`'s reducer and corrupt
  `totalExperiments` in `05`'s `stranded_rate`.
- **Resolved per `00`:** `00` §5.4 + the seam table §7 say the Event stream is owned/emitted by **`01`**
  ("Event stream | `Event` | 01 (sole emitter) | 06 only consumes"). **`01` is the sole append path.**
  `02` *triggers* `design`/`validate`/`result` **through the `ctx.emit` callback that `01` injects** —
  i.e. `02`'s `emit` IS `01`'s sink, not a second bus. `02` §5's `runExperiment(dispatch, ctx)` already
  takes `ctx.emit` from the caller, and `07` §6.1 makes `makeLiveEventBus` the one `EventSink`. **Action:
  neither `01` nor `02` constructs its own bus; `01` passes `ctx.emit` into `02.runExperiment`; assert
  exactly one `design` + one `validate` + one `result` per experiment (already in `02` §10 acceptance).**
  Note the converged change vs the old build: the single `train_start` split into the two-beat
  `design` (propose+solve) → `validate` (`opentrons_simulate`). Both are emitted via the same injected
  sink; the split is purely about giving `06` a distinct "running the real simulator" frame.

### [A5] `Event.version` semantics on `claim`/`design`/`validate` vs `promote` — under-specified, docs agree
- `00` §5.4: `version?` = "base at claim/design/validate; new at promote." `00` explicitly: "`01` must
  always populate `version` on `promote`."
- `01` §5 table: `claim`/`design` carry `version = baseVersion`; `promote` carries the new `version`;
  `rebase` carries `version = champion.version` (the **target base** it rebases onto).
- `06` §12 flags: "Confirm `promote` always carries `version`"; reducer auto-increments locally if absent
  (defensive).
- **Not a conflict, but pin it:** on `claim`/`design`/`validate`/`strand`/`rebase`, `version` = the
  **base** champion version; on `promote`, `version` = the **new** champion version. **Action: `01` always
  populates `version` on `promote` so `06` never guesses.** Matches `05` §4.1 (`rebase` carries
  `version: champion.version`). Flagged (low).

### [A6] `objective` on a `rebase` event — `00` says "optional", `05` emits version-only, `06` handles both
- `00` §5.4: `objective?` present on `result`/`promote` "and `rebase` if a re-eval objective is known."
- `05` §4.1 table: the `rebase` event row carries **only** `{version}`; the post-rebase objective lands on
  the subsequent `promote`.
- `06` §2.1 + §12: assumes `rebase` *may* carry the re-validated post-rebase `objective` (to place the
  green connector at the right height) but **tolerates absence** (targets the following `promote`'s y).
- **Not a conflict** (all three make `objective` optional on `rebase`), but producer and consumer must
  agree on the common case. **Resolution: per `05` §4.1 (owner of the `rebase` emission), `rebase` carries
  `version` only; the objective arrives on the `promote` that follows a successful rebase.** `06` already
  handles this. **Action: W6's green connector targets the subsequent `promote.objective`; do not require
  `rebase.objective`.** (Low.)

### [A7] **The task-harness API has THREE names across `03`/`04`/`05` — RECONCILE** — med (NEW, replaces old entityId seam)
This is the converged-build analogue of the old `entityId` seam. The in-process cellforge bridge that
solves+validates+scores a candidate cell model is named **differently in three docs**:
- `00` §5.5 (conceptual surface): `solve(process, topology)` / `validate(model, {runOpentronsSim:true})`
  / `score(model)` — **and these are the REAL cellforge Python names** (verified on disk:
  `solve(process, topology)`, `validate(model, *, run_opentrons_sim=...)`; `score` does NOT exist in
  cellforge — it's the net-new objective).
- `03` §0/§6: `solveAndValidate(cellModel, catalog) -> GroundingResult` + `scoreObjective(inputs) -> number`.
- `04` §7.1: `applyOp(model, proposal) -> CellModel` + `evaluate(model, spec) -> {objective, feasible,
  simPassed, signals, instrumentsUsed, repairIters, artifactRef, outcome}`.
- `05` §3.2: calls `applyPatch(...)`, `solve(...)`, `validate(...)`, `objective(...)` directly.
- **Conflict:** four call-site vocabularies for one pipeline. If W5's `rebase.ts` calls `solve()/validate()`
  but W4 only exports `evaluate()`, the rebase won't compile; if W3 exports `solveAndValidate` but W4's
  `evaluate` re-implements the same loop, the verifier runs twice with two cache keys.
- **Resolved per `00` §7 seam table** (which assigns `score`/search-space to **04** and the grounding
  bridge to **03**): collapse to **ONE in-process surface, owned by W4's `src/task/`**, exporting exactly:
  `applyOp(model, proposal)`, `evaluate(model, spec)` (which internally calls cellforge `solve` +
  `validate(run_opentrons_sim=True)` and the W4 `objective()` composite), and re-exporting the lower-level
  `solve`/`validate`/`objective` for `05`'s rebase to call directly. **W3's `solveAndValidate`/`scoreObjective`
  become thin wrappers over W4's surface (or W3 owns the *catalog adapter + verdict cache* and W4 owns
  `applyOp`/`evaluate`/`objective` — the cleaner split).** **Action: W4 publishes the canonical in-process
  API names before B-block; W3 and W5 import them, do not re-declare.** Lock with `03`+`04`+`05`. (This is
  the most likely "compiles in isolation, breaks on integration" seam.)

### [A8] `ExperimentResult.dimension` — `07` carries it, `00`/`01`/`02`/`05` do NOT — **HIGH** (NEW, replaces old featuresUsed seam)
This is the converged-build analogue of the old `featuresUsed` silent-data-loss seam.
- `00` §5.3: `ExperimentResult` has **no `dimension` field**. `dimension` lives **only** on `QueueItem`
  (`00` §5.2). `01` §2, `02` §3, `03` §3.2, `05` §8.1 all type `ExperimentResult` **without** `dimension`.
- `07` §3.1 writes `ExperimentResult: { …, dimension:'instrument'|…|'consolidation', … }` in its
  `verifier.jsonl`/`interactions.jsonl` record shape — i.e. it **adds a `dimension` field to
  `ExperimentResult` that the canonical type doesn't have.**
- `05` §3.1 needs the patch's `dimension` to drive `parsePatch`/`conflicts`/`tryMerge` in the rebase. It
  currently reads it from `result.proposal` (free-text) + the `QueueItem.dimension`, **not** from
  `ExperimentResult.dimension`.
- **Conflict, and it bites:** if W7 records `ExperimentResult.dimension` but W5's rebase reads dimension
  off the `QueueItem`/`proposal` instead, the two disagree about where dimension provenance lives; if a
  consumer trusts `result.dimension` it will be `undefined` on anything `01`/`02` produce.
- **Resolved per `00`:** `00` is authoritative and **`ExperimentResult` has no `dimension`** — dimension
  is a property of the *proposal/QueueItem*, not the result. Two clean options, pick one in `00` first:
  **(a)** keep `00` as-is and make **`07` drop `dimension` from its `ExperimentResult` fixture shape**
  (record it on the `QueueItem`/`proposal` instead), and have **`05` read dimension from the proposal it
  rebases** (it already plans to via `parsePatch(stale.modelDiff, stale.proposal)`); or **(b)** if the
  rebase genuinely needs dimension on the result for replay, **add `dimension` to `ExperimentResult` in
  `00` §5.3** and have `01`/`02`/`05` all carry it (worker copies it from `proposal.json`). **Recommendation:
  (a)** — keep `ExperimentResult` lean; dimension is recoverable from the proposal, and the
  `modelDiff` is the load-bearing thing rebase re-applies. **Action: reconcile `00`+`07`+`05` on where
  `dimension` lives before B-block; do not let `07`'s fixture shape silently introduce a contract field
  `00` doesn't bless.** (Same failure-mode class as the old A8: a fixture/parser carrying a field the
  canonical type lacks.)

### [N9] `mode` literal threading — three docs, must be byte-identical strings (unchanged)
- `00`/`01`/`02`/`05`/`06`/`07` all use `'baseline' | 'composed'`. No conflict. `02` §10 even greps
  `buildPrompt` for forbidden phrases. **No action beyond: never introduce a synonym; `mode` originates in
  `01`'s sweep, passed on `dispatch`, echoed by `02` onto every event, filtered by `06`.** (Matches `02`
  §11.7, `07` §6.4.)

### [N10] `baseVersion` source of truth — consistent, but it is the load-bearing field (unchanged)
- `00` §5.2/§5.3, `01` §4 (claim stamps it), `02` §4/§7 (parser overrides file value with dispatch value),
  `05` §6.3 (entire strand/rebase detection rests on it). **All agree:** `baseVersion` is stamped at
  **claim** = `champion.version`, round-tripped untouched, and the agent's file value is sanity-only.
  **No conflict.** Action: keep the `02` parser rule ("`baseVersion` always from dispatch, never the
  file") — it's the guard that makes `05` correct. `05` §6.3 flags this as "the integrity of every number
  in this doc rests on it."

### [N11] Rebase execution model: **in-process (`05`/`00`) vs re-dispatch (`01` §9)** — **HIGH** (the one real runtime conflict)
This is the sharpest conflict in the series, and it is a **direct disagreement**, not a meta-note.
- `00` §5.6 (authoritative): **"The `composed` rebase does NOT re-dispatch. When step 7(d) rebases, it
  runs in the orchestrator process against cellforge's in-process `solve`/`validate`/`score` … NOT by
  spinning up another Managed-Agent sandbox. Doc 01 must call doc 05's rebase routine, not re-enter
  `dispatch`."**
- `05` §3.2 (owner of the algorithm): rebase runs **in-process**, synchronous, against `04`'s
  `applyPatch`/`solve`/`validate`/`objective`; *"Why not have the worker rebase? … Composition is
  fundamentally an orchestrator concern."* Explicitly **no second sandbox round-trip**.
- `02` §1 + §11.3: **"the worker never rebases; it only reports."** Agrees with 05/00.
- **`01` §9 CONTRADICTS this:** its `composeRebase(stale, champion, dispatch, events)` signature takes a
  `DispatchFn` and step 2 says *"Construct a `DispatchInput` … re-dispatch to a designer (02) to re-apply
  + re-solve + re-validate"*; `01` §13 step 7 says "wire `composeRebase` (re-dispatch through the same
  `DispatchFn`)." This is the **stale pre-reframe rebase model** that `00`/`02`/`05` have all moved off.
- **Resolved per `00` §5.6 + `05` (owner):** **rebase runs IN-PROCESS against `04`'s `applyOp`/`evaluate`
  (and the lower-level `solve`/`validate`/`objective`) — NO re-dispatch, no second Managed-Agent.** This
  is what makes the demo fast/synchronous and replay-deterministic (the rebase re-uses the same recorded
  verdict cache keyed by the cell-model hash, `07` B3). **Action: rewrite `01` §9 + §13-step-7 — `01`'s
  decision adapter calls `05.rebaseAndRevalidate(stale, champion)` directly; delete the `DispatchFn`
  parameter and the re-dispatch path from `composeRebase`.** This also aligns with C3 (01 is a thin
  adapter). Flagged as the must-fix runtime seam. (It is *cheap* to fix now and *expensive* later because
  it changes 01's module boundary and the rebase budget accounting in `05` §6/`01` §15.5.)

### [N12] Interactions API wire shape — deliberately deferred, insulated (unchanged)
- `02` §6 freezes the **method surface** (`InteractionsClient`) but says request/response bodies "get
  nailed down in `00` during P0." `00` does not yet contain them. **Not a conflict — a known open slot.**
  Action: only `02`'s client method bodies change when the wire format lands; keep `Api-Revision:
  2026-05-20` in one constant (`02` §2). `07` R2 treats a revision mismatch as a first-class failure.

### [N13] Stale "00/siblings still carry ProteinGym framing" meta-notes — **OUTDATED, delete on contact** (NEW)
`03` §3/§15, `04` §11, `06` §12 (and `01` §15 seam #7) each contain a note saying *"the committed `00`
still shows the old ProteinGym shapes (`metric`, `getFeatures`, `train_start`); reconcile `00` first."*
**This is no longer true** — `00` on disk **is** the converged contract (champion = cell model,
`objective`, `design`/`validate`, solver+`opentrons_simulate`, dispatch `{assaySpec, champion, proposal,
catalog}`). These meta-notes were written mid-migration and are now describing a state that doesn't exist.
- **Not a runtime conflict** (the docs already conform to the converged `00`), but they will **mislead a
  builder** into thinking `00` needs re-pointing when it's already done. **Action (doc hygiene): strike the
  "00 is stale / re-point 00 first" paragraphs from `03` §3+§15, `04` §11 intro, `06` §12 bullet 1, and
  `01` §15 #7 — replace with "conforms to the converged `00` (done)."** Low severity, but do it so the
  integration story is honest. No code moves.

### Seam summary table
| ID | Severity | Seam | Authoritative resolution |
|---|---|---|---|
| C1 | low | `Event.expId` number vs string | `00`: canonical = **string**; W6 orders by `ts`, never `expId` |
| C2 | med | gate (`passesGate`/eps) missing from `00`/`05`; now **feasibility-hard** | lift gate into a shared util; **inject into `05.resolveResult`**; both modes + post-rebase use it; precondition `feasible && simPassed` |
| C3 | **high** | `applyResult` (01) vs `resolveResult` (05) duplicate the decide step | **`05.resolveResult` is sole owner**; `01` is a thin adapter that injects the gate + commits via Blackboard |
| C4 | **high** | `01` and `02` both emit `design`/`validate`/`result` | **`01` sole emitter**; `02` triggers via injected `ctx.emit` (one append path); assert 1×each/exp |
| A5 | low | `Event.version` on promote | `01` always populates `promote.version` (new version); base version elsewhere |
| A6 | low | `objective` on `rebase` | per `05`: `rebase` carries `version` only; objective on the following `promote`; W6 tolerates both |
| A7 | med | task-API named 4 ways (`solve/validate/score` vs `solveAndValidate/scoreObjective` vs `applyOp/evaluate` vs `applyPatch/objective`) | **W4 owns ONE canonical in-process surface** (`applyOp`/`evaluate` + re-exported `solve`/`validate`/`objective`); W3=catalog+cache wrapper, W5 imports |
| A8 | **high** | `07` adds `dimension` to `ExperimentResult`; `00` has it only on `QueueItem` | keep `ExperimentResult` lean (`00` wins); `07` records dimension on the proposal/QueueItem; `05` reads dimension from `proposal` |
| N9 | none | `mode` strings | keep literal `'baseline'`/`'composed'` everywhere |
| N10 | none | `baseVersion` | stamped at claim, dispatch-authoritative, round-tripped untouched |
| N11 | **high** | rebase re-dispatch (`01` §9) vs in-process (`00`/`05`/`02`) | **in-process via `04.applyOp`+`evaluate`, NO re-dispatch** (05 owns); rewrite `01` §9 |
| N12 | open | Interactions wire bodies | deferred to P0; insulated behind `02`'s method surface; pin `Api-Revision: 2026-05-20` |
| N13 | low | stale "00 is ProteinGym, re-point first" meta-notes in 01/03/04/06 | **outdated — `00` is already converged**; strike those paragraphs (doc hygiene, no code) |

**Pre-coding lock list (do these before B-block):** **C3, C4, A8, N11** — they change module
boundaries/data shapes and are cheap now, expensive later. (Same four IDs as the prior pass — the
convergence moved their *content* onto cellforge but not their *positions*.) Add **A7** (the task-API
name collapse) to the same lock session, since W3/W4/W5 all compile against it.

---

## 3. PARALLEL TRACK ASSIGNMENT (4-person team)

The team is four people (per `deepmind-hack-agihouse/COLLABORATORS.md`): **Micah Stubbs** (repo owner),
**Will Stark**, **Karen Ma**, **Ainur Nygmet**. **Ainur owns the lab-automation / cellforge domain** —
so Ainur anchors the track that touches the real Python package, the catalog/objective semantics, and the
Diagnostician. The docs were written solo-buildable with stub/replay-first discipline, so the four tracks
rarely block each other. Assignments group docs by **shared module boundary + shared rhythm**,
minimizing cross-track contract negotiation, and put the highest-severity seams *inside* a single track.

### Track P — "Plumbing & Control" (the spine) — **Micah Stubbs**
**Docs:** `00` (own it), `01`, `05`.
**Why grouped & why Micah:** `00` is the contract root and Micah owns the repo, so the person who can
merge `contracts.ts` first and adjudicate cross-track shape disputes should hold it. `01` and `05` are the
two halves of the control fork (C3 says they share `resolveResult`; N11 is the rebase-execution model) —
keeping them on one track resolves the four highest-severity seams (C2 gate-injection, C3 fork-ownership,
N11 in-process-rebase) **within** the track instead of across a boundary.
**Very first commit:** `src/contracts.ts` — `00` §5 types **verbatim** (converged: `Champion{ id,
version, cellModelRef, objective, feasible }`; `QueueItem` with the `dimension` enum; `ExperimentResult`
with `objective`/`feasible`/`simPassed`/`modelDiff` and **no** `dimension`; `Event` with `design`/`validate`
types; `DispatchInput{ assaySpec, champion, proposal, catalog }`), exported, `tsc`-green, **committed**
(unblocks all other tracks; satisfies the repo's commit-integrity rule). Immediately follow with
`src/orchestrator/blackboard.ts` + `events.ts` against a fake `DispatchFn`.
**Owns the lock decisions:** publishes the final `resolveResult` signature (C3), the shared
feasibility-hard gate util (C2), confirms `ExperimentResult` stays lean (A8 option a), and — with Track S
— rewrites `01` §9 to call `05.rebaseAndRevalidate` **in-process** (N11). Strikes the stale N13 meta-notes
in `01` §15.

### Track S — "Science, Sandbox & cellforge" (the real lab work) — **Ainur Nygmet** (domain owner)
**Docs:** `02`, `03`, `04`.
**Why grouped & why Ainur:** these three form the actual experiment pipeline against the **real cellforge
package** — `04` defines the `objective`/search space, `03` wraps the catalog + solver + `opentrons_simulate`
verifier, `02` runs `design_cell` in the sandbox. Their tightest seams (A7 the task-API name collapse, A8
where `dimension` lives, N11's `04.applyOp`/`evaluate` in-process API the rebase calls) are all **internal
to this track**, so the cellforge domain owner hammers them out as one person. This is also where the
(now-small) additive scientific work lives — the `objective` composite cellforge lacks, and wiring
`design_cell` + `opentrons_simulate` for the sandbox — so concentrate that expertise with Ainur.
**Very first commit:** `src/task/objective.ts` + `objective.test.ts` (`04` §8 step 2) — the composite
(`cost/throughput/footprint`, normalized to the seed so seed≡1.0, LOWER=better) with the seed-identity,
monotonicity, and composition-sanity tests. It's pure, depends only on `Instrument.unit_cost_usd` /
`Operation.duration_s` / `deck_slots` (all already on the cellforge IR), and is the thing W2's
`worker_design.py` and W5's `rebaseAndRevalidate` both call. In parallel within the track, hand-write
`fixtures/grounding/<seed>.json` (`03` §12 A.1) so Track P's fake worker sees real-shaped grounding.
**Critical-path duty:** land `04`'s canonical in-process surface — `applyOp` / `evaluate` (+ re-exported
`solve`/`validate`/`objective`) — early (resolving A7), because Track P's `05.rebaseAndRevalidate` (N11)
and Track S's own `02` worker both block on it. Also owns the **Act-2 Diagnostician** wiring
(`pipeline.run_cell(model, break_spec)` → `diagnostician.diagnose` → `artifact/diagnosis.json`), since it's
pure cellforge — but it's a side-branch, do it after the Act-1 worker is real.

### Track V — "Viz & the money shot" (the demo surface) — **Will Stark**
**Docs:** `06` (+ the Act-2 Diagnostician *panel*, rendering only).
**Why grouped & why Will:** `06` is a **pure read model** — it consumes ONLY the `Event` stream and three
optional static sidecars (`protocol.py`, `diagnosis.json`, `proposals.json`). It owns no control logic and
no cellforge, so it's the cleanest decoupling and can run fully on synthetic data until the corpus exists.
It's the highest-surface-area UI build (`06` §10 budgets ~22–24h of the 36) and the thing judges actually
watch, so it deserves a dedicated owner.
**Very first commit:** `viz/lib/eventStore.ts` — the reducer (`06` §2.2, the converged version with
`designing`/`validating` card phases and the **descending** champion line since lower=better) + a
hand-written 14-event fixture covering every `type` (incl. `design` + `validate` + `rebase`), with the
idempotency unit test (`06` §10 step 1). Needs nothing but `00`'s `Event` shape; produces a demoable
artifact by step 3 (cards spawning/designing/validating/promoting/stranding/rebasing from synthetic
`dev.jsonl`), entirely independent of the other tracks. Then build the `AccumulationChart` (descending
step-lines, red stranded dots, green rebase connectors, the single-agent-cellforge seed rule) and the
Config-B split-screen money shot.
**Integration duty:** owns the final `demo.jsonl` + `demo.protocol.py` + `demo.diagnosis.json` swap and the
`DEMO_CLAIM_MODE` (`beats_seed`/`structural_only`) honesty switch — but only at E/F blocks, so this track
is never blocking. Strikes the stale N13 meta-note in `06` §12.

### Track R — "Reliability, Replay & the corpus" (insurance + glue) — **Karen Ma**
**Docs:** `07` (+ the cross-track recording/sweep glue).
**Why grouped & why Karen:** `07` is the de-risk spine — the boundary wrappers, the four-rung fallback
ladder, `preflight.sh`, and the recorded corpus that makes the demo network-free. It touches **every**
track's seam at the *recording* layer (it wraps B1 dispatch from `02`, B2 Gemini from `01`, B3 verifier
from `03`, and emits the `events.jsonl` `06` plays), so a dedicated owner who sees all four boundaries
keeps the replay honest. With 4 people we can afford to split this from Track P (in a 3-person world it
would merge into P — see fallback below).
**Very first commit:** `src/harness/boundary.ts` (`Boundary<Req,Res>` + `wrapBoundary` + `FixtureStore`)
and **wrap B3 (the verifier) FIRST** (`07` §9 A-block) — it's **offline, free, needs no Google creds**, so
Karen can record a real `solve + opentrons_simulate` verdict on the seed cell model on hour one and prove
`ALLOW_VERIFIER_RERUN` re-derives the identical verdict (the L2 "we didn't fake the simulator" check). In
parallel, scaffold `src/harness/event-bus.ts` (`makeLiveEventBus` / `makeStreamPlayer`) so Track P emits
through it and Track V reads SSE from it.
**Integration duty:** owns the both-modes-same-seed corpus recording (D-block), the Act-2 recording
(E-block), the L2 equality test + `preflight.sh` + `faculty.mp4` (F-block), and the `manifest.json` gate
that `demo.sh` checks (composed < baseline, both modes, `opentronsSimulate.available`,
`diagnosticianLocalized`). Strikes the stale N13 meta-note if present in `07`.

### Cross-track handoffs (the only synchronization points)
1. **t≈1h:** Track P (Micah) commits `contracts.ts` → unblocks S, V, R. *(Hard barrier — the only one.)*
   cellforge is already on disk, so Track S needs no second "asset ready" barrier.
2. **t≈B-block:** Track S (Ainur) publishes the canonical task-API surface — `applyOp`/`evaluate` +
   re-exported `solve`/`validate`/`objective` (A7) — and confirms `dimension` provenance (A8) → Track P's
   `05.rebaseAndRevalidate` (N11) and Track R's verifier recorder consume them.
3. **t≈C/D-block:** Track P's `dispatch` injects Track S's real `runExperiment` (which wraps
   `design_cell` + `opentrons_simulate`); Track P runs the both-modes-same-seed sweep → produces
   `runs/*.jsonl` and (via Track R) the recorded corpus.
4. **t≈E/F-block:** Track V (Will) swaps synthetic `dev.jsonl` for the real `demo.jsonl` +
   `demo.protocol.py` + `demo.diagnosis.json` from Track R's recording; sets `DEMO_CLAIM_MODE` from the
   real final objective vs the seed. Track R freezes the demo `runId` and the `faculty.mp4` floor.

### Each track's very-first commit (one-line recap)
| Track | Owner | Docs | Very first commit |
|---|---|---|---|
| P — Plumbing & Control | **Micah Stubbs** | `00`, `01`, `05` | `src/contracts.ts` (00 §5 verbatim, committed) → then `blackboard.ts`+`events.ts` |
| S — Science, Sandbox & cellforge | **Ainur Nygmet** | `02`, `03`, `04` | `src/task/objective.ts` + `objective.test.ts` (the composite cellforge lacks) ‖ `fixtures/grounding/<seed>.json` |
| V — Viz & money shot | **Will Stark** | `06` | `viz/lib/eventStore.ts` (converged reducer) + 14-event fixture + idempotency test |
| R — Reliability & corpus | **Karen Ma** | `07` | `src/harness/boundary.ts` + `wrapBoundary`, **wrap B3 verifier first** (offline, no creds) |

### If only 3 builders
Merge **Track R into Track P** (one person owns `00`/`01`/`05`/`07` — all the TypeScript orchestrator +
record/replay read-side, which share the `Event` contract intimately and the `makeLiveEventBus`/`makeStreamPlayer`
seam). Keep **Track S** (`02`/`03`/`04` — the cellforge/sandbox half) with **Ainur** (domain owner) and
**Track V** (`06`) with **Will**. The seam between S and the P+R bundle is exactly the
`dispatch`/`evaluate`/`Event` boundary — the cleanest cut in the system, the one `00` §7 already draws.

### If only 2 builders
Merge **Track V into the P+R bundle** (one person owns `00`/`01`/`05`/`06`/`07` — all the
TypeScript-orchestrator + read-side, which share the `Event` contract), and give **Track S** (`02`/`03`/`04`
— the cellforge/science/sandbox half) to **Ainur**. The seam between them is the
`dispatch`/`getFeatures→evaluate`/`Event` boundary — `00` §7's clean cut.

---

### One-line operating rule
**`00` wins every tie; cellforge is a real asset you wrap (never rewrite) and its missing piece is only
the `objective`; build the stub/replay path first on every track so nothing blocks; lock C3/C4/A8/N11
(+A7) before writing real module code; the rebase runs IN-PROCESS, never re-dispatched.**
