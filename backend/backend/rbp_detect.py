"""
rbp_detect.py

HMM-based receptor-binding protein (RBP) domain detection for PhaGenome.
Adapted from PhageRBPdetect v2 (dimiboeckaerts/PhageRBPdetection, MIT
License, Copyright 2021 dimiboeckaerts).

Cite: Boeckaerts D, Stock M, Criel B, Gerstmans H, De Baets B, Briers Y.
"Identification of phage receptor-binding protein sequences with hidden
Markov models and an extreme gradient boosting classifier." Viruses.
2022;14(6):1329. https://doi.org/10.3390/v14061329

NOTE: only the HMM domain-detection method from PhageRBPdetect is used
here. Their ProtTrans-embedding + XGBoost method is deliberately excluded
from this live endpoint: the original authors' own standalone script
documents that computing embeddings can take 10+ minutes per protein on
CPU, which is unworkable for an on-demand web request. That method is
better suited to an offline/batch validation step, not a live endpoint.

REQUIRES: hmmer (hmmscan, hmmpress) — already installed in the PhaGenome
Dockerfile. RBPdetect_phageRBPs.hmm must be present at RBP_HMM_PATH
(pressed with hmmpress at image build time — see Dockerfile addition).
"""

import os
import math
import subprocess
import tempfile
import uuid

from Bio import SeqIO
from Bio.SearchIO import HmmerIO

RBP_HMM_PATH = "/app/pharokka_db/RBPdetect_phageRBPs.hmm"

N_BLOCKS = [
    'Phage_T7_tail', 'Tail_spike_N', 'Prophage_tail', 'BppU_N', 'Mtd_N',
    'Head_binding', 'DUF3751', 'End_N_terminal', 'phage_tail_N', 'Prophage_tailD1',
    'DUF2163', 'Phage_fiber_2', 'unknown_N0', 'unknown_N1', 'unknown_N2', 'unknown_N3',
    'unknown_N4', 'unknown_N6', 'unknown_N10', 'unknown_N11', 'unknown_N12', 'unknown_N13',
    'unknown_N17', 'unknown_N19', 'unknown_N23', 'unknown_N24', 'unknown_N26', 'unknown_N29',
    'unknown_N36', 'unknown_N45', 'unknown_N48', 'unknown_N49', 'unknown_N53', 'unknown_N57',
    'unknown_N60', 'unknown_N61', 'unknown_N65', 'unknown_N73', 'unknown_N82', 'unknown_N83',
    'unknown_N101', 'unknown_N114', 'unknown_N119', 'unknown_N122', 'unknown_N163',
    'unknown_N174', 'unknown_N192', 'unknown_N200', 'unknown_N206', 'unknown_N208',
]

C_BLOCKS = [
    'Lipase_GDSL_2', 'Pectate_lyase_3', 'gp37_C', 'Beta_helix', 'Gp58', 'End_beta_propel',
    'End_tail_spike', 'End_beta_barrel', 'PhageP22-tail', 'Phage_spike_2', 'gp12-short_mid',
    'Collar', 'unknown_C2', 'unknown_C3', 'unknown_C8', 'unknown_C15', 'unknown_C35',
    'unknown_C54', 'unknown_C76', 'unknown_C100', 'unknown_C105', 'unknown_C112',
    'unknown_C123', 'unknown_C179', 'unknown_C201', 'unknown_C203', 'unknown_C228',
    'unknown_C234', 'unknown_C242', 'unknown_C258', 'unknown_C262', 'unknown_C267',
    'unknown_C268', 'unknown_C274', 'unknown_C286', 'unknown_C292', 'unknown_C294',
    'Peptidase_S74', 'Phage_fiber_C', 'S_tail_recep_bd', 'CBM_4_9', 'DUF1983', 'DUF3672',
]


def press_hmm_database(hmm_path: str = RBP_HMM_PATH):
    """
    Idempotent — safe to call even if already pressed at build time.
    Kept here as a runtime fallback in case the Dockerfile step is skipped.
    """
    pressed_exts = (".h3i", ".h3f", ".h3m", ".h3p")
    if all(os.path.exists(hmm_path + ext) for ext in pressed_exts):
        return
    subprocess.run(["hmmpress", hmm_path], capture_output=True, text=True)


def _single_hmmscan(hmm_path: str, fasta_path: str):
    out_path = fasta_path + ".out.txt"
    cmd = f"hmmscan {hmm_path} {fasta_path} > {out_path}"
    subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=60)
    with open(out_path) as handle:
        scan_res = list(HmmerIO.Hmmer3TextParser(handle))
    os.remove(out_path)
    return scan_res


def detect_rbp_domains(protein_fasta_path: str, hmm_path: str = RBP_HMM_PATH) -> list:
    """
    Scans a protein multi-FASTA file for RBP-associated domains.
    Returns a list of dicts, one per protein, in the same style as
    PhaGenome's other per-gene result lists (e.g. the "genes" list in
    /annotate).
    """
    records = list(SeqIO.parse(protein_fasta_path, "fasta"))
    results = []

    for record in records:
        name = record.id
        sequence = str(record.seq)

        tmp_fasta = os.path.join(
            tempfile.gettempdir(), f"rbp_{uuid.uuid4().hex}.fasta"
        )
        with open(tmp_fasta, "w") as fh:
            fh.write(f">{name}\n{sequence}\n")

        try:
            scan_res = _single_hmmscan(hmm_path, tmp_fasta)
        finally:
            if os.path.exists(tmp_fasta):
                os.remove(tmp_fasta)
            stray_out = tmp_fasta + ".out.txt"
            if os.path.exists(stray_out):
                os.remove(stray_out)

        domains, scores, biases, ranges = [], [], [], []
        for line in scan_res:
            for hit in line.hits:
                try:
                    hsp = hit._items[0]
                except (IndexError, AttributeError):
                    continue
                aln_range = (hsp.query_range[0], hsp.query_range[1])
                if hit.bitscore >= 18 and hit.id not in domains:
                    domains.append(hit.id)
                    scores.append(hit.bitscore)
                    biases.append(hit.bias)
                    ranges.append(aln_range)

        n_domains, c_domains = [], []
        for j, dom in enumerate(domains):
            om_score = math.floor(math.log(scores[j], 10))
            om_bias = math.floor(math.log(biases[j] + 1e-5, 10))
            if om_score > om_bias and dom in N_BLOCKS:
                n_domains.append(dom)
            elif om_score > om_bias and dom in C_BLOCKS and scores[j] >= 25:
                c_domains.append(dom)

        results.append({
            "protein_id":       name,
            "is_rbp_candidate": bool(n_domains or c_domains),
            "n_domains":        n_domains,
            "c_domains":        c_domains,
        })

    return results
