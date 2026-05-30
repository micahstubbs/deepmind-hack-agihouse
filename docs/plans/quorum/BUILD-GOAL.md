# Quorum — Build Goal

**Working name:** **Quorum** *(alts: Confluence · Colony · Syncytium)* — a swarm of AI design agents that reach a collective decision about the best lab-automation workcell, coordinating through one shared cell model. The swarm coordinates by *stigmergy* on the blackboard; promotion is the *quorum*.

> The hackathon build = **cellforge × AutoScientists**, converged. (The pure-AutoScientists/ProteinGym framing of the `00`–`07` docs is being re-pointed onto this.)

## The goal (one paragraph)

Quorum turns cellforge from one agent repairing a single lab-automation design to feasibility into a **swarm** of design agents — each a Google Managed Agent — that concurrently explores the space of *valid* heterogeneous workcells and converges on the best one (lowest BOM cost, highest throughput, smallest deck footprint), grounded the whole way by cellforge's real constraint solver and `opentrons_simulate` as an **un-gameable verifier**, and emitting a runnable Opentrons protocol. The swarm runs on AutoScientists' shared-state design — a champion cell model `p*`, an experiment log `ℒ`, a forum `ℱ`, per-team queues `Qₖ` — but closes the gap Harvard's own evaluation never exercised: under true concurrency, design improvements built on a champion that has since advanced get **stranded** or **clobber** one another, so adding agents stops paying off; Quorum adds a **rebase/compose** step so concurrent improvements *compound*, runs the many proposers on cheap **Gemini 3.5 Flash** while a stronger model only arbitrates hard repairs, and allocates exploration by principled value instead of fixed repair rules. The demo is **30 live Managed-Agent sandboxes designing in parallel**, split-screen *baseline-clobber* vs *composed-rebase* — the champion design's cost and throughput visibly improving on the composed side while the baseline strands work — then a second act where the **Diagnostician** reads the run's logs and localizes a deliberately injected break across robots → LIMS → bioinformatics. Because the verifier is a real simulator and not a scorable benchmark, there is nothing to game; the artifact is a protocol you could actually run; and the honest headline is **the first true-concurrency characterization of an agent-design swarm plus a composition fix that makes parallel design compound.**

## What's true vs. what's new (be honest in every doc)

- **cellforge gives us (real, working today):** the canonical cell-model IR (`model.py`); catalog + solver + `opentrons_simulate` grounding (the un-gameable verifier); the real Opentrons-protocol artifact; the Diagnostician (robots→LIMS→bioinformatics break localization). It runs **one** agent, propose→validate→repair, to **one feasible** design — it is **not** a metric optimizer today.
- **AutoScientists gives us:** the shared-state swarm (`p*`, `ℒ`, `ℱ`, `Qₖ`), the discovery cycle (discussion → critique-as-compute-gate → noise-aware promotion → stagnation→reorg), and the four fixes.
- **The convergence adds:** an optimization **objective** (cheapest/fastest/smallest among *valid* designs) + the **composition fix** (rebase concurrent design improvements onto the current champion so they compound) + **Flash** proposers + the live swarm demo. Don't overclaim cellforge "already optimizes" — it doesn't; we add that.

## The four fixes, mapped
1. **Prove the parallel thesis** — N concurrent design agents beat single-trajectory cellforge; composition makes it scale with workers.
2. **Principled allocation** — a bandit over design dimensions (instrument · assignment · layout · repair) replaces cellforge's fixed repair rules.
3. **Anti-gaming verification — FREE here** — the solver + `opentrons_simulate` are un-gameable arbiters; nothing to game.
4. **Cost-effectiveness** — cheap Gemini 3.5 Flash proposers; a strong model only for hard repairs/critique.
