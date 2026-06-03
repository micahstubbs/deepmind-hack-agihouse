# Lessons

## 2026-05-30T15:05 - Verify installed MCP package behavior, not just source

**Problem**: The published `operaton-mcp@1.1.0` package installed successfully, but its runtime behavior differed from the audited GitHub source: `OPERATON_GUARD=read-only` did not filter mutating tools from `tools/list`.

**Root Cause**: The npm package was stale relative to the GitHub repository. The built `dist/` in the published package lacked the guard module and guard-aware generated tool registry present in the audited source.

**Lesson**: For MCP servers and other generated-tool packages, auditing source is not enough. Verify the exact installed artifact, especially generated `dist/` files and runtime behavior for safety controls.

**Solution**: Rebuilt the audited GitHub checkout after installing dev dependencies, packed it with `npm pack`, installed the tarball globally, and verified the durable install was not a `/tmp` symlink. Then confirmed `OPERATON_GUARD=read-only` reduced `tools/list` to read-only tools and blocked mutating tool names from the advertised tool surface.

**Prevention**: When installing a security-sensitive tool from npm, compare the installed package behavior against the audited source. If installing from a source checkout that has a `prepare` script, run `npm ci` first so dev-time build tools such as `tsx` are available before packing or global installation.

## 2026-05-30T15:12 - Stdio MCP servers do not own the integration port

**Problem**: The user asked to run `operaton-mcp` with an available port from the port registry, but `operaton-mcp` itself uses MCP stdio transport and does not listen on a TCP port.

**Root Cause**: The port belonged to the target Operaton REST endpoint that the MCP server connects to, not to the MCP server process. Treating every server as a TCP listener would have allocated the wrong resource.

**Lesson**: Before allocating a port for an MCP integration, identify the transport boundary. Stdio MCP servers need a port only for their upstream/downstream HTTP service, mock backend, or bridge, not for the MCP process itself.

**Solution**: Used the port registry to allocate TCP port `20000` for a local mock Operaton REST service, started the mock at `http://127.0.0.1:20000/engine-rest`, and ran `operaton-mcp` over stdio with `OPERATON_BASE_URL` pointing at that mock. Verified MCP initialize, read-only `tools/list`, and a successful `processDefinition_count` call returning `{ "count": 0 }`.

**Prevention**: For future MCP runs, explicitly state whether the allocated port is for the MCP listener, an HTTP bridge, or the backend service the MCP server targets. Register the actual listening service name in the port registry.

## 2026-05-30T18:20 - Science Skills GA library: runnable scripts + the empty-User-Agent 403

**Problem**: Wiring `google-deepmind/science-skills` into cellforge. Two non-obvious failures wasted the first run: (1) `uniprot_tools.py get <acc>` rejected `-o file` ("unrecognized arguments") — it writes the entry to **stdout**, not a file; (2) `fetch_structure.py <acc>` returned **HTTP 403 Forbidden** from `alphafold.ebi.ac.uk`.

**Root Cause**: (1) The UniProt `get` subcommand has no output flag (unlike `search`/`stream`); only some subcommands take `--output`. (2) The GA scripts send an **empty `User-Agent`** unless `SCIENCE_SKILLS_USER_AGENT` is set, and EBI/AlphaFold reject empty UAs with a 403 (the error body even hints at the fix).

**Lesson**: The GA "Science Skills" are not just markdown — each skill dir ships runnable `scripts/*.py` invoked with `uv run scripts/X.py` **from inside the skill dir** (so `uv` resolves that skill's `pyproject`). Per-script CLIs differ; do not assume a uniform `-o`. Always export `SCIENCE_SKILLS_USER_AGENT="<name>/<ver> (<contact>)"` before running any of them, or EBI-hosted endpoints (UniProt, InterPro, AlphaFold) 403.

**Solution**: Set `SCIENCE_SKILLS_USER_AGENT` in the subprocess env; redirected UniProt `get` stdout to the raw file; kept `--output` for InterPro/PDB/Europe PMC. Smoke-tested ONE live call (UniProt P04637) before the 5-skill fan-out — which is exactly what surfaced both bugs cheaply. Distilled outputs to a committed `assay_context.json`; gitignored the 1.5 MB raw UniProt JSON (regenerable).

**Prevention**: For any new science-skill, first `grep -nE "add_argument|add_parser" scripts/*.py` to learn its real CLI, and run a single-accession probe under the UA env var before recording fixtures.

## 2026-05-30T18:25 - Prove an optional enrichment layer is inert with an invariant test

**Problem**: Adding Science-Skills biology enrichment to cellforge risked corrupting the project's core honesty thesis ("`opentrons_simulate` is the only verifier; databases never influence the design").

**Root Cause**: A comment saying "this layer is non-load-bearing" is not enforcement — future edits could quietly let the enrichment leak into the solver/objective/compile path.

**Lesson**: When you bolt an optional/decorative layer onto a system whose value depends on an un-gameable core, encode the boundary as a **test of the invariant**, not a convention. Here: attaching an `AssayContext` to the `AssaySpec` must produce a **byte-identical compiled Process** (`_op_signature(plain) == _op_signature(enriched)`). This is the design-side analogue of the "property test over symptom test" rule.

**Solution**: `tests/test_science_skills.py` builds the same spec with and without context and asserts identical op signatures, plus degrade-to-`None` tests for missing/malformed fixtures. The enrichment field on `AssaySpec` is typed `context: object | None` and ignored by `build_process`.

**Prevention**: Any new optional layer (narration, telemetry, enrichment) over a verifier-grounded core ships with an invariant test proving the core path is unchanged when the layer is present vs. absent.

## 2026-05-30T18:15 - Gemini Live native-audio rejects TEXT-only WebSocket sessions

**Problem**: A Gemini Live API WebSocket probe initially opened the socket but closed before setup completed, which could be mistaken for a successful connectivity test if the harness only checks `onopen`.

**Root Cause**: The current native-audio Live model (`gemini-2.5-flash-native-audio-preview-12-2025`) rejects `responseModalities: ["TEXT"]` with close code 1007. A real pass required `responseModalities: ["AUDIO"]`, waiting for `setupComplete`, sending a client turn, receiving streamed audio bytes, receiving `turnComplete`, and closing cleanly.

**Lesson**: For stateful AI APIs, transport-level connection success is not API success. A Live API harness must assert protocol milestones and payload evidence, not just WebSocket open/close behavior.

**Solution**: Updated the harness to treat Live as successful only when it observes `setupComplete`, receives server messages with nonzero PCM audio bytes, observes `turnComplete`, and closes with code 1000. The successful run streamed 90,240 bytes of PCM audio and returned token usage metadata.

**Prevention**: When adding Live/streaming API probes, log close codes and reasons during debugging, then encode the required protocol milestones as pass criteria in the reusable harness.

## 2026-05-31T02:23 - A "free" parameter coupled to an instrument fork is a coherence trap

**Problem**: The M-102 ELISA fixture encoded the antigen-coat incubation as `60 min @ 4 °C`. It validated, ran end-to-end, and passed every existing test — but it is biologically incoherent: a 4 °C coat needs a 16–24 h hold, not 60 minutes.

**Root Cause**: SOP M-102.3 §6.2.7 forks the coat into two mutually exclusive paths that require *different instruments* — warm (1 h @ 37 °C, shaker-incubator) or cold (16–24 h @ 4–8 °C, cold storage). The encoder treated `duration_min` and `temp_c` as independent free parameters and picked one from each path. The deeper cause: the cell had no policy for *which incubator it owns*, and the duration is a property of that choice, not a free knob. The user named the smell exactly — "it doesn't know which incubator to choose."

**Lesson**: When a source spec offers a fork that is tied to a hardware/resource choice, parameters that look independent are actually coupled. Encoding them as free fields lets a structurally-valid-but-physically-impossible combination slip through. Resolve the instrument choice *first* (here: a single ThermoFisher shaker-incubator → warm path only), then the dependent parameters fall out — and pin the coupling as an invariant.

**Code Issue**:
```
// Before (incoherent: cold temp, warm duration)
{ "id": "incubate_coat", "duration_min": 60, "temp_c": 4 }
// After (warm path, one incubator runs every bind)
{ "id": "incubate_coat", "duration_min": 60, "temp_c": 37 }
```

**Solution**: Added `thermofisher_incubator()` (Cytomat 2C450-Shaker) as the default incubator, switched the coat to the 37 °C warm path, and added two regression tests: the default incubator must be ThermoFisher, and **no `incubate` step may pair a cold temperature (≤15 °C) with a short hold (<600 min)** — a property test over the coherence invariant, not the one symptom.

**Prevention**: When modeling a spec with instrument-dependent forks, make the instrument choice explicit and singular before filling dependent parameters, and write a coherence-invariant test (the valid *combinations*, not just per-field ranges) so an incoherent pairing fails CI even if each field is individually in-range.

## 2026-06-03T00:00 - Deleting an HTML element orphans references that point at its id

**Problem**: When removing the "Ready for a static launch." `<h2 id="deploy-title">` from `site/index.html`, the enclosing `<section ... aria-labelledby="deploy-title">` was left pointing at an id that no longer existed — a silent accessibility regression that no test or build step would catch.

**Root Cause**: `aria-labelledby` (like `aria-describedby`, `<label for>`, and `href="#id"`) is a cross-element reference by id. Removing the referenced element does not remove or error the reference; the relationship just goes dangling and assistive tech falls back to nothing.

**Lesson**: Before deleting an element, grep the file for its `id` value. Any `aria-labelledby`/`aria-describedby`/`for`/`href="#…"` that names that id must be repaired in the same edit, not left orphaned.

**Code Issue**:
```html
<!-- Before: section labelled by the heading -->
<section aria-labelledby="deploy-title">
  <h2 id="deploy-title">Ready for a static launch.</h2>
</section>

<!-- After deleting the heading WITHOUT fixing the ref (broken) -->
<section aria-labelledby="deploy-title"> <!-- points at nothing -->

<!-- Correct: collapse to a self-contained label -->
<section aria-label="labspine.ai">
```

**Solution**: Switched the section to `aria-label="labspine.ai"` so it carries its own accessible name instead of referencing a deleted node.

**Prevention**: When removing markup, search the surrounding file for the element's `id` first (`grep id-value file`) and resolve every inbound reference in the same change.
