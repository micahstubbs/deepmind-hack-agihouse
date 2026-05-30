# AutoScientists Paper Notes

## Citation

**Title:** AutoScientists: Self-Organizing Agent Teams for Long-Running Scientific Experimentation  
**Authors:** Shanghua Gao, Ada Fang, Marinka Zitnik  
**arXiv:** 2605.28655v1 [cs.AI], 2026-05-27  
**HTML:** https://arxiv.org/html/2605.28655v1  
**PDF:** https://arxiv.org/pdf/2605.28655v1  
**Website:** https://autoscientists.openscientist.ai  
**Code:** https://github.com/mims-harvard/AutoScientists  
**License noted on arXiv HTML:** CC BY 4.0

Local PDF: [autoscientists-2605.28655v1.pdf](autoscientists-2605.28655v1.pdf)

## Short Summary

AutoScientists proposes decentralized teams of long-running AI agents for computational scientific experimentation. Instead of a single planner assigning fixed tasks, agents read shared experimental state, form or revise teams around promising hypotheses, critique proposals before compute is spent, run experiments, and record both wins and dead ends.

The paper reports improvements over prior AI-agent approaches across biomedical machine learning, language-model training optimization, and protein fitness prediction. The most relevant product pattern is not the benchmark result itself; it is the operational structure: shared state, proposal critique, team reorganization, experiment logs, dead-end memory, and final proof artifacts.

## Relevance To Mechanism Atlas

Mechanism Atlas should not attempt full long-running experimentation during the hackathon. It can borrow the paper's strongest workflow ideas in a compact form:

- **Shared state:** keep a visible run log of every source lookup, synthesis step, and generated artifact.
- **Proposal critique:** have a critic step flag weak mechanism edges, missing evidence, and overclaims.
- **Dead-end memory:** record unsupported hypotheses instead of silently dropping them.
- **Champion mechanism:** mark the current best-supported mechanism hypothesis and show why it won.
- **Proof artifacts:** export a report, evidence table, graph JSON, and reusable `SKILL.md`.

## Design Patterns To Borrow

1. **Discussion before execution**

   Before generating the final mechanism graph, show candidate mechanism paths and a critique step. This makes the system feel scientific rather than like a one-shot summarizer.

2. **Evidence-first progression**

   Every edge in the graph should carry source links, confidence, and uncertainty. Avoid unsupported biological claims.

3. **Negative results as first-class output**

   If a proposed mechanism has weak evidence or conflicting literature, show it in an "unsupported or unresolved" section.

4. **Reusable workflow bundle**

   The final export should prove repeatability: `SKILL.md`, run log, evidence JSON, graph JSON, and report markdown.

5. **Research-only guardrails**

   Frame outputs as research support. Avoid clinical diagnosis, treatment recommendation, or patient-specific interpretation.

## Hackathon Scope Translation

Use this paper as conceptual support for the demo narrative:

> "AutoScientists shows that serious scientific agents need shared state, critique, memory of failed directions, and proof artifacts. Mechanism Atlas applies that pattern to a single high-legibility workflow: variant-to-mechanism synthesis."

Do not build:

- Multi-day autonomous experimentation.
- Actual distributed agent scheduling.
- GPU experiment execution.
- Benchmark optimization loops.

Build:

- A visible run trace.
- A critic pass.
- A mechanism graph.
- An evidence table.
- A proof/export bundle.

