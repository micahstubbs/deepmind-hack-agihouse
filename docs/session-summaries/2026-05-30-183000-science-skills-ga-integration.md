# Session Summary — Science Skills GA library integration

**Date:** 2026-05-30
**Issue:** `deepmind-hack-agihouse-qb9` (feature)

## Summary

Wired the Google DeepMind **Science Skills** GA library (`google-deepmind/science-skills`) into
cellforge so the project genuinely *uses* Track 3's marquee science assets. Selected the **relevant
subset** for an antibody-vs-antigen indirect ELISA (UniProt, InterPro, AlphaFold DB, RCSB PDB,
Europe PMC), recorded it live against the worked-example antigen **p53 / TP53 (UniProt P04637)**, and
surfaced it as an optional `--enrich` enrichment that grounds the assay biology without touching the
`opentrons_simulate` verifier.

## Completed work

- **Relevance triage (web + repo):** fetched the real 37-skill list from the GA repo; classified each
  against our actual workflow (antigen + antibody + assay method). Verdict: 5 core + a few secondary;
  the genomics/variant/expression/pathway/chemistry skills are *not* what we do. Written into
  `docs/plans/track3-sponsor-stack-integration.md` (§ relevance verdict).
- **Vendored + audited** the GA library to `vendor/science-skills` (gitignored). Security audit of the
  5 core skill scripts: CLEAN (thin REST clients, no subprocess/eval/exec, only public bio endpoints).
- **`scripts/record_assay_context.py`** — record-once orchestrator: drives the 5 GA skill scripts via
  `uv run` (sets `SCIENCE_SKILLS_USER_AGENT` to avoid EBI 403), distils a small `assay_context.json`.
- **`cellforge/science_skills.py`** — runtime reader: `get_assay_context(accession) -> AssayContext |
  None`; degrades to `None`; derived facts (`expected_western_band_kda`, `coating_mass_ng_per_well`,
  domain names, structure-confidence label, `summary_lines`).
- **Wiring:** optional `context` field on `AssaySpec` (inert to compile chain); `cellforge --enrich
  <ACC>` flag; report renders an "Assay biology (Science Skills enrichment)" section.
- **Fixture:** `fixtures/science-skills/P04637/assay_context.json` (committed) — p53: 43,653 Da →
  43.7 kDa band, 4 InterPro domains, AlphaFold mean pLDDT 75.06, 316 PDB structures, 329 Europe PMC
  papers. Raw provenance gitignored (regenerable).
- **Tests:** `tests/test_science_skills.py` — 10 tests incl. the **honesty invariant** (enrichment
  cannot change the compiled Process). Full suite: **309 → 319 passing**.

## Key design decision

Databases ground the **input** (antigen biology) and decorate the Diagnostician **narration**; the
simulator stays the **sole verifier**. Enforced by test, not just convention. This keeps the
un-gameable thesis intact while honestly exercising Science Skills + 5 databases.

## Verify

```bash
python -m pytest tests/test_science_skills.py -q
python -m cellforge.cli --assay fixtures/assay_elisa_m102.json --enrich P04637 --inject-break none
# (re-record live) python scripts/record_assay_context.py P04637
```

## Next session context

- Optional Tier 1/2 (see analysis doc): Diagnostician narration enrichment; AlphaFold epitope-
  accessibility note; publish cellforge's grounding as our own Science Skill (`workflow_skill_creator`).
- The literature query is broad p53; could tighten per-antibody for sharper top hits.
- Other antigens: run the record script with any UniProt accession to add a fixture.
