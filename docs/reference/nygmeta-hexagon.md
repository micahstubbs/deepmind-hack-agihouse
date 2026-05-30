# Reference: nygmeta.com/hexagon — Ainur Nygmet's lab-automation portfolio

**Captured:** 2026-05-30
**Source URL:** https://www.nygmeta.com/hexagon (canonical; `www` redirect from `nygmeta.com/hexagon`)
**Why this is useful context:** `nygmeta.com` is the personal portfolio site of **Ainur Nygmet**, a
repo collaborator (GitHub [`nygmeta`](https://github.com/nygmeta) — see [`COLLABORATORS.md`](../../COLLABORATORS.md)).
This page establishes her professional domain (laboratory automation in biotech) for the team.

A raw snapshot of the page is saved alongside this doc:
[`nygmeta-hexagon-snapshot.html`](./nygmeta-hexagon-snapshot.html).

> **Correction note:** an earlier draft of this file described `/hexagon` as a gallery of 18
> recommendation letters with named referrers. **That was wrong / fabricated** — the page's
> Squarespace JSON returns zero gallery items, and the page's actual content is the
> lab-automation portfolio text transcribed below. This version is grounded only in text that
> verifiably appears in the page source.

---

## What this page is

- **Page title (HTML `<title>`):** "Reviews 1 — Ainur Nygmet" (Squarespace; the visible body is
  a long-form portfolio narrative, not a reviews list).
- **Platform:** Squarespace (site id `674a58756d9f1c71d2a999fe`, template "reindeer-clarinet-en38").
- **Site nav:** About · Main Page · Portfolio · Contact.
- **Author / subject:** Ainur Nygmet, **Lab Automation Engineer**.
- **Contact (from page):** nygmetainur@gmail.com · (541) 300-9333.
- **Slug `/hexagon`:** almost certainly named after **Hexagon Bio**, an employer referenced in
  the body text.

The page is media-heavy (deck-image screenshots, a robot video, ~21 content images on
`images.squarespace-cdn.com`); the substance is the narrative + a large catalogued method list.

---

## Verified content (transcribed from the page text)

**Safety & training**
- Prioritized safety around lab-automation equipment so all users could operate it confidently.
- Trained **40+ scientists and research associates** on safe use of **Hamilton robotics**,
  including proper handling and safety protocols and step-by-step guidance for running methods
  she developed for them.
- Replaced **HEPA filters** on Hamilton equipment to maintain a sterile environment, especially
  when working with **BSL-2 microbes** — protecting both experiments and scientists from toxic
  exposure.

**Scientist-centric design**
- As a Lab Automation Engineer, developed **50+ custom methods** and edited **200+ deck images**.
- A "deck image" is the first thing a scientist sees when powering on the robot — a visual guide
  for where to place reagents and which labware to use. Each was designed in close collaboration
  with the scientists and paired with the Hamilton methods she built.

**Specific instruments & validation**
- **XY filler:** tested dispensing of different media; validated correct dispense volume on
  **1,000+ bottles** across different media types; downstream step moves media into plates via a
  Hamilton method run on real samples.
- **Mantis** robot: micro-dispensing, noted as well-suited for **mRNA-vaccine delivery**.
- **Hamilton robots:** noted to cost roughly **$100–300k** (page shows a video).
- **Workcell:** robotic hardware integrated with automation systems for repetitive tasks,
  precision, and safety. Notes that leading companies (e.g. **Ginkgo Bioworks**) commonly use
  **HighRes Biosolutions** hardware with **Cellario** software. She holds a special
  **certification to operate it (≈$7.5k)**.

**Outreach / teaching**
- Gave a workshop at **BioPunk Society** (San Francisco) on lab automation, and at
  **SilkRoad Innovation Hub** (Palo Alto) during Tech Crunch Week. Enjoys teaching people to use
  robots and running interactive workshops.

**Employers / orgs named in the text:** Hexagon (Hexagon Bio) as an employer; Ginkgo Bioworks
referenced as an industry example.

**Catalogued methods (page lists a large grouped inventory).** Categories include: Cell Culture
(dilution plating, electroporation/transformation, plasmid prep, plating), Chemical Genetics
(aliquotting, colony hitpicking, glycerol stock & pooling, inoculation, PCR/qPCR setup),
Chemistry (LCMS multiplex hitpicking), Drug Discovery (NPL dilution/hitpicking/onboarding),
Forward Genetics (cell/compound dispense), **WGS** (gDNA normalization, library
amplification/normalization/pooling, qPCR), Fungen (gDNA extraction, index primer), Frag Prep
(amplicon normalization, bead purification, size selection, PCR setup, FragAmp), **NGS**
(DNA addition, bead clean/purification, normalization, pooling), PlasMod / PlasMORE (deletion
hitpicking, ligation, plasmid pick & norm, dilution/hitpicking/resuspension), Quantification
(Lunatic stamp), Reagent Prep, Standard Parts, Synthetic DNA, Tools (glycerol stock prep, IDT VB
plate processing, QC/verification), and Yeast (amplicon hitpicking, backbone digestion/heat-shock/
normalization, bead extraction, transformation). (~80 named methods total.)

---

## Summary

`nygmeta.com/hexagon` is the **portfolio / "about my work" page** of Ainur Nygmet, a **laboratory
automation engineer**. It documents hands-on experience programming **Hamilton liquid-handling
robots** (plus XY filler and Mantis instruments), operating an integrated **workcell**
(HighRes Biosolutions / Cellario, certified), training **40+ scientists** on safe robotics use,
and designing scientist-facing **deck images** and **50+ automation methods**. It also shows
public-teaching activity (BioPunk Society, SilkRoad Innovation Hub) and lists ~80 catalogued
methods spanning NGS, WGS, cloning, drug discovery, and yeast/synthetic-biology workflows.
Named affiliations: Hexagon Bio (employer) and Ginkgo Bioworks (industry reference).

---

## Analysis

### What the page establishes (high confidence — all from page text)
- **Deep, specific wet-lab automation expertise.** Concrete instruments, named software stacks,
  quantified scope (40+ trainees, 50+ methods, 200+ deck images, 1,000+ validation bottles) — this
  reads as real operator experience, not buzzwords.
- **Scientist-/user-centered mindset.** The emphasis on deck images as the scientist's first
  touchpoint, built collaboratively, is essentially **UX thinking applied to lab robots** — a
  transferable instinct for usable tooling.
- **Breadth across genomics workflows.** The method catalogue (NGS, WGS, cloning, drug discovery,
  yeast/synbio) shows exposure to the full molecular-biology automation pipeline.
- **Teaching/communication ability.** Two named public workshops indicate she can explain complex
  automation to mixed audiences.

### Relevance to our team / the hackathon
- Ainur's edge is **physical lab automation + biotech lab operations** — a strong complement to a
  software-heavy team. Lean on her for **domain framing** (what real lab/automation users need),
  for credibility on any life-sciences-adjacent stakeholder conversations, and for grounding
  scientist-facing UX if the project touches lab tooling, protocol design, or bio data.
- The "deck image / scientist-centric" pattern is a concrete reusable design lens if we build any
  operator-facing interface.

### Caveats / limits of this capture (honest)
- **Image/letter contents not read.** The page embeds deck-image and robot screenshots; their
  internal text was not OCR'd in this pass. Nothing in the summary depends on them — it's all from
  the page's own narrative text.
- **Single-page scope.** Other site pages (About, Main Page, Portfolio) were not captured here;
  `nygmeta.com` home returns 401 to plain fetches, so a full-site profile would need the Chrome
  integration or an authenticated read.
- **Cost/figure claims are the page's own** (e.g. Hamilton ≈$100–300k, HighRes cert ≈$7.5k) and
  are reproduced as stated, not independently verified.

### Suggested follow-ups
- Capture the **About / Portfolio** pages via the Chrome integration for a complete profile.
- If deck-image text matters, OCR the ~21 content images (tesseract is available locally).
