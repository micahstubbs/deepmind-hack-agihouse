# labspine — demo deck (text)

> Hackathon demo deck, judge-facing. **10 content slides + close · ~4.5–5 min talk + live demo.**
> Each slide = **On screen** (what the slide shows) + **🎤 Talk track** (what you say).
> Source of truth for content: [`labspine.md`](labspine.md). Slide separators are `---` (Marp/reveal-compatible).

---

## 1 · Title  ·  ~20s

**On screen:**

> # labspine
> ### Many agents design one lab. The spine keeps their improvements from colliding.
> <small>cellforge × AutoScientists, converged · Google Managed Agents + Gemini 3.5 Flash</small>

**🎤 Talk track:** "labspine is a swarm of AI agents that design *real* lab-automation workcells in parallel — and **compose** their improvements instead of clobbering each other. Here's why that's hard, and what we built."

---

## 2 · The paper  ·  ~25s

**On screen:**

> **AutoScientists** showed the right shape for scientific agents.
> <small>Gao · Fang · Zitnik · arXiv 2605.28655v1 · May 27 2026 · https://arxiv.org/abs/2605.28655</small>

- **Borrow:** shared-state swarm pattern: champion, log, forum, team queues.
- **Test:** the part the paper did not exercise: true concurrency.
- **Add:** rebase / compose so stale-base wins can stack instead of collide.

**🎤 Talk track:** "This was inspired by AutoScientists, a paper from Gao, Fang, and Zitnik that came out on May 27. It gets the structure right for serious scientific agents: shared state, teams, logs, critique, and proof artifacts. We borrow that shape, test the concurrency case it did not exercise, and add the rebase/compose layer for lab automation design."

---

## 3 · The problem  ·  ~30s

**On screen:**

- Add more AI design agents → you'd expect better designs.
- At **true concurrency**, you get the opposite.
- A win built on a champion that already moved on → **stranded**, or it **clobbers** another agent's win.
- **Parallel design stops paying off.**

**🎤 Talk track:** "Swarms of design agents are the obvious next step. But run them truly concurrently and the wins collide — one agent improves a design that another has already replaced, so the work strands or overwrites. Adding agents stops helping. That is the gap we wanted to make visible and measure."

---

## 4 · labspine — the idea  ·  ~35s

**On screen:**

- Up to **30 Google Managed Agents** design heterogeneous workcells **in parallel**.
- Each runs a real loop: **propose → solve → validate (`opentrons_simulate`) → repair**.
- They converge on the **best** workcell — composite objective: **lowest BOM cost · highest throughput · smallest deck footprint**.
- The verifier is a **real simulator** → **nothing to game.** A deck either runs or it doesn't.

**🎤 Talk track:** "labspine wraps cellforge — a real, working single-agent lab designer — in a swarm. Every agent proposes a change, assigns each assay step to a capable instrument, lays out the Opentrons deck, and validates against the *real* `opentrons_simulate`. There's no proxy metric to exploit — the simulator is the arbiter. The output is a protocol you could actually run."

---

## 5 · The fix — REBASE / COMPOSE  ·  ~30s

**On screen:**

- When a worker wins against a champion that has **since advanced**…
- …labspine **re-applies its patch onto the current champion** and **re-runs the solver + `opentrons_simulate`** before promoting.
- Concurrent improvements **compound instead of colliding.**
- The spine — one canonical cell model everyone reads/writes — is what makes this possible.

**🎤 Talk track:** "Our fix is rebase-and-compose. Instead of throwing away a stale win, we replay that design patch onto the *current* best design and re-verify it on the simulator. Because every agent works against one shared spine — the canonical cell model — improvements stack instead of fighting."

---

## 6 · Act 1 — the money shot  ·  ~50s  ·  🔴 LIVE

**On screen:**

> **Same seed. 30 agents. Split-screen.**
>
> **Left / baseline** → stale-base winners **strand in red.** Work thrown away.
> **Right / composed** → the same winners **rebase, re-verify, and stack.**
>
> Agent A's *cheaper instrument* + Agent B's *tighter deck* → **cheaper AND tighter**, proven by the simulator.

**🎤 Talk track:** "Watch the live swarm. Same starting design, same 30 agents, only difference is the mode. On the left — baseline — you see wins flash red and strand. On the right — composed — those same wins rebase onto the champion and stack. One agent found a cheaper instrument, another found a tighter deck layout; baseline keeps one and loses the other, composed keeps both. The workcell ends up cheaper *and* tighter — and the simulator confirms it still runs."

> *Cue: switch to the Faculty viz split-screen. Let it run ~15s before talking over it.*

---

## 7 · Act 2 — the Diagnostician  ·  ~35s  ·  🔴 LIVE

**On screen:**

- Run the champion design → inject a break (`silent_drop` / `wrong_id` / `lims_reject`).
- The Diagnostician follows **each sample's identity** across **robots → LIMS → bioinformatics**.
- **Localizes the break to the exact op/instrument** — a structured diagnosis, **not a stack trace.**
- Artifact bundle: `out/protocol.py` + deck diagram + BOM + Diagnostician report.

**🎤 Talk track:** "It doesn't just design — it diagnoses. We run the winning design and inject a real failure: a sample silently dropped at a hand-off. The Diagnostician traces every sample's identity across the robots, the LIMS, and the bioinformatics, and points to the *exact* operation where the break happened. That's the difference between 'something failed' and 'this instrument dropped sample S003 at this step.'"

> *Cue: switch to the Diagnostician panel; highlight the localized op.*

---

## 8 · Architecture  ·  ~25s

**On screen:**

```
 ┌──────────────────────────────────────────────────────────────┐
 │ ORCHESTRATOR · Gemini 3.5 Flash · control + all JSON parsing    │
 │                                    modes: baseline ▕ composed   │
 └──────────┬──────────────────────────────────────┬─────────────┘
            │ dispatch                      promote │
            ▼                                       │
 ┌────────────────────┐   ExperimentResult   ┌──────┴──────────────┐
 │ SWARM              │ ── objective·feasible ►│ BLACKBOARD          │
 │ 30 Managed Agents  │                       │ champion cell model │
 │ propose→solve→     │                       │ p* · event stream   │
 │ validate→repair    │                       └──────┬──────────────┘
 └─────────┬──────────┘                event stream  ▼  → FACULTY VIZ
           │ verify (un-gameable)
           ▼
 ┌───────────────────────────────────────┐
 │ cellforge (hardware-free)              │
 │ catalog · solver · opentrons_simulate  │
 └───────────────────────────────────────┘
```

**🎤 Talk track:** "Quick architecture: a Gemini Flash orchestrator dispatches to the swarm and is the *only* thing that parses agent output. Agents verify against cellforge; results promote a champion on the blackboard; the event stream drives the live viz. Both modes run the identical pipeline — only the promotion rule differs."

---

## 9 · The stack — load-bearing, not decorative  ·  ~25s

**On screen:**

- **Google Managed Agents** — 30 isolated Linux sandboxes (Interactions API `2026-05-20`). *No fn-calling/SO/MCP inside — that constraint is **why** the orchestrator exists.*
- **Gemini 3.5 Flash** — cheap proposers **+** the control plane parsing every agent's stdout; a stronger model only for hard repairs.
- **cellforge** — real, hardware-free Python: catalog + solver + `opentrons_simulate`, the un-gameable verifier.

**🎤 Talk track:** "The new stack is doing real work. The Managed Agents have no function-calling inside the sandbox — that's exactly why we needed a Gemini Flash orchestrator as the control plane. And because the verifier is a hardware-free simulator, anti-gaming is free and the whole thing runs without a lab."

---

## 10 · Why it holds up  ·  ~25s

**On screen:**

> **The contribution:** the first **true-concurrency characterization** of an agent-design swarm, **plus a composition fix that makes parallel design compound** — on an **un-gameable real-simulator verifier**, emitting a **runnable protocol.**

- Every claim is **measured, not asserted.**
- Worst case is still a real first result.

**🎤 Talk track:** "So what's the contribution? It's the first measurement of what happens when you take this kind of design swarm to true concurrency — and a fix that makes adding agents pay off again. Grounded on a simulator you can't game, producing a protocol you could actually run. Thank you — happy to dive into any layer."

---

### Presenter notes

- **Total:** ~4–4.5 min talk; Slides 5 & 6 are the live demo — budget the most time there.
- **If the live swarm is flaky:** the Faculty viz replays from a recorded run; nothing on stage touches a live API unless you choose to.
- **Honesty guardrails (do not drift):** never claim time savings ("hours→minutes"), never say cellforge "already optimizes" (the swarm *adds* optimization), never say "we beat Harvard." The composition win is shown, the effect size is reported as measured.
