# M-102 Indirect ELISA — incubation times, the incubator fork, and what cellforge encodes

**Source:** NCI ACL SOP **M-102.3** "Evaluation using Indirect ELISA"
(`docs/reference/sops/text/M-102.3-indirect-elisa.txt`).
**Related:** GitHub issue **#2** (domain sign-off, @nygmeta), the fixture
`fixtures/assay_elisa_m102.json`, and the catalog incubator
`cellforge.catalog.thermofisher_incubator`.

## 1. The literal SOP incubation steps

| Step | SOP § | Time | Temperature / motion | Equipment implied |
|------|-------|------|----------------------|-------------------|
| Antigen coat | 6.2.7 | **1 hour** (warm) **— OR —** **16–24 hours** (cold) | 37 °C, mild shaking @ 350 RPM **— OR —** 4–8 °C, no shaking | shaker-incubator **OR** cold storage (4 °C) |
| Block | 6.2.10 | 30 min – 1 hour | 37 °C, mild shaking @ 350 RPM | shaker-incubator |
| Primary antibody | 6.3.2 | 30 min – 1 hour | 37 °C, shaking @ 350 RPM | shaker-incubator |
| Secondary (GAM/GAR-HRP) | 6.4.3 | 30 min – 1 hour | 37 °C, mild shaking @ 350 RPM | shaker-incubator |
| TMB develop | 6.5.2 | ~5 min (up to +2 min for weak antibodies) | room temperature | bench (no incubator) |

Washes (§6.2.8 etc.) are 3× 250 µL/well PBS-T on the BioTek microplate washer
between every bind; they are not timed incubations.

> Reader note: M-102.3 §6.5.4 names a **Tecan** microplate reader for the A450
> read, whereas the older M-102.1 / our catalog use a **BioRad iMark** (§8.1.1).
> Minor version drift — flagged for sign-off, not load-bearing for incubation.

## 2. Why the agent couldn't pick a time: the incubator fork

The antigen coat (§6.2.7) is the only step with **two valid paths that use two
different instruments**:

- **Warm path** — 1 hour @ 37 °C with shaking, on a shaker-**incubator**.
- **Cold path** — 16–24 hours @ 4–8 °C, static, in **cold storage** (a fridge).

A solver/agent cannot choose a single `duration_min` for the coat without first
deciding *which incubator the cell has*: the duration is a property of the
temperature path, not a free parameter. The other three binds are ranges
(30 min – 1 hour), which also need a point value chosen.

## 3. The bug this produced

The original `fixtures/assay_elisa_m102.json` coat step was:

```json
{ "id": "incubate_coat", "duration_min": 60, "temp_c": 4 }
```

This mixes the two paths — the **cold** temperature (4 °C) with the **warm**
duration (60 min). Biologically incoherent: a 4 °C coat needs an overnight
(16–24 h) hold, not 60 minutes. It is the "doesn't know which incubator to
choose" ambiguity showing up as a silently wrong fixture.

## 4. Decision (resolved)

Direction from the assay domain expert on issue #2 — @nygmeta: *"We need
thermofisher incubator or just use Automata workflow"* — and from the project
owner: *"use any thermofisher incubator; you decide the time, so long as we use
a thermofisher incubator."*

So the demo cell:

- **Incubator:** Thermo Scientific **Cytomat 2C450-Shaker** — an automation-grade
  heated shaker-incubator (`cellforge.catalog.thermofisher_incubator`), replacing
  the SOP-named Boekel Jitterbug in `default_cell_instruments()`. The Boekel
  function is retained in the catalog as an alternative.
- **Path:** the **warm** coat (1 h @ 37 °C), so a *single* incubator runs every
  bind. The cold-overnight coat is deliberately not modeled (it would require a
  separate 4 °C cold-storage instrument the cell does not have).
- **Chosen times** (all within SOP ranges):

| Fixture step | Encoded | SOP basis |
|--------------|---------|-----------|
| `incubate_coat` | 60 min @ 37 °C | §6.2.7 warm option ("one hour at 37 °C") |
| `incubate_block` | 60 min @ 37 °C | §6.2.10 (30–60 min) → top of range |
| `incubate_primary` | 60 min @ 37 °C | §6.3.2 (30–60 min) → top of range |
| `incubate_secondary` | 60 min @ 37 °C | §6.4.3 (30–60 min) → top of range |
| `develop` | 5 min @ 25 °C (RT) | §6.5.2 ("usually 5 minutes") |

The coherence invariant — no cold temperature paired with a short hold — is now
pinned by `tests/test_elisa.py::test_incubation_steps_are_temperature_time_coherent`
and `::test_default_cell_incubator_is_thermofisher`.

## 5. Still open for domain sign-off (issue #2)

1. Confirm the **warm coat path** (1 h @ 37 °C) is acceptable for the demo vs. the
   cold-overnight option.
2. Confirm 60 min (top of the 30–60 min range) for block / primary / secondary.
3. Reader identity — Tecan (M-102.3) vs. BioRad iMark (M-102.1 / catalog).
4. The dilution-series abstraction (single primary transfer vs. literal
   1:1K…1:10,000K series) — unchanged from the original issue.
