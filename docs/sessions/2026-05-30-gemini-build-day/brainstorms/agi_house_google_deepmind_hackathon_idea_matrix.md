# AGI House x Google DeepMind Hackathon — Idea Matrix + Build Brief

**Prepared for:** Will Stark / X Fusor / CDoS-style builder strategy  
**Date:** 2026-05-29  
**Goal:** Create a large pool of serious project ideas across all three tracks, score them by hackathon-winning factors, and define the top three ideas per track in a format a coding agent can take forward.

---

## Executive recommendation

Your instinct is right: **Track 1 will probably be the most crowded** because every strong engineer will see “agentic coding + Antigravity” and build some version of bug fixer, PR reviewer, migration agent, or codebase assistant.

The strategic move is:

> **Submit under Track 3, but bring Track 1-level agent infrastructure seriousness.**

The best overall build is:

# **Mechanism Atlas**
## Gene / variant / disease → evidence-backed mechanism map + scientific workflow proof

It should feel like this:

> “A researcher enters a gene, variant, or disease question. In minutes, the system pulls from scientific databases, maps protein/domain/structure/literature evidence, generates a mechanistic hypothesis graph, proposes next experiments, and exports the whole thing as a reusable Science Skill / Antigravity workflow.”

This gives you three advantages:

1. **Lower crowd density** than Track 1.
2. **Real use of new Google DeepMind science infrastructure**, not just generic LLM summarization.
3. **Your CDoS/SkillForge thesis still appears underneath**: human research workflow → agent workflow → reusable skill → proof bundle.

The recommended final submission can be framed as:

# **Mechanism Atlas**
### A scientific workflow compiler for mechanism discovery.

If Track 3 judges are highly scientific, foreground the biology/research outcome.  
If judges are more builder/product-oriented, foreground the reusable workflow/agent proof layer.

---

## Scoring system

All ideas are scored 1–5 on four criteria:

| Criterion | Meaning |
|---|---|
| **Buildability** | Can a strong small team build a credible MVP during the event? |
| **Demoability & Arc** | Can the project create a clear “before → magic → proof” stage moment? |
| **Novelty** | Is it meaningfully different from likely hackathon submissions? |
| **Usefulness** | Would someone keep using this after the event? |

**Total score** is an unweighted average. Tie-breakers: fit with new Google stack, judge memorability, and your personal design/product edge.

---

## Strategic map

| Track | Crowding estimate | Best strategic angle |
|---|---|---|
| Track 1 — Agentic Coding | Highest | Only enter if the project is meta-infrastructure, not another coding helper. |
| Track 2 — Multimodal Creator Tools | Medium-high | Win through taste, cinematic UX, and a concrete creator/business workflow. Avoid generic “video generator.” |
| Track 3 — AI for Science | Lowest-medium | Best opportunity. Build a serious science workflow with visual proof, citations, and reproducibility. |

---

## Source-grounded assumptions

This brief is based on the event description plus the following official/current references checked on 2026-05-29:

- Google I/O 2026 developer highlights: Antigravity 2.0, Antigravity SDK, Managed Agents, AI Studio ecosystem integrations.
  - https://blog.google/innovation-and-ai/technology/developers-tools/google-io-2026-developer-highlights/
- Google Developers Blog I/O 2026 keynote recap: Antigravity 2.0, CLI, subagents, sandboxing, credential masking, hardened Git policies.
  - https://developers.googleblog.com/all-the-news-from-the-google-io-2026-developer-keynote/
- Managed Agents announcement: single API call to an Antigravity agent in isolated Linux, tools/code/web, resumable environment, custom agents with AGENTS.md/SKILL.md.
  - https://blog.google/innovation-and-ai/technology/developers-tools/managed-agents-gemini-api/
- Gemini 3.5 Flash docs: GA, agentic execution, coding, long-horizon tasks, 1M context, 65k output, Interactions API beta.
  - https://ai.google.dev/gemini-api/docs/interactions/whats-new-gemini-3.5
- Gemini Live API docs: low-latency real-time voice/vision over audio/image/text streams with tool use and transcripts.
  - https://ai.google.dev/gemini-api/docs/live-api
- Gemini Omni announcement: Gemini Omni Flash is available in Gemini/Flow/YouTube first; developer/enterprise APIs are described as coming in the following weeks.
  - https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-omni/
- Gemini for Science announcement: Science Skills in Antigravity, 30+ life-science databases/tools, structural bioinformatics/genomic analysis workflows.
  - https://blog.google/innovation-and-ai/technology/research/gemini-for-science-io-2026/
- Google DeepMind Science Skills GitHub repo: skills structure, install path, prerequisites/API-key caveats.
  - https://github.com/google-deepmind/science-skills

Critical product assumption: Do not make Track 2 depend entirely on Gemini Omni developer API unless the event guarantees access. Build a fallback using Live API, Nano Banana/image tools, screenshots, FFmpeg/Remotion-style assembly, or fixture media.

---

## Overall top ideas


| Rank | Track | ID | Idea | Total | Why |
|---:|---|---|---|---:|---|
| 1 | Track 1 | T1-01 | **SkillForge** | **4.75** | Strongest CDoS-aligned primitive. Makes Antigravity more valuable instead of competing with it. |
| 2 | Track 2 | T2-01 | **Product Story Configurator** | **4.75** | Best fit for your design advantage. Strong visual demo with agency/startup usefulness. |
| 3 | Track 3 | T3-01 | **Mechanism Atlas** | **4.75** | Best Track 3 flagship. It compresses a real scientific reasoning workflow and uses Science Skills naturally. |
| 4 | Track 1 | T1-02 | **ProofPack** | **4.50** | Great demo arc and very useful; turns Antigravity artifacts into a judgeable proof contract. |
| 5 | Track 2 | T2-02 | **AccessLens Live** | **4.50** | High usefulness and emotionally clear demo. Can use Live API without depending on full Omni video API. |
| 6 | Track 2 | T2-03 | **LaunchTrailer Agent** | **4.50** | Hackathon teams instantly understand the need. Strong self-referential demo. |
| 7 | Track 2 | T2-15 | **Interactive Trailer Generator** | **4.50** | Very adjacent to LaunchTrailer; keep one, not both. |
| 8 | Track 3 | T3-02 | **ReproBench Agent** | **4.50** | High usefulness beyond biology and less risk than wet-lab claims. |
| 9 | Track 1 | T1-05 | **Incident Twin** | **4.25** | Useful and dramatic, but setup complexity is higher. |
| 10 | Track 2 | T2-04 | **OmniDirector** | **4.25** | Powerful if Omni API access is real; risky if developer API is not available in-room. |
| 11 | Track 3 | T3-04 | **Hypothesis Arena** | **4.25** | Strong arc but risks looking like a lightweight Co-Scientist clone. |
| 12 | Track 1 | T1-04 | **Browser Bug Reproducer** | **4.25** | Extremely demoable, but many teams may build bug-fixing agents. |


---

## Track 1 — Agentic Coding and Builder Tools


**Track read:** Highest builder density. The only way to stand out is to avoid “agent that writes/fixes code” and instead build **infrastructure for trusted agent labor**: skills, proof, evals, MCP/tool exposure, reusable workflow capture.



| ID | Idea | Build | Demo/Arc | Novelty | Useful | Total | Crowd Risk | Status | One-line MVP |
|---|---|---:|---:|---:|---:|---:|---|---|---|
| T1-01 | **SkillForge** — Show a workflow once; compile it into a reusable Antigravity skill and managed agent. | 4 | 5 | 5 | 5 | **4.75** | Med | Winner | Transcript/video → workflow graph → SKILL.md/AGENTS.md → managed sandbox run → proof bundle. |
| T1-02 | **ProofPack** — Spec-to-implementation verifier that forces agents to produce evidence, not just code. | 4 | 5 | 4 | 5 | **4.50** | Med | Winner | Paste feature spec → agent builds → verifier maps requirements to tests/screenshots/logs → pass/fail dashboard. |
| T1-05 | **Incident Twin** — On-call simulator that reconstructs an outage and proposes a runbook with rollback. | 3 | 5 | 4 | 5 | **4.25** | Med | Strong alternate | Synthetic logs + metrics → timeline → culprit hypothesis → remediation PR/runbook. |
| T1-04 | **Browser Bug Reproducer** — Screenshot/video bug report → failing Playwright test → patch → verified recording. | 4 | 5 | 3 | 5 | **4.25** | High | Strong alternate | Upload bug recording → agent writes regression test → fixes UI → records passing walkthrough. |
| T1-03 | **MCP Foundry** — Turn messy API docs into an MCP server, usage examples, and eval tests. | 4 | 4 | 4 | 5 | **4.25** | Med | Winner | Input docs/OpenAPI → generate MCP server → run sample calls → export tool package. |
| T1-06 | **CI Autopilot** — The agent that watches CI, fixes failures, and opens a PR with proof. | 5 | 4 | 3 | 5 | **4.25** | High | Strong alternate | GitHub Action fails → managed agent inspects logs → patch → tests → PR summary. |
| T1-11 | **PR Treaty** — A multi-agent code review chamber where reviewer/author/tester converge on a mergeable PR. | 4 | 4 | 4 | 4 | **4.00** | Med | Pool | Open PR → reviewer agent critiques → author agent patches → tester verifies. |
| T1-15 | **Repository Surgeon** — High-risk autonomous refactor with checkpoints, rollback, and diff proof. | 4 | 4 | 3 | 5 | **4.00** | High | Pool | Small repo → safe branch → planned refactor → rollback demo → tests. |
| T1-08 | **Migration Swarm** — Parallel agents migrate a codebase across framework/library versions. | 3 | 4 | 3 | 5 | **3.75** | High | Pool | Small Next/Vite migration fixture → subagents update routes, components, tests. |
| T1-09 | **Security Review Swarm** — Threat model, exploit repro, patch, and security regression tests. | 3 | 4 | 3 | 5 | **3.75** | Med | Pool | Small vulnerable app → static scan + exploit proof + patch + test. |
| T1-12 | **Design System Refactor Agent** — Detect inconsistent UI and refactor components into a coherent design system. | 4 | 4 | 3 | 4 | **3.75** | Med | Pool | Messy app fixture → component audit → token extraction → refactor → screenshots. |
| T1-10 | **Agent Skill Evaluator** — A leaderboard/test harness for Antigravity skills. | 4 | 3 | 4 | 4 | **3.75** | Low | Pool | Run same tasks across skills → grade success, time, errors, evidence quality. |
| T1-13 | **Workspace Memory Compiler** — Convert completed agent artifacts into durable project rules and reusable memory. | 4 | 3 | 4 | 4 | **3.75** | Low | Pool | Artifacts folder → patterns → AGENTS.md update → future task improvement. |
| T1-14 | **Agent Cost/Latency Planner** — Plan which tasks should be parallel, delegated, cached, or human-approved. | 4 | 3 | 4 | 4 | **3.75** | Low | Pool | Workflow input → execution DAG → model/tool/runtime cost estimate. |
| T1-07 | **Repo Cartographer** — Generate a living map of a codebase: routes, data flow, risks, ownerless zones. | 5 | 3 | 3 | 4 | **3.75** | High | Pool | Repo ingest → architecture graph → onboarding doc → suggested tasks. |



### Top 3 winners for Track 1


- **SkillForge** — Show a workflow once; compile it into a reusable Antigravity skill and managed agent. Score: **4.75**. Strongest CDoS-aligned primitive. Makes Antigravity more valuable instead of competing with it.

- **ProofPack** — Spec-to-implementation verifier that forces agents to produce evidence, not just code. Score: **4.50**. Great demo arc and very useful; turns Antigravity artifacts into a judgeable proof contract.

- **MCP Foundry** — Turn messy API docs into an MCP server, usage examples, and eval tests. Score: **4.25**. Practical, developer-useful, and directly tied to the tool-exposure problem.


---

## Track 2 — Multimodal Agents and Creator Tools


**Track read:** Strong visual potential, but high wrapper risk. The winning version should not be “generate a video from a prompt.” It should be an end-to-end creator workflow with memory, iteration, provenance, and a visible timeline/proof layer.



| ID | Idea | Build | Demo/Arc | Novelty | Useful | Total | Crowd Risk | Status | One-line MVP |
|---|---|---:|---:|---:|---:|---:|---|---|---|
| T2-01 | **Product Story Configurator** — Sketch/CAD/brief → interactive product configurator + cinematic launch assets. | 4 | 5 | 5 | 5 | **4.75** | Med | Winner | Upload product image/sketch + brand brief → variants → landing hero → short launch storyboard. |
| T2-02 | **AccessLens Live** — Real-time multimodal accessibility layer: captions, scene descriptions, object context, plain-language summaries. | 4 | 5 | 4 | 5 | **4.50** | Low | Winner | Webcam/video stream → live transcript + scene/object description + simplified summary + export notes. |
| T2-03 | **LaunchTrailer Agent** — App prototype → launch trailer, screenshots, captions, voiceover script, and social cuts. | 4 | 5 | 4 | 5 | **4.50** | Med | Winner | Input live app URL → browser capture → detect features → generate video plan + assets + publish pack. |
| T2-15 | **Interactive Trailer Generator** — Turns any app/site into a clickable, narrated mini demo trailer. | 4 | 5 | 4 | 5 | **4.50** | Med | Strong alternate | URL → browse app → capture screenshots → script → interactive demo page. |
| T2-04 | **OmniDirector** — Rough clips + natural language direction → edited creator video timeline. | 3 | 5 | 4 | 5 | **4.25** | High | Strong alternate | Use placeholder/stub video assembly if Omni is inaccessible; focus on edit decisions and timeline. |
| T2-06 | **CourseForge Live** — Record a workshop → course modules, recap clips, exercises, quiz, and landing page. | 4 | 5 | 3 | 5 | **4.25** | Med | Strong alternate | Video/transcript → modules → generated slides/quiz → clips/storyboards. |
| T2-05 | **Brand Police for Creators** — Checks whether every asset matches a brand system, then fixes the weak pieces. | 4 | 4 | 4 | 5 | **4.25** | Low | Strong alternate | Brand kit + assets → scorecard → corrected copy/images/layout. |
| T2-08 | **Design Crit Room** — Upload a design; the agent critiques it and generates three improved directions. | 5 | 4 | 3 | 5 | **4.25** | High | Pool | Screenshot → critique rubric → improved mockups/copy. |
| T2-07 | **Spatial Vibe Editor** — Point at a room/product display and remix it into themed concepts. | 3 | 5 | 4 | 4 | **4.00** | Med | Pool | Room photo/video → style brief → redesign boards + item callouts. |
| T2-10 | **Localize Studio** — Creator video localization: subtitles, voice direction, cultural adaptation, thumbnails. | 3 | 5 | 3 | 5 | **4.00** | High | Pool | Clip/transcript → localized script → subtitle file → thumbnail concepts. |
| T2-09 | **Heritage Restorer** — Old photos + family story → restored images and a micro-documentary package. | 4 | 5 | 3 | 4 | **4.00** | Med | Pool | Photo upload → restore/colorize plan → narration script → storyboard. |
| T2-13 | **Live Museum Guide** — Camera-guided docent that explains objects/artifacts in layered depth. | 4 | 4 | 4 | 4 | **4.00** | Low | Pool | Image/video input → identification → narrative levels → audio guide. |
| T2-14 | **Remix Lineage Tracker** — Shows how assets changed across iterations and produces provenance/rights notes. | 4 | 3 | 5 | 4 | **4.00** | Low | Pool | Upload versions → diff visual/copy changes → provenance report. |
| T2-11 | **Creator Twin Memory** — Learns a creator's style from previous content and drafts new assets in that voice. | 3 | 4 | 3 | 5 | **3.75** | Med | Pool | User-owned samples → style guide → new post/video brief. |
| T2-12 | **Prompt-to-Ad Campaign** — One product description → full creative campaign with variants and test matrix. | 5 | 4 | 2 | 4 | **3.75** | High | Pool | Product brief → image/copy/video prompts → landing layout. |



### Top 3 winners for Track 2


- **Product Story Configurator** — Sketch/CAD/brief → interactive product configurator + cinematic launch assets. Score: **4.75**. Best fit for your design advantage. Strong visual demo with agency/startup usefulness.

- **AccessLens Live** — Real-time multimodal accessibility layer: captions, scene descriptions, object context, plain-language summaries. Score: **4.50**. High usefulness and emotionally clear demo. Can use Live API without depending on full Omni video API.

- **LaunchTrailer Agent** — App prototype → launch trailer, screenshots, captions, voiceover script, and social cuts. Score: **4.50**. Hackathon teams instantly understand the need. Strong self-referential demo.


---

## Track 3 — AI for Science


**Track read:** Best competitive opening. The strongest demos will prove a specific scientific workflow got compressed from hours into minutes. Avoid unsafe or overclaimed medical advice; frame outputs as research support with citations and uncertainty.



| ID | Idea | Build | Demo/Arc | Novelty | Useful | Total | Crowd Risk | Status | One-line MVP |
|---|---|---:|---:|---:|---:|---:|---|---|---|
| T3-01 | **Mechanism Atlas** — Gene/variant/disease → evidence-backed mechanism map, structure/literature table, and experiment ideas. | 4 | 5 | 5 | 5 | **4.75** | Low | Winner | Input gene/variant → query Science Skills/APIs → produce mechanism graph + evidence table + citations + next experiments. |
| T3-02 | **ReproBench Agent** — Paper → reproducibility audit, missing-methods checklist, and runnable notebook scaffold. | 4 | 5 | 4 | 5 | **4.50** | Low | Winner | Upload/paste paper → extract claims/methods → create notebook/tests → score reproducibility. |
| T3-04 | **Hypothesis Arena** — Multi-agent idea tournament for research hypotheses with citations and critique rounds. | 3 | 5 | 4 | 5 | **4.25** | Med | Strong alternate | Research challenge → proposer agents → critic agents → ranking → citation-backed brief. |
| T3-03 | **Science SkillForge** — Natural-language research question → reusable Science Skill workflow with SKILL.md, scripts, and proof run. | 4 | 4 | 5 | 4 | **4.25** | Low | Winner | Question → workflow DAG → generated Science Skill folder → run on fixture → export bundle. |
| T3-07 | **Drug Repurposing Scout** — Disease → target/pathway/compound hypothesis matrix. | 2 | 5 | 4 | 5 | **4.00** | High | Pool | Known disease fixture → literature/target extraction → ranked hypotheses. |
| T3-11 | **Enzyme Evolution Planner** — Target reaction → mutation/evolution strategy map and screening design. | 2 | 4 | 5 | 5 | **4.00** | High | Pool | Known enzyme fixture → literature summary → candidate mutation rationale. |
| T3-05 | **Variant Triage Board** — VCF/list of variants → prioritized variants with domain, structure, ClinVar/literature evidence. | 3 | 4 | 4 | 5 | **4.00** | Med | Strong alternate | Demo CSV of variants → evidence cards → priority score → research-only report. |
| T3-06 | **Protein Function Scout** — Unknown or poorly annotated protein → likely function, domains, structure, homologs, papers. | 4 | 4 | 4 | 4 | **4.00** | Low | Pool | Protein accession → UniProt/InterPro/AFDB/OpenAlex → function hypotheses. |
| T3-08 | **Literature Evidence Table Builder** — Turns 30 papers into a structured comparison table with custom attributes. | 5 | 3 | 3 | 5 | **4.00** | Med | Pool | OpenAlex query → abstracts/full text when available → evidence table. |
| T3-12 | **Materials Literature Miner** — Scientific question outside bio → papers, variables, gaps, candidate experiments. | 3 | 4 | 4 | 4 | **3.75** | Med | Pool | OpenAlex-only literature graph + table. |
| T3-14 | **Peer Review Simulator** — Manuscript → simulated reviewer panel, rebuttal plan, and evidence gaps. | 3 | 4 | 4 | 4 | **3.75** | Med | Pool | Paper text → reviewer agents → critique/rebuttal matrix. |
| T3-09 | **Lab Meeting Copilot** — Before a lab meeting, generate claims, questions, risk flags, and next-action cards. | 4 | 4 | 3 | 4 | **3.75** | Low | Pool | Paper bundle → 10-minute lab meeting deck + Q&A. |
| T3-10 | **Assay Selector** — Given a hypothesis, recommend computational/wet-lab assay families and required controls. | 3 | 3 | 4 | 5 | **3.75** | Med | Pool | Hypothesis → assay categories → controls → literature rationale. |
| T3-15 | **BioDB Query Copilot** — Plain English to multi-database bioinformatics query plan and normalized results. | 4 | 3 | 4 | 4 | **3.75** | Low | Pool | Question → APIs selected → fetched results → normalized JSON + table. |
| T3-13 | **Grant Novelty Radar** — Proposal idea → novelty map, competing papers, gap statement, reviewer objections. | 4 | 3 | 3 | 4 | **3.50** | Low | Pool | Idea text → OpenAlex corpus → gap/competition report. |



### Top 3 winners for Track 3


- **Mechanism Atlas** — Gene/variant/disease → evidence-backed mechanism map, structure/literature table, and experiment ideas. Score: **4.75**. Best Track 3 flagship. It compresses a real scientific reasoning workflow and uses Science Skills naturally.

- **ReproBench Agent** — Paper → reproducibility audit, missing-methods checklist, and runnable notebook scaffold. Score: **4.50**. High usefulness beyond biology and less risk than wet-lab claims.

- **Science SkillForge** — Natural-language research question → reusable Science Skill workflow with SKILL.md, scripts, and proof run. Score: **4.25**. Bridges your Track 1 idea into Track 3. Meta, but still science-specific.


---

# Build cards for the 9 winning ideas



### T1-01 — SkillForge

**Track:** Track 1 — Agentic Coding and Builder Tools  
**Tagline:** Show a workflow once; compile it into a reusable Antigravity skill and managed agent.  
**Score:** 4.75 / 5  
**Why it can win:** Strongest CDoS-aligned primitive. Makes Antigravity more valuable instead of competing with it.  
**MVP:** Transcript/video → workflow graph → SKILL.md/AGENTS.md → managed sandbox run → proof bundle.  

**Demo arc**
1. Start with a messy, human-realistic input.
2. Show the agent decomposing the problem into a workflow graph.
3. Show one nontrivial action happening live: tool call, code execution, visual analysis, database lookup, or test run.
4. Reveal the proof object: report, screenshot, citations, test output, generated file bundle, or replay trace.
5. End with the repeatability claim: this is not a one-off prompt; it is a reusable system.

**Coding-agent build brief**
- Create a Next.js app with a left-side input panel, center workflow/status trace, and right-side proof/report panel.
- Build an adapter layer so every external model/tool can run in `live` mode or `fixture` mode.
- Implement `Run`, `Replay fixture`, and `Export bundle` buttons.
- Every output must carry provenance: source URL, API response, generated artifact path, or test output.
- Avoid hidden magic: show the intermediate plan and verification steps.



### T1-02 — ProofPack

**Track:** Track 1 — Agentic Coding and Builder Tools  
**Tagline:** Spec-to-implementation verifier that forces agents to produce evidence, not just code.  
**Score:** 4.50 / 5  
**Why it can win:** Great demo arc and very useful; turns Antigravity artifacts into a judgeable proof contract.  
**MVP:** Paste feature spec → agent builds → verifier maps requirements to tests/screenshots/logs → pass/fail dashboard.  

**Demo arc**
1. Start with a messy, human-realistic input.
2. Show the agent decomposing the problem into a workflow graph.
3. Show one nontrivial action happening live: tool call, code execution, visual analysis, database lookup, or test run.
4. Reveal the proof object: report, screenshot, citations, test output, generated file bundle, or replay trace.
5. End with the repeatability claim: this is not a one-off prompt; it is a reusable system.

**Coding-agent build brief**
- Create a Next.js app with a left-side input panel, center workflow/status trace, and right-side proof/report panel.
- Build an adapter layer so every external model/tool can run in `live` mode or `fixture` mode.
- Implement `Run`, `Replay fixture`, and `Export bundle` buttons.
- Every output must carry provenance: source URL, API response, generated artifact path, or test output.
- Avoid hidden magic: show the intermediate plan and verification steps.



### T1-03 — MCP Foundry

**Track:** Track 1 — Agentic Coding and Builder Tools  
**Tagline:** Turn messy API docs into an MCP server, usage examples, and eval tests.  
**Score:** 4.25 / 5  
**Why it can win:** Practical, developer-useful, and directly tied to the tool-exposure problem.  
**MVP:** Input docs/OpenAPI → generate MCP server → run sample calls → export tool package.  

**Demo arc**
1. Start with a messy, human-realistic input.
2. Show the agent decomposing the problem into a workflow graph.
3. Show one nontrivial action happening live: tool call, code execution, visual analysis, database lookup, or test run.
4. Reveal the proof object: report, screenshot, citations, test output, generated file bundle, or replay trace.
5. End with the repeatability claim: this is not a one-off prompt; it is a reusable system.

**Coding-agent build brief**
- Create a Next.js app with a left-side input panel, center workflow/status trace, and right-side proof/report panel.
- Build an adapter layer so every external model/tool can run in `live` mode or `fixture` mode.
- Implement `Run`, `Replay fixture`, and `Export bundle` buttons.
- Every output must carry provenance: source URL, API response, generated artifact path, or test output.
- Avoid hidden magic: show the intermediate plan and verification steps.



### T2-01 — Product Story Configurator

**Track:** Track 2 — Multimodal Agents and Creator Tools  
**Tagline:** Sketch/CAD/brief → interactive product configurator + cinematic launch assets.  
**Score:** 4.75 / 5  
**Why it can win:** Best fit for your design advantage. Strong visual demo with agency/startup usefulness.  
**MVP:** Upload product image/sketch + brand brief → variants → landing hero → short launch storyboard.  

**Demo arc**
1. Start with a messy, human-realistic input.
2. Show the agent decomposing the problem into a workflow graph.
3. Show one nontrivial action happening live: tool call, code execution, visual analysis, database lookup, or test run.
4. Reveal the proof object: report, screenshot, citations, test output, generated file bundle, or replay trace.
5. End with the repeatability claim: this is not a one-off prompt; it is a reusable system.

**Coding-agent build brief**
- Create a Next.js app with a left-side input panel, center workflow/status trace, and right-side proof/report panel.
- Build an adapter layer so every external model/tool can run in `live` mode or `fixture` mode.
- Implement `Run`, `Replay fixture`, and `Export bundle` buttons.
- Every output must carry provenance: source URL, API response, generated artifact path, or test output.
- Avoid hidden magic: show the intermediate plan and verification steps.



### T2-02 — AccessLens Live

**Track:** Track 2 — Multimodal Agents and Creator Tools  
**Tagline:** Real-time multimodal accessibility layer: captions, scene descriptions, object context, plain-language summaries.  
**Score:** 4.50 / 5  
**Why it can win:** High usefulness and emotionally clear demo. Can use Live API without depending on full Omni video API.  
**MVP:** Webcam/video stream → live transcript + scene/object description + simplified summary + export notes.  

**Demo arc**
1. Start with a messy, human-realistic input.
2. Show the agent decomposing the problem into a workflow graph.
3. Show one nontrivial action happening live: tool call, code execution, visual analysis, database lookup, or test run.
4. Reveal the proof object: report, screenshot, citations, test output, generated file bundle, or replay trace.
5. End with the repeatability claim: this is not a one-off prompt; it is a reusable system.

**Coding-agent build brief**
- Create a Next.js app with a left-side input panel, center workflow/status trace, and right-side proof/report panel.
- Build an adapter layer so every external model/tool can run in `live` mode or `fixture` mode.
- Implement `Run`, `Replay fixture`, and `Export bundle` buttons.
- Every output must carry provenance: source URL, API response, generated artifact path, or test output.
- Avoid hidden magic: show the intermediate plan and verification steps.



### T2-03 — LaunchTrailer Agent

**Track:** Track 2 — Multimodal Agents and Creator Tools  
**Tagline:** App prototype → launch trailer, screenshots, captions, voiceover script, and social cuts.  
**Score:** 4.50 / 5  
**Why it can win:** Hackathon teams instantly understand the need. Strong self-referential demo.  
**MVP:** Input live app URL → browser capture → detect features → generate video plan + assets + publish pack.  

**Demo arc**
1. Start with a messy, human-realistic input.
2. Show the agent decomposing the problem into a workflow graph.
3. Show one nontrivial action happening live: tool call, code execution, visual analysis, database lookup, or test run.
4. Reveal the proof object: report, screenshot, citations, test output, generated file bundle, or replay trace.
5. End with the repeatability claim: this is not a one-off prompt; it is a reusable system.

**Coding-agent build brief**
- Create a Next.js app with a left-side input panel, center workflow/status trace, and right-side proof/report panel.
- Build an adapter layer so every external model/tool can run in `live` mode or `fixture` mode.
- Implement `Run`, `Replay fixture`, and `Export bundle` buttons.
- Every output must carry provenance: source URL, API response, generated artifact path, or test output.
- Avoid hidden magic: show the intermediate plan and verification steps.



### T3-01 — Mechanism Atlas

**Track:** Track 3 — AI for Science  
**Tagline:** Gene/variant/disease → evidence-backed mechanism map, structure/literature table, and experiment ideas.  
**Score:** 4.75 / 5  
**Why it can win:** Best Track 3 flagship. It compresses a real scientific reasoning workflow and uses Science Skills naturally.  
**MVP:** Input gene/variant → query Science Skills/APIs → produce mechanism graph + evidence table + citations + next experiments.  

**Demo arc**
1. Start with a messy, human-realistic input.
2. Show the agent decomposing the problem into a workflow graph.
3. Show one nontrivial action happening live: tool call, code execution, visual analysis, database lookup, or test run.
4. Reveal the proof object: report, screenshot, citations, test output, generated file bundle, or replay trace.
5. End with the repeatability claim: this is not a one-off prompt; it is a reusable system.

**Coding-agent build brief**
- Create a Next.js app with a left-side input panel, center workflow/status trace, and right-side proof/report panel.
- Build an adapter layer so every external model/tool can run in `live` mode or `fixture` mode.
- Implement `Run`, `Replay fixture`, and `Export bundle` buttons.
- Every output must carry provenance: source URL, API response, generated artifact path, or test output.
- Avoid hidden magic: show the intermediate plan and verification steps.



### T3-02 — ReproBench Agent

**Track:** Track 3 — AI for Science  
**Tagline:** Paper → reproducibility audit, missing-methods checklist, and runnable notebook scaffold.  
**Score:** 4.50 / 5  
**Why it can win:** High usefulness beyond biology and less risk than wet-lab claims.  
**MVP:** Upload/paste paper → extract claims/methods → create notebook/tests → score reproducibility.  

**Demo arc**
1. Start with a messy, human-realistic input.
2. Show the agent decomposing the problem into a workflow graph.
3. Show one nontrivial action happening live: tool call, code execution, visual analysis, database lookup, or test run.
4. Reveal the proof object: report, screenshot, citations, test output, generated file bundle, or replay trace.
5. End with the repeatability claim: this is not a one-off prompt; it is a reusable system.

**Coding-agent build brief**
- Create a Next.js app with a left-side input panel, center workflow/status trace, and right-side proof/report panel.
- Build an adapter layer so every external model/tool can run in `live` mode or `fixture` mode.
- Implement `Run`, `Replay fixture`, and `Export bundle` buttons.
- Every output must carry provenance: source URL, API response, generated artifact path, or test output.
- Avoid hidden magic: show the intermediate plan and verification steps.



### T3-03 — Science SkillForge

**Track:** Track 3 — AI for Science  
**Tagline:** Natural-language research question → reusable Science Skill workflow with SKILL.md, scripts, and proof run.  
**Score:** 4.25 / 5  
**Why it can win:** Bridges your Track 1 idea into Track 3. Meta, but still science-specific.  
**MVP:** Question → workflow DAG → generated Science Skill folder → run on fixture → export bundle.  

**Demo arc**
1. Start with a messy, human-realistic input.
2. Show the agent decomposing the problem into a workflow graph.
3. Show one nontrivial action happening live: tool call, code execution, visual analysis, database lookup, or test run.
4. Reveal the proof object: report, screenshot, citations, test output, generated file bundle, or replay trace.
5. End with the repeatability claim: this is not a one-off prompt; it is a reusable system.

**Coding-agent build brief**
- Create a Next.js app with a left-side input panel, center workflow/status trace, and right-side proof/report panel.
- Build an adapter layer so every external model/tool can run in `live` mode or `fixture` mode.
- Implement `Run`, `Replay fixture`, and `Export bundle` buttons.
- Every output must carry provenance: source URL, API response, generated artifact path, or test output.
- Avoid hidden magic: show the intermediate plan and verification steps.


---
# Primary build recommendation: Mechanism Atlas

## One-liner

**Mechanism Atlas turns a gene, variant, or disease question into an evidence-backed mechanism map and a reusable scientific agent workflow.**

## Submission track

**Track 3 — AI for Science**

## Why this is probably the highest EV path

- Track 3 is likely less crowded than Track 1.
- Science Skills are new, official, and specific enough to reward real stack usage.
- A scientific mechanism graph is visually memorable.
- The workflow can use Antigravity/Managed Agents underneath, so it still shows agentic builder depth.
- It can become a real product primitive later: research workflow compiler, literature-to-hypothesis engine, scientific due-diligence agent, grant/R&D copilot.

## Demo input options

Use public, non-sensitive examples. Avoid diagnosing a real person.

Recommended fixtures:

1. **AK2 / rare genetic disease mechanism**  
   Pros: directly aligned with Google's Science Skills launch story.  
   Cons: judges may recognize it as the official example, so make your UI/workflow unique.

2. **CFTR F508del / protein folding and cystic fibrosis**  
   Pros: rich public data, well-known mechanism, easy to validate.  
   Cons: less novel scientifically.

3. **BRCA1 missense variant in a functional domain**  
   Pros: ClinVar/literature-rich, strong variant triage story.  
   Cons: must be careful with clinical-advice framing.

4. **TDP-43 / ALS protein aggregation mechanism**  
   Pros: interesting mechanistic story.  
   Cons: more literature-heavy, less clean variant workflow.

I would use **CFTR F508del** for reliable demo fixture, then show **AK2** as “live run” or second scenario if Science Skills work smoothly.

## MVP user flow

1. User enters:
   - Gene/protein: `CFTR`
   - Variant: `F508del`
   - Research question: `What mechanism links this variant to disease phenotype, and what follow-up experiments would clarify it?`

2. System creates a plan:
   - Resolve gene/protein identifiers.
   - Pull UniProt function/domain annotations.
   - Pull InterPro domain/family data.
   - Pull AlphaFold Database structure metadata or link.
   - Pull ClinVar variant interpretations when available.
   - Pull OpenAlex/literature evidence.
   - Synthesize mechanism candidates.
   - Generate uncertainty and evidence grade.
   - Propose next experiments at a high-level research category level.

3. UI shows live trace:
   - `Resolved gene symbol`
   - `Fetched protein function`
   - `Mapped variant to domain/structure`
   - `Gathered literature`
   - `Built mechanism graph`
   - `Generated experiment cards`
   - `Exported Science Skill`

4. Output panels:
   - **Mechanism graph**
   - **Evidence table**
   - **Variant/domain/structure card**
   - **Literature cards**
   - **Hypothesis ranking**
   - **Next-experiment suggestions**
   - **Reusable workflow export**

5. Final proof:
   - `mechanism_report.md`
   - `evidence.json`
   - `workflow_graph.json`
   - `skills/mechanism-atlas/SKILL.md`
   - `demo_replay.json`

## Interface concept

### Left panel — Query
- Gene / protein / disease
- Optional variant
- Research question
- Toggles:
  - `Use live APIs`
  - `Use cached fixture`
  - `Export as Science Skill`
  - `Show uncertainty`

### Center panel — Mechanism graph
Nodes:
- Gene
- Protein
- Domain
- Variant
- Structure region
- Molecular effect
- Cell pathway
- Phenotype
- Evidence source
- Suggested experiment

Edges:
- `encodes`
- `located_in`
- `disrupts`
- `supported_by`
- `uncertain`
- `test_with`

### Right panel — Evidence and proof
- Source table
- Confidence / uncertainty
- Contradictions
- Next experiment cards
- Export bundle

## Suggested Next.js file structure

```txt
app/
  page.tsx
  api/
    run-mechanism/route.ts
    export-skill/route.ts
components/
  QueryPanel.tsx
  RunTrace.tsx
  MechanismGraph.tsx
  EvidenceTable.tsx
  HypothesisCards.tsx
  ExperimentCards.tsx
  ProofBundlePanel.tsx
lib/
  agents/
    planner.ts
    synthesizer.ts
    critic.ts
  adapters/
    uniprot.ts
    interpro.ts
    alphafold.ts
    clinvar.ts
    openalex.ts
    scienceSkills.ts
    managedAgent.ts
  fixtures/
    cftr_f508del.json
    ak2_rare_disease.json
  scoring/
    evidenceScore.ts
  export/
    makeSkillBundle.ts
types/
  mechanism.ts
```

## TypeScript data model

```ts
export type MechanismRun = {
  id: string
  query: ResearchQuery
  status: "planning" | "fetching" | "synthesizing" | "verifying" | "complete" | "error"
  trace: RunTraceEvent[]
  graph: MechanismGraph
  evidence: EvidenceItem[]
  hypotheses: Hypothesis[]
  experiments: ExperimentSuggestion[]
  proofBundle: ProofBundle
}

export type ResearchQuery = {
  gene?: string
  protein?: string
  variant?: string
  disease?: string
  question: string
  mode: "fixture" | "live"
}

export type EvidenceItem = {
  id: string
  sourceName: string
  sourceType: "UniProt" | "InterPro" | "AlphaFoldDB" | "ClinVar" | "OpenAlex" | "Paper" | "Generated"
  url?: string
  claim: string
  quoteOrSummary: string
  confidence: number
  usedInHypothesisIds: string[]
}

export type Hypothesis = {
  id: string
  title: string
  mechanism: string
  evidenceIds: string[]
  confidence: number
  uncertainty: string[]
  falsifiablePredictions: string[]
}

export type ExperimentSuggestion = {
  id: string
  title: string
  purpose: string
  category: "structural" | "genomic" | "cellular" | "literature" | "computational"
  rationale: string
  safetyLevel: "high-level-only"
  validatesHypothesisIds: string[]
}

export type ProofBundle = {
  reportMarkdown: string
  evidenceJson: unknown
  workflowGraphJson: unknown
  exportedSkillPath?: string
  cachedReplayPath?: string
}
```

## Agent roles

### Planner Agent
Converts the user query into a tool plan. It should produce structured JSON only.

### Database Agents
One adapter per source. Each adapter returns normalized evidence items.

### Synthesis Agent
Turns evidence into mechanism graph and hypotheses.

### Critic Agent
Checks:
- Unsupported claims
- Clinical overclaiming
- Missing uncertainty
- Missing citations
- Contradictions between evidence sources

### Packager Agent
Exports:
- Report
- JSON
- SKILL.md
- Demo replay fixture

## Safety / scientific integrity rules

- Always label output as **research support, not medical advice**.
- Never make treatment recommendations.
- Do not claim a variant is pathogenic unless grounded in cited public evidence.
- Keep experiment suggestions at high-level categories unless the user is a qualified scientist and the event rules allow detailed protocols.
- Show uncertainty prominently.
- Every generated hypothesis must point to evidence IDs.
- Prefer “may suggest,” “is consistent with,” and “hypothesis” language over definitive claims.

## Build plan for coding agent

### Phase 1 — Static fixture demo
- Create Next.js UI.
- Create `cftr_f508del.json` fixture with realistic normalized evidence.
- Render run trace over time.
- Render graph/table/cards.
- Export report.

### Phase 2 — Live public API adapters
- Implement UniProt lookup.
- Implement InterPro lookup if time.
- Implement OpenAlex search.
- Add ClinVar adapter if straightforward.
- AlphaFold can be a link/metadata card if full structure visualization is too much.

### Phase 3 — Agentic synthesis
- Add Gemini 3.5 Flash call to synthesize hypotheses from normalized evidence.
- Add critic pass that checks each claim has evidence.

### Phase 4 — Science Skill export
- Generate `skills/mechanism-atlas/SKILL.md`
- Include `scripts/fetch_uniprot.ts`
- Include `scripts/fetch_openalex.ts`
- Include `examples/cftr_f508del.md`
- Add manifest.

### Phase 5 — Demo polish
- Add “Replay the live run” button.
- Add beautiful evidence confidence badges.
- Add export zip.
- Add 90-second demo script.

## 90-second demo script

**0–10s: Pain**  
“Scientific knowledge is exploding. A researcher can spend hours jumping between UniProt, AlphaFold, ClinVar, papers, and internal notes just to form one mechanism hypothesis.”

**10–25s: Input**  
“I’ll enter a gene and variant: CFTR F508del. The question: what mechanism links this variant to disease phenotype, and what should we test next?”

**25–55s: Agentic run**  
“The system resolves identifiers, pulls structured evidence from scientific databases, maps the variant to domains and structure context, reads literature, and builds a mechanism graph.”

**55–75s: Proof**  
“Every claim is tied to a source. Unsupported claims are flagged. The result is not a diagnosis; it is a research hypothesis map with uncertainty.”

**75–90s: Repeatability**  
“And the workflow is exported as a reusable Science Skill, so the next researcher can run the same scientific process again on a different gene.”

## Success criteria

The demo succeeds if a judge understands these five things in under 90 seconds:

1. This is using the new science stack.
2. It compresses a real research workflow.
3. It produces structured, cited, inspectable evidence.
4. It is not overclaiming.
5. It creates a reusable agent workflow, not just a chat answer.

---
# Secondary build recommendation: SkillForge as Track 1 fallback

If Track 3 falls apart due to API access or lack of science confidence, fall back to **SkillForge**.

## Pivot story

“Science workflows are one example. The deeper primitive is turning human workflows into reusable agent skills.”

MVP:
- Input a workflow transcript.
- Extract steps.
- Generate SKILL.md.
- Run fixture.
- Export proof bundle.

This remains CDoS-aligned and can later become a real product.

---
# Tertiary build recommendation: Product Story Configurator as Track 2 fallback

If the team has strong visual/design capacity and the event provides good multimodal tools, build **Product Story Configurator**.

MVP:
- Upload product sketch.
- Enter brand brief.
- Generate product variants, hero copy, landing page, and launch trailer storyboard.
- Use image generation for visuals.
- Use browser screenshots/Remotion-style assembly for fallback video.

This is the most visually striking option and best aligned with AIM Design, but it is more likely to be crowded than Track 3.

---
# How to choose on event day

Use this decision tree:

```txt
Do we have reliable Science Skills / API access and at least one science-fluent teammate?
  Yes → Build Mechanism Atlas.
  No → Do we have reliable Antigravity/Managed Agents access?
       Yes → Build SkillForge or ProofPack.
       No → Do we have reliable image/video/Live API access?
            Yes → Build Product Story Configurator or AccessLens Live.
            No → Build fixture-first UI with adapters and replay mode.
```

## Mandatory hackathon reliability pattern

Every project must have:

1. **Live mode** — uses real APIs/tools.
2. **Fixture mode** — deterministic replay for demo.
3. **Proof mode** — source/evidence/test artifacts.
4. **Export mode** — something judges can inspect after the demo.

This prevents the classic hackathon death spiral: live API fails, no demo.

---
# Prompt for a coding agent

Copy this into Antigravity/Codex/Claude Code when starting the recommended build:

```md
You are building Mechanism Atlas for the AGI House x Google DeepMind hackathon.

Goal:
Create a polished Next.js MVP that turns a gene/variant research question into an evidence-backed mechanism map, evidence table, hypothesis cards, experiment cards, and an exportable Science Skill bundle.

Non-negotiables:
- Must run in fixture mode without external APIs.
- Must support live adapters where possible.
- Every claim must map to an evidence item.
- Must label output as research support, not medical advice.
- Must export mechanism_report.md, evidence.json, workflow_graph.json, and a generated skills/mechanism-atlas/SKILL.md.
- UI must show a clear agentic run trace.

Build order:
1. Scaffold Next.js app.
2. Create types in types/mechanism.ts.
3. Create fixture data for CFTR F508del and optionally AK2.
4. Build UI components: QueryPanel, RunTrace, MechanismGraph, EvidenceTable, HypothesisCards, ExperimentCards, ProofBundlePanel.
5. Build /api/run-mechanism route that first returns fixture data.
6. Add live adapters for UniProt and OpenAlex.
7. Add synthesis/critic agent calls if Gemini API key exists; otherwise use deterministic fixture synthesis.
8. Add export-skill endpoint.
9. Add demo replay mode.
10. Polish visuals and write demo script inside README.md.

Visual direction:
Premium scientific mission control. Dark interface, glass panels, subtle graph glow, evidence badges, crisp typography. Avoid generic chatbot UI.

Demo:
Default query is CFTR F508del. A second optional query is AK2 rare disease mechanism. The app should feel like it compressed hours of research into a structured, cited, reusable workflow.
```

---
# Final take

If you want the highest chance of winning, do **not** enter the obvious Track 1 dogfight unless your implementation is exceptionally polished.

Build a Track 3 project that feels like:

> “Google DeepMind’s science stack, turned into an actual researcher workbench with proof.”

The winning phrase is:

# **Mechanism Atlas**
## From scientific question to cited mechanism map in minutes.
