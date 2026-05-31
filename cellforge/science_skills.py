"""Optional Science-Skills enrichment for the assay's biology.

This is the runtime *reader* half of cellforge's integration with the Google
DeepMind **Science Skills** GA library (``google-deepmind/science-skills``). The
*recorder* (``scripts/record_assay_context.py``) drives the real GA skill
scripts — UniProt, InterPro, AlphaFold DB, RCSB PDB, Europe PMC — and commits a
small ``assay_context.json`` per antigen under ``fixtures/science-skills/``. This
module loads that fixture and exposes it as an :class:`AssayContext`.

Why this layer exists (and what it deliberately does NOT do)
------------------------------------------------------------
The relevant Science Skills for an antibody-vs-antigen indirect ELISA are the
**protein** + **literature** ones — they ground the *antigen* (identity, mass,
domains, structure confidence) and the *method* (published protocols). They are
NOT genomic/variant/pathway tools, and they NEVER feed the solver, the
``objective``, or the ``opentrons_simulate`` verifier. Per
``docs/plans/quorum/03-science-skills-grounding.md`` §10/§14 this layer:

- grounds the assay **input** and decorates the Diagnostician **narration** only;
- is **replay-first** (reads committed fixtures; opens no socket at demo time);
- **degrades to ``None``** on any miss — a missing fixture means "less context,"
  never "the design changed" or "the run failed."

Public API::

    get_assay_context(accession) -> AssayContext | None
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

_REPO = Path(__file__).resolve().parent.parent
_DEFAULT_FIXTURES = _REPO / "fixtures" / "science-skills"


@dataclass(frozen=True)
class AssayContext:
    """Distilled, demo-safe biology for one assay antigen.

    Every field is derived from a real Science Skills query, captured at record
    time. ``source`` is ``'replay'`` when loaded from a committed fixture.
    """

    accession: str
    antigen: dict = field(default_factory=dict)
    domains: list[dict] = field(default_factory=list)
    structure: dict = field(default_factory=dict)
    literature: dict | None = None
    derived: dict = field(default_factory=dict)
    skills_used: list[str] = field(default_factory=list)
    provenance: str = ""
    source: str = "replay"

    # --- usable derived facts (not just printable trivia) ------------------- #

    @property
    def mol_weight_da(self) -> float | None:
        return self.antigen.get("mol_weight")

    @property
    def expected_western_band_kda(self) -> float | None:
        """Predicted SDS-PAGE / Western band for the antigen (mass / 1000).

        A real, checkable number a bench scientist uses to confirm the right
        protein ran — grounds the M-103 Western-blot sibling SOP.
        """
        return self.derived.get("expected_western_band_kda")

    def coating_mass_ng_per_well(self, conc_ug_per_ml: float = 10.0,
                                 volume_ul: float = 100.0) -> float:
        """Antigen mass coated per well at the SOP's 10 ug/ml x 100 ul/well.

        Independent of MW (mass-based), but exposed here so the enrichment can
        annotate the antigen-coat step with a concrete quantity.
        """
        return round(conc_ug_per_ml * (volume_ul / 1000.0) * 1000.0, 1)

    def domain_names(self, kinds: tuple[str, ...] = ("domain",)) -> list[str]:
        return [d["name"] for d in self.domains if d.get("type") in kinds]

    def structure_confidence_label(self) -> str | None:
        plddt = self.structure.get("mean_plddt")
        if plddt is None:
            return None
        if plddt >= 90:
            band = "very high"
        elif plddt >= 70:
            band = "confident"
        elif plddt >= 50:
            band = "low"
        else:
            band = "very low"
        return f"AlphaFold mean pLDDT {plddt} ({band})"

    def summary_lines(self) -> list[str]:
        """Human-readable enrichment for the run report / Diagnostician."""
        ag = self.antigen or {}
        lines = [
            f"- Antigen: **{ag.get('name')}** "
            f"({ag.get('gene')}, {ag.get('organism')}; UniProt {self.accession})",
            f"- Mass: {ag.get('mol_weight')} Da "
            f"-> expected Western band ~{self.expected_western_band_kda} kDa; "
            f"coat {self.coating_mass_ng_per_well()} ng/well at 10 ug/ml x 100 ul",
        ]
        doms = self.domain_names()
        if doms:
            lines.append(f"- Domains (InterPro): {', '.join(doms)}")
        conf = self.structure_confidence_label()
        if conf or self.structure.get("pdb_count") is not None:
            bits = [b for b in (conf,) if b]
            if self.structure.get("pdb_count") is not None:
                ids = ", ".join(self.structure.get("pdb_top_ids", [])[:4])
                bits.append(f"{self.structure['pdb_count']} experimental PDB structures"
                            + (f" (e.g. {ids})" if ids else ""))
            lines.append("- Structure: " + "; ".join(bits))
        lit = self.literature or {}
        if lit.get("hit_count") is not None:
            lines.append(f"- Literature (Europe PMC): {lit['hit_count']} papers for "
                         f"\"{lit.get('query')}\"")
            for ref in (lit.get("top") or [])[:3]:
                cite = ref.get("doi") or ref.get("pmid") or ""
                lines.append(f"  - {ref.get('year')}: {ref.get('title')} ({cite})")
        if self.skills_used:
            lines.append(f"- Grounded by Science Skills: {', '.join(self.skills_used)}")
        return lines


def get_assay_context(accession: str, *,
                      fixtures_dir: Path | str | None = None) -> AssayContext | None:
    """Load the committed Science-Skills enrichment for ``accession``.

    Returns ``None`` (never raises) when no fixture exists or it is malformed —
    the degrade-to-null contract. To (re)generate a fixture, run
    ``python scripts/record_assay_context.py <accession>``.
    """
    if not accession:
        return None
    root = Path(fixtures_dir) if fixtures_dir is not None else _DEFAULT_FIXTURES
    path = root / accession / "assay_context.json"
    if not path.is_file():
        return None
    try:
        d = json.loads(path.read_text())
    except (json.JSONDecodeError, OSError):
        return None
    return AssayContext(
        accession=d.get("accession", accession),
        antigen=d.get("antigen") or {},
        domains=d.get("domains") or [],
        structure=d.get("structure") or {},
        literature=d.get("literature"),
        derived=d.get("derived") or {},
        skills_used=d.get("skills_used") or [],
        provenance=d.get("provenance", ""),
        source="replay",
    )
