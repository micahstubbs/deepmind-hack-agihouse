# AGI House Google DeepMind Build Day - Converged Build Plan

> **⚠️ SUPERSEDED (2026-05-30, issue `jro`).** This plan proposed building
> **Mechanism Atlas** (Track 3 — a gene/variant mechanism-map app). The project
> that was actually built is **cellforge** — a lab-automation cell agent — per
> [`2026-05-30-lab-automation-cell-agent-design.md`](./2026-05-30-lab-automation-cell-agent-design.md).
> This document is retained for historical context only; it does **not** describe
> the current codebase. For the live design, see the cellforge design doc above.

## Decision

Build **Mechanism Atlas** under **Track 3 - AI for Science**.

One-liner:

> Mechanism Atlas turns a gene or variant question into a cited mechanism map, protein impact narrative, next-experiment plan, and reusable Science Skill proof bundle.

This is the convergence of:

- **Mechanism Atlas** from the second brainstorm.
- **Variant Council** from the first brainstorm.
- **Protein Impact Navigator** from the first brainstorm.
- **Science SkillForge / ProofPack** as the proof and repeatability layer.

## Why This Is The Best Convergence

Both brainstorms agree on the same strategic read:

- Track 1 is highly buildable but crowded.
- Track 2 is visually strong but has Omni API uncertainty.
- Track 3 is the best crowd-adjusted opportunity because Science Skills are new, official, and less likely to be saturated.

The best single project is not a generic science assistant. It should be a narrow, visual, evidence-backed workflow:

1. Start with a gene or variant.
2. Pull grounded evidence from public biology sources.
3. Map the variant into protein/domain/function context.
4. Produce a mechanism graph.
5. Propose high-level follow-up experiments.
6. Export the workflow as a reusable skill/proof bundle.

That keeps the science track differentiation while still showing agentic workflow seriousness.

## Final Product Shape

### Name

**Mechanism Atlas**

### Tagline

**From variant to mechanism map in minutes.**

### User

Computational biology researchers, translational scientists, biotech founders, and scientific due-diligence teams.

### Pain

Variant or target triage usually requires jumping across UniProt, ClinVar, AlphaFold DB, InterPro, literature search, notes, and slide/report writing. The painful part is not any single lookup. It is connecting evidence into a defensible mechanism story with uncertainty and next steps.

### MVP Input

Use one reliable fixture:

- Gene/protein: `CFTR`
- Variant: `F508del`
- Question: `What mechanism links this variant to disease phenotype, and what experiments would clarify it?`

Optional second demo if live APIs cooperate:

- `AK2` or another Science Skills-aligned example.

## Must-Have Demo Artifact

The final screen must show four concrete proof objects:

1. **Evidence table** with source, claim, confidence, and citation/link.
2. **Mechanism graph** connecting variant -> protein/domain effect -> cellular process -> phenotype.
3. **Protein impact card** explaining the residue/domain/structure context in plain language.
4. **Science Skill export** containing `SKILL.md`, a run log, and the fixture output.

If those four artifacts are visible, the demo feels complete even if live APIs are partially stubbed.

## 90-Second Demo Script

0-10 seconds:

"Researchers lose hours moving from a variant to a defensible mechanism hypothesis. Mechanism Atlas compiles that workflow into a reusable scientific agent."

10-25 seconds:

Enter `CFTR F508del` and click **Run Atlas**. Show the live trace:

- Resolve gene/protein.
- Fetch function/domain annotations.
- Map variant to protein context.
- Gather literature and database evidence.
- Build mechanism graph.
- Generate experiment cards.
- Export skill bundle.

25-50 seconds:

Reveal the mechanism graph. Narrate:

"It connects the deletion to protein folding/processing, downstream chloride transport disruption, phenotype relevance, and the strongest evidence behind each edge."

50-70 seconds:

Click the protein impact card and evidence table. Show citations, confidence levels, and uncertainty flags.

70-85 seconds:

Show next-experiment cards:

- Validate protein maturation/trafficking.
- Measure channel function.
- Compare rescue/modulator response.

Keep this research-only. Do not imply diagnosis or treatment recommendation.

85-90 seconds:

Click **Export Science Skill**:

"The output is not just a report. It is a reusable workflow with sources, run log, and a skill definition that can be rerun on the next variant."

## Build Scope

### Phase 1 - Fixture-first UI

Build a polished static run for `CFTR F508del`.

Required screens:

- Query panel.
- Agent trace.
- Mechanism graph.
- Evidence table.
- Protein impact card.
- Experiment cards.
- Export bundle preview.

### Phase 2 - Adapter Layer

Every data source should have a `fixture` and `live` mode.

Likely adapters:

- UniProt adapter.
- ClinVar adapter.
- InterPro/domain adapter.
- AlphaFold DB metadata/link adapter.
- OpenAlex/literature adapter.
- Synthesis adapter using Gemini.

### Phase 3 - Agentic Synthesis

Use Gemini for:

- Evidence normalization.
- Mechanism edge generation.
- Uncertainty grading.
- Experiment-card generation.
- Plain-language explanation.

Keep structured JSON outputs internal and validate them before rendering.

### Phase 4 - Export Proof Bundle

Generate a downloadable or visible bundle:

- `SKILL.md`
- `run_log.json`
- `evidence.json`
- `mechanism_graph.json`
- `report.md`

This is the Track 1 seriousness inside the Track 3 submission.

## Cut List

Do not build these for the hackathon MVP:

- Large VCF ingestion.
- Patient-specific interpretation.
- Clinical recommendation language.
- Full 3D protein viewer unless a simple library drops in quickly.
- Broad disease-to-target discovery.
- Drug repurposing claims.
- Autonomous web crawling across arbitrary sources.

## Fallback Strategy

### If Science Skills or biology APIs are hard in-room

Stay with fixture data and make the proof layer honest:

- "Replay fixture" uses cached public evidence.
- "Live run" fetches only one or two sources.
- The UI clearly labels fixture versus live evidence.

The win condition is not full database coverage. It is a credible workflow compiler and proof artifact.

### If judges seem less science-heavy

Pitch it as:

> A reusable workflow compiler for scientific due diligence.

Emphasize the skill export, provenance, and repeatability.

### If judges are deeply scientific

Pitch it as:

> A research-only variant mechanism workbench.

Emphasize grounded evidence, uncertainty, domain/structure context, and careful experiment suggestions.

## Secondary Options

### Track 1 fallback: SkillForge / ProofPack

Use only if the team cannot credibly execute the science workflow.

Converged concept:

> Show a workflow once, compile it into `AGENTS.md` / `SKILL.md`, run it, and produce a proof pack.

Why it is good:

- Very platform-native.
- Strong Antigravity alignment.
- Useful beyond the hackathon.

Why it is worse than Mechanism Atlas:

- Track 1 is crowded.
- It can feel meta unless the demo workflow is very concrete.

### Track 2 fallback: AccessLens Live

Use only if you want the strongest human/emotional demo.

Converged concept:

> Live camera and voice assistant that reads critical text, describes scenes, simplifies clutter, and creates guided next actions.

Why it is good:

- Immediate value.
- Live API-native.
- Low Omni dependency.

Why it is worse than Mechanism Atlas:

- Accessibility claims require care.
- Real-time demos are latency-sensitive.
- It may be harder to show a durable proof artifact.

## Final Ranking

| Rank | Build | Track | Why |
| --- | --- | --- | --- |
| 1 | Mechanism Atlas | Track 3 | Best crowd-adjusted upside, strongest Science Skills fit, defensible demo artifact. |
| 2 | SkillForge / ProofPack | Track 1 | Best platform-native fallback, but crowded and meta. |
| 3 | AccessLens Live | Track 2 | Best human demo, but real-time and safety constraints are higher. |
| 4 | Bug-to-Repro / Browser Bug Reproducer | Track 1 | Very demoable, but likely crowded. |
| 5 | Product Story Configurator | Track 2 | Visually strong, but Omni/API uncertainty and creator-tool wrapper risk. |

## Practical Build Command

If starting now, build the first version as:

> A Next.js single-page app with fixture-backed `CFTR F508del` data, animated agent trace, graph visualization, evidence table, and exportable skill/proof bundle. Add live adapters only after the demo path is visually complete.

