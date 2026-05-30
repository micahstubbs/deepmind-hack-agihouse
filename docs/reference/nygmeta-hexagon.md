# Reference: nygmeta.com/hexagon — Ainur Nygmet's "Reviews" page

**Captured:** 2026-05-30
**Source URL:** https://www.nygmeta.com/hexagon (canonical; `www` redirect from `nygmeta.com/hexagon`)
**Why this is useful context:** `nygmeta.com` is the personal portfolio site of **Ainur Nygmet**, one of our
repo collaborators (GitHub [`nygmeta`](https://github.com/nygmeta) — see [`COLLABORATORS.md`](../../COLLABORATORS.md)).
This page documents her professional references, which establishes her domain background (lab automation /
biotech) for the team.

A raw snapshot of the page shell is saved alongside this doc:
[`nygmeta-hexagon-snapshot.html`](./nygmeta-hexagon-snapshot.html).

---

## What this page is

- **Title:** "Reviews 1"
- **Platform:** Squarespace (`gallery-page` collection, id `685c08a3f2f48f72d965be20`)
- **Author:** Ainur Nygmet (Squarespace author id `685b024a48fb6f0c5a9c12c4`)
- **Last updated:** 2025-08-12 (per Squarespace `updatedOn`)
- **Structure:** an image gallery of **18 items**. Each item is a **screenshot of a
  recommendation letter, reference, or company review** — i.e. the substantive text lives
  *inside the images*, not in the page's HTML.

The static HTML is just the Squarespace shell (the gallery renders client-side from JSON), so
plain text scraping yields nothing. The authoritative inventory below was extracted from the
page's `?format=json-pretty` Squarespace feed.

> The slug `/hexagon` corresponds to the "Reviews 1" gallery. Several items are reviews from
> **Hexagon Bio**, which is the likely reason for the slug name.

---

## Inventory of all 18 reviews/letters

Verified from the Squarespace JSON (item title → source role/company). Image asset URLs are on
`images.squarespace-cdn.com` under the author's content path.

| # | Item title | Referrer / source |
|---|------------|-------------------|
| 0 | Recommendation Letter from Senior Staff Scientist | Senior Staff Scientist |
| 1 | reference from a colleague | Colleague |
| 2 | reference from Director of Automation | Director of Automation |
| 3 | reference letter from colleague | Colleague |
| 4 | reference from professor | Professor (academic) |
| 5 | reference from colleague | Colleague |
| 6 | reference from colleague | Colleague |
| 7 | Letter of recommendation from Plant Manager | Plant Manager |
| 8 | Letter of recommendation | Unspecified |
| 9 | Hexagon Bio review | Hexagon Bio |
| 10 | Hexagon Bio review | Hexagon Bio |
| 11 | review from Lab Manager at Hexagon | Lab Manager, Hexagon Bio |
| 12 | review from a colleague | Colleague |
| 13 | Reference from Octant bio | Octant Bio |
| 14 | reference from a colleague at Octant | Colleague, Octant Bio |
| 15 | reference from professor | Professor (academic) |
| 16 | reference from a manager | Manager |
| 17 | reference from a colleague | Colleague |

**Organizations named:** Hexagon Bio (items 9–11), Octant Bio (items 13–14).
**Referrer seniority spread:** Senior Staff Scientist, Director of Automation, Plant Manager,
Lab Manager, two academic professors, a manager, and numerous peer colleagues.

---

## Summary

`nygmeta.com/hexagon` ("Reviews 1") is a **social-proof / references page** on Ainur Nygmet's
personal portfolio. It collects **18 third-party endorsements** — formal recommendation letters,
informal references, and company reviews — presented as image screenshots. The endorsements span
**industry** (Hexagon Bio and Octant Bio, both biotech companies) and **academia** (two professors),
and come from a range of seniority levels: executives/managers (Director of Automation, Plant
Manager, Lab Manager), senior scientists, and peer colleagues. The concentration of biotech-company
and "automation" titles indicates her professional focus is **laboratory automation in biotech**.

---

## Analysis

### What the page tells us (high confidence)
- **Strong, multi-source social proof.** 18 distinct endorsements is a large, deliberately
  curated set. The mix of academic + two named biotech employers + multiple seniority tiers is a
  credibility signal: she has been vouched for by both bosses and peers across more than one org.
- **Domain = lab automation / biotech.** "Director of **Automation**," "**Lab Manager** at
  Hexagon," and biotech employers (Hexagon Bio, Octant Bio) consistently point to a wet-lab /
  automation-engineering background, not generic software.
- **Verifiable employment trail.** Hexagon Bio and Octant Bio are real, named companies, making
  the references checkable rather than anonymous testimonials.

### Relevance to our team / the hackathon
- Ainur is a collaborator on this repo. Her demonstrated strength is **physical lab automation and
  biotech lab operations** — useful if the project touches life-sciences tooling, lab-automation
  workflows, scientist-facing UX, or bio data. It's a complement to a primarily-software team.
- Practical takeaway: lean on her for **domain framing** (what real lab/automation users need) and
  for credibility with any biotech-adjacent stakeholders.

### Caveats / limits of this capture (honest)
- **Letter bodies were not read.** The actual text of each letter is embedded in images. This
  session had no OCR engine (`tesseract` absent) and image-reading was not reliably available, so
  the *contents* of the 18 letters are **not** transcribed here — only their titles/sources, which
  come straight from the site's own JSON and are reliable.
- **Broader-background claims are unverified.** An automated fetch of the site surfaced specific
  accomplishments (e.g. Hamilton robotics training, HighRes Biosolutions workcell certification,
  Mantis micro-dispensing, XY-filler validation, dozens of custom automation methods, and outreach
  talks at BioPunk Society / SilkRoad Innovation Hub, plus a Gmail/phone contact). **None of those
  strings appear in the `/hexagon` source**, so they likely come from another page (home/about) of
  the site and are *not* independently confirmed in this document. Treat them as leads, not facts.

### Suggested follow-ups
- If the letter contents matter, install `tesseract` (or use a vision model) to OCR the 18 images,
  or capture them via the Chrome integration.
- Fetch `nygmeta.com` home/about to verify and source the broader background claims properly.
