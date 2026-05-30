# 01 — Orchestrator & Blackboard (Workstream W1)

**Owner:** Solo builder · **Track:** AI for Science (AGI House × Google DeepMind) · **Window:** ~36h
**Build:** **Quorum** = cellforge × AutoScientists, converged.
**This doc covers:** the Gemini 3.5 Flash **orchestrator** and the **blackboard** over the champion **cell model** — the heartbeat/dispatch loop that spawns N Managed-Agent **designers**, owns all shared state (`Champion` / `QueueItem` / `ExperimentResult`), runs the noise-aware **promotion gate** (must pass the solver + `opentrons_simulate` **and** improve the objective), performs the `baseline` (clobber/strand) vs `composed` (rebase) decision, and emits the append-only **Event** stream the viz consumes.

> The orchestrator is the **only** component that holds control logic. Managed Agents have **no function-calling / structured-output / MCP** — they emit stdout + files, and the worker shim parses them. All branching, queueing, promotion, rebase, and event emission live here. Gemini 3.5 Flash is used for the small JSON-shaped control decisions (design-patch proposal generation, KEEP-borderline adjudication), never for orchestration plumbing. A stronger model is reserved for **hard repairs** only and is invoked inside the worker (`02`), not here.

> **What's real vs. what's new (honesty, restated for this doc).** cellforge today is **constraint-satisfaction to one feasible design** — propose → solve → validate → repair (deterministic rules) → loop to FEASIBILITY, then compile a runnable Opentrons protocol. It is **not** a metric optimizer. Quorum is the convergence that **adds** the optimization objective (cheapest / fastest / smallest among *valid* designs), the **swarm** of concurrent designers, and the **composition fix** (rebase). Nowhere in this doc do we claim cellforge "already optimizes." The composition effect size is **measured by the sweeps in `05`, never asserted**; the floor result is the first true-concurrency characterization of an agent-design swarm. Anti-gaming is **free**: `opentrons_simulate` is a real simulator, not a scorable benchmark — there is nothing to game.

**Read alongside:**
- `00-architecture-and-contracts.md` — authoritative expansion of every type/event/mode below. If anything here disagrees with 00, **00 wins** (and 00 is being re-pointed onto the converged contracts in the same sweep — see §15 seam #7).
- `BUILD-GOAL.md` — the anchor: the converged Quorum goal, the four fixes, and the two-act demo.
- `02-managed-agent-worker.md` — the worker side of the `dispatch input` / `worker returns` contract; how a designer runs cellforge's **propose → solve → validate → repair** on a patch, computes the `objective`, derives `simPassed` from `opentrons_simulate`, and captures a re-appliable patch for rebase.
- `03-science-skills-grounding.md` — **the grounding/verifier is cellforge's catalog + solver + `opentrons_simulate`** (the un-gameable arbiter). Science Skills is **optional** biology enrichment for the assay, not the core; the orchestrator passes its handle through dispatch but never depends on it.
- `04-task-and-metric.md` — `assaySpec`, the assay DAG, the **objective** composite (cost / throughput / footprint; **LOWER = better** — exact formula owned by `04`), and the design search space proposals draw from.
- `05-concurrency-composition-contribution.md` — the experiment design that drives `stranded_rate(W)` and `accumulation(W)` sweeps; the orchestrator is the harness that produces those numbers. **05 owns the composition algorithm; 01 adapts/dispatches it** (see §9, §15 seam #1).
- `06-faculty-viz-and-demo.md` — the consumer of the Event stream; the split-screen baseline-clobber vs composed-rebase view, then act 2 (the Diagnostician).
- `07-reliability-replay-and-risks.md` — the record/replay harness this loop runs against, plus failure handling. cellforge runs **hardware-free** (`opentrons_simulate` is a real, free verifier), which is a major reliability win.

---

## 1. Responsibilities & non-goals

### 1.1 In scope (W1)
1. Own the **blackboard**: the single in-process source of truth for the champion **cell model** `Champion`, the `QueueItem` queue, and the `ExperimentResult` log.
2. **Heartbeat/dispatch loop**: maintain up to `W` concurrent Managed-Agent designers; claim pending queue items; dispatch; collect results.
3. **Proposal generation**: ask Gemini 3.5 Flash for the next batch of `QueueItem.proposal`s (design patches) across the search-space `dimension`s `'instrument' | 'assignment' | 'layout' | 'repair' | 'consolidation'` (see `04`).
4. **Decision policy** per returned `ExperimentResult`, branching on `mode`:
   - `baseline` → clobber-or-strand (current AutoScientists behavior).
   - `composed` → rebase-and-recheck when the winner's base is stale.
5. **Promotion gate**: a candidate may replace the champion **only** if it is `feasible` (passed solver + `opentrons_simulate`, i.e. `simPassed`) **and** improves the objective. Noise-aware **second-check** when the objective is within tolerance.
6. Emit the **append-only Event stream** that `06` renders.
7. Drive the **sweeps** (`05`): run the loop at multiple `W` and in both modes, recording `stranded_rate(W)` and `accumulation(W)`.
8. Run under the **record/replay** harness (`07`) so the demo is deterministic and offline-safe.

### 1.2 Out of scope (owned elsewhere)
- Building/calling the Managed Agent sandbox; running cellforge propose→solve→validate→repair; parsing agent stdout/files → `02`.
- The catalog + solver + `opentrons_simulate` verifier implementation and the optional Science Skills enrichment → `03`.
- Defining the `assaySpec`, the exact **objective** composite, and the search-space content → `04`.
- The composition **algorithm** (rebase/compose semantics) → `05` (01 dispatches it).
- The Next.js viz → `06`.

---

## 2. Shared contracts used here (verbatim)

These are **the** types, in their **converged** (Quorum) shape. Do not introduce alternatives. (`00` is authoritative; it is being re-pointed onto exactly these shapes — see §15 seam #7.)

```ts
// Blackboard state (JSON-serializable)
interface Champion {
  id: string;               // stable identity of the champion lineage (not the version)
  version: number;          // int, monotonic; bumped on every promote (KEEP)
  cellModelRef: string;     // pointer to the champion's CellModel IR artifact (path or content hash)
  objective: number;        // composite of cost/throughput/footprint — LOWER = better (formula in 04)
  feasible: boolean;        // passed solver + opentrons_simulate (an infeasible model is never champion)
}

interface QueueItem {
  id: string;
  proposal: string;         // a design patch to try (natural language / pseudo-diff, from Gemini)
  dimension: 'instrument' | 'assignment' | 'layout' | 'repair' | 'consolidation';
  claimedBy?: string;       // agentId once claimed
  baseVersion?: number;     // int — champion.version at claim time
  status: 'pending' | 'claimed' | 'done';
}

interface ExperimentResult {
  expId: string;
  agentId: string;
  baseVersion: number;      // int — the champion.version the worker built on
  proposal: string;
  objective: number;        // composite the worker computed from the resulting cell model (LOWER = better)
  feasible: boolean;        // did the resulting model pass solver + opentrons_simulate
  simPassed: boolean;       // opentrons_simulate specifically accepted the compiled protocol
  outcome: 'KEEP' | 'DISCARD' | 'STRANDED' | 'FAILED'; // FAILED = infeasible OR opentrons_simulate rejected
  modelDiff: string;        // the re-appliable design patch (used by rebase)
  artifactRef: string;      // pointer to the worker's output bundle (compiled protocol + deck + BOM + logs)
  ts: number;
}

// Orchestrator -> Worker (dispatch input)
interface DispatchInput {
  assaySpec: AssaySpec;     // see 04 — the assay DAG + objective definition
  champion: Champion;       // the current champion CELL MODEL (carries cellModelRef)
  proposal: string;         // the design patch to apply on champion.cellModelRef
  catalog: Catalog;         // the instrument catalog (03) — capabilities the solver assigns against
}
// Worker -> Orchestrator: returns ExperimentResult
//   (worker runs cellforge propose->solve->validate->repair on the patch; objective computed
//    from the resulting model; simPassed from opentrons_simulate. See 02.)

// Append-only event stream (the viz consumes ONLY this)
interface Event {
  type: 'spawn' | 'claim' | 'design' | 'validate' | 'result' | 'promote' | 'strand' | 'rebase';
  agentId: string;
  expId?: string;
  objective?: number;       // present on 'validate'/'result'/'promote' (and 'rebase' if a re-eval objective is known)
  version?: number;         // int — relevant champion.version (base at claim/design; new at promote)
  mode: 'baseline' | 'composed';
  ts: number;
}

type Mode = 'baseline' | 'composed';
```

**Mode semantics (the whole point):**
- `baseline` — current AutoScientists behavior. On a worker `KEEP` whose `baseVersion !== champion.version`, compare the candidate `objective` to the **current** `champion.objective`; if it improves (past the gate, and `feasible`), **REPLACE** (clobber). A stale-base `KEEP` that does **not** beat the current champion is recorded `outcome:'STRANDED'` — its design work is thrown away.
- `composed` — **the fix**. On a `KEEP` whose `baseVersion !== champion.version`, **REBASE** the design patch (`modelDiff`) onto the **current** champion cell model and **re-run solver + validate** (`opentrons_simulate`) before promotion, so concurrent improvements **compound** instead of colliding.

**The canonical composition example (use it everywhere):** agent A swaps in a cheaper instrument (lowers cost); agent B improves the deck layout (tightens footprint). `baseline` lets one clobber the other (only one promotes; the other strands). `composed` rebases B's layout patch onto A's cheaper champion and **re-validates on the real simulator**, so **both** compound — cheaper **and** tighter — and the simulator proves the merged design still runs.

**Instruments (this loop produces them — see `05`):**
- `stranded_rate(W) = strandedExperiments / totalExperiments` at concurrency `W`.
- `accumulation(W) = champion.objective trajectory over experiments` at concurrency `W`, `baseline` vs `composed`. (Because LOWER objective = better, a *good* trajectory **descends**.)

---

## 3. Module layout (W1 files)

All W1 code lives under `src/orchestrator/`. Node 20+ / TypeScript, ESM.

```
src/
  orchestrator/
    types.ts              # re-exports the shared contract types from 00 (single import site for W1)
    blackboard.ts         # Blackboard class: champion cell model, queue, results, append(event). The ONLY mutator of state.
    events.ts             # EventBus: append-only log + subscribe(); fans out to SSE (06) and the recorder (07)
    proposer.ts           # Gemini 3.5 Flash: proposeBatch(assaySpec, champion, history) -> QueueItem[] (design patches)
    gemini.ts             # thin Gemini API client (JSON-mode helper, retry, record/replay shim hook)
    decision.ts           # applyResult(result, mode): pure-ish decision policy -> {action, events, nextChampion?}
    gate.ts               # promotion gate: passesGate (feasible + objective improved), isBorderline(), reconfirm()
    rebase.ts             # composeRebase(staleResult, champion, dispatch): re-apply patch, re-run solver+validate, return ExperimentResult
    dispatcher.ts         # spawn/claim/dispatch to designers (calls into 02); concurrency limiter
    loop.ts               # the heartbeat: orchestrate() main control loop; sweep driver
    config.ts             # W, gate thresholds, seeds, budgets, mode, replay flags (env-overridable)
    ids.ts                # monotonic id/version helpers (expId, agentId, version bump)
    index.ts              # CLI entrypoint: parse flags -> run one (mode,W) cell or a full sweep
  worker/                 # 02 — dispatch target: cellforge propose->solve->validate->repair (referenced, not owned here)
  science/                # 03 — catalog + solver + opentrons_simulate verifier (+ optional Science Skills) (referenced)
  shared/contracts.ts     # 00 — the verbatim types above (source of truth)
```

**State store choice:** **in-process, single-writer, in-memory, with an append-only JSONL mirror to disk.**
- Rationale (36h, solo): no external DB. One Node process owns the blackboard; the only mutator is the `Blackboard` class. Concurrency is over *designer I/O* (sandboxes running cellforge + `opentrons_simulate`), not over *state writes* — every state mutation is funneled through the single-threaded event loop, so we get serialization for free and **no locks**.
- Durability/debuggability: every `Event` and every `ExperimentResult` is appended to `runs/<runId>/events.jsonl` and `runs/<runId>/results.jsonl` as it happens. This is also exactly what the replay harness (`07`) reads back, and what the sweep analysis (`05`) crunches. A crash loses only in-flight designers, never committed history.
- The champion snapshot at each promotion is written to `runs/<runId>/champions/<version>.json` — the **CellModel IR** plus its `objective`/`feasible` — so rebase and post-hoc analysis can reconstruct any version's design.

---

## 4. Blackboard (`blackboard.ts`)

The blackboard is a class with **all** mutations as methods. Reads return frozen snapshots so callers (dispatcher, viz feed) can't mutate shared state.

```ts
class Blackboard {
  private _champion: Champion;            // the champion CELL MODEL
  private _queue: QueueItem[] = [];
  private _results: ExperimentResult[] = [];
  private events: EventBus;
  readonly mode: Mode;
  readonly runId: string;

  constructor(seedChampion: Champion, mode: Mode, events: EventBus, runId: string);

  // ---- reads (snapshots; never live refs) ----
  champion(): Champion;                 // structuredClone
  pendingItems(): QueueItem[];          // status==='pending'
  results(): ExperimentResult[];
  stats(): { total: number; stranded: number; kept: number; failed: number };

  // ---- queue mutations ----
  enqueue(items: QueueItem[]): void;    // status defaulted to 'pending'
  claim(itemId: string, agentId: string): QueueItem; // sets claimedBy, baseVersion = champion.version, status='claimed'; emits 'claim'
  markDone(itemId: string): void;       // status='done'

  // ---- result + promotion mutations ----
  recordResult(r: ExperimentResult): void;        // append to _results + results.jsonl; emits 'result'
  promote(next: Champion, viaExpId: string): void; // version already bumped by caller; persist IR snapshot; emit 'promote'

  // event passthrough so callers emit through one place
  emit(e: Omit<Event, 'mode' | 'ts'>): void;       // fills mode+ts, appends to log
}
```

**Invariants the blackboard enforces (assert in dev):**
- `champion.version` is strictly monotonic; `promote()` requires `next.version === _champion.version + 1`.
- **The champion is always feasible.** `promote()` rejects any `next` with `feasible === false` — an infeasible cell model can never become champion (it never passed the solver + `opentrons_simulate`). The seed champion (§12) is a feasible cell model whose objective is measured once.
- `claim()` stamps `baseVersion = champion.version` **at claim time** — this is the value compared later to detect staleness. Never re-stamp.
- A `QueueItem` can be claimed once. Double-claim throws (the dispatcher must respect `pendingItems()`).
- `recordResult` is append-only; results are never edited (a rebase produces a **new** `ExperimentResult`, it does not mutate the stale one).

---

## 5. Event stream (`events.ts`)

Append-only. The viz (`06`) and recorder (`07`) are pure subscribers; they never write.

```ts
class EventBus {
  private log: Event[] = [];
  private subs: ((e: Event) => void)[] = [];
  constructor(private mode: Mode, private sink: (e: Event) => void /* JSONL writer */);

  append(partial: Omit<Event, 'mode' | 'ts'>): Event; // stamps mode + ts=Date.now(), pushes, fans out
  subscribe(fn: (e: Event) => void): () => void;       // returns unsubscribe
  snapshot(): Event[];                                  // full log (for late SSE joiners / replay)
}
```

**Event emission map — exactly when each `type` fires:**

| `type` | Emitted by | When | Carries |
|---|---|---|---|
| `spawn` | dispatcher | a Managed-Agent designer is created for a claim | `agentId` |
| `claim` | blackboard.claim | a `QueueItem` moves pending→claimed | `agentId`, (`version` = baseVersion) |
| `design` | dispatcher | worker shim reports it began cellforge propose→solve→repair on the patch (`02`) | `agentId`, `expId`, (`version` = baseVersion) |
| `validate` | dispatcher | worker shim reports `opentrons_simulate` ran on the candidate (`02`) | `agentId`, `expId`, `objective?` |
| `result` | blackboard.recordResult | an `ExperimentResult` lands | `agentId`, `expId`, `objective` |
| `promote` | blackboard.promote | a new champion cell model is installed (gate passed: feasible + improved) | `agentId`, `expId`, `objective`, `version` |
| `strand` | decision (baseline) | a stale-base KEEP loses → `outcome='STRANDED'` | `agentId`, `expId`, `objective` |
| `rebase` | rebase (composed) | a stale-base KEEP's patch is re-applied onto the current champion + re-validated | `agentId`, `expId`, `version` (target champion version) |

`mode` is stamped on **every** event so the split-screen view (`06`) can route baseline vs composed without ambiguity, even when both modes run in one process for the side-by-side demo.

> **Naming note (vs the pre-reframe series):** the converged Event taxonomy replaces the old `train_start` with the two-beat `design` (cellforge proposes/solves/repairs the patch) → `validate` (`opentrons_simulate` runs). This mirrors the cellforge loop and gives `06` a distinct "running the real simulator" beat to render. There is **no** `train` event anywhere — the swarm designs and validates, it does not train a model.

---

## 6. Proposer (`proposer.ts` + `gemini.ts`)

Gemini 3.5 Flash generates the *content* of work — **design patches** — not the *control flow*. It returns a small JSON array of proposals across the search-space dimensions defined in `04`. Flash is the **cheap proposer** (fix #4: cost-effectiveness); the strong model is reserved for **hard repairs** inside the worker (`02`), never here.

```ts
// proposer.ts
async function proposeBatch(
  assaySpec: AssaySpec,
  champion: Champion,            // the current champion CELL MODEL (objective + feasible + cellModelRef)
  history: ExperimentResult[],   // recent outcomes so it doesn't repeat losers
  n: number
): Promise<QueueItem[]>;
```

- **Prompt shape:** system describes the assay DAG and the **objective** (a composite of BOM cost, throughput, and deck footprint where **LOWER = better** — exact formula owned by `04`), the instrument **catalog** (Opentrons OT-2/Flex, Bio-Rad CFX thermocycler, sealed microfluidic sub-cell, PreciseFlex transport arm, Hamilton STAR as vendor #2 — from `03`), the design `dimension`s, and the current champion summary (its objective + which instruments it uses). User asks for `n` candidate **design patches**, each `{ proposal, dimension }` over `dimension ∈ {'instrument','assignment','layout','repair','consolidation'}`.
  - `instrument` — add/swap/remove an instrument (e.g. swap a pricey arm for a cheaper one, or add an Opentrons Flex to clear a `VOLUME_EXCEEDS_CAPABILITY`).
  - `assignment` — re-assign which capable instrument runs an operation (the solver's job; the patch nudges it).
  - `layout` — re-pack the Opentrons deck (free up slots, reduce footprint).
  - `repair` — apply a targeted structural fix (the cellforge repair rules become *proposals* the bandit can choose, not a fixed ladder — fix #2: principled allocation).
  - `consolidation` — merge/share resources across ops (e.g. one tiprack for two ops) to cut cost/footprint.
- **Output contract:** strict JSON array `[{ proposal: string, dimension: string }]`. `gemini.ts` runs JSON-mode, strips any stray code fences, and validates with a tiny schema check (incl. `dimension` ∈ the enum); on parse failure it retries once with a "return JSON only" reminder, then falls back to a **static proposal bank** baked from `04` (so the loop never stalls on a flaky model call). This mirrors the project-wide `parseJsonPayload()` discipline.
- `proposeBatch` assigns `id` (via `ids.ts`) and `status:'pending'`; `baseVersion`/`claimedBy` are left unset until claim.
- **Grounding note:** proposals are graded by cellforge's solver + `opentrons_simulate` — an **un-gameable** verifier. The proposer can suggest anything; only patches whose resulting cell model is **feasible** and **improves the objective** survive the gate. (Optional Science Skills biology enrichment for the assay is owned by `03` and is **not** required for the core loop.)
- **Record/replay:** every Gemini call goes through `gemini.ts`, which in `replay` mode reads a recorded response keyed by a hash of the request. See `07`.

---

## 7. Decision policy (`decision.ts`) — the baseline/composed branch

This is the heart of W1. Given an `ExperimentResult` and the current `mode`, decide what happens to the champion cell model and which events fire. Kept as close to pure as possible: it takes a champion snapshot in and returns an intent; the caller (`loop.ts`) applies it through the blackboard so there is exactly one writer.

```ts
interface Decision {
  action: 'PROMOTE' | 'DISCARD' | 'STRAND' | 'REBASE' | 'GATE_RECHECK';
  nextChampion?: Champion;          // present iff action==='PROMOTE'
  events: Omit<Event, 'mode' | 'ts'>[];
  // for GATE_RECHECK / REBASE, loop.ts performs the follow-up dispatch
  recheck?: { proposal: string; baseVersion: number; modelDiff: string; expId: string };
}

function applyResult(r: ExperimentResult, champion: Champion, mode: Mode): Decision;
```

**Algorithm:**

```
applyResult(r, champion, mode):
  if r.outcome == 'FAILED':
      return DISCARD            // infeasible OR opentrons_simulate rejected; result event already logged
  if !r.feasible || !r.simPassed:
      // defensive: a non-feasible / un-simulated candidate can NEVER promote (un-gameable verifier)
      return DISCARD
  if r.outcome == 'DISCARD':
      return DISCARD            // worker self-determined it didn't improve the objective over its own base
  // r.outcome == 'KEEP' (feasible, simPassed, and improved the objective over the base it designed on)
  fresh = (r.baseVersion == champion.version)

  if fresh:
      // candidate built on the current champion — clean comparison
      if passesGate(r.objective, champion.objective):   // improved past PROMOTE_EPSILON (LOWER is better)
          return GATE_RECHECK if isBorderline(r.objective, champion.objective) else PROMOTE(buildChampion(r, champion))
      else:
          return DISCARD

  else:  // STALE base (champion advanced while this designer ran)
      if mode == 'baseline':
          // AutoScientists behavior: compare absolutely to CURRENT champion objective
          if passesGate(r.objective, champion.objective):
              return GATE_RECHECK if isBorderline else PROMOTE(buildChampion(r, champion))   // clobber
          else:
              return STRAND   // <-- the stranding loss baseline incurs; emit 'strand'
      else:  // mode == 'composed' — THE FIX
          return REBASE  // re-apply r.modelDiff onto current champion, re-run solver + opentrons_simulate (see §9)
```

Notes:
- `buildChampion(r, champion)` returns the next `Champion`: `version = champion.version + 1`, `objective = r.objective`, `feasible = true` (it passed; the gate already required `feasible && simPassed`), `cellModelRef`/`id` derived from the worker artifact (`r.artifactRef`, `r.modelDiff`). Version bump and the actual `promote()` happen in `loop.ts` so the blackboard stays the single writer.
- **`passesGate` compares in the LOWER-is-better direction** (an improvement is `champion.objective - candidate.objective >= PROMOTE_EPSILON`). Feasibility is a *hard* precondition checked before the numeric comparison ever runs — see §8.
- The **only** structural difference between modes is the `else`/stale branch: `baseline` clobbers-or-strands; `composed` rebases. Everything else is shared. This keeps the head-to-head honest — same proposer, same designers, same gate, same assay, same simulator; **only the composition step differs**. (`05` relies on this for a clean A/B.)
- We never claim the fix works until the sweep measures it. The worst case `composed` still has to characterize is "rebase didn't help" — and `baseline` at high `W` still gives us the **first true-concurrency `stranded_rate` characterization** of an agent-design swarm, which is itself the contribution floor.

---

## 8. Promotion gate (`gate.ts`) — feasibility-hard + noise-aware

A candidate may replace the champion **only** if **(1)** it is `feasible` (passed the solver + `opentrons_simulate`, i.e. `simPassed === true`) **and (2)** it improves the objective past a noise margin. Feasibility is the un-gameable arbiter; the noise margin stops the champion from ratcheting on simulator/measurement jitter in the cost/throughput estimate (which would otherwise let a lucky stale clobber look like progress in `baseline` and pollute the comparison).

```ts
function passesGate(candidate: number, current: number): boolean;
  // current - candidate >= PROMOTE_EPSILON   (LOWER objective is better; default eps from config)
  // PRECONDITION (checked by the caller before this): candidate result is feasible && simPassed.

function isBorderline(candidate: number, current: number): boolean;
  // PROMOTE_EPSILON <= (current - candidate) < BORDERLINE_BAND   (improvement is real but within the noise band)

function reconfirm(
  r: ExperimentResult,
  champion: Champion,
  dispatch: DispatchFn
): Promise<{ confirmed: boolean; secondObjective: number; expId: string }>;
  // re-run the SAME design patch on the same base with a different solver/sim seed (config.SEEDS[1]);
  // the re-run must ALSO be feasible && simPassed;
  // confirmed = (champion.objective - mean(r.objective, secondObjective)) >= PROMOTE_EPSILON
```

**Gate flow (driven by `loop.ts`):**
1. A KEEP that is `feasible && simPassed`, clears `passesGate`, but is `isBorderline` → `action: 'GATE_RECHECK'`.
2. `loop.ts` dispatches a **second-check** re-run of the *same* design patch on the *same* base (a fresh designer, different solver/sim seed, `expId` linked). Emits a normal `design` → `validate` → `result`. The re-run must itself be `feasible && simPassed` (a re-run that fails to simulate fails the recheck).
3. If the **mean** of the two objectives still clears `PROMOTE_EPSILON` over the champion → promote (version bump, `promote` event). Else → `DISCARD` (do not strand; a failed gate recheck on a fresh base is just a non-improvement).
4. A clear, non-borderline improvement (≥ `BORDERLINE_BAND` better than champion) promotes immediately — no second check, to save budget.

The gate applies identically in both modes, and after a `composed` rebase the **rebased** result must pass the same gate — feasibility-hard included — so composition can never sneak a noisy or infeasible win through.

> **Why feasibility can't be gamed:** `simPassed` comes from `opentrons_simulate`, a real Opentrons simulator, not a scorable benchmark. There is no surrogate score to overfit; a patch either yields a cell model the simulator accepts or it doesn't. This is fix #3 (anti-gaming), and it is **free** here.

---

## 9. Rebase / compose (`rebase.ts`) — the composition fix (01 adapts; 05 owns the algorithm)

Only reached in `composed` mode for a stale-base KEEP. **`05` owns the composition algorithm** (how a patch is rebased onto a newer cell model and what "compose" means structurally); **`01` adapts it** — it constructs the dispatch, re-runs solver + validate through the same worker path, and folds the fresh result back through the gate. This is the prior integration seam resolution: 01 does not re-implement the algorithm, it orchestrates a re-dispatch.

```ts
async function composeRebase(
  stale: ExperimentResult,     // KEEP whose baseVersion < champion.version
  champion: Champion,          // current (newer) champion CELL MODEL
  dispatch: DispatchFn,        // re-dispatch to a designer (02) to re-apply + re-solve + re-validate
  events: EventBus
): Promise<ExperimentResult>;   // a NEW result, baseVersion = champion.version
```

**Procedure:**
1. Emit `rebase` event (`agentId = stale.agentId`, `expId = stale.expId`, `version = champion.version` = target base).
2. Construct a `DispatchInput` whose `champion` is the **current** champion cell model and whose `proposal` re-applies `stale.modelDiff` onto it. The patch representation and how the worker re-applies + re-solves it is defined in `02` (the worker accepts `{ assaySpec, champion, proposal, catalog }` and reproduces the design change on the new base, then runs cellforge solve → validate → `opentrons_simulate`). The orchestrator treats it as: *"take this champion cell model, re-apply this previously-winning design patch, re-solve and re-validate, re-measure the objective."*
3. The worker returns a **fresh** `ExperimentResult` with `baseVersion = champion.version`, a freshly computed `objective`, and `feasible`/`simPassed` from re-running `opentrons_simulate` on the merged design.
4. Feed that fresh result back through `applyResult` (it is now `fresh`, so it takes the clean-comparison path) → gate (feasibility-hard) → promote if it clears. Record it as its own result (append-only; the stale one stays in the log with no separate strand event — in `composed` we **never** strand, we rebase).

**The worked example (what the demo shows):** the stale KEEP is agent B's layout patch, measured on champion v=K. While B ran, agent A's cheaper-instrument patch promoted to v=K+1. In `composed`, `composeRebase` re-applies B's layout patch onto the **K+1 (cheaper)** champion and re-runs `opentrons_simulate`. If the merged "cheaper + tighter" cell model is feasible and improves the objective, it promotes to v=K+2 — **both** improvements compounded, and the **simulator proved the combination still runs**. `baseline` would have stranded B entirely.

**Honesty guardrails baked into rebase:**
- A rebase can **fail to compose** — the patch may not apply cleanly onto the newer cell model, or it applies but the solver/`opentrons_simulate` now rejects it (e.g. the cheaper instrument lacks the capability B's layout assumed), or it composes but no longer improves the objective. All of these are fine and expected sometimes: the rebased result simply doesn't clear the gate → `DISCARD`. We log the attempt; we do not pretend it succeeded. The **measured fraction of rebases that compose** is itself a reported result in `05`.
- Rebase consumes a designer slot and budget (it re-runs the solver + simulator); the loop accounts for these so the `accumulation(W)` comparison is fair (composed pays for its rebases; if its champion objective still descends faster, that's real).

---

## 10. Dispatcher & concurrency (`dispatcher.ts`)

```ts
type DispatchFn = (input: DispatchInput) => Promise<ExperimentResult>;

class Dispatcher {
  constructor(private W: number, private bb: Blackboard, private dispatch: DispatchFn);
  // claims up to (W - inflight) pending items and runs them; resolves results back into the loop
  async pump(): Promise<void>;
  inflight(): number;
}
```

- **Concurrency model:** a simple semaphore of width `W` (the demo runs `W = 30` live Managed-Agent sandboxes). While `inflight < W` and `pendingItems()` is non-empty: pick a pending item, allocate an `agentId` (emit `spawn`), `bb.claim(itemId, agentId)` (emit `claim`), build `DispatchInput` from a **fresh champion snapshot**, call `dispatch` (the designer — `02` — emits `design`, then `validate` when `opentrons_simulate` runs, returns `ExperimentResult`). On resolve: `bb.recordResult` (emit `result`), then hand the result to `loop.ts` for `applyResult`.
- **Why a snapshot at dispatch:** the champion can advance between claim and dispatch; we capture `baseVersion` at **claim** (in the blackboard) and pass the champion cell-model snapshot at **dispatch**. The staleness check later is `result.baseVersion !== currentChampion.version`. This is precisely the window that creates stranding under concurrency — and it widens with `W`, which is the effect `stranded_rate(W)` measures.
- **Backpressure:** if the queue empties but the sweep isn't done, the loop asks the proposer for another `proposeBatch` (§6). The loop is "always keep `W` designers busy until the experiment budget `B` is spent."
- **Real vs replay dispatch:** `dispatch` is injected. In live mode it's the Managed-Agent designer from `02` (which runs cellforge + `opentrons_simulate` in the sandbox). In replay mode it's the recorded-result player from `07`. The orchestrator code is identical — only the injected `DispatchFn` changes. This is what lets the demo run offline and deterministically. (cellforge is hardware-free, so even a *live* run needs no lab — `opentrons_simulate` is the whole verifier.)

---

## 11. Main loop (`loop.ts`)

```ts
interface RunResult {
  mode: Mode;
  W: number;
  finalChampion: Champion;
  results: ExperimentResult[];
  events: Event[];
  strandedRate: number;                    // stranded_rate(W)
  accumulation: { exp: number; objective: number }[]; // champion.objective trajectory (descends when improving)
}

async function orchestrate(cfg: RunConfig): Promise<RunResult>;
```

**Heartbeat (one tick):**
1. `dispatcher.pump()` — fill idle designer slots from the queue (claims/spawns/dispatches).
2. Drain resolved results: for each, `applyResult(r, bb.champion(), cfg.mode)`:
   - `PROMOTE` → bump version, `bb.promote(next, expId)` (emit `promote`); record accumulation point (the new champion objective).
   - `DISCARD` → nothing further.
   - `STRAND` (baseline only) → set `result.outcome='STRANDED'` for the record, emit `strand`.
   - `GATE_RECHECK` → run `reconfirm` (§8); resolve to PROMOTE or DISCARD.
   - `REBASE` (composed only) → run `composeRebase` (§9); feed the fresh result back through this same step.
3. If `pendingItems()` is low and budget remains → `proposer.proposeBatch(...)` → `bb.enqueue(...)`.
4. Stop when **experiment budget `B`** is spent (counting designers, gate rechecks, and rebases) and all inflight resolve.
5. Compute `strandedRate = stranded/total` and the `accumulation` trajectory; return `RunResult`. Persist `RunResult` to `runs/<runId>/summary.json`.

**Sweep driver:** `runSweep(modes, Ws, seed)` runs `orchestrate` for each `(mode, W)` cell against the **same** recorded designer results (so baseline and composed see identical underlying experiments and the only difference is the composition policy). Emits a combined `sweep.json` for `05` to chart `stranded_rate(W)` and `accumulation(W)` baseline-vs-composed, and for `06` to drive the side-by-side. Running both modes off one recording is what makes the head-to-head an apples-to-apples comparison rather than two independent noisy runs.

---

## 12. Config (`config.ts`)

```ts
interface RunConfig {
  mode: Mode;                 // 'baseline' | 'composed'
  W: number;                  // concurrency (designers); swept e.g. [1,2,4,8,16,30]
  budgetExperiments: number;  // B — total dispatches allowed (designers + rechecks + rebases)
  seeds: number[];            // [primary, secondSeed, ...] — solver/sim seeds for the noise recheck
  PROMOTE_EPSILON: number;    // min objective improvement to promote (LOWER is better; units = the 04 composite)
  BORDERLINE_BAND: number;    // below this improvement, require a second-seed reconfirm
  replay: 'live' | 'record' | 'replay';
  runId: string;
  proposalBatchSize: number;  // n per proposeBatch (default 6)
  seedChampion: Champion;     // version 0 — a FEASIBLE seed cell model; its objective is measured once at startup
}
```

All values env-overridable (`W1_W`, `W1_MODE`, `W1_EPSILON`, `W1_REPLAY`, …) so the demo and the sweeps can be parameterized from `index.ts` without code edits.
- The **seed champion** is a **feasible** CellModel IR — the minimal valid workcell for the assay (it must already pass the solver + `opentrons_simulate`, because the champion is always feasible). Its `objective` is measured once at startup (version 0); we do **not** hardcode it.
- `PROMOTE_EPSILON` / `BORDERLINE_BAND` are in the **units of the `04` objective composite** (cost/throughput/footprint blend). Their defaults are calibrated from the measured seed-to-seed variance of the objective on the simulator (owned by `04`/`05`), not guessed — see §15 seam #4.

---

## 13. Build steps (W1, in order)

1. **Scaffold** `src/orchestrator/*` and `types.ts` re-exporting the verbatim **converged** contracts from `00`/`shared/contracts.ts` (`Champion` with `cellModelRef`/`objective`/`feasible`, etc.). Get `tsc` green on empty stubs.
2. **Blackboard + EventBus** (`blackboard.ts`, `events.ts`): in-memory state + JSONL mirror. Unit-test the invariants (monotonic version, claim-once, stamped baseVersion, **champion-always-feasible**).
3. **IDs + config** (`ids.ts`, `config.ts`): monotonic `version`/`expId`/`agentId`, env overrides, the feasible seed champion.
4. **Fake designer** (a local `DispatchFn` that returns deterministic `ExperimentResult`s from a fixture — varying `objective`, `feasible`, `simPassed`) so the loop is testable **before** `02` lands. This is also the seed of the replay player (`07`).
5. **Decision + gate** (`decision.ts`, `gate.ts`): implement §7/§8 against the fake designer; unit-test every branch — fresh KEEP, stale KEEP baseline→strand, stale KEEP composed→rebase, FAILED, infeasible/`!simPassed`→DISCARD, borderline→recheck→promote/discard, and the LOWER-is-better comparison direction.
6. **Dispatcher + loop** (`dispatcher.ts`, `loop.ts`): semaphore of width `W`, full heartbeat, budget stop, accumulation/stranded computation.
7. **Rebase** (`rebase.ts`): wire `composeRebase` (re-dispatch through the same `DispatchFn`); with the fake designer, simulate "patch still composes + improves on newer base" vs "no longer feasible / no longer improves" cases.
8. **Proposer + Gemini** (`proposer.ts`, `gemini.ts`): JSON-mode design-patch call + static fallback bank (over the 5 dimensions); record/replay shim.
9. **Sweep driver + CLI** (`index.ts`): `runSweep([baseline,composed], [1,2,4,8,16,30])` off one recording; write `sweep.json` + per-cell `summary.json`.
10. **Swap in the real designer** from `02` (cellforge propose→solve→validate→repair + `opentrons_simulate` in a Managed-Agent sandbox) for live mode; record a golden run; verify replay reproduces identical events.
11. **Hand `events.jsonl` / SSE to `06`** and `sweep.json` to `05`/`06`.

Acceptance for each step is its unit test passing + `tsc` clean (per project commit-integrity rule: never import an uncommitted module — keep `02`/`03` behind injected interfaces until they're committed).

---

## 14. Acceptance criteria (W1 "done")

**Functional**
- [ ] Loop spawns and keeps `W` designers busy until budget `B` is spent; never exceeds `W` inflight (verified at `W = 30`).
- [ ] Every state mutation goes through `Blackboard`; `champion.version` is strictly monotonic; no double-claims; **no infeasible cell model is ever promoted to champion.**
- [ ] `claim()` stamps `baseVersion = champion.version` at claim time; staleness is detected as `result.baseVersion !== champion.version`.
- [ ] The gate is **feasibility-hard**: a result with `feasible === false` or `simPassed === false` can never promote, in either mode, including after a rebase.
- [ ] `baseline`: a stale-base KEEP that does not improve the current champion objective is recorded `outcome:'STRANDED'` and emits exactly one `strand` event; a stale-base KEEP that improves it clobbers (promotes).
- [ ] `composed`: a stale-base KEEP **never** strands; it emits a `rebase` event, re-applies the patch onto the current champion, re-runs the solver + `opentrons_simulate`, and promotes iff the rebased result is feasible and passes the gate.
- [ ] Promotion gate: a borderline KEEP triggers a second-seed reconfirm (which must itself be feasible/simPassed); promotes only if the two-seed mean clears `PROMOTE_EPSILON`; a clear improvement promotes without a second seed.
- [ ] The eight `Event` types fire exactly per the §5 map, each stamped with the correct `mode` and `ts`, in the order a viewer would expect (`spawn`→`claim`→`design`→`validate`→`result`→{`promote`|`strand`|`rebase`}).

**Measurement (feeds `05`)**
- [ ] `orchestrate` returns `strandedRate` and the `accumulation` trajectory per `(mode, W)`.
- [ ] `runSweep` runs both modes off one recorded set of designer results, so baseline vs composed differ **only** in the composition policy.
- [ ] Output `sweep.json` lets `05`/`06` plot `stranded_rate(W)` (expected to rise with `W` in baseline) and `accumulation(W)` (composed champion objective expected to **descend** at least as fast as baseline; the effect size is **measured and reported, not assumed**).

**Reliability (feeds `07`)**
- [ ] In `replay` mode the loop is fully deterministic (no network, no live sandboxes), reproducing a golden `events.jsonl` byte-for-event.
- [ ] A `FAILED` designer result (infeasible or `opentrons_simulate` rejected) is handled as `DISCARD` and frees its slot; a flaky Gemini call falls back to the static proposal bank; neither stalls the loop.

**Honesty / framing**
- [ ] No claim that cellforge "already optimizes," and no claim that the composition fix works, appears anywhere before `05`'s sweep measures it; the floor result ("first true-concurrency characterization of an agent-design swarm") holds even if `composed` shows no gain.
- [ ] No "hours into minutes" / time-compression framing anywhere; the value prop is **parallel-design scaling** (compounding vs colliding) + the un-gameable real-simulator verifier + the runnable Opentrons artifact.
- [ ] The artifact is named: `out/protocol.py` (real Opentrons) + deck diagram + BOM + (act 2) the Diagnostician report.

---

## 15. Seams to other docs (resolve during integration)

These are the cross-doc contract edges W1 depends on. Flagged for the integration pass:

1. **Composition algorithm ownership (rebase)** — **`05` owns the composition algorithm**; `01` adapts it (constructs the re-dispatch, re-runs solver + `opentrons_simulate`, folds the fresh result through the gate). The concrete patch (`modelDiff`) format and the worker's re-apply + re-solve semantics are owned by `02`. The `DispatchInput` for a rebase carries `{ assaySpec, champion, proposal:<re-applied modelDiff>, catalog }`. **Lock the re-apply contract with `02` and the algorithm boundary with `05`.**
2. **Catalog handle threading** — `catalog` is passed through `DispatchInput` to the designer (the solver assigns operations to capable instruments against it). Its exact shape is owned by `03-science-skills-grounding.md`. The **optional** Science Skills biology enrichment is *not* in the core dispatch path; if used, it threads as an extra opaque handle the orchestrator never reads. **Confirm the `Catalog` shape with `03`.**
3. **`AssaySpec` + search-space dimensions** — `assaySpec` content and the `dimension` enum (`'instrument'|'assignment'|'layout'|'repair'|'consolidation'`) come from `04-task-and-metric.md`; the proposer prompt and the static fallback bank must match `04`'s defined search space. **Sync the dimension enum with `04`.**
4. **Objective definition + gate thresholds** — the exact **objective** composite (how cost/throughput/footprint combine; confirm **LOWER = better**) is owned by `04`. `PROMOTE_EPSILON` / `BORDERLINE_BAND` are in those units and must be calibrated from the measured seed-to-seed variance of the objective on `opentrons_simulate` (owned by `04`/`05`). **Lock the objective formula with `04`; calibrate thresholds after the first real run.**
5. **Budget accounting fairness** — `composed` spends extra dispatches on rebases (each re-runs the solver + simulator); `05` must count these against the budget so `accumulation(W)` is a fair comparison. **Agree the budget definition with `05`.**
6. **Event-stream consumption** — `06` consumes the Event stream and `mode` field only; confirm the SSE transport (the EventBus `sink`), that late joiners get `snapshot()`, and that `06` renders the new `design`/`validate` beats (replacing the old `train_start`). The split-screen is a pure `mode` filter. Act 2 (the Diagnostician report) is read from the champion `artifactRef`, not the Event stream. **Align transport + the two-act surface with `06`.**
7. **00 contract re-point (in-flight)** — the authoritative `00-architecture-and-contracts.md` still shows the **pre-reframe** ProteinGym field names in its TS blocks (`metric`, `codeRef`, `featuresUsed`, `scienceSkills`, `baseFeaturesRef`, the `train_start` event, the `getFeatures` grounding). This doc conforms to the **converged** contracts per `BUILD-GOAL.md` and the reframe (`objective`, `cellModelRef`, `feasible`, `simPassed`, `modelDiff`, `assaySpec`, `catalog`, `dimension` enum, `design`/`validate` events, solver + `opentrons_simulate` as the verifier). **`00` must be re-pointed onto these shapes in the same sweep; until it is, treat this doc's §2 as the converged target and reconcile `00` to match.** (This is a doc-series migration seam, not a runtime disagreement — all `01`–`07` move together.)
