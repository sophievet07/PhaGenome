"""
genome_identity.py

Whole-genome nucleotide identity calculation for phage genome pairs,
inspired by the VIRIDIC algorithm (Moraru et al., "VIRIDIC — a novel
tool to calculate the intergenomic similarities of prokaryote-infecting
viruses", Viruses 2020, 12(11):1268, https://doi.org/10.3390/v12111268).

IMPORTANT — this is NOT a byte-for-byte reimplementation of VIRIDIC's
exact algorithm. It replicates the core idea (sum identical matches
across all non-overlapping BLASTN alignments between a genome pair,
normalize by genome length, rather than reporting a single top-HSP
percent identity) using the same BLAST+ toolchain already deployed in
PhaGenome. For a definitive taxonomic classification, users should
still run the actual VIRIDIC tool (viridic.icbm.de) with multiple
reference genomes for proper species/genus clustering — this module
exists to give a more defensible in-line confidence estimate than a
raw single-HSP top-hit percent identity, which is what PhaGenome
previously used.

Rationale for this fix (see conversation notes): PhaGenome's original
/blast confidence logic used the top BLASTN HSP's raw %identity,
computed over only the aligned region — which can be misleadingly
high when only a small, well-conserved fragment of the genome aligns
well. An independent VIRIDIC run on a real test genome (98.4% BLAST
top-hit identity) returned only 86.65% whole-genome similarity and
classified the pair as different species, same genus — directly
contradicting PhaGenome's "high confidence, same species" claim.

REQUIRES: blastn, blastdbcmd (already in the PhaGenome Docker image).
"""

import os
import subprocess
import tempfile


def _run(cmd, timeout=60):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def _read_fasta_length(path: str) -> int:
    length = 0
    with open(path) as f:
        for line in f:
            if not line.startswith(">"):
                length += len(line.strip())
    return length


def _merge_and_sum_identical(hsps: list) -> int:
    """
    hsps: list of (qstart, qend, nident) tuples, query coordinates
    normalized so qstart <= qend.
    Merges overlapping query-coordinate intervals and sums nident for
    the non-overlapping portion, so a region hit by two overlapping
    HSPs isn't double-counted (matching VIRIDIC's stated approach of
    removing overlaps between alignments before summing).
    """
    if not hsps:
        return 0
    hsps_sorted = sorted(hsps, key=lambda h: h[0])
    total = 0
    cur_start, cur_end, cur_nident = hsps_sorted[0]
    total_covered_end = cur_start - 1

    for qstart, qend, nident in hsps_sorted:
        if qstart > total_covered_end:
            # Fully new, non-overlapping region
            total += nident
            total_covered_end = qend
        elif qend > total_covered_end:
            # Partial overlap: approximate the non-overlapping identity
            # contribution proportionally to the non-overlapping length.
            overlap_len = total_covered_end - qstart + 1
            hsp_len = qend - qstart + 1
            new_len = hsp_len - overlap_len
            if hsp_len > 0 and new_len > 0:
                total += int(round(nident * (new_len / hsp_len)))
            total_covered_end = qend
        # else: fully contained in already-covered region, skip entirely

    return total


def compute_whole_genome_identity(query_fasta: str, accession: str,
                                   db_path: str) -> dict:
    """
    Computes a VIRIDIC-inspired whole-genome identity between the query
    sequence and a single reference genome (the BLAST top hit),
    extracted from the existing BLAST database via blastdbcmd.

    Returns a dict with the whole-genome identity percentage, aligned
    fractions for both genomes, and genome lengths — or an "error" key
    if the calculation could not be completed (callers should fall back
    to the original top-hit %identity in that case, not hard-fail).
    """
    try:
        query_len = _read_fasta_length(query_fasta)

        with tempfile.TemporaryDirectory() as tmp:
            ref_fasta = os.path.join(tmp, "ref.fa")
            extract_cmd = [
                "blastdbcmd", "-db", db_path,
                "-entry", accession, "-out", ref_fasta,
            ]
            r1 = _run(extract_cmd)
            if r1.returncode != 0 or not os.path.exists(ref_fasta):
                return {"error": f"Could not extract reference genome "
                                  f"{accession}: {r1.stderr[:200]}"}

            ref_len = _read_fasta_length(ref_fasta)
            if ref_len == 0 or query_len == 0:
                return {"error": "Empty query or reference sequence."}

            out_tsv = os.path.join(tmp, "pairwise.tsv")
            # VIRIDIC's default BLASTN parameters, per Moraru et al. 2020
            blast_cmd = [
                "blastn", "-query", query_fasta, "-subject", ref_fasta,
                "-out", out_tsv,
                "-outfmt", "6 qstart qend nident",
                "-word_size", "7", "-reward", "2", "-penalty", "-3",
                "-gapopen", "5", "-gapextend", "2",
                "-evalue", "1",
            ]
            r2 = _run(blast_cmd)
            if r2.returncode != 0:
                return {"error": f"Pairwise BLASTN failed: {r2.stderr[:200]}"}

            hsps = []
            if os.path.exists(out_tsv):
                with open(out_tsv) as f:
                    for line in f:
                        parts = line.strip().split("\t")
                        if len(parts) != 3:
                            continue
                        qstart, qend, nident = int(parts[0]), int(parts[1]), int(parts[2])
                        if qstart > qend:
                            qstart, qend = qend, qstart
                        hsps.append((qstart, qend, nident))

            total_identical = _merge_and_sum_identical(hsps)
            # Aligned-fraction estimate via merged query-coordinate coverage
            covered_positions = set()
            for qstart, qend, _ in hsps:
                covered_positions.update(range(qstart, qend + 1))
            aligned_fraction_query = len(covered_positions) / query_len if query_len else 0

            larger_genome = max(query_len, ref_len)
            whole_genome_identity = round(
                (total_identical / larger_genome) * 100, 2
            ) if larger_genome else 0.0

            return {
                "whole_genome_identity": whole_genome_identity,
                "query_length": query_len,
                "reference_length": ref_len,
                "aligned_fraction_query": round(aligned_fraction_query * 100, 1),
                "length_ratio": round(
                    min(query_len, ref_len) / max(query_len, ref_len) * 100, 1
                ),
                "method": "VIRIDIC-inspired whole-genome BLASTN identity "
                          "(Moraru et al., Viruses 2020, 12(11):1268)",
            }

    except Exception as e:
        return {"error": f"Whole-genome identity calculation failed: {e}"}
