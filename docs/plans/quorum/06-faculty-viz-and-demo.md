# 06 — Quorum Viz & Demo

> **Workstream W6.** The live **Quorum** visualization and the **two-act, 90-second** judged
> demo. This surface is a **pure read model**: it consumes **ONLY** the append-only `Event`
> stream (see `00-architecture-and-contracts.md` → EVENT STREAM). It never reads the
> Blackboard, never calls a worker, never touches a Managed Agent, never runs the solver or
> `opentrons_simulate`. If it isn't an `Event`, the viz does not know about it.

> **Build = cellforge × AutoScientists, converged (working name *Quorum*).** This doc was
> re-pointed off the pure-AutoScientists/ProteinGym framing onto the converged build per
> `BUILD-GOAL.md`. The swarm/shared-state/orchestrator/event-stream scaffolding is preserved;
> the **domain, task, verifier, and artifact** are now cellforge's: a swarm of design agents
> exploring **valid heterogeneous lab-automation workcells**, grounded by cellforge's **solver +
> `opentrons_simulate`** as an **un-gameable verifier**, converging on the **best** design
> (lowest BOM cost / highest throughput / smallest deck footprint) and emitting a **runnable
> Opentrons protocol**.

**Honesty floor (carries through every beat).** cellforge **today** is constraint-satisfaction
to **one feasible** design — it is **not** a metric optimizer. The convergence is what *adds*
optimization + the swarm + the composition fix. The viz never implies cellforge "already
optimizes"; it shows the **swarm** driving the **objective** down, and the composition effect is
**whatever the recorded run measured** — worst case, the first true-concurrency characterization
of an agent-design swarm (§7.4).

**Sibling docs referenced here:**
- `00-architecture-and-contracts.md` — **authoritative** types (`Champion`=cell model, `Event`, `ExperimentResult`, `objective`, modes). All shapes below conform to it.
- `01-orchestrator-and-blackboard.md` — who *emits* the events and the event-bus transport.
- `02-managed-agent-worker.md` — the Managed-Agent design worker that runs cellforge propose→validate→repair and returns an `ExperimentResult`.
- `03-science-skills-grounding.md` — **optional** assay-biology enrichment; **not** the verifier (the solver + `opentrons_simulate` are).
- `04-task-and-metric.md` — the exact **`objective`** composite (cost / throughput / footprint; **LOWER = better**) and `feasible`/`simPassed` definitions.
- `05-concurrency-composition-contribution.md` — the `baseline` (clobber) vs `composed` (rebase-and-revalidate) behaviors this UI dramatizes; the `stranded_rate(W)` and `accumulation(W)` instruments.
- `07-reliability-replay-and-risks.md` — the record/replay harness that de-risks this demo; cellforge runs **hardware-free**, a major reliability win.
- `BUILD-GOAL.md` — the anchor: the converged Quorum goal + the two-act demo.

---

## 1. Goal of this surface

A judge must *see* and *believe* **four** things within 90 seconds — three in Act 1 (the swarm),
one in Act 2 (the Diagnostician):

1. **It is a real swarm on the real stack.** N Google **Managed-Agent** designers work
   **concurrently**, each running cellforge's real loop (propose a patch → solve → validate with
   `opentrons_simulate` → repair) on its own valid candidate workcell. Not a mock; cards spawn,
   design, validate, and report independently.
2. **The champion objective is improving.** A single number, big — but here **lower is better**
   (the composite of BOM cost / throughput / deck footprint from `04`). It steps **down** as the
   swarm finds cheaper / faster / tighter *valid* designs. The swarm is **optimizing**, not
   animating noise — and every promoted champion is `feasible` (passed the solver **and**
   `opentrons_simulate`), so the number is un-gameable.
3. **The money shot:** side-by-side, **baseline** designers visibly **STRANDED in red** (a
   good design thrown away because the champion moved under them) vs the **composed** run
   **REBASED in green** — the same improvement re-applied onto the *current* champion,
   **re-validated by the simulator**, and kept — so the composed objective pulls **ahead**
   (further down). This is the contribution from `05-concurrency-composition-contribution.md`,
   made visible. Then the reveal: the **real compiled Opentrons protocol** for the winning cell.
4. **Act 2 — the Diagnostician.** The run injects a deliberate break; the Diagnostician reads the
   run logs and **localizes** it across **robots → handoff → LIMS → bioinformatics** — naming the
   exact silent hand-off drop (e.g. `silent_drop` / `wrong_id` / `lims_reject`) and the sample it
   lost. Structured diagnosis, not a stack trace.

Everything else on screen is supporting cast. If a panel doesn't advance one of those beliefs, it
is decoration and gets cut before decoration costs us the gasp.

**Non-goals for W6:** no auth, no persistence of UI state, no responsive/mobile, no settings
panel, no light theme (ship dark only), no editing the run from the UI. The UI is a **window**,
not a control room. (The one allowed control is the demo driver in §9, behind a key the audience
never sees.)

---

## 2. The only input: the Event stream

This is the exact contract from `00-architecture-and-contracts.md`. **Do not invent fields.** The
viz must tolerate unknown future fields but must never *require* any field not listed here.

```ts
// Append-only. The viz consumes ONLY this. (00-architecture-and-contracts.md → EVENT STREAM)
type Event = {
  type: 'spawn' | 'claim' | 'design' | 'validate' | 'result' | 'promote' | 'strand' | 'rebase';
  agentId: string;
  expId?: string;
  objective?: number;          // composite cost/throughput/footprint — LOWER IS BETTER (04)
  version?: number;            // champion version on 'promote'; baseVersion context elsewhere
  mode: 'baseline' | 'composed';
  ts: number;                  // ms epoch; the viz's clock of record
};
```

> **Re-point note (vs the old ProteinGym doc):** `metric` (Spearman, higher-better) → **`objective`**
> (composite, **lower-better**); the old `train_start` event → the two cellforge-loop events
> **`design`** (propose+solve a patch) and **`validate`** (run `opentrons_simulate`). Everything
> downstream — the reducer, the chart's y-direction, the narration — follows from those two
> changes plus the verifier swap.

### 2.1 What each event means *to the UI* (and nothing more)

The UI assigns **purely visual** meaning. It must not re-derive design, run the solver, or judge
feasibility; it just renders state transitions. Authoritative semantics live in
`01-orchestrator-and-blackboard.md` and `05-concurrency-composition-contribution.md`; the table
below is the rendering contract only.

| `type`     | Card visual transition                                          | Lane / curve effect                                                                          |
|------------|----------------------------------------------------------------|----------------------------------------------------------------------------------------------|
| `spawn`    | A new agent card appears in `idle` state.                      | Adds a seat in the Quorum grid for that `mode`.                                               |
| `claim`    | Card → `claimed` (shows the `proposal`/dimension label\*).     | —                                                                                            |
| `design`   | Card → `designing` (propose patch + solve; indeterminate pulse).| —                                                                                            |
| `validate` | Card → `validating` (`opentrons_simulate` running; tighter pulse).| —                                                                                          |
| `result`   | Card → `result`, shows `objective`, flashes ↓ (better) or ↑.   | Drops a **point** on that mode's accumulation curve at `objective` (provisional).             |
| `promote`  | Card → `promoted` (brief green halo), then back to idle.       | Sets `champion.objective = objective` for `mode`; **step the champion line DOWN**; spark-lite.|
| `strand`   | Card → `stranded` (**red** badge "STRANDED").                  | Marks the just-dropped result point **red**; increments stranded counter for `mode`.          |
| `rebase`   | Card → `rebasing` (**green** "REBASE" pulse), then result.     | Draws a **green connector** from the stale point onto the champion line; re-validated `objective`.|

\* *Proposal/dimension text:* `Event` does not carry `proposal`/`dimension`. The card shows a
**short stable label** derived from `agentId` + `expId` (e.g. `agent-3 · exp-1f`) and, if present,
a human title the orchestrator may *optionally* fold into `expId` as a slug. **The UI must render
fine with only `agentId`/`expId`.** Richer proposal text (e.g. "swap OT-2 → Flex", "tighten deck
layout") comes from a *separate optional* `proposals.json` sidecar in replay mode (§7.3) — never
required, never blocks live mode. (`dimension ∈ 'instrument' | 'assignment' | 'layout' | 'repair'
| 'consolidation'`, per `00`'s `QueueItem`.)

### 2.2 Deriving champion state from events (the reducer)

The viz keeps an **in-memory derived store** rebuilt by folding the event log. This is the single
source of truth for every pixel. Pseudocode (TypeScript, framework-agnostic):

```ts
type Mode = 'baseline' | 'composed';

interface AgentCardState {
  agentId: string;
  mode: Mode;
  phase: 'idle' | 'claimed' | 'designing' | 'validating' | 'result' | 'promoted' | 'stranded' | 'rebasing';
  lastExpId?: string;
  lastObjective?: number;
  updatedTs: number;
}

interface CurvePoint {
  expId?: string;
  objective: number;       // LOWER is better
  ts: number;
  kind: 'result' | 'promote' | 'rebase';
  stranded: boolean;       // true once a 'strand' lands for this expId
}

interface ModeState {
  championObjective: number | null;  // last 'promote' objective for this mode (the current best/lowest)
  championVersion: number | null;    // last 'promote' version
  cards: Record<string, AgentCardState>;
  results: CurvePoint[];             // every 'result' point, provisional then resolved
  championLine: CurvePoint[];        // only points that became champion (monotone-ish DOWN step)
  strandedCount: number;
  experimentCount: number;           // every 'result' counts as one experiment
}

function reduce(state: Record<Mode, ModeState>, e: Event) {
  const m = state[e.mode];
  switch (e.type) {
    case 'spawn':
      m.cards[e.agentId] = { agentId: e.agentId, mode: e.mode, phase: 'idle', updatedTs: e.ts };
      break;
    case 'claim':
      patchCard(m, e, 'claimed');
      break;
    case 'design':
      patchCard(m, e, 'designing');     // propose patch + cellforge solve
      break;
    case 'validate':
      patchCard(m, e, 'validating');    // opentrons_simulate running
      break;
    case 'result': {
      patchCard(m, e, 'result', e.objective);
      m.experimentCount += 1;
      if (typeof e.objective === 'number') {
        m.results.push({ expId: e.expId, objective: e.objective, ts: e.ts, kind: 'result', stranded: false });
      }
      break;
    }
    case 'promote':
      patchCard(m, e, 'promoted', e.objective);
      if (typeof e.objective === 'number') {
        m.championObjective = e.objective;            // lower than the previous champion by construction
        m.championVersion = e.version ?? (m.championVersion ?? 0) + 1;
        m.championLine.push({ expId: e.expId, objective: e.objective, ts: e.ts, kind: 'promote', stranded: false });
      }
      break;
    case 'strand': {
      patchCard(m, e, 'stranded');
      const p = lastResultFor(m, e.expId);
      if (p) p.stranded = true;
      m.strandedCount += 1;
      break;
    }
    case 'rebase':
      patchCard(m, e, 'rebasing', e.objective);
      // a 'rebase' that re-validates below (better than) champion will be followed by a 'promote';
      // here we only render the green connector + provisional re-validated point.
      if (typeof e.objective === 'number') {
        m.results.push({ expId: e.expId, objective: e.objective, ts: e.ts, kind: 'rebase', stranded: false });
      }
      break;
  }
  return state;
}
```

**Invariant:** the reducer is **pure and idempotent over an ordered prefix** — feeding events
`[0..k]` always yields the same `ModeState`. This is what makes replay (§7) and the scrubber
trivially correct: position = "fold events up to index *k*."

**Ordering & clock:** events are consumed **in arrival order** on the bus; `ts` is used for the
x-axis and for replay pacing, **not** for reordering. The orchestrator
(`01-orchestrator-and-blackboard.md`) guarantees per-agent causal order (`spawn` < `claim` <
`design` < `validate` < `result` < {`promote`|`strand`|`rebase`}). The viz does **not** sort; if a
`result` arrives for an unknown card it **lazily spawns** a placeholder card (defensive, see §8).

> **Lower-is-better is load-bearing in the reducer.** The champion line is a **monotone-ish
> *descending* step** (each `promote` lowers `championObjective`). `04` owns the exact composite and
> its sign; the viz assumes only that smaller numbers are better and renders "down = good." A
> `promote` that *raised* the objective is data we render faithfully, never silently flip (§8.3).

---

## 3. Screen layout ("Quorum")

One full-bleed dark page. Three regions in Act 1; Act 2 swaps the main region for the
Diagnostician. 16:9, designed for a projector at the front of a room (assume the back row reads it).

```
┌──────────────────────────────────────────────────────────────────────────┐
│  HEADER  ·  QUORUM · Heterogeneous Workcell Design @ True Concurrency      │  ~8vh
│          Champion objective  [ $▼ / thru▲ / slots▾ ]   feasible ✓  · W = N │
├───────────────────────────────┬──────────────────────────────────────────┤
│  QUORUM GRID                   │   ACCUMULATION CHART                       │
│  N live Managed-Agent cards    │   champion objective trajectory (DOWN)    │
│  (split into the two modes      │   two lines: baseline vs composed         │
│   during the money shot)        │   seed (single-agent cellforge) ref rule  │  ~74vh
│                                 │   red dots = STRANDED, green = REBASED     │
│                                 │   leading label = cost / thru / slots      │
├───────────────────────────────┴──────────────────────────────────────────┤
│  COLLISION FEED · append-only events (latest 6) · "promote $▼ 0.41 composed"│  ~10vh
│  STATS · stranded_rate baseline 41% | composed 0% · designs 38 · sim ✓ 38   │  (~8vh)
└──────────────────────────────────────────────────────────────────────────┘
```

The layout has **three configurations**, toggled by demo step (§9):

- **Config A — "Swarm" (single mode).** One unified Quorum grid of N cards, one accumulation
  line. Used in the opening beats to establish "real swarm, real *descent*." `mode` here is
  `composed` by default so the very first impression already shows the good behavior, but the grid
  is mode-agnostic visually.
- **Config B — "Split" (the money shot).** The grid splits **left = baseline**, **right =
  composed**, and the accumulation chart shows **both** lines. STRANDED-red (left) vs REBASED-green
  (right) reads at a glance and the composed line pulls **further down** (better).
- **Config C — "Diagnostician" (Act 2).** The grid/chart region is replaced by the Diagnostician
  panel (§6.2): a left→right pipeline lane **robots → handoff → LIMS → bioinformatics** with the
  tracked sample identity and the localized break highlighted. The header/feed persist for
  continuity.

Transitions A→B and B→C are single animated swaps (≈600ms) so it feels like one product, not three
screens.

---

## 4. Components (Next.js + React)

All UI is **client-side**; the data arrives over SSE/WebSocket (transport defined in
`01-orchestrator-and-blackboard.md`) or from a replay file (§7). Stack per
`00-architecture-and-contracts.md`: **Next.js viz**. Keep it to the App Router with a single route.

```
viz/
  app/
    page.tsx                 # the Quorum page (mounts <Quorum/>)
    layout.tsx               # dark theme, fonts, full-bleed reset
    api/
      events/route.ts        # GET: SSE proxy/passthrough of the live Event bus (dev)
  components/
    Quorum.tsx               # top-level orchestration of regions + A/B/C config
    Header.tsx               # title, big champion objective (cost/thru/slots), feasible ✓, W=N
    QuorumGrid.tsx           # the N-card grid; splits into two columns in Config B
    AgentCard.tsx            # one Managed-Agent designer; phase → visual state
    AccumulationChart.tsx    # the two-line champion (descending) trajectory + stranded/rebased marks
    CollisionFeed.tsx        # append-only latest-N event log line ("the live collision feed")
    StatsBar.tsx             # stranded_rate(W) per mode + design counter + sim-pass counter
    SeedRule.tsx             # the single-agent-cellforge seed reference rule + label
    ProtocolReveal.tsx       # the real compiled out/protocol.py + deck diagram + BOM (Act 1 close)
    Diagnostician.tsx        # Act 2: robots→handoff→LIMS→bioinformatics localization panel
  lib/
    eventStore.ts            # the reducer (§2.2) + React hook (useQuorumState)
    eventSource.ts           # live transport: SSE/WS client → dispatch(Event)
    replay.ts                # replay transport: JSON log → timed dispatch(Event)
    selectors.ts             # derived view-model (curve paths, stranded marks, deltas)
    format.ts                # objective formatting (cost/thru/slots), delta arrows, mode colors
    palette.ts               # the exact colors/tokens (red=strand, green=rebase, ...)
  public/
    replay/                  # recorded Event logs (see 07-reliability-replay-and-risks.md)
      demo.jsonl             # the canonical 90s demo log (BOTH acts: swarm + Diagnostician)
      demo.proposals.json    # OPTIONAL card-title sidecar (never required)
      demo.protocol.py       # the real compiled Opentrons protocol for the winning champion
      demo.diagnosis.json    # OPTIONAL pre-rendered Diagnostician report for Act 2 (never required)
```

### 4.1 Component contracts

Every component is **dumb**: it takes a slice of derived state and renders. No component fetches;
only `eventSource.ts`/`replay.ts` produce events, and only `eventStore.ts` holds state.

```ts
// eventStore.ts
export function useQuorumState(): {
  baseline: ModeState;
  composed: ModeState;
  latestEvents: Event[];       // ring buffer, last 50, for the collision feed
  config: 'A' | 'B' | 'C';     // demo layout config (C = Diagnostician)
  setConfig(c: 'A' | 'B' | 'C'): void;
};

// dispatch is the ONLY way events enter the store
export function dispatch(e: Event): void;
```

```ts
// Header.tsx
interface HeaderProps {
  championObjective: number | null;  // shown big; from the *foreground* mode in Config A,
                                      // or from `composed` in Config B. LOWER IS BETTER.
  breakdown?: {                       // OPTIONAL display split of the composite (04 owns it);
    costUsd?: number;                 //   absent ⇒ show only the composite number.
    throughput?: number;
    deckSlots?: number;
  };
  feasible: boolean;                  // champion passed solver + opentrons_simulate (un-gameable)
  seed: number | null;               // single-agent cellforge seed objective (reference rule)
  W: number;                          // active agent count (distinct cards)
  improvedFromSeed: boolean;          // true once championObjective < seed → glow the number
}
```

```ts
// AgentCard.tsx
interface AgentCardProps {
  card: AgentCardState;             // phase drives the whole visual
  // derived label, NOT from a required Event field:
  label: string;                    // e.g. "agent-3 · exp-1f" (+ optional proposal title)
}
// phase → visual:
//  idle       : dim outline, "ready"
//  claimed    : label appears, subtle border-accent
//  designing  : indeterminate pulse, "designing…" (propose patch + cellforge solve)
//  validating : tighter pulse + sim glyph, "opentrons_simulate…" (the un-gameable verifier)
//  result     : objective chip with ▼ (better) / ▲ (worse) vs champion; brief flash; feasible tick
//  promoted   : green halo + "→ champion" for ~1.2s, then idle
//  stranded   : RED badge "STRANDED", objective chip greyed/struck
//  rebasing   : GREEN "REBASE" pulse + small arrow "→ champ", then result (re-validated)
```

```ts
// AccumulationChart.tsx
interface AccumulationChartProps {
  baseline: CurvePoint[];           // championLine for baseline (descending step) + result scatter
  composed: CurvePoint[];           // championLine for composed (descending step) + result scatter
  baselineResults: CurvePoint[];    // all result/rebase points (for stranded-red dots)
  composedResults: CurvePoint[];
  seed: number;                     // single-agent cellforge seed objective → dashed reference rule
  showBaseline: boolean;            // false in Config A (single mode), true in Config B
  yDomain: [number, number];        // composite range with padding — see 04 for sane bounds
  yBetter: 'down';                  // explicit: lower objective renders LOWER on the chart
}
// Renders:
//  - champion step-lines (baseline = amber/desaturated, composed = green), stepping DOWNWARD on promote
//  - result scatter (small dots), red if stranded, green ring if rebased
//  - the single-agent-cellforge SEED dashed horizontal rule + right-edge "single-agent cellforge (seed)"
//  - the latest champion value as a leading dot/label on each line ($ / thru / slots)
```

```ts
// StatsBar.tsx — surfaces the instruments from 05-concurrency-composition-contribution.md
interface StatsBarProps {
  strandedRateBaseline: number;     // stranded_rate(W) = stranded/designs, baseline
  strandedRateComposed: number;     // ~0 by construction; shown to make the point
  designsBaseline: number;          // total experiments (designs) in baseline arm
  designsComposed: number;
  simPassedBaseline: number;        // count of feasible (opentrons_simulate-passed) designs — the un-gameable tally
  simPassedComposed: number;
  W: number;
}
```

```ts
// ProtocolReveal.tsx — the Act-1 close: prove the artifact is real and runnable
interface ProtocolRevealProps {
  protocolSrc: string;              // contents of out/protocol.py (the REAL compiled Opentrons protocol)
  deckDiagram?: unknown;            // optional deck-layout diagram for the winning champion
  bom?: { instrument: string; unitCostUsd: number }[]; // optional bill of materials (from the cell model)
  championObjective: number;        // the winning composite, for the caption
}
// Renders a syntax-highlighted, scroll-frozen view of protocol.py + (optional) deck diagram + BOM table.
// This is a STATIC artifact from the recorded run (07); the viz does not compile anything.
```

```ts
// Diagnostician.tsx — Act 2: localize the injected break across the pipeline
interface DiagnosticianProps {
  // The Diagnostician's structured output is NOT an Event-stream concept; it is a static
  // artifact from the recorded run (07) — the viz only renders it. (See §6.2.)
  report: {
    stages: ('cell' | 'handoff' | 'lims' | 'bioinformatics')[]; // the pipeline lanes, left→right
    sampleId: string;                                            // the tracked sample identity
    breakStage: 'cell' | 'handoff' | 'lims' | 'bioinformatics';  // where it was localized
    failureClass: string;                                        // e.g. 'silent_drop' | 'wrong_id' | 'lims_reject'
    message: string;                                             // structured, human-readable (NOT a stack trace)
    opId?: string;                                               // the cell-model Operation implicated, if any
    instrumentId?: string;                                       // the implicated instrument, if any
  };
}
// Renders the four-stage lane, traces the sampleId left→right, and lights the breakStage in red
// with the failureClass + message. Honest framing: this is cellforge's REAL Diagnostician output,
// rendered; the viz did not diagnose anything.
```

### 4.2 Charting

Use a **lightweight SVG line chart** — hand-rolled path math in `selectors.ts` (no heavy dep
needed; `d3-shape` only if convenient). Two reasons: (a) we need full control of the step-line +
stranded-dot + rebase-connector overlays, and (b) a custom SVG is trivial to drive
deterministically from the reducer for replay. Curve paths are **memoized selectors** over
`ModeState`, recomputed only when `results`/`championLine` length changes.

- **Champion line** = monotone **descending** step path through `championLine` points (x =
  experiment index or `ts`, y = `objective`, with **smaller y plotted lower**).
- **Stranded dot** = a `result` point with `stranded === true`, rendered as a filled **red** dot
  that **springs back up** (a short upward tick — "regressed / thrown away," the *opposite* of the
  good direction) to read "wasted."
- **Rebase connector** = a **green** dotted segment from the stale `result` point down onto the
  champion line, terminating in a green ring — "re-applied, re-validated by the simulator, and
  kept."

X-axis is **experiment ordinal** (1..N) by default for legibility; an `xMode: 'ordinal' | 'time'`
flag exists but ordinal is the demo default (time can bunch points). **The x-axis is a *scaling*
axis — number of designs — never wall-clock; there is no time-compression story here** (§9 hard
rules).

---

## 5. Visual language (so red/green and "down = good" read instantly)

From `palette.ts`. These are load-bearing — the entire demo thesis is "red = wasted, green =
compounded, **down = cheaper/faster/tighter**," so all three must be unmistakable on a projector.

| Token              | Use                                            | Value (dark theme)              |
|--------------------|------------------------------------------------|---------------------------------|
| `--bg`             | page background                                | `#0B0E14` (near-black slate)     |
| `--fg`             | primary text                                   | `#E6EAF2`                        |
| `--muted`          | labels, axes                                   | `#8A93A6`                        |
| `--composed`       | composed champion line, REBASE pulse, KEEP     | `#2BD576` (green)                |
| `--composed-dim`   | composed result dots                           | `#1C8E4E`                        |
| `--baseline`       | baseline champion line                         | `#E8A13C` (amber — "still valid, just plateaus") |
| `--strand`         | STRANDED badge + thrown-away dots              | `#FF4D4D` (red)                  |
| `--feasible`       | "feasible ✓" + sim-pass tally                  | `#2BD576`                        |
| `--champ-glow`     | header number glow once below seed             | `#2BD576` @ 24px blur            |
| `--seed-rule`      | the single-agent-cellforge seed reference rule | `#8A93A6` dashed                 |
| `--break`          | Act 2 localized-break stage highlight          | `#FF4D4D` (red)                  |

**Type:** one display number (champion `objective`, with cost/thru/slots breakdown) at ~`12vh`,
tabular figures so it doesn't jitter as it steps. Everything else is a clean grotesque (Inter /
system-ui). Monospace only for the collision-feed event lines (`promote $▼ 0.41 composed`) and the
`protocol.py` reveal.

**Motion budget (deliberately small):**
- card phase transitions: 150–250ms ease-out;
- champion line step-**down**: 400ms with a tiny overshoot on `promote`;
- stranded dot spring-back-up: 300ms ease-out (regresses);
- rebase connector draw (downward, onto the champion): 350ms stroke-dashoffset;
- A→B / B→C swap: 600ms.
No idle/ambient animation beyond the `designing`/`validating` pulses — motion must *mean* an
event, or the eye stops trusting it.

**Accessibility/legibility hedge:** red vs green is also encoded by **shape** (stranded = filled
dot that springs the wrong way; rebased = ring + connector toward the champion) and by **text**
("STRANDED" / "REBASE" / "feasible ✓"), so a colorblind judge or a bad projector still reads the
story. This is demo insurance, not optional polish.

---

## 6. How the UI tells the contribution story (mapping events → narrative)

### 6.1 Act 1 — the swarm (compounding vs colliding)

The thesis from `05-concurrency-composition-contribution.md` is: *concurrent design improvements
either **collide** (baseline clobber → strandings, diminishing returns) or **compound** (composed
rebase-and-revalidate → stacked gains).* The viz makes each half legible:

**Baseline half (left, amber + red):**
- Multiple cards `design` + `validate` against the *same* `baseVersion`.
- One promotes (`promote`) → champion steps **down** (amber, cheaper/faster/tighter).
- The others `result` then `strand` → **red dots spring back up**; the amber line flattens.
- `StatsBar` shows `stranded_rate(W)` climbing for baseline as W grows. This is the
  diminishing-returns visual.

**Composed half (right, green):**
- Same concurrency, same `baseVersion` collisions.
- A stale-base winner emits `rebase` (green connector drawn **down** onto the current champion —
  its patch re-applied and **re-validated by `opentrons_simulate`**), then `promote` → champion
  steps down again (green).
- **No red.** `stranded_rate(W)` ≈ 0 for composed.
- The green line **out-descends** the amber line as designs accrue — `accumulation(W)` made
  visible.

**The canonical composition example (use it verbatim in narration and, if labelled, on the
cards):** *agent A swaps in a **cheaper instrument** (e.g. consolidates onto an Opentrons Flex);
agent B improves the **deck layout** (tighter footprint).* Both are improvements on the same base.
**Baseline** lets one clobber the other — B lands on a champion A already moved, loses in absolute
terms, and is **STRANDED** (red); the swarm keeps only one of the two wins. **Composed** rebases
B's layout patch onto A's cheaper champion and **re-runs the solver + `opentrons_simulate`**, so
**both compound** — the champion is **cheaper AND tighter**, and the simulator *proves* it's still
a valid, runnable cell. That joint win is the green line pulling ahead.

**The single sentence the visuals must earn:** *"Same agents, same task, same compute — the only
difference is whether a stale-base win gets thrown away (red) or **rebased onto the champion and
re-validated by the simulator** and kept (green) — so the design gets cheaper, faster, and tighter
at once."* If a judge looks away and back, the red-left / green-right / green-further-down gestalt
re-tells that sentence without words.

**Act-1 close — the artifact reveal (`ProtocolReveal`).** When the composed line settles at its
best, swap in the **real compiled Opentrons protocol** (`out/protocol.py`) for the winning
champion, with its deck diagram + BOM. This is the un-gameable payoff: *the swarm didn't optimize a
score, it produced a workcell you could actually run.* The protocol is a **static artifact from the
recorded run** (§7.2) — the viz compiles nothing.

> **Honesty guardrail (carries from the framing rules):** the green-beats-amber gap is **whatever
> the recorded run actually measured** (`05` + `07`). The UI renders the real `accumulation(W)` from
> real events. If, on the day, composition's measured edge is small, the demo still stands as *the
> first true-concurrency characterization of an agent-design swarm* — the viz then leans on the
> **stranded_rate** contrast (structural: baseline strands by construction, composed does not)
> rather than overclaiming the curve gap. **Anti-gaming is free here:** every promoted point passed
> `opentrons_simulate`, so there is no score to game. **Never animate a gap the data didn't
> produce.** See §7.4.

### 6.2 Act 2 — the Diagnostician (localize the injected break)

After the swarm story lands, Config C swaps the main region for the **Diagnostician** panel. The
run has a **deliberately injected break** somewhere in the pipeline; cellforge's real Diagnostician
(`diagnostician.py` + `pipeline.py`) ran the winning cell (mock), emitted logs across **cell →
handoff → LIMS → bioinformatics**, followed each sample's identity, and **localized** the break.
The viz renders that structured report (not a stack trace):

- A four-stage lane **robots → handoff → LIMS → bioinformatics**, left→right.
- The **tracked sample identity** (`sampleId`) traced along the lane.
- The **localized break** stage lit in red, labelled with its `failureClass` (e.g. `silent_drop`,
  `wrong_id`, `lims_reject`) and a structured `message`, plus the implicated `opId` / `instrumentId`
  if present.

**The single sentence Act 2 earns:** *"When a real workcell silently drops a sample between the
robot and the LIMS, the Diagnostician follows the sample's identity across the whole pipeline and
tells you exactly where — and why — it vanished."* The Diagnostician's output is a **static
artifact from the recorded run** (`demo.diagnosis.json`, §7.3) — the viz does **not** diagnose; it
renders cellforge's real diagnosis.

---

## 7. Replay-driven reliability (the de-risk)

Per `07-reliability-replay-and-risks.md`, the demo **must not depend on live Managed-Agent latency,
network, or quota** at judging time. The viz is built so that **live mode and replay mode are
byte-identical to the renderer** — both just call `dispatch(Event)`. (A reliability bonus inherited
from cellforge: the verifier is `opentrons_simulate`, which is **hardware-free and free to run** —
there is no robot in the loop to fail on stage.)

### 7.1 Two transports, one sink

```ts
// eventSource.ts (LIVE)
export function startLiveTransport(onEvent: (e: Event) => void): () => void {
  const es = new EventSource('/api/events');           // SSE from orchestrator bus (01-…)
  es.onmessage = (m) => onEvent(JSON.parse(m.data) as Event);
  return () => es.close();
}

// replay.ts (REPLAY)
export async function startReplay(
  log: Event[],
  onEvent: (e: Event) => void,
  opts: { speed?: number; preserveGaps?: boolean } = {}
): Promise<() => void> {
  const speed = opts.speed ?? 1;
  let cancelled = false;
  const t0 = log[0]?.ts ?? 0;
  const start = performance.now();
  for (const e of log) {
    if (cancelled) break;
    const targetMs = (e.ts - t0) / speed;
    await waitUntil(start + targetMs);                 // schedule by recorded ts
    if (!cancelled) onEvent(e);
  }
  return () => { cancelled = true; };
}
```

The Quorum page chooses transport by env/flag:
- `?replay=demo` (or `NEXT_PUBLIC_QUORUM_MODE=replay`) → load `public/replay/demo.jsonl`, run `startReplay`.
- default / `?live=1` → `startLiveTransport`.

**Default for the judged run is REPLAY.** Live mode runs in rehearsal and as a "want to see it
actually hit the API?" encore (§9, optional beat).

### 7.2 The recorded log

`public/replay/demo.jsonl` is one `Event` per line (JSONL), produced by the recorder in
`07-reliability-replay-and-risks.md` from a *real* swarm run (real Managed Agents, real cellforge
solver, real `opentrons_simulate` validation, real objectives). **We do not fabricate objectives,
and every `feasible` champion really passed the simulator.** We *select* a good real run and freeze
it. Properties the log must have for the demo to land:

- Contains **both** modes (`baseline` and `composed`) over the same proposals so the split-screen
  is apples-to-apples.
- Has at least one clean **strand** sequence in baseline (collision → one promote, ≥2 strands) —
  ideally the cheaper-instrument vs tighter-layout collision (§6.1) so the canonical example is
  real.
- Has at least one clean **rebase → promote** sequence in composed on a stale base (the rebased
  patch **re-validated** by `opentrons_simulate` before promotion).
- composed `championObjective` ends **below** (better than) baseline `championObjective`, and
  ideally **below the single-agent-cellforge seed** for the header glow. (If the real run doesn't
  beat the seed, we do **not** fake it — we relabel per §7.4 and still show the structural
  stranded-rate win.)
- The run's winning champion has a committed **`demo.protocol.py`** (the real compiled artifact) and
  the run carries a **`demo.diagnosis.json`** for Act 2 (the real Diagnostician output for the
  injected break).

### 7.3 Optional sidecars (card titles, protocol, diagnosis)

Three optional sidecars enrich the demo without ever gating rendering:

- **`demo.proposals.json`** maps `expId → { title, dimension }` purely for nicer card labels (e.g.
  "swap OT-2 → Flex", "tighten deck layout", "add tiprack"). **Strictly optional**; absent ⇒ cards
  show `agentId · expId`. (`dimension` mirrors `QueueItem.dimension` from `00`.)
- **`demo.protocol.py`** is the real compiled Opentrons protocol for the winning champion, rendered
  by `ProtocolReveal` (§6.1). If absent, the Act-1 close falls back to showing the final
  objective/BOM only.
- **`demo.diagnosis.json`** is cellforge's real Diagnostician report for Act 2 (§6.2). If absent,
  Act 2 is skipped and the demo ends on the protocol reveal (still a complete story).

None of these are `Event`s; the viz renders them as static artifacts beside the live event-driven
surfaces.

### 7.4 Honest-fallback switch

A single constant `DEMO_CLAIM_MODE` controls the framing copy so we never overclaim:

```ts
// format.ts
export type DemoClaimMode = 'beats_seed' | 'structural_only';
// 'beats_seed'      : the recorded composed run's champion objective is BELOW the single-agent
//                     cellforge seed → "the swarm finds cheaper/faster/tighter valid designs than
//                     single-agent cellforge, and composition makes it scale with workers."
// 'structural_only' : it did not clearly beat the seed → copy drops the comparative claim and the
//                     contrast leans on stranded_rate (baseline strands, composed doesn't) +
//                     "the first true-concurrency characterization of an agent-design swarm."
```

Set from the actual recorded `demo.jsonl` at build time (a tiny script reads the final composed
objective and the seed). This is the mechanism that keeps the live narration truthful regardless of
how the optimization shook out. **In neither mode do we claim cellforge "already optimizes" — the
swarm + composition are what add optimization.**

### 7.5 Scrubber & determinism (rehearsal tool, not shown to judges)

Because the reducer is idempotent over prefixes (§2.2), a dev-only scrubber can set "play to event
*k*" by re-folding `events[0..k]`. Used to (a) find the exact frames where the A→B split and the
B→C Diagnostician swap should trigger, and (b) recover instantly if a live demo derails — jump to a
known-good index. Hidden behind `?dev=1`.

---

## 8. Defensive rendering rules (so nothing on stage can crash it)

The viz must degrade, never throw. Concrete rules:

1. **Unknown `agentId` on `claim`/`design`/`validate`/`result`/etc.** → lazily `spawn` a
   placeholder card first, then apply. (Out-of-order or dropped `spawn`.)
2. **Missing `objective` on `result`/`promote`** → keep the card transition, but **drop no point**
   and **don't move the champion line**. (Never plot `undefined`.)
3. **`promote` with a *worse* objective than the current champion** → still accept (orchestrator is
   authority); render the step (the line is allowed to go the wrong way). We do **not** silently
   "fix" the data. (Should not happen in `composed`, where rebase only promotes a re-validated
   improvement; if it appears in a recording we re-record, per `07`.)
4. **Duplicate events** (same `expId`+`type`) → reducer is idempotent on card phase; for curve
   points, dedupe by `(expId, kind, ts)`.
5. **Empty stream / transport error** → show a calm "waiting for the swarm…" idle state with N
   greyed seats, never a stack trace. (Demo driver, §9, will not advance past this state.)
6. **Burst of events** (replay at speed, or live catch-up) → batch `dispatch` into a single React
   state commit per animation frame (rAF-coalesced) so the chart doesn't thrash; visual transitions
   still fire but are time-sliced.
7. **More cards than the grid fits** → grid caps visible cards at a layout max (e.g. 15 per mode for
   the N=30 demo) and shows "+k more designing" rather than overflowing; the *counts/curves* still
   include all agents.
8. **Missing/empty `demo.protocol.py` or `demo.diagnosis.json`** → degrade per §7.3 (protocol
   reveal falls back to objective/BOM; Act 2 is skipped) — never block Act 1 or throw.

---

## 9. The 90-second, two-act demo script (beat-by-beat)

**Hard rules (carry the framing constraints):**
- **No time-compression language.** Never say "hours," "in seconds we did what takes…," "compress,"
  "speed up the design." The story is **parallel-design scaling: compounding vs colliding**, an
  **un-gameable real-simulator verifier**, and a **runnable artifact**. Every x-axis is **design
  count** (a scaling axis), never time.
- **Be honest about cellforge.** cellforge today = feasibility (one feasible design); the
  convergence **adds** optimization + the swarm + composition. Never say cellforge "already
  optimizes."
- **Land the gasp early.** The split-screen money shot happens around **0:30–0:45**, not at the
  end. Open with the swarm + descending objective, hit the contrast fast, then explain *why* it
  matters; the protocol reveal and Act 2 close it out.
- **Replay-driven.** The driver advances a recorded log on keypress/auto-timer; the speaker never
  waits on a network.

The demo is driven by a hidden **Demo Driver**: a keyboard-stepped state machine over layout
configs + replay position. Spacebar = advance beat; `←/→` = nudge replay; `L` = (rehearsal) switch
to live. Each beat lists the **driver action**, the **on-screen result**, and the **one line the
founder says**.

| t (s) | Beat | Driver action | On-screen | Spoken line (no time framing) |
|------:|------|---------------|-----------|-------------------------------|
| 0:00 | **Cold open — the swarm is real** | Config **A**, start replay (composed), 0.6× for first ~6s | N (=30) Managed-Agent cards spin up (`spawn`→`claim`→`designing`→`validating`), header objective small | "Every card here is a Google Managed Agent — its own Linux sandbox — designing a real lab-automation workcell right now, in parallel. Each one runs cellforge: propose a change, solve the layout, and **validate it on `opentrons_simulate`**." |
| 0:08 | **It's optimizing valid designs** | replay → 1.0× | First `result`s land; champion objective steps **down** (cost ▼ / throughput ▲ / slots ▾); "feasible ✓" ticks; seed rule visible | "cellforge alone repairs **one** design to feasibility — it doesn't optimize. The swarm does: watch the champion get **cheaper, faster, and tighter** — and every promoted design just passed the simulator, so there's nothing to game." |
| 0:18 | **Beating single-agent cellforge** | continue | Champion line descends below the dashed single-agent-cellforge seed rule; header number glows if it beats the seed | *beats_seed:* "It's already below what single-agent cellforge produces — a cheaper, tighter **valid** workcell, found by the swarm." / *structural_only:* "It's closing on — and exploring past — what single-agent cellforge produces, with a real concurrent swarm." |
| 0:30 | **THE SPLIT (money shot)** | press to Config **B**; both lines on | Grid splits left=baseline / right=composed; **red STRANDED dots spring up on the left**, **green REBASE connectors stack down on the right** | "Here's the catch everyone hits with concurrency. Same agents, same task — left vs right. Watch agent A make it **cheaper** and agent B make it **tighter** at the same time." |
| 0:40 | **Name the failure (red)** | hover/auto-highlight the baseline strand cluster | Left: amber line flat, several **red** "STRANDED" cards; StatsBar baseline stranded_rate ~40% | "On the left — today's behavior — B's tighter layout lands on a champion A already moved, loses in absolute terms, and gets thrown away. **Stranded.** The swarm keeps only one of the two wins. Parallelism stops paying off." |
| 0:52 | **Name the fix (green)** | auto-highlight the composed rebase→promote | Right: **green REBASE** re-applies B's layout onto A's cheaper champion, **re-validates on `opentrons_simulate`**, then `promote`; green line steps down; composed stranded_rate ≈ 0 | "On the right is our fix: **rebase**. We re-apply that stale win's patch onto the current champion and **re-run the solver and the simulator** — so the design ends up cheaper **and** tighter, and the simulator proves it still runs." |
| 1:02 | **The payoff curve** | let both lines run to end of swarm log | Green champion line pulls **below** amber; StatsBar: baseline strand% high, composed ~0; design counts equal; sim-pass tally = design count | "Same compute, same agents — the green swarm keeps everyone's work, so concurrent improvements **compound**. The composed champion pulls ahead as we add workers; the baseline plateaus." |
| 1:12 | **Reveal the real protocol** | press to show `ProtocolReveal` | `out/protocol.py` (real Opentrons) + deck diagram + BOM for the winning champion | "And this isn't a leaderboard number — it's a **runnable Opentrons protocol** for the winning workcell. Real instruments, real deck, real cost." |
| 1:22 | **ACT 2 — the Diagnostician** | press to Config **C** | Lane **robots → handoff → LIMS → bioinformatics**; the tracked sample traced left→right; the injected break lights **red** with its failure class | "Act two: we inject a silent failure into the running cell. The Diagnostician follows each sample's identity across robots, the hand-off, the LIMS, and bioinformatics — and localizes exactly where it dropped: a **silent hand-off drop** of this sample. Not a stack trace — a diagnosis." |
| 1:30 | **Close** | (optional) press `L` for live encore | Freeze on the diagnosis, or one live card runs a real design end-to-end | "A live swarm of AI designers on Managed Agents, grounded by a real simulator — where parallel design actually **compounds** into a workcell you could run, and a Diagnostician that tells you when it breaks." |

**Encore (optional, only if rehearsal was clean):** press `L` to flip one panel to **live**
transport and let a single real Managed Agent run a design end-to-end (propose → solve → validate
on `opentrons_simulate`), proving the recording is faithful to the live system. If anything stalls
> 3s, the driver auto-reverts to the frozen replay frame (no dead air).

**Speaker safety net:** the whole script is legible **without audio** — a judge reading only the
screen gets: real swarm → objective descending below the seed → red stranded (left) vs green
rebased (right) → green ahead → a real `protocol.py` → the Diagnostician localizing the break. The
narration adds the *why*; the visuals carry the *what*.

---

## 10. Build steps (solo, ~36h budget — W6 slice)

Ordered so there's a **demoable artifact after step 3**, then progressive polish. Each step has a
checkpoint you can stop at and still have something.

1. **Skeleton + reducer (2h).** Scaffold `viz/` (Next App Router, dark `layout.tsx`). Implement
   `eventStore.ts` (reducer §2.2) + `useQuorumState`. Unit-test the reducer against a hand-written
   14-event fixture covering every `type` (incl. `design` + `validate`). *Checkpoint: reducer
   green.*
2. **Replay transport + a fixture log (2h).** Implement `replay.ts`. Write a tiny **synthetic**
   `public/replay/dev.jsonl` (NOT the demo log — just for building UI before the real run exists)
   with a baseline strand and a composed rebase, objectives **descending**. Wire `?replay=dev`.
   *Checkpoint: events stream into the store on load.*
3. **Quorum grid + cards + header (4h).** `QuorumGrid` + `AgentCard` (all phases incl.
   `designing`/`validating`) + `Header` (big objective + cost/thru/slots, feasible ✓, seed rule
   label, W). No chart yet. *Checkpoint: cards visibly
   spawn/claim/design/validate/result/promote/strand/rebase from the synthetic log — already a
   compelling artifact.*
4. **Accumulation chart (4h).** `AccumulationChart` + `selectors.ts` path math: **descending**
   champion step-lines, result scatter, **red stranded dots**, **green rebase connectors**, the
   single-agent-cellforge seed dashed rule. Single-mode (Config A) first. *Checkpoint: the
   descending curve reads.*
5. **A/B split + money shot (3h).** Config B split layout, both lines, StatsBar with
   `stranded_rate` + sim-pass tally. The A→B animated split. Tune red/green + down-is-good so it
   reads on a projector (test by squinting / screenshot at 50%). *Checkpoint: the gasp moment
   exists.*
6. **Protocol reveal + Diagnostician panel (3h).** `ProtocolReveal` (render `demo.protocol.py` +
   deck + BOM) and `Diagnostician` (Config C lane: robots→handoff→LIMS→bioinformatics, sample
   trace, localized break). Drive both from static sidecars + a synthetic `demo.diagnosis.json`.
   *Checkpoint: both acts have an ending.*
7. **Demo Driver (2h).** Keyboard state machine over beats (§9): config switches A/B/C, replay
   speed nudges, highlight cues, `L` live-toggle with auto-revert. *Checkpoint: spacebar walks the
   whole 90s, both acts.*
8. **Swap in the REAL recorded log (1h, after `07`/`05` produce it).** Replace `dev.jsonl` with
   `demo.jsonl` from a real run; commit the real `demo.protocol.py` + `demo.diagnosis.json`; run the
   build-time script that sets `DEMO_CLAIM_MODE` (§7.4) from the real final objective vs seed; add
   optional `demo.proposals.json` labels. *Checkpoint: the demo tells the true story from real
   data.*
9. **Polish + safety (2h).** Motion timings, tabular figures, defensive rules (§8) verified by
   fuzzing the dispatcher with malformed events, "+k more designing" overflow, "waiting for the
   swarm" idle, missing-sidecar degradation. Rehearse §9 end-to-end ≥3×. *Checkpoint: nothing on
   stage can throw; the run is muscle memory.*
10. **Live transport (1h, optional/last).** `eventSource.ts` SSE client against the orchestrator
    bus (`01-…`); behind `?live=1` and the `L` encore. Only if steps 1–9 are solid. *Checkpoint:
    live encore works in rehearsal.*

> Total W6 ≈ 22–24h of the ~36h, but the **demoable artifact exists after step 3** and a **complete
> fake-data two-act demo after step 7**, so the real-data swap (step 8) is the only hard dependency
> on sibling workstreams (`05`/`07`). If those slip, W6 still demos on synthetic data — but the
> **claim** then degrades to "UI/architecture preview," which we'd disclose. The whole point of
> steps 1–7 being self-contained is that W6 is never on the critical path's blocking end.

---

## 11. Acceptance criteria

W6 is "done for demo" when **all** of these hold against the **real** `demo.jsonl`:

**Correctness (read-model fidelity):**
- [ ] The UI reads **only** `Event`s; grepping `components/` and `selectors.ts` finds no reference
      to `Champion`/`ExperimentResult`/`QueueItem` *fetching* (those types may be imported for shape
      only, but the data path is events). Static sidecars (`protocol.py`, `diagnosis.json`,
      `proposals.json`) are the only non-Event inputs and are clearly artifact-rendered, not live.
- [ ] Reducer is idempotent: folding `events[0..k]` twice yields identical `ModeState` (test).
- [ ] Every `Event.type` produces its specified card transition and curve effect (table §2.1),
      including `design` + `validate` phases, verified by the 14-event fixture + the real log.
- [ ] No `undefined` ever reaches the chart (missing-`objective` rule §8.2); the champion line steps
      **down** on each `promote` (lower-is-better, §2.2).

**The four beliefs (story fidelity):**
- [ ] **Real swarm:** N (=30) cards spawn/claim/design/validate independently from the log; W shown
      in header matches distinct `agentId` count.
- [ ] **Improving objective:** champion line is visibly monotone-ish **down**; the
      single-agent-cellforge seed rule is present and labeled; header number is tabular and glows
      iff `DEMO_CLAIM_MODE === 'beats_seed'` and the champion objective is below the seed; "feasible
      ✓" is shown and the sim-pass tally equals the design count (every champion passed
      `opentrons_simulate`).
- [ ] **Money shot:** in Config B, baseline shows ≥1 **red STRANDED** cluster (ideally the
      cheaper-instrument vs tighter-layout collision) with springing dots; composed shows ≥1 **green
      REBASE** connector→promote whose point was **re-validated**; composed champion line ends
      **below** baseline; StatsBar shows baseline `stranded_rate(W) > 0` and composed ≈ 0. **These
      numbers come from the recorded run, not constants.**
- [ ] **Artifact + Act 2:** `ProtocolReveal` renders the real `demo.protocol.py` (+ deck/BOM if
      present); the Diagnostician (Config C) renders the real `demo.diagnosis.json` localizing the
      injected break across robots→handoff→LIMS→bioinformatics with a `failureClass` and the tracked
      `sampleId` — a structured diagnosis, not a stack trace.

**Reliability (de-risk):**
- [ ] Default judged mode is **replay**; full 90s (both acts) runs with **no network**.
- [ ] Demo Driver walks all beats §9 on spacebar (Config A→B→C); `←/→` nudge; `L` live-toggle
      reverts to frozen frame on >3s stall.
- [ ] Fuzzing `dispatch` with malformed/out-of-order/duplicate events never throws and never blanks
      the screen (§8); missing protocol/diagnosis sidecars degrade gracefully (§8.8).
- [ ] Cold reload at any point recovers to a coherent frame (idempotent reducer); dev scrubber can
      jump to any event index and to either act swap.

**Legibility (projector test):**
- [ ] At 50% screenshot scale (proxy for back-of-room), red-left / green-right / **green-further-down**
      is readable **without** color (shape + text encodings present); "down = cheaper/faster/tighter"
      reads unambiguously.
- [ ] Champion objective digits (cost/thru/slots) do not reflow as the value changes (tabular figures).

**Honesty:**
- [ ] `DEMO_CLAIM_MODE` is set from the real final objective vs the seed; narration copy (§9)
      matches it; no copy claims cellforge "already optimizes"; no animated gap exceeds the recorded
      `accumulation(W)`; no "hours/minutes/compress/speed" language anywhere in copy or narration
      (grep clean or only in a *rebuttal* context).

---

## 12. Seams & open questions (for the integration pass)

- **Series re-point not yet propagated to siblings (→ `00`/`01`/`02`/`04`/`05`/`07`/`MASTERPLAN`):**
  this doc conforms to the **converged** contracts from `BUILD-GOAL.md` (Event types
  `spawn`/`claim`/**`design`**/**`validate`**/`result`/`promote`/`strand`/`rebase`; **`objective`**
  not `metric`; **lower-is-better**; **solver + `opentrons_simulate`** verifier; cell-model
  champion; **protocol.py** artifact; Diagnostician Act 2). As of this writing the sibling docs
  still carry the **old ProteinGym/Spearman/Kermut/`getFeatures`/`train_start`/`metric`** framing.
  **`00` is authoritative and must be re-pointed first**; once it is, the field/event names here
  match by construction. **Flagged for integration.**
- **Event verb granularity (→ `01`/`05`):** this doc assumes the orchestrator emits **two** loop
  events — `design` (propose patch + cellforge solve) and `validate` (`opentrons_simulate`) — where
  the old doc had a single `train_start`. If `01` collapses these into one event, only the card
  phase machine (§2.2) changes; the chart/contribution are unaffected. Confirm `01` emits both.
- **`objective` on `rebase` events (→ `05`):** §2.1 assumes a `rebase` may carry the
  **re-validated** post-rebase `objective` (so the green connector lands at the right height) and is
  then followed by a `promote`. If `05` instead emits only `promote` with the final objective and
  `rebase` carries none, the connector targets the *subsequent* `promote` y-value. The reducer
  tolerates both (rebase objective optional); confirm which `01`/`05` emit.
- **Composite objective shape & bounds (→ `04`):** the chart needs a sane `yDomain` (composite
  range with padding) so the descent and the seed rule are both visible; the optional header
  breakdown (cost/thru/slots) needs `04` to expose those sub-components on the promote path (or a
  sidecar). If `04` exposes only the scalar composite, the header shows the single number and the
  breakdown is omitted. **`04` owns the exact composite and its sign (lower=better).**
- **`feasible` / `simPassed` surfacing (→ `00`/`05`):** the header "feasible ✓" and the StatsBar
  sim-pass tally express that every promoted champion passed the solver + `opentrons_simulate`. The
  `Event` shape carries no explicit `feasible` flag; the viz infers "champion is feasible" from the
  fact that only feasible candidates are promoted (per `00`/`05`). If a per-event feasibility flag
  is wanted on `result` cards, that's a contract change owned by `00` — the UI must keep working
  without it.
- **Champion `version` semantics (→ `00`/`01`):** `promote.version` is the champion's new version.
  The UI uses it only for display/debug; it does not gate rendering. If omitted, the UI
  auto-increments locally (defensive). Confirm `promote` always carries `version`.
- **Card label source (→ `00`):** `Event` carries no `proposal`/`dimension`; richer card titles
  come only via the optional `demo.proposals.json` sidecar keyed by `expId`. For proposal text on
  cards in **live** mode, either (a) fold a slug into `expId`, or (b) add an *optional* field to
  `Event` — a contract change owned by `00`; the UI must keep working without it.
- **Protocol + diagnosis artifacts (→ `07`):** `demo.protocol.py` (the real compiled Opentrons
  protocol for the winning champion) and `demo.diagnosis.json` (the real Diagnostician report for
  the injected break) are **static sidecars** produced by the recorded run, not `Event`s. `07`
  owns recording/committing them alongside `demo.jsonl`; W6 only renders them and degrades if
  absent (§7.3, §8.8). Confirm `07` emits both with the demo run.
- **Recorded-run selection (→ `07`):** which real run becomes `demo.jsonl` is a `07` decision; W6
  only requires it satisfies §7.2's properties (both modes, a clean strand cluster, a clean
  rebase→promote with re-validation, composed below baseline, a committed protocol + diagnosis). If
  no real run beats the single-agent-cellforge seed, `DEMO_CLAIM_MODE='structural_only'` is the
  agreed honest fallback (§7.4) — confirm sibling docs use the same fallback language so narration,
  MASTERPLAN, and viz copy agree.
