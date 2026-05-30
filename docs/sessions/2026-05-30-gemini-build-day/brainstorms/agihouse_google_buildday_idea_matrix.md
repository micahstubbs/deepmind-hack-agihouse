# AGI House / Google DeepMind Build Day — Idea Matrix + Winners

This memo builds a **large idea pool across all three tracks**, scores them, and then narrows to the **top 3 winners per track**.

I treated your word **“demobility” as “demoability”**.

## How to read the scores

Each idea is scored from **1.0–5.0** on:

- **Buildability** — can this realistically ship in a fast build-day / hackathon window?
- **Demoability** — can this land hard in a 60–120 second live demo?
- **Novelty** — will it feel non-obvious in the room?
- **Usefulness** — does it solve a real workflow rather than just showing model capability?

### Weighted score

`Weighted = 0.30 * Buildability + 0.30 * Demoability + 0.15 * Novelty + 0.25 * Usefulness`

The weighting is intentionally hackathon-biased:
- **Buildability and demoability dominate**
- **Usefulness matters more than novelty**
- **Novelty still counts, but it does not rescue a fragile build**

## My strategic take

- **Track 1** is the deepest surface for raw build speed, but likely the most crowded.
- **Track 2** has high visual upside, but some of the most exciting Omni-dependent ideas still need API-access certainty.
- **Track 3** is the best asymmetry. It is likely less crowded, and Science Skills make it possible to build something that feels much more defensible than a generic “research assistant.”

If I were maximizing **probability-adjusted upside**, I would bias toward **Track 3**.

## Platform realities that should shape the build

- **Gemini 3.5 Flash is GA and tuned for agentic/coding work.** It supports 1M context, 65k output, and is the main production-ready model for agentic execution and coding.
- **Managed Agents / Antigravity are powerful, but still preview.** The Antigravity agent can execute code, manage files in a Linux sandbox, browse/search the web, and accept text + image inputs. Files persist across interactions if you reuse the environment.
- **Antigravity agent limitations matter.** As documented right now, structured outputs are not supported; `function_calling`, `mcp`, `file_search`, `google_maps`, and `computer_use` are not yet supported; only text and image are supported as multimodal input.
- **The Interactions API is the right surface for new agentic builds, but it is Beta and changing.** It supports server-side history, typed execution steps, background processing for some agents, and new capabilities first. The May 2026 migration guide says the legacy schema is removed on June 8, 2026, so pin an API revision.
- **Live API sessions have real limits.** Without compression, audio-only sessions are limited to 15 minutes and audio+video sessions to 2 minutes, so track-2 demos should be short and tightly scripted unless you explicitly handle session extension.
- **Gemini Omni Flash is real, but public API rollout is still lagging the announcement.** Google says Omni Flash is available in Gemini app / Flow / YouTube Shorts now, with developer and enterprise API access rolling out in the coming weeks. So any track-2 idea that depends on Omni should have a graceful fallback.
- **Nano Banana / Gemini 3 image models are ready today.** Gemini 3.1 Flash Image supports fast generation/editing, grounding with Google Search and Image Search, up to 14 reference images, and new aspect ratios. That makes Nano Banana the safe backbone for creator-tool demos.
- **Science Skills are one of the biggest asymmetries in the room.** Google says Science Skills are available on GitHub and directly in Antigravity, spanning genomics, structural biology, cheminformatics, literature search, and more, integrating 30+ databases/tools. Some skills like AlphaGenome and OpenAlex require API keys, while others like ClinVar can still work without one (with lower rate limits).

## Track 1 — Agentic Coding and Builder Tools

| Rank | Idea | Build | Demo | Novel | Useful | Weighted | Crowd | Risk | One-line concept |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Shiproom | 4.5 | 5.0 | 4.0 | 5.0 | 4.700 | High | Low-Med | Turn a product request + screenshot + repo into acceptance criteria, code patch, tests, and a PR summary. |
| 2 | Agent Bootstrapper | 4.5 | 4.0 | 4.5 | 4.5 | 4.350 | Medium | Low | Upload SOPs/docs/tool notes and auto-generate AGENTS.md, SKILL.md files, plus an eval harness for a managed agent. |
| 3 | Incident Commander | 4.0 | 4.5 | 3.5 | 5.0 | 4.325 | Medium-High | Low-Med | Logs, traces, and stack traces go in; reproduced bug, root-cause tree, patch, and rollback plan come out. |
| 4 | UI Surgeon | 4.0 | 5.0 | 3.5 | 4.0 | 4.225 | High | Med | Give it a screenshot and repo and it upgrades the frontend to a premium UI without breaking app logic. |
| 5 | Repo Red Team | 4.0 | 4.0 | 3.0 | 5.0 | 4.100 | Medium-High | Low-Med | A multi-agent security, performance, and accessibility reviewer that opens issues and optional auto-fixes. |
| 6 | EvalForge | 4.5 | 3.5 | 3.5 | 4.5 | 4.050 | Medium | Low | Convert support tickets and bug reports into reproducible regression tests and an eval suite. |
| 7 | Migration Pilot | 4.0 | 4.0 | 3.0 | 4.5 | 3.975 | High | Low-Med | Automate framework, API, or library migrations with checkpointed tests and human-readable change logs. |
| 8 | Change Archaeologist | 3.5 | 4.0 | 4.0 | 4.0 | 3.850 | Medium | Med | Ask why a codebase behaves this way and get a change graph, blast-radius report, and recommended safe edits. |

## Track 2 — Multimodal Agents and Creator Tools

| Rank | Idea | Build | Demo | Novel | Useful | Weighted | Crowd | Risk | One-line concept |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Accessibility Lens | 4.0 | 4.5 | 4.5 | 5.0 | 4.475 | Low-Medium | Low-Med | Live camera + voice assistant that describes scenes or UIs, simplifies clutter, reads critical text, and creates guided next actions. |
| 2 | Live Creative Director | 4.0 | 5.0 | 4.0 | 4.5 | 4.425 | Medium | Low-Med | A real-time camera/mic coach for framing, lighting, pacing, hooks, and performance, with generated reference frames. |
| 3 | Brief-to-Campaign Studio | 3.5 | 5.0 | 4.0 | 5.0 | 4.400 | Medium | Med-High | Start from a brief and a few product assets, then generate moodboards, storyboards, hero stills, copy, and optional video variants. |
| 4 | Showroom Configurator | 4.0 | 4.5 | 4.0 | 4.5 | 4.275 | Medium | Low-Med | Point the camera at a room or product, ask for style/material changes, and get photoreal variants instantly. |
| 5 | Live Ad Critic | 4.0 | 4.0 | 3.5 | 4.0 | 3.925 | Medium | Low-Med | Analyze an ad draft or recording live, score the hook, pacing, visual clarity, and CTA, then generate improved variants. |
| 6 | Creator Toolsmith | 3.5 | 4.0 | 4.5 | 4.0 | 3.925 | Medium | Med | Use natural language to generate small bespoke creator tools or presets for a particular workflow. |
| 7 | Character Consistency Reel Maker | 3.0 | 4.5 | 4.0 | 4.0 | 3.850 | Medium | High | Maintain character identity, wardrobe, and tone across a sequence of short scenes for creators or brands. |
| 8 | Podcast-to-Launch Kit | 3.5 | 4.0 | 3.0 | 4.5 | 3.825 | High | Med | Turn a long-form audio/video file into clips, titles, thumbnails, captions, episode art, and social posts. |

## Track 3 — AI for Science

| Rank | Idea | Build | Demo | Novel | Useful | Weighted | Crowd | Risk | One-line concept |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Variant Council | 4.0 | 4.5 | 4.5 | 5.0 | 4.475 | Low | Low-Med | Given a gene or variant, assemble a research dossier across ClinVar, UniProt, AFDB, and papers, then propose mechanism + next experiments. |
| 2 | Protein Impact Navigator | 4.0 | 5.0 | 4.0 | 4.5 | 4.425 | Low | Low-Med | Map a mutation onto structure, domain, and function, then explain likely impact with a visual residue-level narrative. |
| 3 | Target Scout | 3.5 | 4.0 | 4.5 | 5.0 | 4.175 | Low | Med | Start from a disease or phenotype and rank candidate biological targets with mechanistic and literature evidence. |
| 4 | Paper-to-Hypothesis Lab | 3.5 | 4.0 | 4.5 | 4.5 | 4.050 | Low-Medium | Med | Feed in a paper set and get ranked hypotheses, evidence gaps, and the next few decisive experiments. |
| 5 | Reviewer 2 for Biology | 4.0 | 3.5 | 4.0 | 4.5 | 3.975 | Low-Medium | Low-Med | Check a biotech manuscript, deck, or claim set against databases and literature, then flag overclaims, missing controls, and citation gaps. |
| 6 | Drug Repurposing Scout | 3.0 | 4.0 | 4.5 | 4.5 | 3.900 | Low | High | Connect disease pathways to candidate repurposing molecules, supporting evidence, and open mechanistic questions. |
| 7 | Lab Notebook Synthesizer | 4.0 | 3.5 | 3.5 | 4.5 | 3.900 | Low-Medium | Low-Med | Combine experiment notes, protocols, and papers into a concise next-experiment plan with rationale. |
| 8 | Assay Designer | 3.5 | 3.5 | 4.0 | 4.0 | 3.700 | Low | Med | For a target or variant, propose assays, controls, readouts, and success criteria using grounded scientific context. |

# Top 3 winners per track — actionable briefs
## Track 1 — Agentic Coding and Builder Tools
### 1. Shiproom — weighted 4.700

**One-line concept:** Turn a product request + screenshot + repo into acceptance criteria, code patch, tests, and a PR summary.

**Why this is in the top 3:** Best full-stack wow demo; leans on screenshot input, sandboxed code execution, file persistence, and web access.

**Why it wins**
- It compresses product, design, engineering, and QA into one visibly legible flow.
- It uses the new stack in a way judges immediately understand: screenshot input, sandboxed code execution, multi-step reasoning, persistent files, and typed interaction steps.
- It creates three hard proof artifacts: before/after screenshots, passing tests, and a PR summary / patch file.

**60-second demo**
1. Start with a mediocre or broken app.
2. Upload a screenshot and say: “Make onboarding feel premium and fix the broken coupon state.”
3. Show the agent writing `spec.md`, patching the repo, running tests, and generating a PR summary.
4. End on side-by-side screenshots and green checks.

**MVP scope**
- Input: repo URL or local repo, one screenshot, one goal.
- Pipeline: `spec -> patch -> test -> screenshot compare -> PR summary`.
- Output: patch diff, new screenshot, test results, PR text.

**Build order**
- First: repo mount/clone + patching + test run.
- Second: screenshot ingestion and screenshot comparison.
- Third: polished control-room UI with task timeline.

**Kill complexity**
- Do **not** build full GitHub auth or actual PR creation first.
- Do **not** rely on structured outputs or function calling inside Antigravity; write artifacts to files in the sandbox instead.
- Keep the demo to one frontend change and one logic fix.

### 2. Agent Bootstrapper — weighted 4.350

**One-line concept:** Upload SOPs/docs/tool notes and auto-generate AGENTS.md, SKILL.md files, plus an eval harness for a managed agent.

**Why this is in the top 3:** Very platform-native because Managed Agents explicitly use AGENTS.md and SKILL.md.

**Why it wins**
- It is unusually aligned with Google’s own new platform primitives: `AGENTS.md`, `SKILL.md`, and managed-agent customization.
- It solves a very real pain: most companies do not know how to turn messy docs into a usable agent config.
- It is less crowded than generic migration or debugging agents.

**60-second demo**
1. Drop in a few SOPs, team docs, and tool notes.
2. Generate a working agent package with `AGENTS.md`, one or two `SKILL.md` files, and a tiny eval suite.
3. Run one prompt against the generated agent and show it succeed.

**MVP scope**
- Input: docs, SOPs, API/tool descriptions.
- Pipeline: classify doc intent, derive skills, write markdown files, generate eval prompts.
- Output: downloadable agent folder + preview + test run.

**Build order**
- First: document parser and skill extractor.
- Second: file writer for `AGENTS.md` and `SKILL.md`.
- Third: eval harness and interactive preview.

**Kill complexity**
- Do **not** attempt deep enterprise tool integration on day one.
- Keep the first generated agent narrow: support, onboarding, or triage.
- Use simple heuristics plus model synthesis rather than a giant ontology.

### 3. Incident Commander — weighted 4.325

**One-line concept:** Logs, traces, and stack traces go in; reproduced bug, root-cause tree, patch, and rollback plan come out.

**Why this is in the top 3:** Extremely legible business value; good if you can show a clean fail→fix→pass sequence.

**Why it wins**
- It has obvious enterprise value and a clean fail-to-fix narrative.
- The Antigravity sandbox is perfect for reproducing issues, running tests, and drafting patches.
- It is credible even with a smaller MVP.

**60-second demo**
1. Paste a stack trace or failing logs.
2. Show the agent reproducing the problem locally in the sandbox.
3. Produce a root-cause timeline, a patch, and a rollback plan.
4. Re-run the test and show pass.

**MVP scope**
- Input: logs / trace / stack trace + repo.
- Pipeline: detect likely failing area, reproduce, explain, patch, retest.
- Output: incident brief, failing test, patch file, final result.

**Build order**
- First: log parsing and repo reproduction loop.
- Second: root-cause explanation and patch proposal.
- Third: simple incident dashboard.

**Kill complexity**
- Keep the bug deterministic.
- Skip production observability integrations.
- Use one clean incident example instead of trying to handle every failure mode.

## Track 2 — Multimodal Agents and Creator Tools
### 1. Accessibility Lens — weighted 4.475

**One-line concept:** Live camera + voice assistant that describes scenes or UIs, simplifies clutter, reads critical text, and creates guided next actions.

**Why this is in the top 3:** Explicitly fits the track's accessibility angle and gives a powerful live demo with real human utility.

**Why it wins**
- It is emotionally resonant, practically useful, and explicitly within the track’s example space.
- It showcases Live API in a way a room can feel instantly.
- It is less likely to look like yet another “AI content app.”

**60-second demo**
1. Point the camera at a cluttered scene, street sign, or confusing interface.
2. Ask: “What matters here? Read the important text. What should I do next?”
3. Show concise voice guidance plus a generated simplified card or large-type summary.

**MVP scope**
- Input: live audio/video stream.
- Pipeline: scene analysis -> priority extraction -> spoken guidance -> simplified visual card.
- Output: voice guidance, key text, action list, optional generated simplification image.

**Build order**
- First: live camera/mic loop and voice response.
- Second: key-text extraction and concise action guidance.
- Third: Nano Banana-generated simplification cards.

**Kill complexity**
- Keep the live segment under two minutes unless you implement compression/extension.
- Start with one scenario: signage, grocery shelf, or confusing UI.
- Avoid overpromising full navigation or medical reliability.

### 2. Live Creative Director — weighted 4.425

**One-line concept:** A real-time camera/mic coach for framing, lighting, pacing, hooks, and performance, with generated reference frames.

**Why this is in the top 3:** Very demoable: point a camera at yourself or a product, get instant direction, then generate better shot references.

**Why it wins**
- It is one of the most demoable ways to show multimodal understanding + generation in a single loop.
- The user can feel the system improving something in real time.
- It stays useful even if Omni access is not fully exposed, because Nano Banana still covers generated reference frames well.

**60-second demo**
1. Open camera on a product shot or selfie-video setup.
2. Ask: “How do I make this feel more premium and scroll-stopping?”
3. The agent critiques framing, lighting, pacing, and hook.
4. Generate two or three improved reference frames / storyboard shots.

**MVP scope**
- Input: live camera/mic + optional brand brief.
- Pipeline: analyze shot -> give direction -> generate better reference shots -> optionally rewrite hook/CTA.
- Output: spoken advice, shot checklist, generated references, script tweaks.

**Build order**
- First: live feedback loop.
- Second: reference-frame generation.
- Third: session memory for iterative refinement.

**Kill complexity**
- Don’t attempt full nonlinear video editing first.
- Keep the first use case narrow: product demo, founder intro, or UGC ad.
- If Omni access exists, add a single clip-generation step at the end rather than making it core.

### 3. Brief-to-Campaign Studio — weighted 4.400

**One-line concept:** Start from a brief and a few product assets, then generate moodboards, storyboards, hero stills, copy, and optional video variants.

**Why this is in the top 3:** This becomes much stronger if Omni API access is granted in-room; without it, fall back to stills + storyboard + voiceover.

**Why it wins**
- It has very high perceived value: one brief becomes a small campaign system.
- It can show text, image, voice, and optional video outputs in a single narrative.
- It feels like a real creator tool, not a toy.

**60-second demo**
1. Upload a brief and 2–5 product images.
2. Generate three campaign directions.
3. Pick one and output hero stills, headline options, a 6-shot storyboard, and optional video snippet / shot plan.

**MVP scope**
- Input: brief + assets + brand tone.
- Pipeline: strategy directions -> visual generation -> copy -> storyboard -> optional motion layer.
- Output: moodboard, hero images, copy, storyboard, downloadable pack.

**Build order**
- First: brief parser and direction generator.
- Second: Nano Banana still generation and copy.
- Third: optional Omni layer if direct access is confirmed.

**Kill complexity**
- Design for graceful degradation: stills + storyboard + voiceover script should already feel complete.
- Do **not** make the whole product depend on Omni video generation.
- Keep the first domain narrow: one product, one channel, one ad format.

## Track 3 — AI for Science
### 1. Variant Council — weighted 4.475

**One-line concept:** Given a gene or variant, assemble a research dossier across ClinVar, UniProt, AFDB, and papers, then propose mechanism + next experiments.

**Why this is in the top 3:** Excellent crowd-adjusted bet because it uses Science Skills deeply but still tells a simple story.

**Why it wins**
- It exploits the newest and least crowded surface: Science Skills + grounded life-science databases.
- It tells a simple story that even non-biologists can follow: “Here is a variant; what does the evidence say and what should researchers test next?”
- It can be made visually rich with structure/domain views and evidence tables.

**60-second demo**
1. Enter a known gene + variant (for example a famous pathogenic or well-studied mutation).
2. Show the agent collecting evidence across ClinVar, UniProt, AFDB, and literature.
3. Produce a one-screen dossier: evidence table, likely functional impact, mechanism hypothesis, and next experiments.

**MVP scope**
- Input: gene / protein / variant.
- Pipeline: database retrieval -> evidence normalization -> mechanism summary -> next-experiment proposal.
- Output: research-only report, evidence cards, structure/domain notes, experiment suggestions.

**Build order**
- First: evidence retrieval and normalization.
- Second: single-page dossier UI.
- Third: structure or domain visualization.

**Kill complexity**
- Start with a **single variant**, not full patient files or large VCFs.
- Avoid clinical diagnosis claims; frame everything as research support.
- Prefer skills that work with no extra key or only optional keys for the first version.

### 2. Protein Impact Navigator — weighted 4.425

**One-line concept:** Map a mutation onto structure, domain, and function, then explain likely impact with a visual residue-level narrative.

**Why this is in the top 3:** Probably the most visual science demo; easier to understand than a general 'research assistant'.

**Why it wins**
- It is probably the easiest science idea for judges to understand on first glance.
- It gives a strong visual: a mutation placed into protein context, with a direct explanation of why it matters.
- It uses Science Skills deeply while staying narrow enough to build fast.

**60-second demo**
1. Enter a protein and residue substitution.
2. Show domain context, nearby residues, structural or functional region, and known evidence.
3. End with a crisp impact narrative and suggested validation path.

**MVP scope**
- Input: protein + mutation.
- Pipeline: structure/domain lookup -> annotation -> explanation -> validation suggestions.
- Output: structure view or annotated image, residue notes, concise report.

**Build order**
- First: mutation lookup + evidence summary.
- Second: static structure/domain visualization.
- Third: richer 3D interactivity if time allows.

**Kill complexity**
- Prefer static or lightweight interactive views over a huge 3D app.
- Use one famous protein/variant pair for the demo.
- Keep the explanation short and grounded to visible evidence.

### 3. Target Scout — weighted 4.175

**One-line concept:** Start from a disease or phenotype and rank candidate biological targets with mechanistic and literature evidence.

**Why this is in the top 3:** Biotech-relevant and commercially legible, but requires a tighter evidence and ranking story.

**Why it wins**
- It points toward a real biotech workflow: target discovery and triage.
- It is low-crowding and commercially legible.
- It can later expand into a full research copilot, but the MVP is still concise.

**60-second demo**
1. Input a disease or phenotype.
2. Return three candidate targets with evidence cards and confidence scores.
3. Click into one target to show mechanism, known evidence, and open questions.

**MVP scope**
- Input: disease / phenotype / pathway.
- Pipeline: evidence retrieval -> target scoring -> explanation -> shortlist.
- Output: ranked targets, rationale cards, follow-up reading.

**Build order**
- First: tight ontology for one disease area.
- Second: scoring rubric and evidence cards.
- Third: drill-down pages for one shortlisted target.

**Kill complexity**
- Limit scope to a single disease area.
- Return three targets max.
- Keep scoring transparent instead of pretending to do full drug-discovery magic.


# Overall recommendation

## If you want one build to actually pursue

### Best pure score
**Shiproom (Track 1)**  
It has the highest weighted score because it is incredibly demoable and useful. The downside is strategic: Track 1 is likely the most crowded, so you need a sharp taste-driven wedge to stand out.

### Best crowd-adjusted bet
**Variant Council (Track 3)**  
This is my favorite if you want to maximize odds of feeling differentiated in the room. It uses the newest least-commoditized stack surface, and it can still be made extremely legible for non-scientists.

### Best live human demo
**Accessibility Lens (Track 2)**  
This is the strongest “people feel it instantly” demo. It also avoids being just another creator-content wrapper.

### Best if Omni API access is clearly available in-room
**Brief-to-Campaign Studio (Track 2)**  
If Google gives direct Omni access during the event, this can become the most cinematic demo in the room. Without that certainty, design it to succeed on Nano Banana + Live API first.

## My personal shortlist for you

1. **Variant Council** — best asymmetry, best crowd-adjusted upside.
2. **Shiproom** — best pure hackathon demo, but Track 1 crowd risk is real.
3. **Protein Impact Navigator** — best science demo if you want something even narrower and more visual than Variant Council.

# Build principles for the coding agent

- Prefer **narrow, high-legibility workflows** over broad “AI copilot for everything” products.
- Design the product so the **first 60 seconds already feel complete**.
- Always create at least one **hard proof artifact**:
  - passing test
  - generated dossier
  - ranked evidence table
  - before/after image
  - reproducible patch
- Avoid big integration surfaces unless they are the core magic.
- Make a **graceful fallback** path for any feature that depends on preview or not-yet-fully-public capabilities.
- For anything built on the Interactions API, **pin `Api-Revision: 2026-05-20`** and avoid assuming old schemas survive.

## Sources and platform docs

All factual platform notes in this memo were grounded in official Google / Google DeepMind / Google AI docs as of **May 29, 2026**.

- Google I/O 2026 developer highlights — https://blog.google/innovation-and-ai/technology/developers-tools/google-io-2026-developer-highlights/
- Gemini API release notes / changelog — https://ai.google.dev/gemini-api/docs/changelog
- Gemini 3.5 Flash (Interactions API) — https://ai.google.dev/gemini-api/docs/interactions/whats-new-gemini-3.5
- Antigravity Agent docs — https://ai.google.dev/gemini-api/docs/antigravity-agent
- Building Managed Agents — https://ai.google.dev/gemini-api/docs/custom-agents
- Interactions API overview — https://ai.google.dev/gemini-api/docs/interactions/interactions-overview
- Interactions API migration / breaking changes (May 2026) — https://ai.google.dev/gemini-api/docs/interactions-breaking-changes-may-2026
- Live API session management — https://ai.google.dev/gemini-api/docs/live-api/session-management
- Gemini Omni announcement — https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-omni/
- Sundar Pichai I/O 2026 keynote recap — https://blog.google/innovation-and-ai/sundar-pichai-io-2026/
- Gemini image generation docs / Nano Banana — https://ai.google.dev/gemini-api/docs/image-generation
- Google AI Studio I/O 2026 update — https://blog.google/innovation-and-ai/technology/developers-tools/google-ai-studio-io-2026/
- Google DeepMind Science Skills repo — https://github.com/google-deepmind/science-skills
- Deep Research preview model card — https://ai.google.dev/gemini-api/docs/models/deep-research-preview-04-2026