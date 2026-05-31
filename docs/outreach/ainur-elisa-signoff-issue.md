@nygmeta — requesting your domain sign-off on the ELISA worked example before we lean on it for the demo.

## Context

For the cellforge demo (the lab-automation cell agent), we picked **NCI SOP M-102 "Evaluation using Indirect ELISA"** as the worked example the bench scientist describes, and we've now encoded it end-to-end. We traced it through the whole slice: plain-language SOP → structured `AssaySpec` → constraint solver (instrument assignment + transport) → real Opentrons protocol → simulation → the Diagnostician that localizes pipeline breaks.

**Why M-102 ELISA (over the earlier CRISPR example):** it's a real, citable NCI Antibody Characterization Lab SOP, it's plate-based and liquid-handler-friendly, and every step maps cleanly onto our pipeline.

## What we built

We added two operation types the system was missing — `incubate` and `plate_read` — and modeled them on the actual equipment named in M-102: a **Boekel Jitterbug shaker-incubator** (§8.1.3) for the timed binds and a **BioRad iMark microplate reader** (§8.1.1) for the A450 readout. The encoded assay runs the full sequence:

> antigen coat → block → 5 antibody dilutions in duplicate → GAM-HRP secondary → TMB substrate → H₂SO₄ stop → read A450

with washes between steps, and the readout as the result the system reconciles downstream (robots → LIMS → bioinformatics).

## Where your sign-off would help

1. **Sequence / step order** — is coat → block → primary → secondary → substrate → stop → read faithful to how M-102 is actually run?
2. **Incubation times / temperatures** — we used representative holds (e.g. 60 min binds, a shorter develop). Reasonable, or should they match specific M-102 values?
3. **Volumes** — coat ~50 µL, block/wash ~200 µL, antibodies ~100 µL, stop ~50 µL. Sane for a 96-well indirect ELISA?
4. **Dilution series** — we currently model the 5 antibody dilutions in duplicate as a single "primary antibody" transfer over 8 sample wells. Acceptable abstraction for the demo, or do you want the literal 1:1K…1:10,000K series represented?
5. **Reader / incubator choices** — iMark for A450 and the Boekel Jitterbug for incubation match the SOP; flag if you'd model them differently.

Nothing formal needed — a "looks right" or a list of corrections is perfect.

## Where it lives

- Encoded assay: [`fixtures/assay_elisa_m102.json`](../../fixtures/assay_elisa_m102.json)
- Decision + rationale: [`docs/plans/2026-05-30-lab-automation-cell-agent-design.md`](../plans/2026-05-30-lab-automation-cell-agent-design.md) (the "SOP Decision Record" section)
- New action types / instruments: `cellforge/catalog.py` (`boekel_jitterbug`, `biorad_imark`), `cellforge/assay.py`, `cellforge/nl_frontend.py`
- SOP reference (incl. the cached M-102 text): [`docs/reference/sop-m102-elisa-and-equivalents.md`](../reference/sop-m102-elisa-and-equivalents.md)
