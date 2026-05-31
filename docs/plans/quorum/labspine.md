# labspine

**A swarm of AI agents designs real lab-automation workcells in parallel — and *composes* their improvements instead of clobbering them.**

> The **spine** is one canonical cell model every agent reads from and writes to — the shared substrate that lets concurrent design work compound. `cellforge × AutoScientists`, converged.

---

**The problem.** Add more AI design agents and you'd expect better designs. At true concurrency you get the opposite: an agent's improvement is built on a champion that has already moved on, so it gets **stranded** or **clobbers** another's. Parallel design stops paying off — exactly the gap an AutoScientists-style swarm was never evaluated against (it only ran sequentially).

**labspine.** Up to **30 Google Managed Agents** concurrently design heterogeneous workcells, each running a real loop — **propose → solve** (assign every assay op to a capable instrument, inject transport moves, lay out the Opentrons deck) **→ validate** (the real `opentrons_simulate`) **→ repair** — converging on the **best** workcell by a composite objective: **lowest BOM cost · highest throughput · smallest deck footprint**. The verifier is a real simulator, so there's **nothing to game**: a deck either runs or it doesn't. The output is a protocol you could actually run.

**The fix — REBASE / COMPOSE.** When a worker wins against a champion that has since advanced, labspine re-applies its design patch onto the **current** champion and **re-runs the solver + `opentrons_simulate`** before promotion — so concurrent improvements **compound instead of colliding**.

---

### 🎬 Act 1 — the money shot (live · 30 agents · split-screen · same seed)

- **Left / baseline:** stale-base winners strand in **red** — parallel design work thrown away.
- **Right / composed:** the same winners **rebase** onto the current champion, **re-verify**, and **stack**. Agent A's *cheaper instrument* and Agent B's *tighter deck* compound — the workcell ends up **cheaper AND tighter**, proven by the simulator.

### 🔬 Act 2 — the Diagnostician

The champion design is run and a break is injected (`silent_drop` / `wrong_id` / `lims_reject`). The Diagnostician follows each sample's identity and **localizes the break to the exact op/instrument** across **robots → LIMS → bioinformatics** — a structured diagnosis, not a stack trace.

---

### Architecture

```
 ┌──────────────────────────────────────────────────────────────────────┐
 │ ORCHESTRATOR  ·  Gemini 3.5 Flash  ·  control + all JSON parsing        │
 │                                        modes:  baseline ▕ composed      │
 └──────────┬─────────────────────────────────────────────┬──────────────┘
            │ dispatch {assay · champion p* · proposal}    │ promote
            ▼                                              │
 ┌────────────────────┐     ExperimentResult        ┌──────┴──────────────┐
 │ SWARM              │ ──── objective·feasible ───► │ BLACKBOARD          │
 │ 30 Managed Agents  │                              │ champion cell model │
 │ isolated sandboxes │                              │ p*  ·  event stream │
 │ propose→solve→     │                              └──────┬──────────────┘
 │ validate→repair    │                                     │ events
 └─────────┬──────────┘                                     ▼
           │ verify (un-gameable)                    ┌──────────────┐
           ▼                                          │ FACULTY VIZ  │
 ┌───────────────────────────────────────┐           │ baseline▕comp│
 │ cellforge  (hardware-free)             │           └──────────────┘
 │ catalog · solver · opentrons_simulate  │
 └───────────────────────────────────────┘
 ARTIFACT →  out/protocol.py  +  deck diagram  +  BOM  +  Diagnostician report
```

### The stack — load-bearing, not decorative

- **Google Managed Agents** — 30 isolated Linux sandboxes via the Interactions API (`Api-Revision: 2026-05-20`). No function-calling / structured-output / MCP inside — *that constraint is **why** the orchestrator exists.*
- **Gemini 3.5 Flash** — cheap proposers **and** the control plane that parses every agent's stdout and arbitrates the shared blackboard; a stronger model only for hard repairs.
- **cellforge** — a real, hardware-free Python package: catalog + solver + `opentrons_simulate`, the un-gameable verifier that grounds every design.

---

**The contribution:** the first true-concurrency characterization of an agent-design swarm, plus a composition fix that makes parallel design **compound** — on an un-gameable real-simulator verifier, emitting a runnable protocol.
