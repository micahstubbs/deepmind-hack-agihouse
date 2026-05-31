"""Tests for the Science-Skills assay-biology enrichment layer.

Covers the contract from docs/plans/quorum/03 §10/§14:
  - the committed p53 (P04637) fixture loads into a usable AssayContext;
  - derived facts (expected Western band, coating mass) are real numbers;
  - the layer **degrades to None** on a missing/malformed fixture;
  - the HONESTY INVARIANT: attaching an AssayContext to a spec can NEVER change
    the compiled Process — biology grounds the input, it does not design.
"""

from __future__ import annotations

import json

import pytest

from cellforge.assay import AssaySpec, build_process
from cellforge.science_skills import AssayContext, get_assay_context


# --------------------------------------------------------------------------- #
# Fixture load + usable derived facts
# --------------------------------------------------------------------------- #

def test_p53_fixture_loads_real_biology():
    ctx = get_assay_context("P04637")
    assert ctx is not None, "committed P04637 fixture should load"
    assert ctx.source == "replay"
    assert ctx.antigen["mol_weight"] == 43653
    assert ctx.antigen["gene"] == "TP53"
    # The GA library is the provenance, and the relevant skill subset was used.
    assert "uniprot_database" in ctx.skills_used
    assert "interpro_database" in ctx.skills_used


def test_expected_western_band_is_a_real_number():
    ctx = get_assay_context("P04637")
    # 43653 Da -> 43.7 kDa, the band a scientist confirms on the M-103 Western.
    assert ctx.expected_western_band_kda == pytest.approx(43.7, abs=0.1)


def test_coating_mass_matches_sop_geometry():
    ctx = get_assay_context("P04637")
    # SOP M-102: 10 ug/ml x 100 ul/well = 1000 ng/well (mass-based, MW-free).
    assert ctx.coating_mass_ng_per_well() == pytest.approx(1000.0)


def test_interpro_domains_present():
    ctx = get_assay_context("P04637")
    names = ctx.domain_names()
    assert names, "p53 should have InterPro domains"
    assert any("DNA-binding" in n for n in names)


def test_structure_confidence_label():
    ctx = get_assay_context("P04637")
    label = ctx.structure_confidence_label()
    assert label is not None and "pLDDT" in label


def test_summary_lines_mention_science_skills():
    ctx = get_assay_context("P04637")
    blob = "\n".join(ctx.summary_lines())
    assert "Science Skills" in blob
    assert "UniProt P04637" in blob


# --------------------------------------------------------------------------- #
# Degrade-to-None contract
# --------------------------------------------------------------------------- #

def test_unknown_accession_returns_none():
    assert get_assay_context("NOTREAL999") is None


def test_empty_accession_returns_none():
    assert get_assay_context("") is None


def test_malformed_fixture_returns_none(tmp_path):
    acc = tmp_path / "BADACC"
    acc.mkdir()
    (acc / "assay_context.json").write_text("{ not valid json ")
    assert get_assay_context("BADACC", fixtures_dir=tmp_path) is None


# --------------------------------------------------------------------------- #
# THE HONESTY INVARIANT: enrichment must not change the design
# --------------------------------------------------------------------------- #

def _op_signature(process):
    return [(op.action, tuple(sorted(op.params.items())), tuple(op.inputs),
             tuple(op.outputs)) for op in process.operations]


def test_enrichment_does_not_change_the_compiled_process():
    data = {
        "name": "tiny assay",
        "labware": [{"id": "plate", "kind": "plate96"}],
        "samples": ["S001"],
        "steps": [{"action": "transfer", "params": {"volume_ul": 50},
                   "dest": "plate"}],
    }
    plain = build_process(AssaySpec.from_dict(data))

    enriched_spec = AssaySpec.from_dict(data)
    enriched_spec.context = get_assay_context("P04637")
    assert enriched_spec.context is not None
    enriched = build_process(enriched_spec)

    assert _op_signature(plain) == _op_signature(enriched), (
        "attaching a Science-Skills AssayContext changed the compiled Process — "
        "the enrichment layer must be inert to the design path"
    )
