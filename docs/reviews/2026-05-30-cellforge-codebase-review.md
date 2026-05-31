# Codebase Review — cellforge (and project state)

**Date:** 2026-05-30
**Reviewer:** Claude (codebase-review)
**Pinned to:** `HEAD = 155b668` (re-validated; repo is under **active concurrent modification** by
another session — see F10).
**Verdict:** **Strong core, fast-moving, with coordination + plan-alignment + a couple of
on-thesis correctness gaps.** 187 tests pass. The problems are *which project is the submission*,
*concurrent-session coordination / code quality*, an *untracked security concern*, and a
*misnamed/likely-wrong MCP dependency* (since removed).

---

## How to read this

Each finding has an **ID** (F1…), a **severity**, **evidence**, a **status** (re-checked at
`155b668`), and a **recommendation**. After this, I'll walk the findings with you interactively and
ask, per finding, whether to create Beads.

> ⚠️ **Moving target.** While I was reviewing, another session committed ~11 changes (built
> `nl_frontend`, `ParamSpec`/schemas, humanoid kind, continuous-flow microfluidics) and resolved
> several earlier findings. Statuses below reflect `155b668`, but treat anything code-level as
> "true a few minutes ago."

---

## What's in the repo (orientation)

- **`cellforge/`** — a vendor-neutral **lab-automation "cell" agent** (~1,500+ LOC). Canonical cell
  model (topology + capabilities + process DAG) → solve assignment + transport + deck layout →
  compile a **real Opentrons Protocol API v2** file → validate cheapest-first (structural → optional
  `opentrons_simulate`) → propose→validate→repair loop → mock robots→LIMS→bioinformatics run → a
  **Diagnostician** localizes an injected break to a layer.
- **`docs/plans/`** — **two plans describing different products** (F1).
- **`docs/security-audit.md`** — Codex audit of the removed `Opetron MCP` pointer (verdict: CONCERNS).
- **`.beads/`** — vertical-slice epic done; next-phase epic `ahf` + a few P2/P3 open.
- **`tests/`** — **187 passing** (~1.4s).

---

## Findings

### F1 — Plan vs. implementation divergence (**HIGH**) — *status: OPEN*
`docs/plans/converged-build-plan.md` (titled "Converged Build Plan") says build **"Mechanism Atlas"**
— a Track-3 gene/variant→mechanism **Next.js** app (CFTR/F508del). The actual code is 100%
**cellforge** (lab automation), matching `docs/plans/2026-05-30-lab-automation-cell-agent-design.md`.
"Mechanism Atlas" has no code. The repo currently tells two different stories.
**Recommendation:** Confirm the submission. If cellforge, mark converged-build-plan **superseded**
(header note + link to the cellforge design doc).

### F2 — Default `pytest` was RED — *status: RESOLVED by concurrent session* ✅
Earlier, a bare `pytest` failed at collection (`test_nl_frontend.py`, `test_schemas.py` imported
unbuilt modules). The other session has since built `cellforge/nl_frontend.py` and
`ParamSpec`/`CapabilitySchema`. **Now: 187 passed.** No bead needed — noting so the history is clear.

### F3 — Concurrent uncommitted/unpushed work → collision risk (**HIGH**) — *status: ACTIVE*
At `155b668` the working tree has modified `cellforge/catalog.py` and untracked
`tests/test_humanoid.py`, and **local is 11 commits ahead of `origin/master`** (unpushed). This is a
live second session mid-stream. Any commit/push I make risks clobbering or prematurely publishing
their work. (I deliberately committed **only** this review doc and touched nothing else.)
**Recommendation:** Coordinate via agent-mail before pushing; let the owning session land + push.
This is also why I did **not** auto-push the 11 commits as part of the "pull/merge/push" request.

### F4 — Security-audit "CONCERNS" verdict is untracked (**MEDIUM**) — *status: OPEN*
`docs/security-audit.md` returned **CONCERNS FOUND** for the now-removed `Opetron MCP` pointer: it resolved to
`github.com/operaton/operaton-mcp` — an **Operaton BPMN/DMN workflow engine**, not Opentrons; it
exposes **mutating tools by default**, ships **current high/moderate transitive vulns**, and
defaults to an **unrestricted guard mode**. No bead tracks remediation; the open issue `s4o` is about
CRISPR examples, not this.
**Recommendation:** File an issue: (a) confirm this MCP is the intended dependency (see F5); (b) if
kept — pin it, set a restrictive guard mode, run a dependency audit before use.

### F5 — `Opetron MCP` pointer is misnamed / likely wrong dependency (**MEDIUM**) — *status: RESOLVED*
The committed file was literally named **`Opetron MCP`** and contained one line:
`https://github.com/operaton/operaton-mcp.git`. The project targets **Opentrons** lab robots, but
this points to **Operaton** (a Camunda-fork **workflow engine**) — a classic wrong-link/copy-paste
signal.
**Resolution:** Removed the ambiguous pointer. If BPMN/DMN workflow orchestration becomes intentional
later, add an explicitly named Operaton reference with rationale; if Opentrons integration is meant,
add a correct Opentrons-specific dependency or issue instead.

### F6 — Diagnostician cell-failure attribution — *status: PARTIALLY FIXED, now messy* (**LOW→MED**)
Originally `cell_ok` was a global flag (any op error ⇒ all samples "cell failed"). The concurrent
session changed it to per-sample (`tr.cell_ok = not _op_failed_for_sample(events, tr.sample_id)`) —
**good** — but left dead/contradictory code around it (see F10). The behavior is improved; the code
needs cleanup.
**Recommendation:** Roll into F10 (clean the dead lines, keep the per-sample logic + add a test).

### F7 — Opentrons compiler silently falls back to the largest pipette (**MEDIUM**) — *status: OPEN*
`compilers/opentrons.py::_pick_pipette` still returns `candidates[-1]` (largest pipette) when no
pipette's range fits, with **no diagnostic**. This is exactly the **silent-failure** the project's
design rails against — an out-of-range volume compiles to a plausible-but-wrong protocol.
**Recommendation:** Emit a `Diagnostic` (e.g. `NO_PIPETTE_FOR_VOLUME`) when nothing fits; let the
repair loop add a pipette instead of papering over it.

### F8 — Deck diagram hardcodes the OT-2 grid (**LOW**) — *status: OPEN*
`artifacts.py::_OT2_GRID = [[10,11,12],...]` renders every liquid handler on a 3×4 OT-2 layout. A
Flex (12) or Hamilton STAR (30) deck renders incorrectly. Latent until vendor #2 is demoed.
**Recommendation:** Derive the grid from instrument slot metadata, or guard to OT-2 and print a
neutral list for others.

### F9 — Solver assignment is first-fit (**LOW**) — *status: see note*
`solver.py::_find_instrument` takes the first capable instrument (no cost/throughput/deadlock
awareness). The `bqd` "constraint-solver upgrade" bead is now **closed**, but the solver still looks
first-fit — so either `bqd` was scoped narrower than its title or this remains.
**Recommendation:** Verify what `bqd` actually delivered; reopen/lightweight-track if the optimal
solver wasn't built.

### F10 — Concurrent commits are introducing dead/low-quality code (**MEDIUM**) — *status: NEW*
The diagnostician now contains clear cruft, e.g.:
```python
cell_failed = {tr.sample_id for tr in []}   # always empty
cell_failed = None
cell_failed = None
tr.cell_ok = tr.cell_ok and True            # no-op
tr.cell_ok = True if tr.cell_ok else False  # no-op
cell_failed = None
```
These are harmless to behavior but are noise that will accrete. With a second session committing
fast (11 unpushed commits), quality drift + merge risk compound.
**Recommendation:** A cleanup pass + a lightweight "no dead code / run a linter (ruff) in CI" guard,
and tighter session coordination.

---

## What's genuinely good (keep doing this)

- **Clean IR-as-source-of-truth architecture** — `model.py` is the contract; vendor SDKs are compile
  targets. Docstrings tie each module to a design-doc section.
- **Structured `Diagnostic`s, not stack traces** — routable by failure class; a strong consistent spine.
- **Cheapest-layer-first validation** with an *optional* real `opentrons_simulate` backend.
- **Deterministic propose→validate→repair loop** — reproducible; stops honestly when no rule fires.
- **Real, runnable Opentrons protocol emission** — API-v2 source the simulator accepts.
- **187 passing tests (~1.4s)** with fixtures; strong TDD cadence on the next-phase modules.

---

## Test status (measured at `155b668`)

| Invocation | Result |
|---|---|
| `pytest` (default) | **187 passed** in ~1.4s |
| Working tree | `catalog.py` modified, `tests/test_humanoid.py` untracked (F3) |
| Branch | **11 commits ahead of origin/master**, unpushed (F3) |

---

## Suggested triage order

1. **F3** (coordinate concurrent work / decide on the 11 unpushed commits) — blocks a clean shared state *now*.
2. **F1** (plan alignment) — agree on the submission.
3. **F4 + F5** (the MCP: right dependency? then secure it).
4. **F7** (silent pipette fallback — on-thesis correctness) and **F10** (dead-code cleanup + lint guard).
5. **F6** (fold into F10), **F8** (before vendor-#2 demo), **F9** (verify `bqd` scope).

---

## Next step

I'll walk these with you interactively and, per finding, ask whether to create a Bead (its own issue,
or under epic `s66` cellforge / `ahf` next-phase).
