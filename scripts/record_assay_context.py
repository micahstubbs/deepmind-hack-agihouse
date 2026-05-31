#!/usr/bin/env python3
"""Record-once: run the Google DeepMind **Science Skills** GA library against a
UniProt accession and distil a cellforge ``AssayContext`` fixture.

This is the *live* half of cellforge's optional Science-Skills enrichment. It
drives the real GA skill scripts (vendored under ``vendor/science-skills``) as
subprocesses — UniProt, InterPro, AlphaFold DB, RCSB PDB, Europe PMC — captures
their raw outputs, and distils a small ``assay_context.json`` that the runtime
reader (``cellforge.science_skills.get_assay_context``) loads at demo time.

Design contract (mirrors docs/plans/quorum/03 §10 + §14):
- Databases ground the assay **input** (antigen biology) and decorate the
  Diagnostician **narration**. They NEVER touch the solver / objective /
  ``opentrons_simulate`` verifier.
- The fixture is committed so the demo runs **offline**; the runtime reader
  degrades to ``None`` when a fixture is absent.

Usage::

    python scripts/record_assay_context.py P04637 \
        --lit-query "p53 TP53 monoclonal antibody indirect ELISA"

Requires ``uv`` on PATH (the GA skills declare their own deps). The AlphaFold /
EBI endpoints reject an empty User-Agent, so a polite one is set automatically.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

_REPO = Path(__file__).resolve().parent.parent
_DEFAULT_SKILLS_DIR = _REPO / "vendor" / "science-skills" / "skills"
_USER_AGENT = "cellforge-quorum/0.1 (https://github.com/micahstubbs/deepmind-hack-agihouse)"

# The relevant subset for an antibody-vs-antigen indirect ELISA (see the
# relevance verdict in docs/plans/track3-sponsor-stack-integration.md).
SKILLS_USED = [
    "uniprot_database",
    "interpro_database",
    "alphafold_database_fetch_and_analyze",
    "pdb_database",
    "literature_search_europepmc",
]


def _run_skill(skills_dir: Path, skill: str, argv: list[str], capture_stdout=False):
    """Invoke a GA skill script via ``uv run`` inside its skill directory."""
    env = dict(os.environ, SCIENCE_SKILLS_USER_AGENT=_USER_AGENT)
    cwd = skills_dir / skill
    cmd = ["uv", "run", "--quiet", *argv]
    proc = subprocess.run(
        cmd, cwd=cwd, env=env, text=True,
        stdout=subprocess.PIPE if capture_stdout else None,
        stderr=subprocess.PIPE, timeout=300,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"{skill} failed (rc={proc.returncode}): {proc.stderr[-400:]}")
    return proc.stdout if capture_stdout else None


# --------------------------------------------------------------------------- #
# Per-skill fetch + distil
# --------------------------------------------------------------------------- #

def fetch_uniprot(skills_dir: Path, accession: str, raw_dir: Path) -> dict:
    out = _run_skill(
        skills_dir, "uniprot_database",
        ["scripts/uniprot_tools.py", "get", accession],
        capture_stdout=True,
    )
    (raw_dir / "uniprot.json").write_text(out)
    d = json.loads(out)
    feats = d.get("features", [])
    def _comment(kind: str) -> str | None:
        for c in d.get("comments", []):
            if c.get("commentType") == kind:
                texts = c.get("texts", [])
                if texts:
                    return texts[0].get("value")
        return None
    return {
        "name": d["proteinDescription"]["recommendedName"]["fullName"]["value"],
        "gene": (d.get("genes", [{}])[0].get("geneName", {}) or {}).get("value"),
        "organism": d.get("organism", {}).get("scientificName"),
        "length": d["sequence"]["length"],
        "mol_weight": d["sequence"]["molWeight"],
        "ptm_sites": sum(1 for f in feats if f.get("type") == "Modified residue"),
        "binding_sites": sum(1 for f in feats if f.get("type") == "Binding site"),
        "function": _comment("FUNCTION"),
    }


def fetch_interpro(skills_dir: Path, accession: str, raw_dir: Path) -> list[dict]:
    out_file = raw_dir / "interpro.jsonl"
    _run_skill(
        skills_dir, "interpro_database",
        ["scripts/interpro_client.py", "fetch", "entry",
         "--source_db", "interpro", "--linked_endpoint", "protein",
         "--linked_source_db", "uniprot", "--linked_accession", accession,
         "--limit", "50", "--output", str(out_file)],
    )
    domains = []
    for line in out_file.read_text().splitlines():
        if not line.strip():
            continue
        m = json.loads(line).get("metadata", {})
        domains.append({"accession": m.get("accession"), "name": m.get("name"),
                        "type": m.get("type")})
    return domains


def fetch_alphafold(skills_dir: Path, accession: str, raw_dir: Path) -> dict:
    with tempfile.TemporaryDirectory() as td:
        _run_skill(
            skills_dir, "alphafold_database_fetch_and_analyze",
            ["scripts/fetch_structure.py", accession, "-o", td],
        )
        meta_path = next(Path(td).glob("*metadata.json"))
        meta = json.loads(meta_path.read_text())
        if isinstance(meta, list):
            meta = meta[0]
    (raw_dir / "alphafold_metadata.json").write_text(json.dumps(meta, indent=1))
    return {
        "mean_plddt": meta.get("globalMetricValue"),
        "version": meta.get("latestVersion"),
        "model_created": meta.get("modelCreatedDate"),
    }


def fetch_pdb(skills_dir: Path, accession: str, raw_dir: Path) -> dict:
    out_file = raw_dir / "pdb.json"
    query = json.dumps({
        "type": "terminal", "service": "text",
        "parameters": {
            "operator": "exact_match", "value": accession,
            "attribute": "rcsb_polymer_entity_container_identifiers."
                         "reference_sequence_identifiers.database_accession",
        },
    })
    _run_skill(
        skills_dir, "pdb_database",
        ["scripts/search_pdb.py", "--query", query,
         "--return_type", "polymer_entity", "--rows", "25",
         "--output", str(out_file)],
    )
    d = json.loads(out_file.read_text())
    rs = d.get("result_set", [])
    # 'identifier' looks like '1A1U_1' (entry_entity); keep the 4-char entry id.
    top_ids = []
    for r in rs:
        eid = (r.get("identifier") or "").split("_")[0]
        if eid and eid not in top_ids:
            top_ids.append(eid)
    return {"pdb_count": d.get("total_count", len(rs)), "pdb_top_ids": top_ids[:10]}


def fetch_literature(skills_dir: Path, query: str, raw_dir: Path) -> dict:
    out_file = raw_dir / "europepmc.json"
    _run_skill(
        skills_dir, "literature_search_europepmc",
        ["scripts/europepmc_api.py", "search", query, "--output", str(out_file)],
    )
    d = json.loads(out_file.read_text())
    top = []
    for x in d.get("results", [])[:8]:
        top.append({
            "pmid": x.get("pmid"), "doi": x.get("doi"),
            "title": (x.get("title") or "").rstrip("."),
            "year": x.get("pubYear"), "source": x.get("source"),
        })
    return {"hit_count": d.get("hitCount"), "query": query, "top": top}


def _try(label: str, fn, *a):
    try:
        return fn(*a)
    except Exception as exc:  # degrade: a missing source is "less context", not a crash
        print(f"  [!] {label}: {exc}", file=sys.stderr)
        return None


def record(accession: str, lit_query: str, skills_dir: Path, out_root: Path) -> dict:
    acc_dir = out_root / accession
    raw_dir = acc_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    print(f"[*] Recording AssayContext for {accession} via Science Skills GA library")
    antigen = _try("uniprot", fetch_uniprot, skills_dir, accession, raw_dir)
    domains = _try("interpro", fetch_interpro, skills_dir, accession, raw_dir)
    structure = _try("alphafold", fetch_alphafold, skills_dir, accession, raw_dir) or {}
    pdb = _try("pdb", fetch_pdb, skills_dir, accession, raw_dir) or {}
    structure.update(pdb)
    literature = _try("europepmc", fetch_literature, skills_dir, lit_query, raw_dir)

    mw = (antigen or {}).get("mol_weight")
    context = {
        "accession": accession,
        "antigen": antigen,
        "domains": domains or [],
        "structure": structure,
        "literature": literature,
        "derived": {
            "expected_western_band_kda": round(mw / 1000.0, 1) if mw else None,
        },
        "skills_used": SKILLS_USED,
        "provenance": "google-deepmind/science-skills (GA library, vendored)",
        "recorded_at": datetime.datetime.now(datetime.timezone.utc)
        .isoformat(timespec="seconds"),
    }
    out_file = acc_dir / "assay_context.json"
    out_file.write_text(json.dumps(context, indent=2) + "\n")
    print(f"[+] Wrote {out_file}")
    return context


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("accession", nargs="?", default="P04637",
                   help="UniProt accession of the assay antigen (default: P04637 / p53)")
    p.add_argument("--lit-query",
                   default="p53 TP53 monoclonal antibody indirect ELISA",
                   help="Europe PMC literature query")
    p.add_argument("--skills-dir", type=Path,
                   default=Path(os.environ.get("SCIENCE_SKILLS_DIR", _DEFAULT_SKILLS_DIR)),
                   help="Path to the vendored science-skills/skills directory")
    p.add_argument("--out", type=Path, default=_REPO / "fixtures" / "science-skills",
                   help="Fixture output root")
    args = p.parse_args(argv)

    if not args.skills_dir.exists():
        print(f"error: skills dir not found: {args.skills_dir}\n"
              f"clone it: git clone --depth 1 "
              f"https://github.com/google-deepmind/science-skills.git "
              f"vendor/science-skills", file=sys.stderr)
        return 2

    ctx = record(args.accession, args.lit_query, args.skills_dir, args.out)
    ag = ctx.get("antigen") or {}
    print(f"\n[summary] {ctx['accession']}: {ag.get('name')} "
          f"({ag.get('length')} aa, {ag.get('mol_weight')} Da) | "
          f"{len(ctx['domains'])} InterPro entries | "
          f"pLDDT {ctx['structure'].get('mean_plddt')} | "
          f"{ctx['structure'].get('pdb_count')} PDB | "
          f"{(ctx['literature'] or {}).get('hit_count')} papers")
    return 0


if __name__ == "__main__":
    sys.exit(main())
