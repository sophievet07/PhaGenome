"""
vmr_lookup.py

Authoritative genus/family lookup using ICTV's Virus Metadata Resource
(VMR), rather than guessing genus from a hardcoded family->genus map.

Background (see conversation notes): PhaGenome's original genus
fallback logic guessed "Kayvirus" for a Herelleviridae phage whose
BLAST hit description carried no genus information — but the actual,
ICTV-confirmed genus for that specific phage lineage (Staphylococcus
phage vB_SscM-1 / ZCSS1) is "Sciuriunavirus", a genus that may not
have existed as an ICTV taxon when the genome was originally deposited
to GenBank in 2021. Since GenBank records are never retroactively
rewritten when ICTV creates new genera, any approach that parses
genus from BLAST hit description text will systematically miss such
cases for older submissions.

This module instead looks up the BLAST hit's virus name against a
pre-extracted table derived from ICTV's own VMR spreadsheet
(ictv.global/vmr, CC BY 4.0), filtered to Caudoviricetes (phage)
entries only. Matching is done by normalized virus name rather than
accession number, because a genome's RefSeq accession (what BLAST
databases typically report) frequently differs from the accession
the VMR lists for the same underlying isolate (confirmed case: BLAST
returns NC_047767.1; the VMR lists KX171212 for the same genome).

Build the lookup table with build_vmr_lookup.py against a downloaded
VMR release; re-run whenever a new ICTV MSL is published.
"""

import json
import re
import os

VMR_LOOKUP_PATH = os.path.join(os.path.dirname(__file__), "vmr_lookup.json")

_vmr_data = None


def _load():
    global _vmr_data
    if _vmr_data is None:
        try:
            with open(VMR_LOOKUP_PATH) as f:
                _vmr_data = json.load(f)
        except Exception:
            _vmr_data = {"by_name": {}, "by_accession": {}}
    return _vmr_data


def _normalize_name(name: str) -> str:
    n = (name or "").lower().strip()
    n = re.sub(r",?\s*complete genome\.?$", "", n)
    n = re.sub(r",?\s*complete sequence\.?$", "", n)
    n = re.sub(r"\s+", " ", n)
    return n.strip()


def lookup_vmr_taxonomy(description: str, accession: str = "") -> dict | None:
    """
    Looks up authoritative ICTV taxonomy (family, subfamily, genus,
    species) for a BLAST hit, trying accession first (fast path, rare
    hit given the RefSeq/GenBank accession mismatch issue), then
    falling back to normalized virus name matching.

    Returns None if no match is found in the VMR table — callers
    should fall back to their existing family-level heuristic in that
    case, since the VMR only covers ICTV-recognized exemplar/additional
    isolates, not every GenBank sequence.
    """
    data = _load()

    if accession and accession in data.get("by_accession", {}):
        return data["by_accession"][accession]

    norm = _normalize_name(description)
    if norm in data.get("by_name", {}):
        return data["by_name"][norm]

    return None
