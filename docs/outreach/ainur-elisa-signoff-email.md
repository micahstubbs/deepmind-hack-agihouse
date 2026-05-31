# Email draft — ELISA encoding sign-off (to Ainur Nygmet)

> **Status:** Delivered instead as **GitHub issue
> [#2](https://github.com/micahstubbs/deepmind-hack-agihouse/issues/2)** (assigned
> @nygmeta) — her email isn't obtainable (GitHub private, nygmeta.com is a
> password-locked Squarespace site). This draft is retained as the content record.
> **labspine.ai is set up and verified on Resend** (DKIM + SPF), so
> `<…>@labspine.ai` can send if email is needed later.

**From:** Micah Stubbs <hello@labspine.ai>
**Reply-To:** hi@micah.fyi
**To:** Ainur Nygmet <TBD>
**Subject:** Sign-off needed: M-102 indirect ELISA encoding in cellforge

---

Hi Ainur,

Quick one that needs your domain expertise. For the cellforge demo (the
lab-automation cell agent), we picked **NCI SOP M-102 "Evaluation using Indirect
ELISA"** as the worked example the bench scientist describes, and we've now
encoded it end-to-end. Before we lean on it for the demo, I'd like your sign-off
on the science.

**What we decided and why (M-102 ELISA over the earlier CRISPR example):**
M-102 is a real, citable NCI Antibody Characterization Lab SOP, it's plate-based
and liquid-handler-friendly, and — usefully — every step maps cleanly onto our
pipeline. We traced it through the whole slice: plain-language SOP → structured
AssaySpec → constraint solver (instrument assignment + transport) → real
Opentrons protocol → simulation → the Diagnostician that localizes pipeline
breaks.

**What we built to support it:**
We added two operation types the system was missing — `incubate` and
`plate_read` — and modeled them on the actual equipment named in M-102: a
**Boekel Jitterbug shaker-incubator** (§8.1.3) for the timed binds and a
**BioRad iMark microplate reader** (§8.1.1) for the A450 readout. The encoded
assay runs the full sequence: antigen coat → block → 5 antibody dilutions in
duplicate → GAM-HRP secondary → TMB substrate → H₂SO₄ stop → read A450, with
washes between steps and the readout as the result the system reconciles
downstream.

**Where I'd value your sign-off specifically:**

1. **The assay sequence and step order** — is the coat → block → primary →
   secondary → substrate → stop → read flow faithful to how M-102 is actually
   run?
2. **Incubation times / temperatures** — we used representative holds (e.g. 60
   min binds, a shorter develop). Are these reasonable, or should they match
   specific M-102 values?
3. **Volumes** — coat ~50 µL, block/wash ~200 µL, antibodies ~100 µL, stop ~50
   µL. Sane for a 96-well indirect ELISA?
4. **The dilution series** — we currently model the 5 antibody dilutions in
   duplicate as a single "primary antibody" transfer over 8 sample wells. Is
   that an acceptable abstraction for the demo, or do you want the literal
   1:1K…1:10,000K series represented?
5. **Reader/incubator choices** — iMark for A450 and the Boekel Jitterbug for
   incubation match the SOP; flag if you'd model them differently.

No need for anything formal — a "looks right" or a list of corrections is
perfect. The encoding lives in the repo (`fixtures/assay_elisa_m102.json`) with
the rationale in `docs/plans/2026-05-30-lab-automation-cell-agent-design.md`
(the "SOP Decision Record" section).

Thanks!
— Micah
