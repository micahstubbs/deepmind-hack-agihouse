# Gemini Build Day Doc Session

Date: 2026-05-30

This session collects the brainstorms, convergence notes, and supporting research for the AGI House x Google DeepMind Build Day project direction.

## Core Decision

Build **Mechanism Atlas** for **Track 3 - AI for Science**.

Mechanism Atlas converges the science-track ideas into one scoped product:

> From a gene or variant question, produce a cited mechanism map, protein/domain impact narrative, next-experiment plan, and reusable Science Skill proof bundle.

## Documents

### Brainstorms

- [AGI House / Google DeepMind Build Day - Idea Matrix + Winners](brainstorms/agihouse_google_buildday_idea_matrix.md)
- [AGI House x Google DeepMind Hackathon - Idea Matrix + Build Brief](brainstorms/agi_house_google_deepmind_hackathon_idea_matrix.md)

### Converged Plan

- [Converged Build Plan](converged_build_plan.md)

### Paper

- [AutoScientists paper notes](papers/autoscientists-2605.28655v1.md)
- [AutoScientists PDF](papers/autoscientists-2605.28655v1.pdf)

## Recommended Build Path

Start with a fixture-backed demo for `CFTR F508del`:

1. Query panel for gene, variant, and research question.
2. Animated agent trace showing retrieval, synthesis, graph generation, and export steps.
3. Mechanism graph connecting variant, protein/domain effect, cellular process, phenotype, and evidence.
4. Evidence table with citations and confidence.
5. Protein impact card.
6. High-level experiment cards.
7. Exportable proof bundle with `SKILL.md`, run log, evidence JSON, graph JSON, and report.

Only add live adapters after the fixture path is polished.

