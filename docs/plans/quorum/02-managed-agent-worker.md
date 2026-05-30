# 02 — Managed Agent Worker (Workstream W2)

> **Series:** This is one doc in a parallel-buildable set for **Quorum** (cellforge ×
> AutoScientists, converged). See `MASTERPLAN.md` for the overall plan and
> `00-architecture-and-contracts.md` for the authoritative expansion of all shared
> types/events (this doc conforms to that block exactly). Siblings referenced here:
> `BUILD-GOAL.md` (the anchor — the swarm-design + Diagnostician goal),
> `01-orchestrator-and-blackboard.md` (who dispatches us and consumes our results),
> `03-science-skills-grounding.md` (OPTIONAL biology enrichment for the assay — **not** the
> core verifier), `04-task-and-metric.md` (the design search space + the exact `objective`
> composite we compute), `05-concurrency-composition-contribution.md` (rebase/compose — note:
> the **worker never rebases**; it only reports), `06-faculty-viz-and-demo.md` (consumes the
> events we emit), `07-reliability-replay-and-risks.md` (the record/replay harness this doc
> plugs into).

---

## 1. Scope and one-paragraph mental model

**W2 is the per-scientist worker.** Each design agent in the swarm is a **Google Managed
Agent** — an isolated Linux sandbox reached over the **Interactions API** (pinned to
`Api-Revision: 2026-05-20`). The orchestrator (W1) hands a worker exactly one unit of work via
the `dispatch input` contract; the worker **runs cellforge (Python) inside its sandbox** —
applies the proposed design patch to the current champion **cell model**, then runs cellforge's
own loop (**solve → validate → repair**), where `validate` invokes the real **`opentrons_simulate`**
as an un-gameable verifier, and returns exactly one `ExperimentResult`. **All control logic —
what to try, whether to KEEP/DISCARD, when to rebase — lives in the orchestrator, not in the
agent**, because the Managed Agent has **no function-calling, no structured-output, and no
MCP**. The orchestrator's only channel into the agent's "mind" is the agent's **stdout and the
files it writes** in its sandbox; W2 owns the discipline of making that channel reliable: a
strict file protocol, a parser, and a record/replay shim so the demo never depends on a live
sandbox being healthy in the room.

The contribution lives one layer up (true concurrency + rebase/compose so concurrent design
improvements *compound* instead of colliding — see `05-concurrency-composition-contribution.md`).
W2's job is to make **one design agent** a clean, swappable, fully-instrumented unit that the
orchestrator can run **N at a time** (the demo runs **30**).

> **Honesty (carry it into the code).** cellforge *today* is constraint-satisfaction to **one
> feasible** design — it is **not** a metric optimizer. The optimization (cheapest/fastest/
> smallest among *valid* designs) and the swarm are what the convergence **adds**. The worker
> computes an `objective` (a composite of BOM cost / throughput / deck footprint — `04`) from
> the resulting model so the orchestrator can rank designs, but the worker never claims a
> design is "best" and never decides promotion. The un-gameable arbiter of *validity* is
> `opentrons_simulate`, not a scorable benchmark — so anti-gaming is **free** here.

### What W2 owns vs. does not own

| W2 owns | W2 does **not** own |
|---|---|
| Interactions API client (create agent, send turn, poll, fetch files) | Deciding which proposal to run (W1) |
| The worker **file protocol** (`result.json`, `objective.txt`, `sim.json`, `model.diff`, `log.ndjson`) | KEEP/DISCARD/STRANDED/promotion decisions (W1) |
| The agent **prompt template** (plain-text task brief, since no tools/JSON-mode) | Rebase/compose of a stale-base design patch (W1, see `05-…`) |
| stdout/file **parsing** into a typed `ExperimentResult` | The blackboard + champion-version bookkeeping (W1) |
| Driving cellforge `solve → validate(opentrons_simulate) → repair` on the patch | The exact `objective` composite definition (W4 owns the formula) |
| Computing `objective`, `feasible`, `simPassed` from the resulting cell model | The bandit / value-based allocation over dimensions (W1) |
| Emitting `design` / `validate` / `result` events for one experiment | The viz (W6) — we only append events |
| Record/replay of one worker run (the **P0 real run**) | Optional Science-Skills assay enrichment internals (W3) |

---

## 2. The hard constraints (read before writing any code)

1. **Pin the revision.** Every Interactions API call sends header `Api-Revision: 2026-05-20`.
   Put it in one place (`worker/interactions-client.ts`) and never inline it. A drift here is
   the most likely silent failure in the room.
2. **No function-calling / structured-output / MCP inside the agent.** Do **not** ask the
   agent to "return JSON via a tool" or "call the solver as a function". The agent is a sandbox
   that runs cellforge and writes files. The orchestrator does structured reasoning (via
   **Gemini 3.5 Flash**, with a stronger model only for hard repairs/critique — see
   `01-orchestrator-and-blackboard.md`); the agent does compute.
3. **The only outputs we trust are files on the sandbox FS**, fetched after the turn
   completes. stdout is used for liveness/log streaming and last-ditch fallback parsing, not
   as the primary result channel (stdout can be truncated/interleaved).
4. **The verifier is `opentrons_simulate`, and it runs INSIDE the sandbox.** cellforge's
   catalog + solver + `opentrons_simulate` *are* the grounding and the un-gameable verifier.
   It is **hardware-free** (a real, free simulator — a major reliability win: no robot in the
   room). The worker must surface its verdict honestly as `simPassed` (and `feasible`), never
   paper over a rejection. Optional **Science Skills** assay enrichment (`03`) may be injected
   as an extra input file, but it is *enrichment for the biology of the assay*, not the core —
   a worker with no Science-Skills input still produces a valid `ExperimentResult`.
5. **One worker call = one `ExperimentResult`.** No batching, no multi-experiment turns. This
   keeps `baseVersion` semantics clean for the composition layer.
6. **Determinism for the objective.** cellforge's solver and repair rules are deterministic;
   seed anything that isn't (op ordering, tie-breaks). Two runs of the same proposal on the
   same `baseVersion` must produce the same `objective` and the same `simPassed`, or replay and
   the rebase comparison become meaningless.

---

## 3. Where W2 sits in the contracts

W2 is the **right-hand side** of the orchestrator↔worker contract. Exact shapes (authoritative
in `00-architecture-and-contracts.md`; reproduced for implementation convenience):

```ts
// INPUT to the worker (from orchestrator)
interface DispatchInput {
  assaySpec: AssaySpec;        // the lab-automation assay to design a workcell for (W4 owns shape)
  champion: Champion;          // current/base champion CELL MODEL the proposal builds on
  proposal: Proposal;          // the design patch to try this experiment (W1 authored)
  catalog: Catalog;            // cellforge instrument catalog (OT-2/Flex, CFX, microfluidic, PreciseFlex, vendor #2)
}

interface Champion {
  id: string;                  // stable identity of the champion lineage (not the version)
  version: number;             // int — the baseVersion this experiment builds on
  cellModelRef: string;        // pointer to the champion's cell-model IR (model.py state: Topology+Capabilities+Process)
  objective: number;           // composite of cost/throughput/footprint — LOWER = better (formula in 04)
  feasible: boolean;           // passed solver + opentrons_simulate
}

// OUTPUT from the worker (the ONLY thing a worker returns)
interface ExperimentResult {
  expId: string;
  agentId: string;
  baseVersion: number;         // int — copied from champion.version at dispatch
  proposal: Proposal;
  objective: number;           // composite computed from the RESULTING cell model (lower = better)
  feasible: boolean;           // solver assigned every op + injected transport, no unresolved diagnostics
  simPassed: boolean;          // opentrons_simulate accepted the compiled protocol
  outcome: 'KEEP' | 'DISCARD' | 'STRANDED' | 'FAILED'; // FAILED = infeasible OR opentrons_simulate rejected
  modelDiff: string;           // the applied patch as a diff over champion.cellModelRef (so 05 can rebase)
  artifactRef: string;         // pointer to out/ bundle: protocol.py + deck diagram + BOM
  ts: number;
}
```

**Critical contract subtlety — who sets `outcome`.** The worker computes the **raw signals**
needed to decide outcome (the `objective`, `feasible`, `simPassed`, whether the run crashed) but
**the orchestrator owns the KEEP/DISCARD/STRANDED decision**, because those depend on the *live*
champion at decision time, not the base the worker designed against. To keep the contract
honest, the worker fills `outcome` with only the two values it can know on its own:

- `'FAILED'` — the run could not produce a *valid* design: cellforge could not reach feasibility
  (unresolved diagnostics after repair), **or** `opentrons_simulate` rejected the compiled
  protocol (`feasible === false || simPassed === false`), **or** the sandbox/process died with
  no parseable result. `FAILED` is distinct from a valid-but-worse design.
- `'KEEP'` — the run produced a **valid** design (`feasible && simPassed`) with a computed
  `objective`. **"KEEP" from the worker means "this is a valid candidate, here is its cost/
  throughput/footprint number"** — it is *not* a promotion. The orchestrator re-labels it to
  `DISCARD` (objective not better than the live champion) or `STRANDED` (better but
  `baseVersion != champion.version` and we are in `baseline` mode) or leaves it `KEEP` (and
  proceeds to promote / rebase).

> This split is the single most important integration seam between W1 and W2. It is restated
> in `00-architecture-and-contracts.md` and `01-orchestrator-and-blackboard.md`; if the two
> docs disagree, `00` wins. See **§11 Seam flags**.

**Events W2 emits** (append-only; viz consumes only these — `06-faculty-viz-and-demo.md`):

```ts
interface Event {
  type: 'spawn'|'claim'|'design'|'validate'|'result'|'promote'|'strand'|'rebase';
  agentId: string;
  expId?: string;
  objective?: number;          // present on 'result' (and 'validate' if a sim verdict carries a number)
  version?: number;            // int — the relevant Champion.version (base at claim/design)
  mode: 'baseline'|'composed';
  ts: number;
}
```

W2 emits **`design`** (when the agent begins applying the patch + solving), **`validate`** (when
`opentrons_simulate` returns its verdict on the compiled protocol), and **`result`** (when a
parsed `ExperimentResult` is in hand, carrying `objective`). It may emit **`spawn`** when it
creates a fresh Managed Agent, if the orchestrator delegates spawn to the worker factory (see
§6). It does **not** emit `claim`, `promote`, `strand`, or `rebase` — those are orchestrator
state transitions. The `mode` field is passed **down from the orchestrator** on dispatch and
echoed onto every event so the split-screen demo can filter by mode.

---

## 4. The worker file protocol (the contract *inside* the sandbox)

Because the agent has no structured output, **the sandbox filesystem is the API**. The
orchestrator writes inputs into the sandbox before the turn and reads outputs after. Fixed
paths, all under `/work`:

### Inputs (orchestrator → sandbox, written before/with the turn)

| Path | Producer | Contents |
|---|---|---|
| `/work/assay.json` | W4 via W1 | `assaySpec`: the assay DAG to realize as a workcell (operations, sample identities, the objective weights to use) |
| `/work/champion.json` | W1 | `champion` (id, version, cellModelRef, objective, feasible) |
| `/work/proposal.json` | W1 | `proposal`: the design patch to apply (the change + its `dimension`: instrument \| assignment \| layout \| repair \| consolidation) |
| `/work/champion_model.py` | W1 (from `champion.cellModelRef`) | the current champion **cell-model IR** the patch mutates (Topology + Capabilities + Process) |
| `/work/catalog.json` | W1 | the cellforge `catalog`: OT-2/Flex, Bio-Rad CFX, microfluidic sub-cell, PreciseFlex arm, Hamilton STAR as vendor #2 (unit_cost_usd, duration_s, deck_slots per instrument) |
| `/work/skills.json` | **W3** (optional) | OPTIONAL Science-Skills assay enrichment; absent on a bare run. Never required for a valid result. |

### Outputs (sandbox → orchestrator, written by the agent, fetched after the turn)

| Path | Required? | Contents | Consumed by |
|---|---|---|---|
| `/work/result.json` | **yes (primary)** | `{ objective:number, feasible:bool, simPassed:bool, modelDiff:string, artifactRef:string, baseVersion:int, diagnostics?:Diag[], notes?:string }` | W2 parser → `ExperimentResult` |
| `/work/objective.txt` | yes (redundant) | a single float, e.g. `1843.50` (the composite; lower = better) | fallback if `result.json` malformed |
| `/work/sim.json` | yes | `{ simPassed:bool, simulator:'opentrons_simulate'|'structural-only', verdict:string }` | fallback for `simPassed`; also drives the `validate` event |
| `/work/out/protocol.py` | yes | the **real Opentrons Python protocol** cellforge compiled (the runnable artifact) | `artifactRef` points at `/work/out`; W6 / demo |
| `/work/out/deck.txt` (+ `bom.json`) | yes | deck diagram + BOM (instruments, unit costs, footprint) | the artifact bundle (`05-…` rebase re-applies the patch; demo shows it) |
| `/work/model.diff` | yes | the applied patch as a diff over `champion_model.py` (the **modelDiff**) | W1 rebase (`05-…`), `modelDiff` field |
| `/work/log.ndjson` | optional | one JSON object per line: cellforge progress (propose/solve/validate/repair iterations, structured `diagnostics.py` codes — **not** stack traces) that the worker tails for `design`/`validate`/liveness | W2 log streamer → console + (optionally) events |

**Why redundant outputs?** `result.json` is the happy path. But a half-finished sandbox often
writes `objective.txt` and `sim.json` even when full JSON serialization throws. The parser (§5)
tries `result.json` first, then reconstructs from `objective.txt` + `sim.json`, then scrapes the
last `OBJECTIVE=` / `SIM=` lines from stdout, then declares `FAILED`. This multi-tier fallback is
what keeps a single flaky agent from stalling the whole swarm.

> **`baseVersion` is written by the orchestrator, not invented by the agent.** The agent copies
> it straight from `/work/champion.json` into `/work/result.json`. The orchestrator **overrides**
> `result.baseVersion` with the `champion.version` it dispatched against — the file value is only
> a sanity check. If they disagree, log a warning and trust the dispatch value. This guarantees
> the composition layer (`05-…`) always knows the true base the patch was built on.

### The agent program (what actually runs in the sandbox)

cellforge itself runs in the sandbox. A thin self-contained Python entrypoint, `worker_design.py`,
is sent in (baked into the agent image, or written via the turn). It:

1. Loads `/work/assay.json`, `/work/champion.json`, `/work/proposal.json`,
   `/work/champion_model.py`, `/work/catalog.json` (and `/work/skills.json` if present).
2. **Applies the `proposal` patch** to the champion cell model (e.g. swap an instrument, change
   an op→instrument assignment, retune the deck layout — the proposal schema is a small tagged
   union keyed by `dimension`; see `04-task-and-metric.md` for the design search space).
3. Runs cellforge's loop on the patched model (`repair.py design_cell`):
   **solve** (`solver.py`: assign each op to a capable instrument, inject transport `move` ops,
   lay out the Opentrons deck) → **validate** (`validate.py`: cheap structural checks, then the
   real `opentrons_simulate` if installed) → **repair** (deterministic rules from `repair.py`:
   add an Opentrons Flex on `VOLUME_EXCEEDS_CAPABILITY`/`DECK_OVERFLOW`, add a tiprack on
   `NO_TIPRACK`, …) → loop to FEASIBILITY.
4. On feasibility, **compiles the IR** to a real Opentrons protocol (`compilers/opentrons.py`)
   into `/work/out/protocol.py`, and runs `opentrons_simulate` over it as the final gate.
5. **Computes `objective`** from the resulting model using the weights in `assay.json` — the
   composite of BOM cost (`Instrument.unit_cost_usd`), throughput (`Operation.duration_s`), and
   deck footprint (`deck_slots`); the exact formula is owned by `04-task-and-metric.md`. Lower
   is better.
6. Writes all output files atomically (write to `*.tmp`, `os.replace`), emitting structured
   progress lines to `/work/log.ndjson` (cellforge `diagnostics.py` records: `{code, message,
   FailureClass, opId?, instrumentId?}` — **not** stack traces) as it goes.

The script is **deterministic** and **hardware-free**: `opentrons_simulate` is a real, free
verifier that needs no robot. This is what makes replay faithful and the demo safe.

---

## 5. Module layout (W2)

All under `src/worker/` in the Node/TypeScript orchestrator repo. The Python that runs *inside*
the sandbox is **cellforge** plus a thin entrypoint, shipped to the agent under `sandbox/`.

```
src/worker/
  index.ts                  # runExperiment(dispatch): Promise<ExperimentResult> — the public entry
  interactions-client.ts    # thin Interactions API client; pins Api-Revision: 2026-05-20
  agent-factory.ts          # create/reuse a Managed Agent (one sandbox per scientist)
  file-protocol.ts          # constants for /work/* paths + JSON (de)serializers
  injector.ts               # writes assay/champion/proposal/champion_model/catalog (+skills?) into sandbox
  result-parser.ts          # multi-tier parse: result.json -> objective.txt+sim.json -> stdout -> FAILED
  log-streamer.ts           # tails /work/log.ndjson, emits design + validate + console lines
  events.ts                 # buildEvent(...) helpers (design, validate, result, spawn)
  errors.ts                 # typed errors: SandboxTimeout, ParseFailure, SimulatorUnavailable
  replay/
    recorder.ts             # WORKER_MODE=record: captures sandbox I/O to fixtures/
    player.ts               # WORKER_MODE=replay: serves a recorded run, no live API
    transport.ts            # picks live | record | replay based on env
sandbox/
  worker_design.py          # thin entrypoint: apply patch -> cellforge solve/validate/repair -> compile -> objective
  cellforge/                # the real cellforge package (model.py, solver.py, validate.py, repair.py,
                            #   diagnostics.py, catalog.py, compilers/opentrons.py, diagnostician.py, pipeline.py)
  requirements.txt          # cellforge deps + opentrons (provides opentrons_simulate)
fixtures/
  p0-real-run/              # THE captured demo-spine run (see §8)
    dispatch.json
    files_in/               # what we injected (assay/champion/proposal/champion_model/catalog)
    files_out/              # what the agent produced (result.json, objective.txt, sim.json, out/protocol.py, model.diff, ...)
    stdout.log
    events.ndjson
```

### Public entry — `src/worker/index.ts`

```ts
import type { DispatchInput, ExperimentResult, Event } from '../contracts'; // 00-…
import { pickTransport } from './replay/transport';

/**
 * Run exactly one experiment as one Managed Agent worker.
 * Pure w.r.t. the blackboard: it does NOT decide KEEP/DISCARD beyond FAILED/KEEP.
 * emit() appends to the shared event stream (06-faculty-viz-and-demo.md).
 */
export async function runExperiment(
  dispatch: DispatchInput,
  ctx: {
    expId: string;
    agentId: string;
    mode: 'baseline' | 'composed';     // echoed onto every event
    emit: (e: Event) => void;          // append-only event sink
  },
): Promise<ExperimentResult> {
  const t = pickTransport();           // live | record | replay
  return t.runExperiment(dispatch, ctx);
}
```

Every transport implements the same `runExperiment` signature, so the orchestrator never knows
or cares whether it's talking to a real sandbox or a fixture. **This single seam is the entire
de-risk story for W2** — see `07-reliability-replay-and-risks.md`.

### Live transport — the real Interactions API path

```ts
// src/worker/replay/transport.ts (live branch, condensed)
async runExperiment(dispatch, ctx): Promise<ExperimentResult> {
  const agent = await agentFactory.acquire(ctx.agentId);     // create or reuse sandbox
  ctx.emit(buildEvent('spawn', ctx, { version: dispatch.champion.version })); // if newly created

  // 1. Inject the design inputs into the sandbox (champion cell model, proposal patch, catalog,
  //    assay; optional Science-Skills enrichment if present).
  await injector.writeInputs(agent, { dispatch });           // /work/*.json + champion_model.py

  // 2. Start the experiment turn (plain-text brief; NO tools/JSON-mode).
  ctx.emit(buildEvent('design', ctx, { version: dispatch.champion.version }));
  const turn = await client.sendTurn(agent, buildPrompt(dispatch));   // pins Api-Revision

  // 3. Stream the cellforge log for liveness; emit `validate` when opentrons_simulate verdicts.
  const stop = logStreamer.tail(agent, ctx);                 // fires `validate` on the sim line
  await client.waitForTurn(turn, { timeoutMs: TURN_TIMEOUT_MS });
  stop();

  // 4. Fetch output files and parse into ExperimentResult (multi-tier fallback).
  const out = await client.fetchFiles(agent, OUTPUT_PATHS);
  const result = resultParser.parse(out, { dispatch, ctx });

  ctx.emit(buildEvent('result', ctx, { expId: result.expId, objective: result.objective,
                                       version: result.baseVersion }));
  return result;
}
```

---

## 6. Interactions API integration

`src/worker/interactions-client.ts` is the **only** file that talks to Google. Keep it small,
keep the revision pinned, keep retries here.

### Responsibilities

- **Auth + base URL.** Reads creds/endpoint from env (`GOOGLE_*` / hackathon account in
  `deepmind-hack-agihouse/docs/admin/hackathon-account.md`). Never hard-code keys.
- **Pin the revision.** Every request: `headers['Api-Revision'] = '2026-05-20'`. One constant,
  one place.
- **Methods (names are stable across transports):**

```ts
interface InteractionsClient {
  createAgent(opts: { image?: string; setupFiles?: SandboxFile[] }): Promise<AgentHandle>;
  writeFiles(agent: AgentHandle, files: SandboxFile[]): Promise<void>;     // injector uses this
  sendTurn(agent: AgentHandle, promptText: string): Promise<TurnHandle>;   // plain text only
  waitForTurn(turn: TurnHandle, opts: { timeoutMs: number }): Promise<TurnResult>;
  streamStdout(agent: AgentHandle): AsyncIterable<string>;                  // for liveness
  fetchFiles(agent: AgentHandle, paths: string[]): Promise<Record<string, Buffer>>;
  disposeAgent(agent: AgentHandle): Promise<void>;
}
```

> **Exact request/response shapes for the Interactions API are not frozen in this repo yet.**
> They get nailed down in `00-architecture-and-contracts.md` against the live API console
> during P0. This client is written against the **method surface above**, so when the wire
> format lands, only the bodies of these methods change — nothing upstream moves. This is a
> deliberate insulation seam (see §11).

### `agent-factory.ts` — one sandbox per scientist

- `acquire(agentId)` → returns a live `AgentHandle`, creating a Managed Agent the first time
  (its image already contains cellforge + opentrons) and reusing it on subsequent experiments
  for that scientist. A scientist is a long-lived sandbox; an experiment is one turn within it.
  This matches the AutoScientists model of persistent agents reading shared state.
- Pool cap = `MAX_AGENTS` (the concurrency `W` the swarm runs at; the orchestrator owns the
  sweep, W2 just honors the cap). The demo runs **30** concurrent sandboxes. On `disposeAgent`,
  the sandbox is torn down.
- Emits `spawn` **once per newly created agent** (not per turn).

### `buildPrompt(dispatch)` — the plain-text brief

Since there is no JSON mode and no tools, the prompt is a deterministic, plain-English work
order. Skeleton:

```
You are a lab-automation design worker in an isolated sandbox running cellforge.

INPUTS (already present in /work):
  assay.json            - the assay (workcell to design) and the objective weights
  champion.json         - the current best cell-model design you are improving on
  proposal.json         - the single design patch to apply this run (with its dimension)
  champion_model.py     - the champion's cell-model IR (Topology + Capabilities + Process) to mutate
  catalog.json          - the instrument catalog you may assign ops to
  skills.json           - OPTIONAL assay-biology enrichment (may be absent; do not require it)

DO:
  1. Run:  python worker_design.py
  2. It applies proposal.json to champion_model.py, then runs cellforge:
       solve  -> assign ops to capable instruments, inject transport moves, lay out the deck
       validate -> structural checks, then opentrons_simulate (the verifier)
       repair -> deterministic fixes, loop to feasibility
     then compiles the IR to a real Opentrons protocol and computes the objective.
  3. Ensure these files exist when you finish:
       /work/result.json  /work/objective.txt  /work/sim.json
       /work/out/protocol.py  /work/model.diff

DO NOT:
  - call any external API or browse the web (everything you need is in /work)
  - try to "pass" the simulator by editing its output; opentrons_simulate is the arbiter
  - print the result as your final answer; the files are the result
```

The heavy lifting is in cellforge (deterministic, testable offline). The prompt is intentionally
dumb so it replays identically and so a weaker (cheap-Flash-proposed, but locally-executed) run
can't wander off-script. **Note:** the *proposal* the agent applies was authored by the
orchestrator's LLM (Gemini 3.5 Flash for routine proposals, a stronger model only for hard
repairs/critique — `01-…`); the agent itself runs no model, it runs cellforge.

---

## 7. Result parsing (multi-tier fallback) — `result-parser.ts`

```ts
export function parse(
  files: Record<string, Buffer>,
  { dispatch, ctx }: ParseCtx,
): ExperimentResult {
  const base = {
    expId: ctx.expId,
    agentId: ctx.agentId,
    baseVersion: dispatch.champion.version,   // authoritative: dispatch value, NOT file value
    proposal: dispatch.proposal,
    ts: Date.now(),
  };

  // Tier 1: result.json (happy path)
  const rj = tryJson(files['/work/result.json']);
  if (rj && isFinite(rj.objective)) {
    warnIfMismatch(rj.baseVersion, base.baseVersion);   // sanity only
    const feasible = !!rj.feasible;
    const simPassed = !!rj.simPassed;
    return { ...base,
             objective: rj.objective,
             feasible, simPassed,
             modelDiff: rj.modelDiff ?? diffFromFile(files),
             artifactRef: rj.artifactRef ?? '/work/out',
             // a design that didn't pass the verifier is NOT a candidate:
             outcome: (feasible && simPassed) ? 'KEEP' : 'FAILED' };
  }

  // Tier 2: objective.txt + sim.json
  const o = tryFloat(files['/work/objective.txt']);
  const sim = tryJson(files['/work/sim.json']);
  if (o != null && isFinite(o) && sim) {
    const simPassed = !!sim.simPassed;
    return { ...base, objective: o, feasible: simPassed, simPassed,
             modelDiff: diffFromFile(files), artifactRef: '/work/out',
             outcome: simPassed ? 'KEEP' : 'FAILED' };
  }

  // Tier 3: scrape "OBJECTIVE=<float>" and "SIM=pass|fail" from stdout
  const s = scrapeFromStdout(files['__stdout__']);   // { objective?, simPassed? }
  if (s.objective != null && s.simPassed === true) {
    return { ...base, objective: s.objective, feasible: true, simPassed: true,
             modelDiff: '', artifactRef: '', outcome: 'KEEP' };
  }

  // Tier 4: give up — orchestrator treats as a non-promoting failure
  return { ...base, objective: Number.NaN, feasible: false, simPassed: false,
           modelDiff: '', artifactRef: '', outcome: 'FAILED' };
}
```

**Rules the parser enforces:**

- `baseVersion` always comes from the **dispatch**, never the file (see §4).
- **A candidate is only `KEEP` if `feasible && simPassed`.** If `opentrons_simulate` rejected the
  protocol or cellforge never reached feasibility, the worker reports `FAILED` — there is no such
  thing as a "valid but unsimulated" candidate. This is the anti-gaming guarantee made concrete:
  the simulator's verdict is load-bearing in the outcome.
- A `FAILED` result still returns a well-formed `ExperimentResult` (with `objective: NaN`,
  `feasible:false`, `simPassed:false`) so the orchestrator's loop never throws on a dead worker —
  it just doesn't promote.
- The parser is **pure** and **unit-tested** against the captured `fixtures/p0-real-run/files_out/`
  and against corrupted variants (missing `result.json`; a `sim.json` with `simPassed:false`; only
  stdout).

---

## 8. The ONE real run to capture in P0 (the demo spine)

Per the build rules, the demo must rest on **at least one genuine end-to-end Managed-Agent run**,
with everything else replayable around it. W2 owns capturing it. **The P0 real run = one Managed
Agent producing a validated Opentrons protocol.**

### The P0 run definition

- **Assay:** the single canonical fixture assay (`assaySpec` frozen in `04-task-and-metric.md`):
  a small assay DAG of cellforge `Operation`s carrying `sample_ids`, with objective weights set.
- **Champion v0:** the seed cell model — the first *feasible* design cellforge reaches on the
  default catalog (e.g. a single OT-2 plus whatever transport/tipracks repair injects). It is
  **feasible** but deliberately **not optimized** (so the swarm has real headroom to lower cost /
  raise throughput / shrink footprint). Its `objective` is whatever v0 scores.
- **Proposal:** a real, cheap, defensible design move with `dimension:'instrument'` — e.g. swap a
  pricier instrument for a cheaper capable one (lower `unit_cost_usd`) **or** add an Opentrons Flex
  to clear a `VOLUME_EXCEEDS_CAPABILITY`/`DECK_OVERFLOW` diagnostic. One change, one experiment.
- **Execution:** one real Managed Agent, one real turn, real cellforge `solve → validate → repair`,
  real `opentrons_simulate`, real compiled `out/protocol.py`.

### What we capture (so the rest can replay)

Everything the live transport saw, written to `fixtures/p0-real-run/`:

- `dispatch.json` — the exact `DispatchInput`.
- `files_in/` — every file injected into the sandbox (assay, champion, proposal, champion_model,
  catalog, and skills if used).
- `files_out/` — `result.json`, `objective.txt`, `sim.json`, `out/protocol.py`, `out/deck.txt`,
  `out/bom.json`, `model.diff`, `log.ndjson`.
- `stdout.log` — full agent stdout.
- `events.ndjson` — the `spawn`/`design`/`validate`/`result` events, in order, with real `ts`.

`WORKER_MODE=record` produces this automatically (the recorder wraps the live transport and tees
every I/O). The acceptance bar for P0 is: **delete the network, set `WORKER_MODE=replay`, and
`runExperiment` returns a byte-identical `ExperimentResult` and the same event sequence.**

### Why this exact run

It is the smallest thing that proves all three claims at once: (a) Managed Agents on the
Interactions API actually execute cellforge in their sandbox, (b) the grounding/verifier is real
(`opentrons_simulate` genuinely accepts or rejects the compiled protocol — an un-gameable
arbiter, not a scorable benchmark), and (c) the event stream the Faculty viz needs is genuinely
produced by a worker, and the artifact (`out/protocol.py`) is a protocol you could actually run.
The concurrency/composition story (`05-…`) is then demonstrated by replaying *many* such captured
runs at varying `W` — but the spine is one real run, recorded here.

> Live-API gate: capturing the P0 run requires the hackathon Google account and a working
> Interactions endpoint. If the endpoint is flaky in-room, log a `docs/TODOS/human-tests/`-style
> note and fall back to the last good `fixtures/p0-real-run/` — the demo still runs entirely from
> replay. See `07-reliability-replay-and-risks.md` for the full fallback ladder.

---

## 9. Build steps (W2, in order)

A solo builder can land these incrementally; each step is independently testable.

1. **Contracts shim.** Create `src/contracts.ts` (or import from where `00-…` lands) with
   `DispatchInput`, `Champion`, `ExperimentResult`, `Event`, `Proposal`, `AssaySpec`, `Catalog`.
   *Do not re-derive shapes — copy from `00-architecture-and-contracts.md`.* (15 min)
2. **cellforge offline.** Stand up cellforge + opentrons in `sandbox/` and write
   `worker_design.py`; run it **locally** (no Managed Agent) against the W4 fixture assay + a
   seed champion model + the catalog. Confirm it applies the patch, reaches feasibility,
   `opentrons_simulate` passes, it writes all output files, and `objective` is stable across two
   runs. *This de-risks the whole design pipeline before any cloud is involved — and cellforge is
   hardware-free, so this is fully local.* (60–120 min)
3. **File protocol + parser.** Implement `file-protocol.ts` and `result-parser.ts`; unit-test the
   parser against `worker_design.py`'s real output and against corrupted variants (missing
   `result.json`; `sim.json` with `simPassed:false` → must yield `FAILED`; only stdout). (45 min)
4. **Replay transport first.** Build `replay/player.ts` + `transport.ts` and hand-author a
   minimal `fixtures/p0-real-run/`. Make `runExperiment` work end-to-end **in replay** and emit
   the right events (`design`/`validate`/`result`). *Now the rest of the team (W1/W6) can
   integrate against a worker that needs no cloud.* (45 min)
5. **Interactions client (live).** Implement `interactions-client.ts` against the real API
   (revision pinned), then `agent-factory.ts` and `injector.ts`. (90–150 min, API-shape
   dependent)
6. **Live transport + recorder.** Wire the live branch; run `WORKER_MODE=record` to capture the
   **real P0 run** (§8) — one Managed Agent producing a validated `out/protocol.py`. Verify replay
   reproduces it. (60 min)
7. **Log streamer + events polish.** Tail `/work/log.ndjson`, confirm `design` fires at turn
   start, `validate` fires on the `opentrons_simulate` verdict line, and `result` fires with the
   right `objective`/`version`/`mode`. (30 min)
8. **Hand off.** Confirm W1 can call `runExperiment` for N (up to 30) workers concurrently and
   that the `mode` field threads through to every event for the split-screen (`06-…`).

**Critical-path ordering note:** steps 1–4 require **zero** Google API access and unblock W1 and
W6 immediately. Do them first. The live Interactions integration (5–6) is the only part gated on
the room's network, and even if it slips, the captured P0 fixture keeps the demo alive. cellforge
running hardware-free (step 2) means the science is provable on a laptop on day one.

---

## 10. Acceptance criteria (W2 is "done" when…)

**Functional**

- [ ] `runExperiment(dispatch, ctx)` returns a well-formed `ExperimentResult` for the happy path
      and for every corrupted-output case (never throws; worst case `outcome:'FAILED'`,
      `objective:NaN`, `feasible:false`, `simPassed:false`).
- [ ] `outcome` from the worker is only ever `'KEEP'` (valid candidate) or `'FAILED'`; W2 never
      sets `DISCARD`/`STRANDED`/promotion (those are W1's, see §3 and `01-…`).
- [ ] A candidate is `KEEP` **only if `feasible && simPassed`**; an `opentrons_simulate` rejection
      or non-feasible run yields `FAILED` (anti-gaming made concrete).
- [ ] `baseVersion` on the result equals the dispatched `champion.version`, regardless of what the
      agent wrote into `result.json`.
- [ ] `modelDiff` is a re-applyable patch over `champion.cellModelRef` (so `05-…` can rebase it).

**Interactions API**

- [ ] Every outbound request carries `Api-Revision: 2026-05-20` (assert in a client unit test).
- [ ] No prompt/turn asks the agent for tool calls, structured output, or MCP — verified by a
      test that greps `buildPrompt` output for forbidden phrases.
- [ ] One scientist = one reused sandbox across multiple experiments; `MAX_AGENTS` cap honored
      (demo target: 30 concurrent).

**Grounding / verifier**

- [ ] The verifier is `opentrons_simulate` running **inside the sandbox**, hardware-free; the
      agent makes **no** outbound network calls (asserted by `worker_design.py` running offline).
- [ ] The P0 run's `simPassed` genuinely reflects `opentrons_simulate`'s verdict on the compiled
      `out/protocol.py` (i.e. flipping the protocol to something invalid flips `simPassed` to
      false → `FAILED`).
- [ ] Optional Science-Skills enrichment (`skills.json`) is accepted when present and **ignored
      cleanly when absent** — a bare run still produces a valid `ExperimentResult`.

**Events**

- [ ] Exactly one `design`, one `validate`, and one `result` event per successful experiment;
      `spawn` only on new-agent creation; every event carries the correct `mode`
      ('baseline'|'composed').

**De-risk / replay (the bar that matters in the room)**

- [ ] **The real P0 run is captured** in `fixtures/p0-real-run/` and committed (including a real
      `out/protocol.py`).
- [ ] With the network disabled and `WORKER_MODE=replay`, `runExperiment` reproduces the P0
      `ExperimentResult` and event sequence **identically**.
- [ ] W1 and W6 can develop and demo entirely against the replay transport (no Google access
      required to run the Faculty view).

**Determinism**

- [ ] Two live runs of the same proposal on the same `baseVersion` produce the same `objective`
      within `1e-6` and the same `simPassed` (cellforge solver/repair are deterministic; seed any
      tie-breaks).

---

## 11. Seam flags (cross-doc dependencies to resolve in integration)

These are the places where W2's correctness depends on a sibling doc agreeing exactly. Surface to
the integration pass.

1. **`outcome` ownership split (W1 ↔ W2).** W2 emits only `KEEP|FAILED`; W1 re-labels to
   `DISCARD|STRANDED|KEEP` against the *live* champion. Both `00-architecture-and-contracts.md`
   and `01-orchestrator-and-blackboard.md` must state this identically, or STRANDED counting (and
   thus `stranded_rate(W)`) breaks. **This is the highest-risk seam.**
2. **`baseVersion` source of truth (W1 ↔ W2 ↔ W5).** It is the **dispatch** `champion.version`,
   not the agent's file value. The rebase/compose logic in `05-…` relies on this being exact.
3. **`modelDiff` must be re-applyable (W2 ↔ W5).** The composed-mode rebase re-applies a
   stale-base winner's patch onto the *current* champion cell model and **re-runs solver +
   validate** before promotion. W2 guarantees `model.diff` is a clean patch over
   `champion.cellModelRef` (the cell-model IR) so `05-…` can recompute on a new base. The exact
   diff format (textual model.py diff vs. structured IR patch) must be agreed with `05-…`.
4. **`objective` composite definition (W2 ↔ W4).** W2 *computes* `objective` but `04-…` owns the
   exact formula and weights (how cost/throughput/footprint combine; **lower = better**). The
   weights ride in `assay.json`. If `04-…` changes the formula, only `worker_design.py`'s
   objective step changes. Must match `00`'s "LOWER = better" convention exactly.
5. **`AssaySpec` / `Proposal` / `Catalog` shapes (W2 ↔ W4).** `worker_design.py` decodes the
   proposal tagged union (keyed by `dimension`: instrument|assignment|layout|repair|consolidation),
   the assay DAG, and the catalog; those shapes live in `04-task-and-metric.md`. W2 conforms — it
   does not define them.
6. **Interactions API wire format (W2 ↔ `00-…`).** The method surface in §6 is frozen here, but
   the actual request/response bodies and `Api-Revision: 2026-05-20` field semantics get finalized
   in `00-…` during P0. Only the client method bodies should change.
7. **`mode` propagation (W1 ↔ W2 ↔ W6).** `mode` originates in W1's sweep, is passed on dispatch,
   echoed by W2 onto every event, and filtered by W6 for the split-screen. All three must use the
   literal strings `'baseline'|'composed'`.
8. **Optional Science-Skills enrichment (W2 ↔ W3).** `skills.json` is OPTIONAL assay-biology
   enrichment, **not** the verifier. W2 must run correctly with it absent; W3 owns its shape. If
   `00`/`03` later promote any enrichment key to required, flag it — today the core grounding is
   cellforge's catalog + solver + `opentrons_simulate`, not Science Skills.
9. **`Event.expId` primitive type (W2 ↔ W6).** `ExperimentResult.expId` is a `string` (canonical
   experiment identity); `Event.expId` is permissive in `00` (`number | string`). W2 emits the
   same `string` value on every event; W6 must order by `ts`, not by `expId`. (Inherited from
   `00`'s contract note.)
