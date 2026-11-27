"""
host_predict.py

Bacterial host prediction for phage genomes, wrapping PHP (Prokaryotic
virus Host Predictor) — congyulu-bioinfo/PHP, LGPL-3.0 licensed.

Cite: PHP predicts host by k-mer/Gaussian-Model similarity against a
reference set of 60,105 prokaryotic genomes.
https://github.com/congyulu-bioinfo/PHP

PHP.py itself is called as a subprocess (not imported), matching the
same external-tool pattern already used for BLAST/Pharokka/tRNAscan-SE.
Two pandas-compatibility patches (`_stat_axis` -> `.index`) were applied
directly to the vendored PHP.py to work with the current pandas version
— see PHP_DIR/PHP.py lines ~14 and ~25.

REQUIRES (bundled under PHP_DIR):
- PHP.py (patched), countKmer.py, model/ folder
- hostKmer_60105_kmer4 (154MB pre-built k-mer reference file)
- 60105NCBITaxonomyID, 60105Taxonomy (taxonomy lookup files)
"""

import os
import subprocess
import tempfile
import uuid
import urllib.request
import re

PHP_DIR = "/app/php_host"
KMER_FILE_NAME = "hostKmer_60105_kmer4"


def _lookup_taxid_from_gca_row(row: str, header_line: str) -> str | None:
    """
    PHP's _maxScoreHost is actually the SECOND column of
    60105NCBITaxonomyID (the species-level NCBI taxid), not the GCA
    accession in the first column — see conversation notes for how this
    was reverse-engineered from a real test run.
    """
    return row.strip()  # the value IS the taxid already, from the TSV


def _fetch_taxon_name_and_lineage(taxid: str) -> dict:
    """
    Single lightweight NCBI E-utilities call per prediction (not per
    reference genome) to resolve a taxid to a readable name + lineage.
    Falls back gracefully if NCBI is unreachable — a live endpoint
    shouldn't hard-fail just because an external API hiccuped.
    """
    try:
        url = (
            f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
            f"?db=taxonomy&id={taxid}&retmode=xml"
        )
        with urllib.request.urlopen(url, timeout=10) as resp:
            xml = resp.read().decode("utf-8", errors="replace")
        name_match = re.search(r"<ScientificName>(.*?)</ScientificName>", xml)
        lineage_match = re.search(r"<Lineage>(.*?)</Lineage>", xml)
        rank_match = re.search(r"<Rank>(.*?)</Rank>", xml)
        return {
            "scientific_name": name_match.group(1) if name_match else None,
            "lineage": lineage_match.group(1) if lineage_match else None,
            "rank": rank_match.group(1) if rank_match else None,
        }
    except Exception as e:
        return {
            "scientific_name": None,
            "lineage": None,
            "rank": None,
            "lookup_error": str(e),
        }


def predict_host(sequence: str, header: str) -> dict:
    """
    Runs PHP host prediction on a single phage genome sequence.
    Returns predicted host taxid, resolved species name, lineage, and
    the raw genomic-similarity score.
    """
    with tempfile.TemporaryDirectory() as tmp:
        virus_dir = os.path.join(tmp, "virus_in")
        out_dir = os.path.join(tmp, "out") + "/"
        os.makedirs(virus_dir)

        safe_name = f"query_{uuid.uuid4().hex[:8]}"
        fasta_path = os.path.join(virus_dir, f"{safe_name}.fasta")
        with open(fasta_path, "w") as f:
            f.write(f">{header}\n{sequence}\n")

        php_script = os.path.join(PHP_DIR, "PHP.py")
        cmd = [
            "python3", php_script,
            "-v", virus_dir,
            "-o", out_dir,
            "-d", PHP_DIR + "/",
            "-n", KMER_FILE_NAME,
        ]
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=60
        )

        result_tsv = os.path.join(out_dir, f"{KMER_FILE_NAME}_Prediction_Maxhost.tsv")
        if not os.path.exists(result_tsv):
            return {
                "error": "PHP produced no output.",
                "stdout": result.stdout[-500:],
                "stderr": result.stderr[-500:],
            }

        with open(result_tsv) as f:
            lines = f.read().strip().split("\n")
        if len(lines) < 2:
            return {"error": "PHP output file was empty."}

        # Format: queryVirus \t score \t _maxScoreHost(taxid)
        parts = lines[1].split("\t")
        if len(parts) < 3:
            return {"error": f"Unexpected PHP output format: {lines[1]}"}

        _, score, taxid = parts[0], parts[1], parts[2]
        taxon_info = _fetch_taxon_name_and_lineage(taxid)

        return {
            "predicted_host_taxid": taxid,
            "similarity_score": float(score),
            **taxon_info,
            "engine": "PHP (Prokaryotic virus Host Predictor) — "
                      "k-mer/Gaussian-Model, 60,105-genome reference "
                      "(github.com/congyulu-bioinfo/PHP)",
        }
