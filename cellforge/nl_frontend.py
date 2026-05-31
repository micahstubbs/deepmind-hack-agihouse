"""NL front-end: plain-language assay description -> AssaySpec.

Public API
----------
    assay_spec_from_text(text: str) -> AssaySpec

This module contains a **deterministic, keyword-driven heuristic parser** that
recognises common bench-scientist phrasings and emits a valid ``AssaySpec``
suitable for ``build_process``.

Design contract
---------------
The *contract* between this layer and the rest of cellforge is the
``AssaySpec`` dataclass — a name, a labware list, a samples list, and an
ordered steps list.  A real LLM backend can replace the entire heuristic below
by having the model emit the same ``AssaySpec`` JSON; the downstream compilation
chain (``assay.build_process`` → solver → compiler) does not care whether the
spec was produced by regex or GPT-4.  The parser is here so the full vertical
slice runs without any network dependency.

Recognised phrasings
--------------------
Transfers
  ``add <N> ul <reagent> to [the] <dest> [from <source>]``
  ``dispense <N> ul <reagent> into [the] <dest> [from <source>]``
  ``transfer <N> ul <reagent> [from <source>] to [the] <dest>``

Thermocycling
  ``thermocycle <N> cycles [at <D>/<A>/<E>]``
  ``run <N> PCR cycles [at <D>/<A>/<E>]``

Cleanup
  ``clean up [on the microfluidic]``
  ``microfluidic cleanup``

Sample declarations
  ``for samples S001-S004``   — expands to ["S001","S002","S003","S004"]
  ``<N> samples``             — generates ["S001", …, "S<N>"]

Everything else is silently ignored so future phrasings can be added without
breaking existing callers.

Labware naming conventions
--------------------------
Dest/source names are normalised to snake_case.  Spaces are replaced with ``_``
and the article "the" is stripped so "the pcr plate" → "pcr_plate".
"""

from __future__ import annotations

import re
from typing import NamedTuple

from cellforge.assay import AssaySpec

# ---------------------------------------------------------------------------
# Compiled patterns
# ---------------------------------------------------------------------------

# "for samples S001-S004"  or  "samples S001-S004"
_RE_SAMPLE_RANGE = re.compile(
    r"\bfor\s+samples?\s+([A-Za-z]+)(\d+)\s*[-–]\s*([A-Za-z]+)?(\d+)",
    re.IGNORECASE,
)

# "4 samples"  /  "8 samples"
_RE_SAMPLE_COUNT = re.compile(r"\b(\d+)\s+samples?\b", re.IGNORECASE)

# Transfer synonyms: add / dispense / transfer
# Captures: verb, volume, reagent, dest, optional source.
#
# Multi-word labware names (e.g. "pcr plate", "tip rack") are handled by
# matching "words not preceded by a structural keyword" using a non-greedy
# approach: stop on \b(from|to|into)\b.
_RE_TRANSFER = re.compile(
    r"""
    (?P<verb>add|dispense|transfer)         # action verb
    \s+
    (?P<vol>\d+(?:\.\d+)?)                  # numeric volume
    \s*ul\s+                                # unit
    (?P<reagent>(?:(?!\b(?:to|into|from)\b)[A-Za-z_\w][\w]*)(?:\s+(?!(?:to|into|from)\b)[A-Za-z_\w][\w]*)*)
                                            # reagent: words until preposition
    (?:
        # variant 1: "to/into [the] <dest> [from [the] <source>]"
        \s+(?:to|into)\s+(?:the\s+)?
        (?P<dest>(?:(?!\bfrom\b)\S)+(?:\s+(?!(?:from\b))\S+)*)
        (?:\s+from\s+(?:the\s+)?(?P<src>\S+))?
    |
        # variant 2: "from [the] <source> to/into [the] <dest>"
        \s+from\s+(?:the\s+)?(?P<src2>\S+)
        \s+(?:to|into)\s+(?:the\s+)?(?P<dest2>\S+(?:\s+\S+)*)
    )
    """,
    re.IGNORECASE | re.VERBOSE,
)

# Thermocycle:  "thermocycle 30 cycles [at 95/55/72]"
#               "run 30 PCR cycles [at 95/55/72]"
_RE_THERMOCYCLE = re.compile(
    r"""
    (?:thermocycle|run\s+\d+\s+pcr)        # keyword
    .*?
    (?P<cycles>\d+)\s+cycles?              # cycle count
    (?:\s+at\s+(?P<d>\d+)/(?P<a>\d+)/(?P<e>\d+))?  # optional temps
    """,
    re.IGNORECASE | re.VERBOSE,
)

# Simpler fallback: "30 PCR cycles" without leading "run"
_RE_THERMOCYCLE_ALT = re.compile(
    r"""
    (?P<cycles>\d+)\s+pcr\s+cycles?
    (?:\s+at\s+(?P<d>\d+)/(?P<a>\d+)/(?P<e>\d+))?
    """,
    re.IGNORECASE | re.VERBOSE,
)

# Microfluidic cleanup
_RE_CLEANUP = re.compile(
    r"clean\s*up|microfluidic\s+clean",
    re.IGNORECASE,
)

# Incubate detector: the word + a duration in minutes.  Duration and the
# optional temperature are extracted by ``_parse_incubate`` independently of
# their order, so "incubate 60 min at 37" and "incubate at 37 for 60 min" both
# parse.
_RE_INCUBATE = re.compile(r"\bincubate\b.*?\d+(?:\.\d+)?\s*min", re.IGNORECASE)
_RE_INCUBATE_MIN = re.compile(r"(?P<min>\d+(?:\.\d+)?)\s*min(?:ute)?s?", re.IGNORECASE)
_RE_INCUBATE_TEMP = re.compile(r"\bat\s+(?P<temp>\d+(?:\.\d+)?)", re.IGNORECASE)

# Plate read:  "read absorbance at 450 nm"  /  "read A450"  /  "read OD at 450".
# The bare "a" alternative is anchored to digits (``a(?=\d)``) so a line that
# merely contains the word "read" plus a number (e.g. "read barcode 42") is not
# misparsed as an absorbance read.  The full wavelength is captured (``\d+``) so
# an out-of-range value yields a faithful error instead of a silent truncation.
_RE_READ = re.compile(
    r"\bread\b.*?(?:absorbance|fluorescence|\bod\b|a(?=\d))[^\d]*(?P<nm>\d+)",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _normalise_labware_name(raw: str) -> str:
    """Strip leading articles and convert spaces to underscores."""
    s = raw.strip()
    s = re.sub(r"^the\s+", "", s, flags=re.IGNORECASE)
    s = s.strip()
    s = re.sub(r"\s+", "_", s)
    return s.lower()


def _normalise_reagent_name(raw: str) -> str:
    """Lower-case and strip trailing preposition fragments."""
    s = raw.strip()
    # trim trailing "to", "into", "from" if the regex ate too greedily
    s = re.sub(r"\s+(to|into|from)\s*$", "", s, flags=re.IGNORECASE)
    s = s.strip()
    s = re.sub(r"\s+", "_", s)
    return s.lower()


class _TransferMatch(NamedTuple):
    volume_ul: float
    reagent: str
    source: str
    dest: str


def _parse_transfer(line: str) -> _TransferMatch | None:
    m = _RE_TRANSFER.search(line)
    if not m:
        return None
    vol = float(m.group("vol"))
    reagent = _normalise_reagent_name(m.group("reagent"))

    dest_raw = m.group("dest") or m.group("dest2") or ""
    src_raw = m.group("src") or m.group("src2") or ""

    dest = _normalise_labware_name(dest_raw)
    src = _normalise_labware_name(src_raw)

    # Reagent name may have accidentally swallowed the dest — prune at "to/into"
    reagent = re.sub(r"\s*(to|into|from)\s*.*$", "", reagent, flags=re.IGNORECASE).strip("_ ")

    return _TransferMatch(volume_ul=vol, reagent=reagent, source=src, dest=dest)


def _parse_thermocycle(line: str) -> dict | None:
    m = _RE_THERMOCYCLE.search(line) or _RE_THERMOCYCLE_ALT.search(line)
    if not m:
        return None
    params: dict = {"cycles": int(m.group("cycles"))}
    if m.group("d"):
        params["denature_c"] = int(m.group("d"))
        params["anneal_c"] = int(m.group("a"))
        params["extend_c"] = int(m.group("e"))
    return params


def _parse_incubate(line: str) -> dict | None:
    """Extract incubate params (duration required, temperature optional).

    Order-independent: the duration (``N min``) and the temperature (``at N``)
    are searched separately, so both "incubate 60 min at 37" and "incubate at 37
    for 60 min" yield ``{duration_min, temp_c}``.
    """
    if not _RE_INCUBATE.search(line):
        return None
    m = _RE_INCUBATE_MIN.search(line)
    if not m:
        return None
    params: dict = {"duration_min": float(m.group("min"))}
    mt = _RE_INCUBATE_TEMP.search(line)
    if mt:
        params["temp_c"] = float(mt.group("temp"))
    return params


def _expand_sample_range(prefix: str, start: int, end: int, width: int) -> list[str]:
    return [f"{prefix}{n:0{width}d}" for n in range(start, end + 1)]


def _parse_samples(line: str) -> list[str] | None:
    m = _RE_SAMPLE_RANGE.search(line)
    if m:
        prefix = m.group(1).upper()
        start = int(m.group(2))
        end_num = int(m.group(4))
        width = len(m.group(2))
        return _expand_sample_range(prefix, start, end_num, width)

    m2 = _RE_SAMPLE_COUNT.search(line)
    if m2:
        n = int(m2.group(1))
        return [f"S{i:03d}" for i in range(1, n + 1)]

    return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def assay_spec_from_text(text: str) -> AssaySpec:
    """Parse a plain-language assay description into a structured AssaySpec.

    Parameters
    ----------
    text:
        Free-form description from a bench scientist. Can be multi-line.
        Unrecognised lines are silently ignored.

    Returns
    -------
    AssaySpec
        A fully populated spec whose ``build_process()`` will succeed,
        provided every labware reference is internally consistent.

    Notes
    -----
    This is the *heuristic* implementation.  A real LLM backend can replace
    this function entirely: have the model emit ``AssaySpec``-shaped JSON and
    call ``AssaySpec.from_dict(json.loads(response))`` — the downstream
    ``build_process`` chain is agnostic to how the spec was produced.
    """
    lines = text.splitlines()

    name: str = ""
    samples: list[str] = []
    steps: list[dict] = []
    labware_seen: dict[str, dict] = {}   # id -> labware dict, insertion-ordered

    _step_counter = [0]

    def _step_id(prefix: str) -> str:
        _step_counter[0] += 1
        return f"{prefix}_{_step_counter[0]}"

    def _ensure_labware(lw_id: str, kind: str = "plate") -> None:
        if lw_id and lw_id not in labware_seen:
            labware_seen[lw_id] = {"id": lw_id, "kind": kind}

    def _guess_kind(lw_id: str) -> str:
        if "pcr" in lw_id:
            return "pcr_plate"
        if "tip" in lw_id:
            return "tiprack"
        if "reagent" in lw_id or "reservoir" in lw_id:
            return "reservoir"
        return "plate"

    def _assay_plate() -> str:
        """The plate that incubate/read operate on (not a tiprack/reservoir)."""
        for lid, lw in labware_seen.items():
            if lw.get("kind") == "plate":
                return lid
        _ensure_labware("plate", "plate")
        return "plate"

    # First pass: find the assay name (first non-empty, non-directive line)
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        # Skip lines that are obviously directives
        if _RE_SAMPLE_RANGE.search(stripped) or _RE_SAMPLE_COUNT.search(stripped):
            continue
        if _RE_TRANSFER.search(stripped):
            continue
        if _RE_THERMOCYCLE.search(stripped) or _RE_THERMOCYCLE_ALT.search(stripped):
            continue
        if _RE_CLEANUP.search(stripped):
            continue
        if _RE_INCUBATE.search(stripped) or _RE_READ.search(stripped):
            continue
        # Use this line as the name
        name = stripped
        break

    if not name:
        name = "unnamed assay"

    # Second pass: collect samples and steps in order
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue

        # Sample declarations
        parsed_samples = _parse_samples(stripped)
        if parsed_samples is not None:
            samples = parsed_samples
            continue

        # Thermocycle (check before transfer so "pcr cycles" isn't swallowed)
        tc_params = _parse_thermocycle(stripped)
        if tc_params is not None:
            # thermocycle needs input/output labware — use a pcr_plate if one exists
            # or a default "pcr_plate" name
            tc_labware = next(
                (lid for lid in labware_seen if "pcr" in lid), "pcr_plate"
            )
            _ensure_labware(tc_labware, "pcr_plate")
            params = dict(tc_params)
            params["input"] = tc_labware
            params["output"] = tc_labware
            steps.append(
                {
                    "id": _step_id("thermocycle"),
                    "action": "thermocycle",
                    "params": params,
                }
            )
            continue

        # Cleanup
        if _RE_CLEANUP.search(stripped):
            tc_labware = next(
                (lid for lid in labware_seen if "pcr" in lid), "pcr_plate"
            )
            _ensure_labware(tc_labware, "pcr_plate")
            steps.append(
                {
                    "id": _step_id("cleanup"),
                    "action": "microfluidic_cleanup",
                    "params": {"input": tc_labware, "output": tc_labware},
                }
            )
            continue

        # Incubate (timed hold; ELISA block + antibody binds)
        inc_params = _parse_incubate(stripped)
        if inc_params is not None:
            plate = _assay_plate()
            inc_params["input"] = plate
            inc_params["output"] = plate
            steps.append(
                {"id": _step_id("incubate"), "action": "incubate", "params": inc_params}
            )
            continue

        # Plate read (the assay result, e.g. A450 absorbance)
        rd = _RE_READ.search(stripped)
        if rd is not None:
            plate = _assay_plate()
            steps.append(
                {
                    "id": _step_id("read"),
                    "action": "plate_read",
                    "params": {
                        "wavelength_nm": int(rd.group("nm")),
                        "input": plate,
                        "output": plate,
                    },
                }
            )
            continue

        # Transfer
        tr = _parse_transfer(stripped)
        if tr is not None:
            dest_kind = _guess_kind(tr.dest)
            src_kind = _guess_kind(tr.source)
            _ensure_labware(tr.dest, dest_kind)
            if tr.source:
                _ensure_labware(tr.source, src_kind)
            params: dict = {
                "volume_ul": tr.volume_ul,
                "reagent": tr.reagent,
                "dest": tr.dest,
            }
            if tr.source:
                params["source"] = tr.source
            steps.append(
                {
                    "id": _step_id("transfer"),
                    "action": "transfer",
                    "params": params,
                }
            )
            continue

        # Unrecognised line — silently ignore

    return AssaySpec(
        name=name,
        labware=list(labware_seen.values()),
        samples=samples,
        steps=steps,
    )
