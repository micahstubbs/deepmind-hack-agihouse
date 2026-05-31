# SOP Reference: M-102 Indirect ELISA + equivalent public docs

**Date:** 2026-05-30
**Source PDF:** raw PDFs are not tracked in this public-ready repository. Use the
derived text artifacts under `docs/reference/sops/text/` or fetch the original
public SOP from its source if needed.
**Origin:** NCI **CPTAC Antibody Characterization Laboratory (ACL)**, Frederick National Laboratory.
The whole SOP suite is public at **antibodies.cancer.gov** (portal) / proteomics.cancer.gov.
**Why useful:** these are real, citable wet-lab SOPs — exactly the grounding a cellforge "worked
example" needs (NL SOP → AssaySpec → solver → Opentrons compile → Diagnostician). See review
finding **F1**/issue `s4o` (the CRISPR example may be swapped for a cleaner one; **indirect ELISA is
a strong candidate** — plate-based, liquid-handler-friendly, fully specified).

---

## What M-102 is

| Field | Value |
|-------|-------|
| Title | Evaluation using Indirect ELISA |
| SOP # | **M-102** (this copy: version 1, "M-102.1", approved Feb 6 2009) |
| Author | R. Saul / G. Whiteley |
| Purpose | Characterize purified **monoclonal antibody** reactivity to recombinant antigens |
| Readout | Indirect ELISA, GAM-HRP secondary, TMB substrate, A450 on a BioRad iMark reader |

**Assay shape (liquid-handler-relevant):** 96-well plate; antigen coat (10 µg/ml) → block (PBST-BSA)
→ 5 antibody dilutions in duplicate (1:1K…1:10,000K) → GAM-HRP secondary (1:7500) → TMB → H₂SO₄
stop → read A450. Lots of transfer/mix/incubate/wash steps — maps cleanly onto an Opentrons-style
liquid-handler process.

---

## SOPs / documents M-102 references (and equivalent public docs)

M-102's own **§7.4.5** and **§8 Referenced Documents** point to one sibling SOP plus equipment
manuals. "Equivalent doc for each" = the canonical public version on the NCI portal.

| Referenced in M-102 | What it is | Equivalent public doc (found) |
|---|---|---|
| **SOP D-100** — "Data reduction of Indirect ELISA results" (§7.4.5, §8.1.5) | The data-reduction SOP that consumes M-102's A450 readings | **Not published on the public portal** (verified 2026-05-30, issue `p65`/`1pe`). The antibody detail pages (e.g. CPTC-NF1-1) and the DCTD reagents page list only the **method** SOPs (M-series + equipment) under `file/download/characterization_image_sop/…`; no D-series / data-reduction SOP is exposed. D-100 is an internal SOP cited *inside* M-102.1 but not downloadable — obtaining it needs the ACL contact listed by the source. |
| Equipment: BioRad iMark microplate reader manual (§8.1.1) | Vendor operation manual | BioRad product documentation (vendor site) |
| Equipment: BioRad Immunowash washer manual (§8.1.2) | Vendor operation manual | BioRad product documentation (vendor site) |
| Equipment: Boekel Jitterbug shaker/incubator manual (§8.1.3) | Vendor operation manual | Boekel Scientific product documentation (vendor site) |
| Consumable: Pierce 1-Step TMB Turbo Substrate IFU (§8.1.4) | Instructions-for-use | Thermo/Pierce cat. #34022 product page |

**Newer version of M-102 itself:** the portal now hosts **M-102.3** (6 pages) — a later revision of
this same ELISA SOP. Our PDF is the older **M-102.1**.
Download: `antibodies.cancer.gov/file/download/characterization_image_sop/f46ca0a1796952c8e92a07cc4d4e9f2a`

> **Version note (verified via OCR of the cached M-102.3 fixture):** M-102.3 **dropped the explicit
> "D-100" reference**. Where M-102.1 §7.4.5/§8.1.5 says "Perform data reduction according to SOP
> D-100", M-102.3 instead says generically "Perform data analysis as described in the SOP for data
> analysis" / "the data analysis spreadsheet" — no SOP number. So the **D-100 citation is specific to
> the M-102.1 era**. Capturing D-100 (issue `1pe`) is still worthwhile for the M-102.1 worked example,
> but note it may be superseded by a spreadsheet-based workflow in the current revision.

---

## The broader NCI ACL SOP suite (the "M-series" + others)

The ACL characterizes every antibody with an SOP-driven battery: SDS-PAGE, Western blot, ELISA, IHC,
SPR/BLI, immuno-MS, RPPA. Equivalent public SOPs confirmed on antibodies.cancer.gov include:

| SOP # | Title / method | Public download (antibodies.cancer.gov/file/download/characterization_image_sop/…) |
|---|---|---|
| **M-102** | Evaluation using Indirect ELISA (this doc) | `e4795ed47b3aef0a402939ebbe36f0a1` (M-102.1) · `f46ca0a1796952c8e92a07cc4d4e9f2a` (M-102.3) |
| **M-103** | Evaluation using **Western Blot** | `b367b4a842bf659e980a30556dc349b3` (M-103.1) · `10629af866514826ad28b9cb62c78ee5` (M-103.2) |
| **M-105** | **Reverse Phase Protein Array** (RPPA) suitability | (referenced in antibody records) |
| **M-106** | **Immunohistochemistry** (IHC) | (referenced in antibody records) |
| **M-121** | (1-page SOP) | `2b9c44e43c5c9761c168c019666b3d8f` |
| **M-125** | (6-page SOP) | `5887a36ff64746acf9caf36d4215e77c` |
| **M-136** | (4-page SOP) | `4edd50d3901cbb2cb192982032d22b1b` |
| **M-137** | (5-page SOP) | `e542532c6cb33abbc7381ed75dbee05f` |
| **M-140** | (31-page SOP) | `ccb91fc3f4b18f001f0355f443b265e9` |
| **M-146** | (16-page SOP) | `c01d857693158e608ec9c394750a18a6` |
| **M-147** | (7-page SOP) | `7e309aa7ce42cfb0a1d4d5946239a334` |
| **R-119** | vendor SOP series | `a9d3e3989dba311edf588ca02ef1331d` (vendor_sop path) |
| **D-100** | Data reduction of Indirect ELISA results | **not on public portal** — internal SOP cited by M-102.1 §7.4.5/§8.1.5; needs ACL contact (see `1pe`) |
| **M-102 (newer)** | Evaluation using Indirect ELISA (current antibody-page variant) | `7e635b4a142e5d6ac711c79a77a2e203` (253.7 KB, linked from CPTC-NF1-1) |

Modern method SOPs also seen on antibody detail pages (e.g. CPTC-NF1-1): **BLI (Octet Red96e)**,
**SPR (Biacore T200)**, **Imaging Mass Cytometry (Maxpar labeling + FFPE staining)**, **IHC of
NCI60 CMA/TMA**, **Human Protein Atlas evaluation**, **IF (EVOS M5000)**, **Indirect ELISA**,
**Well-base RPPA**, **Western Blot**, **intact-protein immunoprecipitation**.

---

## Cached SOP text fixtures (OCR / text extraction — issue `p65`)

Searchable/citable text for every SOP PDF cached in this repo lives under
`docs/reference/sops/text/`:

| Text fixture | Source PDF | Method |
|---|---|---|
| `M-102.1-indirect-elisa.txt` | M-102 Indirect ELISA source PDF (v1, 5 pp.; raw PDF not tracked) | `pdftotext` (this PDF has a clean text layer; no OCR needed) |
| `M-102.3-indirect-elisa.txt` | M-102 Indirect ELISA source PDF (v3, 6 pp.; raw PDF not tracked) | tesseract OCR (commit 301d43c) |
| `M-103.2-western-blot.txt` | M-103 Western Blot source PDF (v2; raw PDF not tracked) | tesseract OCR (commit 301d43c) |

The M-102.1 text confirms the worked example's instrument grounding: §8.1.1 names
the **BioRad iMark** microplate reader and §8.1.3 the **Boekel Scientific Jitterbug**
shaker/incubator — exactly the `biorad_imark` / `boekel_jitterbug` catalog
instruments encoded for the `plate_read` / `incubate` actions (issue `iyq`).

## Honest gaps (what I did NOT fully resolve)

- **D-100 is not obtainable from public sources** (verified 2026-05-30). It is an
  internal data-reduction SOP cited by M-102.1 (§7.4.5/§8.1.5) but is **not** among
  the method SOPs the portal exposes for download; the antibody detail pages and the
  DCTD reagents page list only M-series + equipment SOPs. So there is no PDF to OCR
  until someone obtains it from the ACL contact listed by the source —
  this is the live blocker on `1pe`, and therefore on the D-100 half of `p65`.
  (Note M-102.3 already dropped the explicit D-100 citation in favor of a generic
  "data analysis spreadsheet", so D-100 may be effectively superseded.)
- **Other portal SOP PDFs are image-based** (scanned) — `tesseract` (installed) is
  the path for any we choose to cache and transcribe later.
- Titles for M-121/125/136/137/140/146/147 are not all confirmed (numbers + page counts + URLs only).

## Suggested next steps (handed to beads)

1. Capture the **D-100** download URL (portal browse) and save the PDF as a grounding fixture.
2. Decide whether **indirect ELISA (M-102)** replaces CRISPR as the cellforge worked-example SOP
   (relates to `s4o`); if yes, encode M-102 as an `AssaySpec` fixture.
3. Optionally OCR + cache the sibling SOP PDFs (D-100, M-103) as reference fixtures.

## Sources

- [CPTAC Antibody Portal — characterization process](https://proteomics.cancer.gov/antibody-portal/about/antibody-characterization-process)
- [Antibody Characterization Lab](https://proteomics.cancer.gov/antibody-portal/about/antibody-characterization-lab)
- [M-102.1 ELISA SOP (download)](https://antibodies.cancer.gov/file/download/characterization_image_sop/e4795ed47b3aef0a402939ebbe36f0a1)
- [M-102.3 ELISA SOP (download)](https://antibodies.cancer.gov/file/download/characterization_image_sop/f46ca0a1796952c8e92a07cc4d4e9f2a)
- [M-103 Western Blot SOP (download)](https://antibodies.cancer.gov/file/download/characterization_image_sop/10629af866514826ad28b9cb62c78ee5)
- [CPTC-NF1-1 antibody detail (method SOP list)](https://antibodies.cancer.gov/detail/CPTC-NF1-1)
- [DCTD antibody characterization program](https://dctd.cancer.gov/drug-discovery-development/reagents-materials/antibodies/characterization-program)
