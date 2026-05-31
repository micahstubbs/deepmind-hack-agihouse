# Track 3 (AI for Science) — Sponsor-Stack Integration Analysis

> **Question this answers:** We are a Track 3 project. Track 3's headline offering is **Science
> Skills** (GA on GitHub + inside **Antigravity**) wrapping **30+ life-science databases**, plus the
> **Managed Agents API**. *Which of these are we actually using, and how could we use them more so the
> build genuinely exercises the sponsor stack — without breaking our honest thesis?*

> **STATUS UPDATE — Tier 0 is implemented.** The real `google-deepmind/science-skills` GA library is
> vendored and driven by `scripts/record_assay_context.py`; the **relevant subset** (UniProt,
> InterPro, AlphaFold DB, RCSB PDB, Europe PMC) is recorded against the worked-example antigen **p53 /
> TP53 (UniProt P04637)** into a committed fixture, and `cellforge.science_skills.get_assay_context()`
> surfaces it via `cellforge --enrich P04637`. A test enforces the honesty invariant: attaching the
> context **cannot change the compiled Process**. **Science Skills is now ● used**, and 5 named
> databases are exercised live (at record time) with offline replay. The verifier is still only
> `opentrons_simulate`. Everything below is the original analysis that motivated this.

**TL;DR.** Quorum/LabSpine is load-bearing on **one** leg of the Track 3 stool — the **Managed
Agents / Interactions API** (the 30-agent design swarm) — and on **Gemini 3.5 Flash**. It *originally*
used **zero** of the marquee science assets: **Science Skills (the library), Antigravity (the IDE), and
all six named databases (UniProt, AlphaFold DB, AlphaGenome, InterPro, ClinVar, OpenAlex) are
currently "optional garnish," wired into no code.** That is a deliberate, *defensible* choice — our
verifier is `opentrons_simulate`, not a database — but it leaves the track's signature surface
unexercised. The fix is **not** to bolt databases onto the verifier (that would corrupt the
un-gameable thesis). It is to ground the **assay input** and **enrich the Diagnostician** with real
biology, and to **ship a Science Skill of our own**. Those are additive, honest, and turn "we
mention biology" into "we query it live."

---

## 1. The integration matrix

Status legend: **● Used (core)** · **◐ Planned-optional (garnish, no code)** · **○ Not used**.
"Insertion point" names the real file/seam where it would plug in.

### 1a. The three pillars of the Track 3 stack

| Sponsor attribute | What it is (verified) | Access | Status | Where it touches our build |
|---|---|---|---|---|
| **Managed Agents API / Interactions API** | Isolated Linux agent sandboxes; `/v1beta/interactions`, pin `Api-Revision: 2026-05-20`; **no function-calling / structured-output / MCP inside the preview sandbox**; stdout+file I/O only | Gemini API key, public preview, free tier + quotas | **● Used (core)** | The whole swarm. `02-managed-agent-worker.md`; the no-fn-call constraint is *why* the Gemini orchestrator exists |
| **Gemini 3.5 Flash** | GA agentic model, 1M ctx / 65k out | Gemini API key | **● Used (core)** | Orchestrator control loop + cheap proposers (`01-orchestrator-and-blackboard.md`) |
| **Science Skills** | `google-deepmind/science-skills` — agent-skills library (SKILL.md format, `npx skills add …`, `uv` deps), GA at Google I/O 2026‑05‑19, Apache‑2.0; 15+ skills over 30+ DBs; ships **inside Antigravity** | GitHub (free); some skills need keys (AlphaGenome, OpenAlex) | **◐ Garnish** | Only `science-skills/getAssayContext()` in `03-…-grounding.md` §10 — **explicitly secondary, "fixture-only / skip" default; no code** |
| **Antigravity** | Agent-first standalone IDE (May 2026); hosts Science Skills; runs Gemini + Claude 4.6 + GPT‑OSS; Managed Agents via Gemini API | Free public preview | **○ Not used** | We build in Claude Code; Node/TS orchestrator + Python cellforge. Antigravity is neither host nor runtime |

### 1b. The six **named** databases from the Track 3 prompt

| Database | Provides | API (verified) | Auth | Status | Honest insertion point |
|---|---|---|---|---|---|
| **UniProt** | Protein sequences, MW, PTMs, features, xrefs (~200M+ entries) | `rest.uniprot.org` REST + batch POST | None | **○** | `nl_frontend.assay_spec_from_text` → ground the M‑102 antigen (seq, MW → expected WB band) |
| **InterPro** | Protein domains/families, signal peptides, TM regions | EBI REST (`/interpro/api`) | None | **○** | Same seam → domain map → which antigen fragment / surface epitope for the indirect ELISA |
| **AlphaFold DB** | Predicted 3D structures (214M+); per‑residue pLDDT | `alphafold.ebi.ac.uk/api` REST + GCS bulk | None | **○** | Assay‑QC enrichment → epitope accessibility / antigen confidence annotation on the AssaySpec |
| **AlphaGenome** | Variant→regulatory/splicing effect predictions | Python SDK (`pip install alphagenome`) | Free non‑commercial **key** | **○** | Optional sample‑stratification context if the target is variant‑linked (Act 2 narration) |
| **ClinVar** | Clinical variant interpretations, star‑rated | NCBI E‑utilities (`eutils…`) | None (read) | **○** | Hypothesis/target context → disease‑relevant positive controls; Diagnostician enrichment |
| **OpenAlex** | Scholarly graph (360M+ works) | `api.openalex.org` REST | Free key (usage credits; $1/day free) | **○** | Literature grounding → pull the canonical published ELISA/WB protocol to seed steps + reagent notes |

### 1c. The wider "30+" — what Science Skills actually wraps (≈34 found)

All **○ Not used**. Grouped so you can see the unexercised surface area at a glance:

| Category | Databases in Science Skills | Plausible use here |
|---|---|---|
| Protein structure | AlphaFold DB, PDB/RCSB, Foldseek, AlphaGenome | Antigen structure/epitope QC; structure similarity search |
| Sequence & families | UniProt, InterPro, Pfam, RNAcentral | Antigen/antibody target grounding |
| Genomics | Ensembl, NCBI/Entrez, dbSNP, gnomAD, AlphaGenome | Variant/allele‑freq context for target choice |
| Expression | GTEx, Human Protein Atlas | Tissue‑expression sanity check for a biomarker target |
| Variants & disease | ClinVar, ClinicalTrials.gov | Disease relevance, positive controls |
| Pathways & networks | Reactome, STRING, KEGG | "Why this step exists" narration; interaction context |
| Chemistry | ChEMBL, PubChem, OpenFDA | Reagent/substrate/compound lookups |
| Transcription factors | JASPAR, UniBind, UCSC TFBS | (low relevance to ELISA/WB) |
| RNA / ontology | Rfam, QuickGO, Gene Ontology | Functional annotation for narration |
| Drug discovery / regulatory | OpenTargets, ENCODE cCREs | Target prioritization |
| Literature | PubMed, Europe PMC, bioRxiv, OpenAlex | Protocol/method synthesis |

**Score:** Track 3 stack = ~**2 of ~40** surfaces used (Managed Agents API + Gemini). Science assets
used = **0**.

---

## 2. Why this is the state we're in (it's not an accident)

The repo carries a **deliberate pivot** documented in `BUILD-GOAL.md` and `03-…-grounding.md`:

- The **original Track 3 idea ("Mechanism Atlas," `converged-build-plan.md`)** was Science‑Skills‑
  *core* — a `getFeatures()` fan‑out over UniProt/ClinVar/AlphaFold/InterPro/OpenAlex feeding a
  regressor. It would have hammered the databases.
- The team **converged onto cellforge × AutoScientists (Quorum)**. There, the contribution is
  **parallel‑design scaling on an un‑gameable verifier** (`opentrons_simulate`). The grounding got
  **re‑pointed** from "databases" to "catalog + solver + simulator," and Science Skills was demoted to
  an *enrichment garnish* with an explicit rule: **degrade silently to `null`; never load‑bearing.**

That pivot is *correct for the thesis* — a real simulator is a stronger, harder‑to‑game grounding
than a feature fan‑out, and "anti‑gaming is free" only holds because the arbiter is a simulator, not
a database. **The cost is optics and surface coverage:** to a Track 3 judge, a build that never
queries a single life‑science database reads as "an orchestration demo that happens to mention
robots" — the exact failure mode `03` warns about. We can close that gap *without* re‑opening the
thesis.

---

## 3. The design principle for adding science assets

> **Databases ground the INPUT and decorate the OUTPUT. The simulator stays the sole VERIFIER.**

```
   scientist's words
        │
        ▼
 ┌──────────────────────┐   ← INSERT science assets HERE (assay biology)
 │ nl_frontend → AssaySpec│     UniProt / InterPro / AlphaFold / OpenAlex
 └──────────┬───────────┘     grounds: antigen identity, fragment, epitope,
            │                   expected WB band, canonical protocol steps
            ▼
   assay.build_process → solver → ┌─────────────────────────┐
                                  │ opentrons_simulate (THE  │  ← NOTHING from a
                                  │ un-gameable VERIFIER)    │     database touches
                                  └────────────┬────────────┘     this. Ever.
            ┌──────────────────────────────────┘
            ▼
   Act 2 Diagnostician report   ← DECORATE HERE (reagent/assay biology context)
        UniProt / Reactome / ClinVar / OpenAlex
```

This keeps every guardrail in `03 §14` intact: the objective is still computed only from
catalog/model facts; `simPassed` is still set only by the real simulator; removing the biology layer
still changes **narration only**, never a design, score, or promotion.

---

## 4. Recommended integrations (tiered, honest, additive)

### Tier 0 — Make Science Skills real, not garnish *(highest leverage, lowest risk)*

1. **Ground the M‑102 antigen via UniProt + InterPro at the `nl_frontend` seam.**
   `nl_frontend.assay_spec_from_text` already declares its contract: "a real LLM backend can replace
   the heuristic by emitting the same `AssaySpec` JSON." Add an **optional enrichment pass** that,
   given the assay's named antigen, fetches from UniProt (sequence, MW, PTM sites) and InterPro
   (domains, signal peptide, TM regions) and attaches an `AssayContext` to the spec. The **MW directly
   predicts the expected Western‑blot band** (M‑103 SOP is in‑repo), so this is biology the agent can
   *use*, not just print. Keyless APIs, cache to `fixtures/science-skills/<assayId>.json`, degrade to
   `null` — exactly the discipline `03 §10` already specifies.

2. **Seed assay steps from the literature via OpenAlex (or Europe PMC).** Query the canonical
   published indirect‑ELISA protocol for the target and use it to (a) sanity‑check the generated step
   DAG and (b) populate `protocolNotes[]` so the Faculty narration reads as real method, not abstract
   ops. Free key, cache + replay.

3. **Consume the *actual* `google-deepmind/science-skills` package**, not a hand‑rolled adapter.
   Install via `npx skills add google-deepmind/science-skills/` and call its UniProt/AlphaFold/OpenAlex
   skills from the enrichment pass. This is the difference between "we reimplemented a UniProt call"
   and "we **use the sponsor's Science Skills**" — the line a Track 3 judge is listening for.

### Tier 1 — Decorate the Diagnostician (Act 2) with biology

4. **Enrich break localization with reagent/assay context.** When the Diagnostician localizes a break
   to an op (e.g. a wash or antigen‑coat step), annotate the report with what that reagent/step *is*
   biologically (UniProt for the antigen, Reactome/GO for pathway context). Still purely explanatory;
   makes Act 2 land as science, not a stack trace.

5. **AlphaFold DB epitope‑accessibility annotation.** Pull the antigen's predicted structure and
   surface a one‑line "epitope region X is solvent‑accessible (pLDDT n)" QC note on the AssaySpec.
   Optional, cached, non‑blocking — but it visibly exercises AlphaFold, a marquee asset.

### Tier 2 — Exercise the *full* sponsor stack (ambitious, demo‑grade)

6. **Run a proposer worker inside Antigravity using Science Skills.** Today every worker is a Managed
   Agent sandbox. Make **one** worker an **Antigravity** session whose proposal step calls Science
   Skills to suggest a biology‑informed assay variant (e.g. a different antigen fragment from InterPro
   domains). Now the demo shows **all four** sponsor surfaces live: Antigravity + Science Skills +
   Managed Agents API + Gemini. (Scope risk: Antigravity is preview and not our build host — gate
   behind a fixture so the demo never depends on it.)

7. **Publish cellforge's assay‑grounding as a Science Skill ("ProofPack").** The old plan's best idea
   survives the pivot: package "compile an AssaySpec → grounded workcell design" as a `SKILL.md` and
   contribute it to / alongside `science-skills`. This flips us from **consumer to producer** of the
   sponsor ecosystem — the strongest possible "we used the stack" story, and a real artifact judges
   can install.

---

## 5. Honesty guardrails (do not violate when adding any of the above)

Carried forward verbatim from `03 §14` / `BUILD-GOAL.md`, because every recommendation here is
designed to respect them:

- **No database output may set `simPassed` or enter the `objective`.** The simulator is the only
  verifier; catalog/model facts are the only objective inputs. Biology grounds the *input* and
  *narration* only.
- **Everything degrades to `null`.** No key, no network, no fixture → the design, score, promotion,
  and demo are byte‑identical. The failure mode is "less narration," never "the swarm stops."
- **Replay‑first.** Cache every database call to committed fixtures keyed by `assayId`/query; the
  judging demo opens no socket.
- **Don't overclaim.** "We query UniProt/AlphaFold/OpenAlex via Science Skills to ground the assay
  biology" is true and sufficient. We never say the databases *verify* the design or that cellforge
  "already optimizes."
- **Keep the headline.** The contribution is still parallel‑design scaling + un‑gameable simulator +
  runnable artifact. Science assets are how we **earn the Track 3 framing**, not the thesis.

---

## 6. Concrete first move (one PR)

`feat: optional UniProt/InterPro assay-context enrichment at the nl_frontend seam`

- New `cellforge/science_skills.py`: `get_assay_context(antigen: str) -> AssayContext | None` —
  UniProt + InterPro lookups, on‑disk cache under `fixtures/science-skills/`, returns `None` on any
  failure.
- Wire it as an **optional** call in `nl_frontend.assay_spec_from_text` (off by default; flag/env to
  enable); attach `AssayContext` to the `AssaySpec` without changing its required contract.
- Commit a fixture for the M‑102 antigen so the path runs offline; one test asserting `None`‑degrade
  changes nothing downstream (mirrors `03 §13` acceptance).
- Stretch in the same PR: call the real `google-deepmind/science-skills` UniProt skill instead of a
  raw REST call, so the dependency on the sponsor package is literal.

This single PR moves Science Skills from **◐ garnish** to **● used**, exercises **2–3 named
databases live**, and touches **nothing** in the verifier — the lowest‑risk way to make the build
honestly a Track 3 build.

---

## Appendix — verified sources (web research, 2026‑05‑30)

- Science Skills: `github.com/google-deepmind/science-skills`; Gemini‑for‑Science I/O 2026 blog
  (`blog.google/innovation-and-ai/technology/research/gemini-for-science-io-2026/`); DeepMind
  whitepaper PDF "Science Skills for Antigravity." GA 2026‑05‑19, Apache‑2.0, `npx skills add`, `uv`.
- Databases: UniProt `rest.uniprot.org`; InterPro `ebi.ac.uk/interpro`; AlphaFold DB
  `alphafold.ebi.ac.uk/api`; AlphaGenome `github.com/google-deepmind/alphagenome` (key);
  ClinVar `eutils.ncbi.nlm.nih.gov` (keyless read); OpenAlex `api.openalex.org` (free key).
- Managed Agents / Interactions API: Gemini API `/v1beta/interactions`, `Api-Revision: 2026-05-20`,
  preview; **no fn‑call/SO/MCP in‑sandbox** — matches our existing worker contract.
- Antigravity: standalone agent IDE, free preview; hosts Science Skills; Gemini + Claude 4.6 +
  GPT‑OSS.

*Uncertainties flagged by research (carry into any build):* whether Science Skills exposes a REST API
vs. skills‑only; per‑skill key/rate‑limit specifics; whether Science Skills uses Claude‑Skills or
Antigravity‑Skills format natively; exact "30+" count (≈34 incl. utility tools); Managed‑Agents GA
pricing.
