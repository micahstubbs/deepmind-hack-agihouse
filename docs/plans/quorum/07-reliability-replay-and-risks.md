# 07 — Reliability, Replay, and Risks (Workstream W7)

> **Cross-cutting de-risk doc.** This workstream is the insurance policy for the
> 36h build: it guarantees the **Faculty** demo (`06-faculty-viz-and-demo.md`) is
> *identical whether it runs live or replayed*, and that no single live dependency
> (Google Managed Agents preview, the Gemini API, conference wifi) can take the
> swarm down on stage.
>
> **The biggest reliability win is structural, not earned by this doc:** cellforge
> runs **hardware-free**. The verifier is **`opentrons_simulate`** — a real, *free*,
> *deterministic* simulator that either accepts a deck layout or rejects it. There is
> no robot to provision, no wet-lab to schedule, no scorable benchmark to game, and
> no GPU training run whose stochasticity we have to wrangle. The "did the design
> actually work?" question is answered locally, offline, by a deterministic process.
> Most of what `W7` does is wrap the few remaining *live* surfaces (Managed-Agent
> dispatch + Gemini control logic) so even those can run from disk.
>
> **Contracts authority:** All type/field/event names below are from
> `00-architecture-and-contracts.md`. When this doc and `00` disagree, **`00` wins**.
> This doc invents **no new** contract names — it records, mutates, and replays the
> existing `Champion` / `QueueItem` / `ExperimentResult` / `Event` shapes only, plus
> the **solver + `opentrons_simulate` verifier** and the **Diagnostician** outputs
> defined in the sibling docs.

---

## 0. What W7 owns (and what it does not)

**W7 owns:**

1. The **record/replay harness** — a thin interception layer around the live
   boundaries (Interactions API dispatch, Gemini 3.5 Flash control logic) that
   captures one real run to disk and replays it deterministically. The
   **solver + `opentrons_simulate` verifier runs in-process and offline**, so it is
   *recorded for the L1 stream* but needs no network wrapper — see §2.
2. The **fallback ladder** — a four-rung degradation path (live → solver-only →
   replay → recorded screen capture) with an explicit, single env switch per rung.
3. The **morning-of access plan** — concrete pre-flight checks and mitigations for
   preview-availability and auth/rate-limit risk over conference wifi.
4. The **cut list** — what gets dropped, in what order, to land a demoable artifact
   inside 36h (one assay, a handful of instruments, one composition example, one
   injected break).
5. The **honest-results contingency** — how we report the composition effect when it
   is small, noisy, or null (the worst-case-is-still-a-result story from
   `MASTERPLAN.md` §2 and `05-concurrency-composition-contribution.md`): the worst
   case is the *first true-concurrency characterization* of an agent-design swarm.

**W7 does NOT own:**

- The orchestrator control loop, Blackboard store, or promotion logic →
  `01-orchestrator-and-blackboard.md`.
- The agent stdout/file protocol or Interactions API call shape →
  `02-managed-agent-worker.md`.
- The cellforge solver / `opentrons_simulate` / repair internals, the catalog, or
  the IR (`model.py`) → `03-science-skills-grounding.md` (grounding/verifier) and the
  cellforge codebase itself.
- The objective definition, the assay DAG, or the search space →
  `04-task-and-metric.md`.
- The REBASE/COMPOSE algorithm or the instruments themselves →
  `05-concurrency-composition-contribution.md`.
- The viz components or the Diagnostician's act-2 staging →
  `06-faculty-viz-and-demo.md`.

W7 **wraps** the live boundaries and **records** everything (including the offline
verifier's verdicts); it does not reimplement any of the above.

---

## 1. Design principle: the Event stream is the demo

From `MASTERPLAN.md` §3 and `06-faculty-viz-and-demo.md`: **the Faculty viz consumes
ONLY the append-only `Event` stream.** That single fact is what makes replay cheap
and faithful:

```ts
// 00-architecture-and-contracts.md → EVENT STREAM
Event: { type:'spawn'|'claim'|'design'|'validate'|'result'|'promote'|'strand'|'rebase',
         agentId, expId?, objective?, version?:int, mode:'baseline'|'composed', ts }
```

Because the viz never reads the Blackboard, the live API, the worker sandboxes, or
the simulator directly, **a faithful replay only has to reproduce the `Event` stream
in the same order with the same payloads.** Everything the judge sees is downstream
of those events. This is the load-bearing invariant of W7:

> **W7 invariant:** If `events.jsonl` is byte-identical between a live run and a
> replay, the Faculty demo is identical. Replay therefore targets the `Event` stream
> as its product, and treats the recorded API traffic + simulator verdicts only as
> the *means* to regenerate it (or, at the top fallback rung, bypasses regeneration
> entirely and plays the recorded stream straight through).

Two distinct replay levels fall out of this (both built in W7):

- **L1 — Stream replay (primary demo path).** Read a recorded `events.jsonl` and
  re-emit it on the same transport the live orchestrator uses, honoring inter-event
  timing. The orchestrator, workers, and simulator are **not in the loop**. This is
  the rung the demo runs on by default. Cannot fail from upstream flakiness because
  there is no upstream.
- **L2 — Boundary replay (faithfulness proof / dev loop).** Run the *real*
  orchestrator and workers, feed the two live boundaries (dispatch, Gemini) from
  recorded fixtures, and **re-run the real solver + `opentrons_simulate`** in-process
  (it is offline and deterministic, so it needs no fixture — it just *recomputes* the
  same verdict). This proves the recording is causally complete: the same
  orchestrator logic, fed the recorded responses, *and* the same real verifier,
  reproduces the recorded `events.jsonl`. Used in dev and as the "we didn't fake it"
  answer to a skeptical judge — and it is *cheap* here precisely because the verifier
  is free and offline.

L1 is what we show. L2 is what makes L1 honest. **Note the asymmetry vs the old
ProteinGym build:** there, the expensive/nondeterministic thing (model training) had
to be recorded at the boundary. Here, the verifier is *deterministic and free*, so L2
can re-derive verdicts rather than replay them — a strictly stronger honesty proof.

---

## 2. The recorded boundaries (two live, one offline)

The orchestrator (`01`) talks to a small number of surfaces. W7 inserts one
interception seam per **live** surface; the **verifier seam is offline** and is
recorded by *capturing its verdict*, not by intercepting a network call. Each seam is
a function-level wrapper, selected at process start by `RUN_MODE` (see §4), so the
orchestrator code is **boundary-agnostic**: it calls the same TypeScript interface in
every mode.

| # | Boundary | Live? | Owned by | What flows | Record key (deterministic hash of…) |
|---|---|---|---|---|---|
| B1 | **Interactions API** (Managed-Agent dispatch + stdout/file poll) | **live** | `02` | dispatch input `{ assaySpec, champion (cell model), proposal, catalog }` → raw agent stdout/files → parsed `ExperimentResult` | `expId` (the orchestrator-minted experiment id) |
| B2 | **Gemini 3.5 Flash** (control logic JSON: proposal generation, dimension tagging, diff/rebase merge, hard-repair arbitration, parse-repair) | **live** | `01` | prompt + context → JSON decision | `sha256(model + ":" + canonicalJSON(promptParts))` |
| B3 | **Solver + `opentrons_simulate` verifier** (assign ops→instruments, inject `move` ops, lay out the deck, run the real simulator) | **offline / in-process** | `03` + cellforge | a candidate cell model (post-patch) → `{ feasible:bool, simPassed:bool, diagnostics[], objective:number, deckLayout, bom }` | `sha256(canonicalJSON(cellModel))` — the patched IR fully determines the verdict |

> **Note on B1:** the agent itself has **no function-calling / structured-output /
> MCP** (`MASTERPLAN.md` §1, `02`). So at B1 we record the *raw* agent stdout/files
> **and** the orchestrator's parsed `ExperimentResult`. Recording both lets L2 replay
> exercise the real parser (proving parse robustness) while L1 replay can skip
> straight to the parsed result.

> **Note on B3 (the reliability keystone):** this is the verifier, and it is **not a
> network call** — it is cellforge's solver plus the real `opentrons_simulate`
> running locally. We treat it as a "boundary" only so that (a) the L1 stream can
> replay its verdicts without re-running it, and (b) the recorder snapshots
> `{ feasible, simPassed, diagnostics, objective }` for audit. Under L2 we *re-run it
> for real* and assert the verdict matches the recording (it must, because the input
> IR hashes equal). **`opentrons_simulate` being free, offline, and deterministic is
> exactly why this whole demo is de-risked:** the part that decides "did the design
> work?" cannot be taken down by conference wifi.

> **Diagnostics, not stack traces.** When `opentrons_simulate` (or the cheap
> structural pre-checks) rejects a candidate, cellforge surfaces **structured
> diagnostics** (`diagnostics.py`: `{ code, message, FailureClass, opId?,
> instrumentId? }`), *not* stack traces. W7 records these verbatim in B3's
> `res.diagnostics`; they are what an `outcome:'FAILED'` (`simPassed === false`)
> carries, and what the Diagnostician (act 2) and the §6 graceful-fail path consume.

### 2.1 The single interception interface

All boundaries implement one shape so the recorder/replayer is uniform:

```ts
// src/harness/boundary.ts  (W7-owned)

export type RunMode = 'live' | 'record' | 'replay';

export interface Boundary<Req, Res> {
  /** Stable name: 'interactions' | 'gemini' | 'verifier'. */
  readonly name: string;
  /** Deterministic key for this request (see table §2). */
  key(req: Req): string;
  /**
   * The real call. For 'interactions'/'gemini' this hits the network.
   * For 'verifier' this runs the in-process solver + opentrons_simulate
   * (no network) — recorded so L1 can skip it, re-run under L2.
   */
  invoke(req: Req): Promise<Res>;
}

/** Wraps a Boundary with record/replay behavior driven by RUN_MODE. */
export function wrapBoundary<Req, Res>(
  b: Boundary<Req, Res>,
  mode: RunMode,
  store: FixtureStore,
): (req: Req) => Promise<Res>;
```

`wrapBoundary` semantics:

- **`live`**: call `b.invoke(req)`, return it, record nothing.
- **`record`**: call `b.invoke(req)`; persist `{ name, key, req, res, ts, latencyMs }`
  to the `FixtureStore`; return `res`. For the verifier, `latencyMs` is the real
  solver+simulate wall time (useful for sizing the live demo).
- **`replay`**: do **not** call `invoke`; look up by `(name, key)`; return the
  recorded `res`, optionally re-imposing recorded `latencyMs` (gated by
  `REPLAY_PRESERVE_TIMING`, §4). On a miss, throw `FixtureMissError` (which the
  orchestrator surfaces as a `FAILED` outcome per §6, not a crash).
- **`replay` exception for the verifier (B3):** because B3 is deterministic and
  offline, an `ALLOW_VERIFIER_RERUN=1` modifier (default on in `RUN_MODE=replay`/L2)
  tells `wrapBoundary` to *re-run* `b.invoke(req)` for B3 and **assert** the verdict
  equals the recording. This is the L2 "we didn't fake the simulator" check, and it
  is free to run.

This is the only place external access is conditionalized. `01`/`02`/`03` import
`wrapBoundary`-produced functions and never branch on mode themselves.

---

## 3. Fixture format and storage layout

All fixtures are **append-only JSONL** (one JSON object per line) — same family as the
`events.jsonl` the viz consumes, so the tooling is shared and diffs are line-oriented.

```
recordings/
  <runId>/                         # one directory per recorded run (runId = ISO ts + short sha)
    manifest.json                  # run metadata (see §3.2)
    events.jsonl                   # the append-only Event stream (THE demo product, §1)
    interactions.jsonl             # B1 fixtures (raw stdout/files + parsed ExperimentResult)
    gemini.jsonl                   # B2 fixtures (control-logic JSON)
    verifier.jsonl                 # B3 fixtures (solver + opentrons_simulate verdicts: feasible/simPassed/diagnostics/objective)
    blackboard.final.json          # final Champion + QueueItem[] + ExperimentResult[] snapshot
    artifact/                      # the runnable artifact for this run (the thing you could actually run)
      protocol.py                  # out/protocol.py — real Opentrons protocol compiled from the champion IR
      deck.svg                     # deck diagram of the champion layout
      bom.json                     # bill of materials (instruments + unit_cost_usd) for the champion
      diagnostician.json           # act-2 Diagnostician report (localized injected break)
    screen/                        # rung-4 fallback assets (§5.4)
      faculty.mp4                  # recorded screen capture of a known-good run (both acts)
      faculty.gif                  # short loop for slides
```

### 3.1 Fixture record shape

```ts
// One line in interactions.jsonl / gemini.jsonl / verifier.jsonl
interface FixtureRecord {
  name: 'interactions' | 'gemini' | 'verifier';
  key: string;          // §2 record key
  req: unknown;         // the request payload (typed per boundary)
  res: unknown;         // the response payload (typed per boundary)
  ts: number;           // epoch ms when recorded
  latencyMs: number;    // real observed latency (incl. solver+simulate wall time for B3)
  // B1 only:
  rawStdout?: string;   // raw Managed-Agent stdout (pre-parse)
  rawFiles?: { path: string; content: string }[]; // agent-written artifacts
}
```

For **B1**, `res` is the parsed `ExperimentResult` exactly as defined in `00`:

```ts
ExperimentResult: { expId, agentId, baseVersion:int, proposal,
                    dimension:'instrument'|'assignment'|'layout'|'repair'|'consolidation',
                    objective:number, feasible:bool, simPassed:bool,
                    outcome:'KEEP'|'DISCARD'|'STRANDED'|'FAILED',
                    modelDiff, artifactRef, ts }
// FAILED = infeasible (solver could not place ops) OR opentrons_simulate rejected the deck.
```

`rawStdout` / `rawFiles` carry the pre-parse agent output so L2 replay can re-run the
`02` parser against real bytes.

For **B3**, `res` is the verifier verdict the orchestrator folds into the outcome:

```ts
// verifier.jsonl res
interface VerifierVerdict {
  feasible: boolean;        // solver assigned every op to a capable instrument + laid out the deck
  simPassed: boolean;       // the REAL opentrons_simulate accepted the compiled protocol
  diagnostics: {            // structured (diagnostics.py), NEVER stack traces
    code: string; message: string;
    failureClass: string;   // e.g. VOLUME_EXCEEDS_CAPABILITY | DECK_OVERFLOW | NO_TIPRACK
    opId?: string; instrumentId?: string;
  }[];
  objective: number;        // composite of BOM cost / throughput / deck footprint — LOWER = better (04 defines it)
  deckLayout: unknown;      // Opentrons deck slots → labware/instruments (for deck.svg)
  bom: unknown;             // instruments + unit_cost_usd (for bom.json)
}
```

### 3.2 `manifest.json`

```ts
interface RunManifest {
  runId: string;
  recordedAt: string;            // ISO 8601
  gitSha: string;                // code version that produced this run
  apiRevision: '2026-05-20';     // pinned Interactions API revision (MASTERPLAN §1)
  geminiModel: 'gemini-3.5-flash';
  opentronsSimulate: {           // the un-gameable verifier — provenance for the honesty story
    available: boolean;          // was the REAL opentrons_simulate present at record time?
    version?: string;            // opentrons package version (pin it; cite on-screen)
  };
  seed: number;                  // RNG seed (§7) — both modes replay identical seed
  modesRecorded: ('baseline' | 'composed')[];
  concurrencyW: number;          // worker count W for this run
  assayRef: string;              // the ONE assay's id (the assay DAG fixture from 04)
  championFinal: {               // final champion objective per mode (LOWER = better)
    baseline?: number; composed?: number;
  };
  strandedRate: { baseline: number; composed: number };    // stranded_rate(W) per mode
  injectedBreak: 'silent_drop' | 'wrong_id' | 'lims_reject'; // act-2 break for the Diagnostician
  diagnosticianLocalized: boolean;  // did the recorded act-2 run correctly localize the break?
  counts: { events: number; interactions: number; gemini: number; verifier: number };
  notes?: string;
}
```

The manifest is what the **demo operator reads** to confirm a recording is the right
one: correct `seed`, both modes present, the **real `opentrons_simulate` was
available** (`opentronsSimulate.available === true`), `championFinal.composed` is a
*lower* (better) objective than `championFinal.baseline`, and the act-2
`diagnosticianLocalized === true`. It is also what `05`/`06` cite when they pin "the
demo run."

> **Objective direction (read carefully):** the composite `objective` from
> `04-task-and-metric.md` is defined so **LOWER = better** (cheaper BOM / higher
> throughput / smaller footprint, combined per `04`'s formula). Every comparison in
> this doc ("better", "improves", "crosses") means *toward lower*. Do not import the
> old ProteinGym "higher Spearman is better / climb to 0.747" mental model — there is
> **no fixed target line** here; the bar is the *current champion's* objective, and
> the story is the composed trajectory descending faster than baseline.

---

## 4. The mode switch (one env var, four rungs)

A single environment variable selects the run mode; a small set of modifiers tune it.
**No other config decides liveness.**

```bash
RUN_MODE=live      # default for dev when APIs are healthy; full network (agents + Gemini); verifier runs in-process
RUN_MODE=record    # live + persist fixtures into recordings/<runId>/ (incl. verifier verdicts)
RUN_MODE=replay    # no network; regenerate events via real orchestrator + RE-RUN verifier (L2)
RUN_MODE=stream    # no network, no orchestrator, no verifier; play events.jsonl straight to viz (L1) ← DEMO DEFAULT
```

Modifiers:

```bash
REPLAY_RUN_ID=<runId>            # which recording to replay/stream (default: newest in recordings/)
REPLAY_PRESERVE_TIMING=1         # re-impose recorded latency/inter-event gaps (default on for stream, off for replay)
REPLAY_SPEED=1.0                 # time multiplier for stream mode (e.g. 1.5 to tighten a demo)
SOLVER_ONLY=1                    # rung-2: live agents + Gemini, but the VERIFIER is forced in-process only (always true anyway; this just also pins agents/Gemini off the fragile path — see §5.2)
ALLOW_VERIFIER_RERUN=1           # L2: re-run opentrons_simulate and ASSERT verdict == recording (default on in replay)
ALLOW_FIXTURE_MISS=warn|fail     # on a replay miss: warn→emit FAILED & continue (default), fail→abort
```

The four fallback rungs map onto these (full ladder in §5):

| Rung | `RUN_MODE` (+modifier) | Live dependencies | Use when |
|---|---|---|---|
| 1 | `live` (or `record`) | Interactions + Gemini (verifier always in-process) | Everything healthy; the real, live demo |
| 2 | `live` + `SOLVER_ONLY=1` (degraded) | minimal — see §5.2 | A live surface is flaky but you still want *some* live compute visible |
| 3 | `stream` (=L1) | **none** | Any live surface flaky/quota'd; **the safe demo default** |
| 4 | screen capture (`screen/faculty.mp4`) | **none** (not even Node) | Total network/laptop failure on stage |

> **Why there is no "cached features" rung anymore.** In the old ProteinGym build the
> single most wifi-fragile dependency was `getFeatures` hitting 30+ external biology
> databases, so a whole rung existed to cache it. **That dependency is gone from the
> critical path.** Grounding + verification is now the *offline* solver +
> `opentrons_simulate`. (Science Skills, if used at all, is *optional* enrichment for
> the assay's biology per `MASTERPLAN.md` §2 / `03` — never on the demo's hot path.)
> So the only genuinely live surfaces are agent dispatch and Gemini control logic,
> and rung 3 retires *both*.

---

## 5. The fallback ladder (live → solver-only → replay → recorded capture)

The operating doctrine: **start as live as conditions allow, and have each lower rung
already warm so the drop is instant and invisible.** Decide the rung **before** walking
on stage using the §8 pre-flight; do not improvise during the demo.

### 5.1 Rung 1 — Live (or Live+Record)

Full swarm: ~30 Managed Agents on the Interactions API (`Api-Revision 2026-05-20`),
Gemini 3.5 Flash generating proposals / tagging dimensions / arbitrating hard repairs,
and **the real `opentrons_simulate` validating every candidate in-process**. Run with
`RUN_MODE=record` during the *final pre-demo rehearsal* so the same run that proves
liveness is captured as the rung-3 fixture (both acts: the swarm *and* the
Diagnostician). This is the ideal: maximal "real use of the new stack + a real
simulator + a runnable artifact" wow.

**Trigger to drop:** any §8 pre-flight check red, or live error rate > ~10% in the last
warm-up run.

### 5.2 Rung 2 — Live compute, verifier-isolated (degraded live)

`RUN_MODE=live SOLVER_ONLY=1`. The verifier is *already* in-process at every rung, so
this rung's job is narrower than the old "cached features" rung: it keeps **as much
live compute visibly running as is healthy** while pinning anything currently fragile
off the hot path. Concretely, if Gemini is rate-limiting but dispatch is fine (or vice
versa), rung 2 lets the operator keep the healthy surface live and serve the unhealthy
one from fixtures, *while the real solver + `opentrons_simulate` continue to run for
real* — so the "agents are actually designing and a real simulator is judging them"
wow is preserved even in a partial outage.

In practice rung 2 is a *thin* band between rung 1 and rung 3 (because the verifier —
the thing judges most want to believe — is offline and never the failing surface). If
*both* live surfaces wobble, skip straight to rung 3; do not babysit a half-live demo.

**Trigger to drop:** both Interactions and Gemini degrade, or dispatch latency makes
the live swarm too slow to read on stage.

### 5.3 Rung 3 — Stream replay (L1) — **the safe default**

`RUN_MODE=stream REPLAY_RUN_ID=<the rehearsal run>`. No network, no orchestrator, no
workers, no simulator. A tiny player reads `recordings/<runId>/events.jsonl` and
re-emits each `Event` on the **same transport the live orchestrator uses** (§6.2),
honoring recorded timing (`REPLAY_PRESERVE_TIMING=1`, tunable with `REPLAY_SPEED`). The
Faculty viz cannot tell the difference — per the §1 invariant, byte-identical
`events.jsonl` ⇒ identical demo, including:

- the split-screen **baseline-clobber vs composed-rebase** money shot (the champion
  objective *descending* — cheaper/tighter/faster — on the composed side while the
  baseline strands work),
- every `design` / `validate` / `result` / `promote` / `strand` / `rebase` firing,
- and **act 2**: the Diagnostician localizing the injected break across robots → LIMS
  → bioinformatics (its report is in `artifact/diagnostician.json`, also replayed
  through the event stream / read by the viz panel).

This rung depends on **nothing live** and is what we run by default at judging unless
we actively choose to go live. It is the literal realization of `MASTERPLAN.md` risk-1
de-risk.

**Trigger to drop:** laptop/browser/Node itself fails (extremely unlikely, but covered).

### 5.4 Rung 4 — Recorded screen capture

`screen/faculty.mp4` (full run, both acts) + `faculty.gif` (loop for slides). A
pre-rendered capture of a known-good rung-1 or rung-3 run, recorded during rehearsal.
Zero dependencies — plays from the local filesystem in any video player or embedded in
the slides. We narrate over it. This is the floor: even with total hardware failure,
the story is told. **Honesty note:** if we ever fall to rung 4, we say so plainly
("this is a recording of a live run we did this morning") — we never present a video as
live.

### 5.5 Rung-drop is one keystroke

The demo operator runs a single script that takes the rung number and launches the
right process tree:

```bash
./scripts/demo.sh 1   # live (record on)
./scripts/demo.sh 2   # live, verifier-isolated (degraded)
./scripts/demo.sh 3   # stream replay  ← default
./scripts/demo.sh 4   # open screen/faculty.mp4 fullscreen
```

`demo.sh` sets `RUN_MODE` + modifiers, points `REPLAY_RUN_ID` at the manifest-selected
run, and starts the viz. Rungs 3 and 4 are **pre-warmed** (process started, paused at
frame 0) before the demo slot so the drop is instant.

---

## 6. How replay plugs into the orchestrator and Event stream

This is the crux: replay must be *wiring*, not a second code path the viz or
orchestrator has to special-case.

### 6.1 The transport seam

The orchestrator appends every `Event` through a single sink, and the viz subscribes to
a single source. W7 defines both so live and replay share them:

```ts
// src/harness/event-bus.ts  (W7-owned)

export interface EventSink {
  emit(e: Event): void;            // orchestrator (01) calls this on every state change
}
export interface EventSource {
  subscribe(cb: (e: Event) => void): () => void;  // viz (06) subscribes to this
}

/** Live: append to events.jsonl AND fan out to SSE for the viz. */
export function makeLiveEventBus(runDir: string): EventSink & EventSource;

/** Stream replay (L1): read events.jsonl and re-emit on a timer to the same SSE. */
export function makeStreamPlayer(runDir: string, opts: {
  preserveTiming: boolean; speed: number;
}): EventSource;
```

- In **live/record/replay** modes, `01` holds an `EventSink` from `makeLiveEventBus`
  and emits on every `spawn`/`claim`/`design`/`validate`/`result`/`promote`/`strand`/
  `rebase`. The bus writes the line to `events.jsonl` **and** pushes it over SSE to the
  viz.
- In **stream** mode, `01` is not started at all. `makeStreamPlayer` reads the recorded
  `events.jsonl` and pushes the same lines over the same SSE channel with recorded
  inter-event delays (scaled by `REPLAY_SPEED`).

The viz (`06`) only ever sees an `EventSource`. **It has no mode awareness.** That is the
entire integration surface between W7 and the demo.

### 6.2 Event ordering and timing fidelity

- **Order** is preserved trivially: `events.jsonl` is append-only and the player reads it
  in file order.
- **Timing**: each `Event` carries `ts`. The player schedules event *i* at
  `(events[i].ts - events[0].ts) / speed` after stream start. With
  `REPLAY_PRESERVE_TIMING=0`, events fire as fast as the viz can paint (used for dev /
  scrubbing). The money shot relies on *relative* timing (baseline stranding vs composed
  rebasing happening in visible sequence), which `ts` deltas preserve exactly.

### 6.3 Boundary replay (L2) wiring

In `RUN_MODE=replay`, `01` and `02` run for real; the two **live** boundaries (B1
dispatch, B2 Gemini) are served from fixtures (§2.1), and the **verifier (B3) is
re-run for real** in-process (`ALLOW_VERIFIER_RERUN=1`). The orchestrator re-derives
`Champion`, `QueueItem`, and `ExperimentResult` from the recorded boundary responses +
the freshly-computed verdicts and **re-emits a fresh `events.jsonl`**. The acceptance
test (§9) asserts that this regenerated stream equals the originally recorded one —
that equality is the proof that the recording is causally complete *and* that the
simulator verdicts in the recording are real (not hand-edited), because re-running the
real `opentrons_simulate` on the same IR reproduces them.

### 6.4 What is NOT replayed

The **mode** (`'baseline'` vs `'composed'`) is **not** a replay concept — it is recorded
*into* each `Event` and `ExperimentResult` at capture time (`00`). A single rehearsal run
records **both** modes on the **same seed** (manifest `modesRecorded: ['baseline',
'composed']`), so the split-screen plays two pre-recorded streams side by side. The viz
filters by `Event.mode`; W7 just supplies both streams from the one run directory.

Likewise the **act-2 Diagnostician** is not a separate replay path: its run emits
events into the *same* `events.jsonl` (and writes `artifact/diagnostician.json`), so
replaying the stream replays act 2 for free.

---

## 7. Determinism: making "one real run" reproducible

Replay is only faithful if the recorded run was itself reproducible enough to trust.
Sources of nondeterminism and how W7 pins them — note how much *smaller* this table is
than the old ProteinGym one, because **the verifier is deterministic and the loop has
no GPU training**:

| Source | Pin |
|---|---|
| **RNG** (proposal sampling, bandit allocation in `05`, any stochastic search) | Single integer `seed` in `manifest.json`; threaded into the orchestrator and every worker dispatch. Both modes use the **same** seed so baseline/composed differ only by promotion/compose logic, not by luck. |
| **Gemini sampling** | Call with `temperature: 0` for all control-logic JSON (proposal gen, dimension tagging, diff/rebase merge, hard-repair arbitration, parse-repair). Deterministic-enough; and in replay it's served from `gemini.jsonl` anyway. |
| **Solver + `opentrons_simulate` (the verifier)** | **Deterministic by construction.** The same patched cell-model IR yields the same assignment, the same injected `move` ops, the same deck layout, and the same simulator verdict. We do not pin it with a seed — we *re-run it* (L2) and assert equality. This is the single biggest reliability difference from the old build: the part that decides correctness is a pure function of the IR. |
| **Managed-Agent sandbox stochasticity** | The agent's *prose* (how it phrases a proposal) may vary, but **the agent does not decide feasibility or objective** — the solver + simulator do, deterministically, on whatever IR the proposal produces. We record the agent's `ExperimentResult` + raw output (B1) and replay *that*; determinism of the *verdict* is guaranteed downstream by B3, not by the sandbox. |
| **Wall-clock `ts`** | Recorded verbatim; the player reconstructs *relative* deltas, so absolute time is irrelevant. |
| **Concurrency interleaving** | The live order of `claim`/`result`/`promote`/`strand`/`rebase` across W workers is itself a recorded fact (it *is* the `events.jsonl` order). Replay reproduces that exact interleaving. We are not re-deriving a "canonical" interleaving — we replay the one we observed. |

> **Honesty boundary (important):** the per-candidate *verdict* is deterministic, but
> the *swarm trajectory* under true concurrency is not — interleaving of claims and
> promotions across W workers can route the search differently run-to-run. That is
> expected and is exactly why `05`/`MASTERPLAN.md` require reporting the composition
> effect (`accumulation(W)`, `stranded_rate(W)`) **with CIs over multiple seeds**, and
> why we **pick the demo seed honestly from within that distribution** rather than
> cherry-picking an outlier. W7's job is to make the *chosen* run perfectly
> replayable — not to manufacture a result. See §10. (We do **not** have to caveat
> "the simulator might disagree on replay" — it won't; that determinism is free.)

---

## 8. Morning-of access risks and pre-flight

Two risks are specific to "this is a brand-new stack, demoed live at a conference":
**preview availability** and **auth/rate-limits over shared wifi.** Both are addressed by
a scripted pre-flight run on arrival, not by hope. Note that the *scientific* surface
(the verifier) is **not** in this risk register at all — it runs offline. The live risk
surface is just dispatch + Gemini.

### 8.1 Risk register (morning-of)

| # | Risk | Likelihood | Impact | Mitigation (rung / action) |
|---|---|---|---|---|
| R1 | **Managed Agents (Interactions API) preview is unavailable / gated** on our account at demo time | Med | High | Account pre-enrolled and verified in pre-flight (§8.2). If gated → drop to **rung 3** (stream); the recording still *shows* ~30 Managed Agents having designed in parallel. |
| R2 | **Interactions API revision drift** — server changes break the pinned `2026-05-20` shape | Low | High | Pin `Api-Revision: 2026-05-20` on every call (`02`); pre-flight asserts a "hello" round-trip matches the recorded shape. On mismatch → **rung 3**. |
| R3 | **Gemini API quota / 429 / auth** mid-demo | Med | High | `temperature:0` + modest call volume; pre-flight burns a few calls to confirm key + quota; on failure → **rung 2** (Gemini served from `gemini.jsonl`, agents stay live) or **rung 3**. |
| R4 | **Conference wifi captive portal / NAT / egress block** to googleapis endpoints | **High** | High | Tether to a phone hotspot as primary; wifi as backup. Pre-flight curls each endpoint. **Rung 3 needs *zero* egress** (and the verifier never needed any), so we are safe. |
| R5 | **`opentrons_simulate` not installed / wrong version** on the demo machine | Low | High | Pre-flight imports it and runs a trivial protocol; asserts `opentronsSimulate.available` and pins the version. If absent at *record* time we fall back to cellforge's cheap structural checks for liveness **and say so**, but the rehearsal recording (made on a machine that *did* have it) is what rung 3 replays — so the demo still shows real-simulator verdicts. |
| R6 | **Laptop disk full** corrupts a recording mid-capture | Med | Med | The cellforge session hit "disk at 100%, 9 GB free." Pre-flight asserts ≥ 5 GB free; JSONL fixtures + the artifact are small, but `screen/faculty.mp4` is not. Keep one known-good recording on an external drive / cloud. |
| R7 | **Clock skew / SSE buffering** makes stream timing jittery on the projector machine | Low | Low | `REPLAY_PRESERVE_TIMING` + `REPLAY_SPEED` tested on the actual demo machine in pre-flight. |
| R8 | **Wrong recording selected** (e.g. a run where composed didn't beat baseline, or act 2 didn't localize) | Low | High | `demo.sh` reads `manifest.json` and refuses to launch rung 3/4 unless `opentronsSimulate.available`, both modes present, `championFinal.composed < championFinal.baseline` (lower = better), and `diagnosticianLocalized === true` (or `--force`). |

### 8.2 Pre-flight script (run on arrival, ~10 min)

```bash
./scripts/preflight.sh
```

Performs, in order, and prints a green/red board:

1. **Secrets present** — `GOOGLE_API_KEY` (Gemini) and Interactions API creds loaded
   from env; correct demo account.
2. **Egress** — `curl` each base endpoint (Interactions, Gemini); detect captive
   portals; report which transport (wifi vs hotspot) is clean.
3. **Interactions hello** — dispatch a trivial no-op agent, poll stdout, confirm the
   `Api-Revision: 2026-05-20` round-trip shape matches `02`'s parser. (R1, R2)
4. **Gemini hello** — one `temperature:0` JSON call; confirm key + quota. (R3)
5. **Verifier present** — `import opentrons` / run `opentrons_simulate` on a trivial
   compiled protocol; assert it accepts, pin the version into `opentronsSimulate`. (R5)
   *(This is offline — it passes even with zero network.)*
6. **Disk** — assert ≥ 5 GB free; abort with a clear message if not. (R6)
7. **Recording sanity** — load newest `recordings/<runId>/manifest.json`; assert both
   modes present, `seed` set, `opentronsSimulate.available`, `championFinal.composed <
   championFinal.baseline`, `diagnosticianLocalized === true`, and `events.jsonl` line
   count == `manifest.counts.events`. (R8)
8. **Stream dry-run** — launch rung 3 headless for 5s on the demo machine; assert events
   flow over SSE and timing is sane. (R7)

`preflight.sh` exits with the **recommended starting rung** printed in bold (e.g.
`RECOMMENDED START: rung 3 (Gemini quota tight; recording verified, verifier present)`).
The operator then runs `./scripts/demo.sh <rung>`.

---

## 9. Build order for W7 (fits the 36h timeline)

Aligned to `MASTERPLAN.md` §5. W7 is built **alongside** `02`/`03` so the demo is never
live-dependent (`MASTERPLAN.md` critical-path note). The verifier seam (B3) is the
*first* thing to wrap because it is offline, free, and lets us record real verdicts
from hour one.

| When (block) | W7 deliverable | Acceptance |
|---|---|---|
| **A (0–4h)** | `boundary.ts` + `FixtureStore`; `wrapBoundary` for **B3 (verifier)** first — it's offline, so recording it needs no creds. Record a solver+`opentrons_simulate` verdict on the seed cell model. | A `verifier.jsonl` line exists; `replay` returns the recorded verdict; `ALLOW_VERIFIER_RERUN` re-runs the real simulator and the verdict matches. |
| **A/B (cont.)** | `wrapBoundary` for **B2 (Gemini)** + **B1 (Interactions)** as `01`/`02` land their first real call. Record the first end-to-end single-worker run. | One `runId/` dir with all three fixture files + a one-event-or-more `events.jsonl` + an `artifact/protocol.py`. |
| **A/B (cont.)** | `event-bus.ts`: `makeLiveEventBus`. | `01` emits through it; `events.jsonl` accrues; viz (`06`) reads SSE. |
| **C (12–20h)** | `makeStreamPlayer` (L1) + `demo.sh` rungs 1–3. | Rung 3 replays the recorded swarm run into the viz with no network, identical to live; `artifact/protocol.py` is present and is a real Opentrons protocol. |
| **D (20–26h)** | Record a **both-modes, same-seed** run once composed mode (`05`) works. Manifest emits `championFinal` + `strandedRate`. | `manifest.json` shows `modesRecorded:['baseline','composed']`; split-screen replays; composed objective < baseline. |
| **E (26–32h)** | Wire **act 2**: record the Diagnostician run (injected break → localization) into the same `events.jsonl` + `artifact/diagnostician.json`; manifest emits `injectedBreak` + `diagnosticianLocalized`. | Rung 3 replays act 2; the report localizes the recorded break. |
| **F (32–36h)** | L2 replay equality test (incl. verifier re-run); `preflight.sh`; capture `screen/faculty.mp4` (both acts); pick + freeze the demo `runId`. | §9 equality test green; pre-flight green board; rung-4 video plays both acts. |

### 9.1 Acceptance criteria (W7 "done")

- [ ] **AC1 — One-switch modes.** `RUN_MODE` ∈ `{live,record,replay,stream}` selects
      behavior with no other config; `01`/`02`/`03`/`06` contain **zero** mode branches.
- [ ] **AC2 — Faithful capture.** A `record` run of the live swarm produces a `runId/`
      with `events.jsonl`, all three `*.jsonl` fixtures (incl. `verifier.jsonl`),
      `manifest.json`, `blackboard.final.json`, and `artifact/` (`protocol.py`,
      `deck.svg`, `bom.json`, and after act 2 `diagnostician.json`).
- [ ] **AC3 — Identical replay (L1).** `stream` replay of that run drives the Faculty viz
      to a **pixel-equivalent** demo (champion objective trajectory descending, every
      `promote`/`strand`/`rebase`, the split-screen, **and act 2's localization**) with
      **no network calls** *and no solver/simulator invocation* (assert via a network
      spy that count == 0 and that `opentrons_simulate` is not invoked).
- [ ] **AC4 — Causal completeness (L2).** `replay` mode (real orchestrator, B1/B2 fed
      from fixtures, **B3 re-run for real**) regenerates an `events.jsonl` **equal** to
      the recorded one (order + payloads), and the re-run `opentrons_simulate` verdicts
      **equal** the recorded `verifier.jsonl`. Diff is empty.
- [ ] **AC5 — Graceful fail.** A candidate that the solver/simulator rejects yields an
      `ExperimentResult` with `feasible:false` and/or `simPassed:false`,
      `outcome:'FAILED'`, **structured diagnostics** (not a stack trace), and a `result`
      `Event` (outcome `FAILED`) — **not** a crash. With `ALLOW_FIXTURE_MISS=warn`, a
      missing B1/B2 fixture likewise yields `FAILED` + continues (ties to
      `MASTERPLAN.md` risk-3 and `02`'s parse-failure handling).
- [ ] **AC6 — Fallback ladder.** `demo.sh 1..4` each launch the correct process tree;
      rung 3/4 require **no** network; rung 4 plays `screen/faculty.mp4` (both acts).
- [ ] **AC7 — Pre-flight.** `preflight.sh` runs all 8 checks (incl. the offline
      `opentrons_simulate` import) and prints a recommended starting rung; refuses rung
      3/4 on a recording missing `opentronsSimulate.available`, with `composed ≥
      baseline`, or `diagnosticianLocalized === false` unless `--force`.
- [ ] **AC8 — Determinism pin.** Two `record` runs on the same `seed` produce
      **identical Gemini fixtures** (temperature 0) and **identical verifier verdicts**
      (deterministic IR → verdict); agent prose may vary and is documented as not
      affecting the verdict (§7, §10).

---

## 10. The honest-results contingency

This is the W7 half of `MASTERPLAN.md` §2 and pairs with the effect-size reporting in
`05-concurrency-composition-contribution.md`. **W7 guarantees the demo is reproducible;
it does not guarantee the composition effect is large.** Those are separate promises and
we keep them separate.

### 10.1 What we measure, not assert

The two instruments (`00`, `05`) are recorded into `manifest.json` for the demo run and
swept over W:

- `stranded_rate(W) = strandedExperiments / totalExperiments` at concurrency `W`.
- `accumulation(W)` = the `champion.objective` trajectory over experiments at `W`,
  baseline vs composed (**LOWER = better**; the headline is the composed curve
  *descending* faster — cheaper/tighter/faster workcell — as `W` grows).

W7's role: ensure each swept run is recorded (one `runId/` per `(W, seed)`), so the
plotted curves in `06` are replayable and auditable, and so the chosen demo seed is
visibly *inside* the measured distribution (manifest carries `seed`, `concurrencyW`,
`championFinal`, `strandedRate`).

### 10.2 Outcome branches (all honest, all shippable)

| Measured outcome | What we show | Claim we make |
|---|---|---|
| **Composition clearly compounds** (composed `accumulation(W)` falls faster/further, `stranded_rate` materially lower) | The money shot at face value (A's cheaper instrument **and** B's tighter layout both surviving on the composed champion, the simulator proving it still runs), with CIs over seeds | "Our REBASE/COMPOSE fix makes concurrent design improvements compound; here is the measured effect with CIs — on a real simulator, not a scorable benchmark." |
| **Effect small or noisy** | The same split-screen + the honest-floor framing | "This is the **first true-concurrency characterization** of an agent-design swarm. We measured `stranded_rate(W)` and `accumulation(W)` — numbers nobody has reported (AutoScientists pinned one GPU and ran sequentially). The composition effect we observe is X ± CI." |
| **Effect null this run** | `stranded_rate(W)` rising under baseline (the *problem* is real and visible) + the runnable artifact + a passing simulator | "Baseline strands parallel design at rate `stranded_rate(W)` — the gap is real and we can see it. Our fix's effect was within noise at this `W`/seed budget; here's the characterization and where it would matter at larger `W`. And here is the artifact: a real Opentrons protocol the swarm produced, that `opentrons_simulate` accepts." |

**Banned regardless of outcome** (`MASTERPLAN.md` §2): "we beat Harvard"; any
"hours→minutes" / time-compression / speed-savings framing; claiming cellforge
"already optimizes" (it doesn't — the convergence *adds* optimization); asserting the
fix works *before* it is measured. The value prop is **parallel-design scaling**
(compounding vs colliding) on an **un-gameable real-simulator verifier**, producing a
**runnable artifact** — never speed.

### 10.3 Anti-gaming is free (state it plainly)

There is **no scorable benchmark to game**. The arbiter is `opentrons_simulate`: a
candidate deck either compiles and passes the real simulator or it does not. A swarm
cannot "find an exploit" that inflates a proxy metric, because the metric of record is
*the simulator's binary acceptance plus a transparent BOM/throughput/footprint
objective computed from the same IR it just validated*. W7 records the verdict and the
objective from the same boundary, so what the audience sees and what the simulator
decided are provably the same number. (Old ProteinGym builds had to *argue* their
metric wasn't gameable; here it's structural.)

### 10.4 The floor is always reachable

Even if **every** live API is down and the composition effect is null, the rung-3
stream replay plays a recorded run that demonstrably:

1. ran a swarm of ~30 Google Managed Agents designing heterogeneous workcells in
   parallel,
2. validated every candidate with the **real `opentrons_simulate`** (an un-gameable,
   hardware-free verifier),
3. shows **baseline stranding vs composed rebasing** (A's cheaper instrument + B's
   tighter layout compounding on the composed side),
4. emits a **runnable Opentrons protocol** (`artifact/protocol.py`) + deck + BOM, and
5. runs **act 2** — the Diagnostician localizing an injected break across robots →
   LIMS → bioinformatics.

That is a complete, defensible demo and a real first-of-its-kind measurement. **There is
no path where we have nothing to show.**

---

## 11. The CUT LIST (to fit 36h)

Cut **top-down**: drop the lowest rows first. Everything above the line marked
**FLOOR** must survive for a coherent demo; the FLOOR row alone is still a real,
honest submission. The four scope dials are exactly the ones `BUILD-GOAL`/`MASTERPLAN`
name: **one assay, a handful of instruments, one composition example, one injected
break.**

### 11.1 Cut order (drop bottom-first)

| Priority to cut | Feature | If cut, fall back to | Notes |
|---|---|---|---|
| 1 (cut first) | **Catalog breadth** — full instrument catalog (Opentrons OT-2/Flex, Bio-Rad CFX, microfluidic sub-cell, PreciseFlex arm, Hamilton STAR/"vendor #2") | **a handful of instruments** — enough to express the one composition example (e.g. OT-2 + Flex + CFX + a transport arm) | The solver + repair rules (`add Flex on VOLUME_EXCEEDS_CAPABILITY/DECK_OVERFLOW`, `add tiprack on NO_TIPRACK`) still demonstrate optimization with a small catalog. |
| 2 | **Large concurrency sweep** — many `W` values for `accumulation(W)` | **W ∈ {1, 4, 8}** (and the headline 30 for the live wow) | Enough to show a trend; `05` reports CIs on these. |
| 3 | **Multi-seed CIs** in the *live* demo | Compute CIs offline, show **one** replayed seed live + a static CI plot | Replay makes the one live seed reproducible; CIs come from recorded sweeps. |
| 4 | **L2 boundary-replay equality test** (AC4) | Ship L1 stream replay only | L2 is the "we didn't fake it / the simulator is real" proof; it's *cheap* here (verifier is free) so keep it if at all possible, but L1 is the demo. |
| 5 | **Multiple assays** | **one assay** (the single assay DAG, per `04`) | One assay carrying `sample_ids` through the Process is the whole story — and it's what act 2's Diagnostician follows. |
| 6 | **Multiple injected breaks** in act 2 | **one injected break** (`silent_drop` *or* `wrong_id` *or* `lims_reject`) | The Diagnostician localizing one deliberately injected break across robots → LIMS → bioinformatics is the act-2 beat; one is enough. |
| 7 | **More than one composition example** | **the one canonical example** — A swaps in a cheaper instrument; B improves the deck layout; composed rebases B onto A and re-validates so **both** compound | This is the example `MASTERPLAN.md` §2 uses everywhere; it is the money shot. |
| 8 | **Live demo at all (rung 1/2)** | **Rung 3 stream replay** as the *primary* demo | The recording still shows ~30 Managed Agents having designed and a real simulator judging; we say it's a replay. |
| 9 | **Polished split-screen animation** | **Two side-by-side line charts** of `champion.objective` from the Event stream | The money shot is the *divergence* of two curves (composed pulling lower); fancy animation is gravy. |
| — **FLOOR (never cut)** — | **One recorded run, replayable (rung 3/4), showing: a swarm of Managed Agents designing valid workcells in parallel; every candidate validated by the real `opentrons_simulate`; baseline `STRANDED` vs composed `rebase` on the one A-cheaper-instrument / B-tighter-layout example; the champion `objective` improving (lower) vs baseline; a runnable `out/protocol.py` + deck + BOM; and act 2's Diagnostician localizing one injected break — with honestly reported numbers.** | rung 4 video | This is the irreducible demo + contribution: parallel-design scaling on an un-gameable verifier, plus a runnable artifact, plus break localization. |

### 11.2 Explicitly OUT of scope for W7 (do not build)

- Any **hardware** path — there is none; the verifier is `opentrons_simulate`, offline.
  (This is a *feature*, not a cut: it is why the build is de-risked.)
- A general-purpose record/replay framework — ours is **three boundaries** (two live +
  one offline-but-recorded) + one event bus, nothing more.
- Fixture *editing* tooling / a fixture UI — fixtures are append-only JSONL, edited (if
  ever) by hand for a demo-seed pick that is documented as such. (And the verifier
  verdicts are *re-derivable*, so editing them is pointless — L2 would catch it.)
- Re-recording the verifier with a seed to "make it deterministic" — it already is;
  we re-run it (L2) instead.
- Multi-machine / distributed replay — single laptop, one process tree.
- Auth/secret rotation tooling — secrets come from env; pre-flight just checks presence.
- Persisting recordings to a database — flat files under `recordings/` only.

---

## 12. Quick reference (operator card)

```
DEMO DEFAULT:  ./scripts/demo.sh 3      # stream replay, zero network, no simulator call
PRE-FLIGHT:    ./scripts/preflight.sh   # 8 checks (incl. offline opentrons_simulate) → prints RECOMMENDED START rung
GO LIVE:       ./scripts/demo.sh 1      # only if pre-flight board is green
DEGRADED LIVE: ./scripts/demo.sh 2      # live where healthy, fixtures where not; verifier still real
FLOOR:         ./scripts/demo.sh 4      # play screen/faculty.mp4 (say it's a recording)

RECORD A RUN:  RUN_MODE=record yarn start          # during final rehearsal (records both acts + verdicts)
PICK THE RUN:  check recordings/<id>/manifest.json # composed < baseline (lower=better), both modes,
                                                   # opentronsSimulate.available, diagnosticianLocalized, seed set
```

**The one invariant to remember:** the viz consumes only `events.jsonl`. Make that file
identical and the demo is identical — live or replayed. The verifier
(`opentrons_simulate`) is offline and deterministic, so "did the design work?" is never
at the mercy of the network. Everything in W7 serves those two facts.

---

### Cross-references

- Contracts (types/events/modes/objective/verifier) → `00-architecture-and-contracts.md` **(authoritative)**
- Orchestrator emits the `Event` stream W7 records/replays → `01-orchestrator-and-blackboard.md`
- B1 Interactions API + agent stdout/file protocol W7 wraps → `02-managed-agent-worker.md`
- B3 solver + `opentrons_simulate` verifier W7 records (and re-runs under L2) → `03-science-skills-grounding.md`
- The one assay DAG / the composite `objective` (cost·throughput·footprint, lower=better) / `seed` → `04-task-and-metric.md`
- `stranded_rate(W)` / `accumulation(W)` instruments + effect-size reporting + REBASE/COMPOSE → `05-concurrency-composition-contribution.md`
- Faculty viz (consumes only the Event stream) + the two-act demo (swarm + Diagnostician) → `06-faculty-viz-and-demo.md`
- Spine / honest value prop / top risks / the canonical composition example → `MASTERPLAN.md`
- Product anchor (what we're building + why it's honest) → `BUILD-GOAL.md`
