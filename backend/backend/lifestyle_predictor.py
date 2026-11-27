"""
lifestyle_predictor.py
-----------------------
Adds BACPHLIP-based lifestyle prediction to PhaGenome, alongside the
existing sequence-based heuristic (genome size / GC% / DTR).

Revised after being given BACPHLIP's actual source module directly
(bacphlip/bacphlip.py) — two corrections made versus the initial
version, both confirmed against the real source rather than inferred:

  1. Output format: the previous parser assumed a 2-column table
     (Virulent, Temperate). The real output (confirmed from source:
     `outfile.write('\t{}\t{}\n'.format('Virulent','Temperate'))` for
     the header, then `'{}\t{}\t{}\n'.format(index, prob0, prob1)` per
     row) is 3 columns — the first is the genome/record ID. Fixed
     below.

  2. Call method: BACPHLIP exposes a plain, importable Python function
     `run_pipeline(input_file_path, force_overwrite, local_hmmsearch)`
     in `bacphlip.bacphlip`. This is simpler and faster than shelling
     out via subprocess to the `bacphlip` CLI — no process spawn
     overhead, and real Python exceptions instead of parsed stderr.
     Switched to this approach below. (Aliased on import to avoid a
     name collision: BACPHLIP's own module also defines a function
     called `predict_lifestyle`, same name as this module's public
     entry point.)

Design:
- run_bacphlip() calls bacphlip.bacphlip.run_pipeline() in-process on
  a temp copy of the submitted genome, then parses the real 3-column
  output format.
- heuristic_lifestyle() is your EXISTING heuristic — kept as a fallback
  so a genome submission never hard-fails if BACPHLIP errors out.
- predict_lifestyle() is the single entry point app.py should call.

Drop this file next to app.py and import predict_lifestyle from it.
"""

import os
import shutil
import tempfile
import logging
from pathlib import Path

logger = logging.getLogger("phagenome.lifestyle")


class LifestylePrediction:
    def __init__(self, lifestyle, confidence, method, evidence=None, raw=None):
        self.lifestyle = lifestyle          # "Lytic" | "Lysogenic" | "Unknown"
        self.confidence = confidence        # float 0-1, or None if not applicable
        self.method = method                # "bacphlip" | "heuristic"
        self.evidence = evidence or []      # list of strings, shown in report
        self.raw = raw                      # raw tool output, for debugging/logs

    def to_dict(self):
        return {
            "lifestyle": self.lifestyle,
            "confidence": self.confidence,
            "method": self.method,
            "evidence": self.evidence,
        }


def _bacphlip_available() -> bool:
    """
    Checks both the importable bacphlip package and the hmmsearch
    binary it shells out to internally, so we fail fast (and fall
    back to the heuristic) instead of hitting a mid-pipeline error.
    """
    if shutil.which("hmmsearch") is None:
        return False
    try:
        import bacphlip.bacphlip  # noqa: F401
        return True
    except ImportError:
        return False


def run_bacphlip(genome_fasta_path: str) -> LifestylePrediction:
    """
    Runs BACPHLIP's run_pipeline() in-process on a single-record genome
    FASTA and returns a LifestylePrediction. Raises RuntimeError on any
    failure — caller (predict_lifestyle) catches this and falls back
    to the heuristic.
    """
    if not _bacphlip_available():
        raise RuntimeError(
            "bacphlip package and/or hmmsearch not available — "
            "check pip install and apt install hmmer in the image"
        )

    import bacphlip.bacphlip as bacphlip_core  # aliased: avoids clashing
                                                # with this module's own
                                                # predict_lifestyle name

    genome_fasta_path = str(genome_fasta_path)
    if not os.path.exists(genome_fasta_path):
        raise RuntimeError(f"Genome FASTA not found: {genome_fasta_path}")

    # Run in an isolated temp dir per request — BACPHLIP writes fixed
    # sibling filenames (<input>.6frame, <input>.hmmsearch, etc.) next
    # to the input, so concurrent Cloud Run requests must never share
    # a working directory.
    with tempfile.TemporaryDirectory() as tmpdir:
        local_fasta = Path(tmpdir) / "genome.fasta"
        shutil.copy(genome_fasta_path, local_fasta)

        try:
            bacphlip_core.run_pipeline(
                str(local_fasta),
                force_overwrite=True,
                local_hmmsearch=False,
            )
        except Exception as exc:
            raise RuntimeError(f"BACPHLIP run_pipeline failed: {exc}") from exc

        # Confirmed exact naming from source: input_file_path + '.bacphlip'
        output_path = Path(str(local_fasta) + ".bacphlip")
        if not output_path.exists():
            raise RuntimeError(f"BACPHLIP completed but no output file at {output_path}")

        return _parse_bacphlip_output(output_path.read_text())


def _parse_bacphlip_output(raw_text: str) -> LifestylePrediction:
    """
    Real BACPHLIP output format (confirmed directly from source —
    predict_lifestyle() in bacphlip/bacphlip.py):

        <TAB>Virulent<TAB>Temperate
        genome_id<TAB>0.92<TAB>0.08

    Three columns per row: an empty/ID column, then the two class
    probabilities. NOT a 2-column table — a genome ID column is
    always present as column 0.
    """
    lines = [l for l in raw_text.strip("\n").splitlines() if l.strip()]
    if len(lines) < 2:
        raise RuntimeError(f"Unexpected BACPHLIP output format: {raw_text!r}")

    header_fields = lines[0].split("\t")   # ['', 'Virulent', 'Temperate']
    data_fields = lines[1].split("\t")     # ['genome_id', '0.92', '0.08']

    if len(header_fields) != 3 or len(data_fields) != 3:
        raise RuntimeError(f"Unexpected column count in BACPHLIP output: {raw_text!r}")

    genome_id = data_fields[0]
    virulent_score = float(data_fields[1])
    temperate_score = float(data_fields[2])

    if virulent_score >= temperate_score:
        lifestyle = "Lytic"
        confidence = virulent_score
    else:
        lifestyle = "Lysogenic"
        confidence = temperate_score

    evidence = [
        "BACPHLIP random forest classifier (protein domain-based)",
        f"Virulent score: {virulent_score:.3f} | Temperate score: {temperate_score:.3f}",
    ]

    return LifestylePrediction(
        lifestyle=lifestyle,
        confidence=round(confidence, 3),
        method="bacphlip",
        evidence=evidence,
        raw=raw_text,
    )


def heuristic_lifestyle(genome_length_bp: int, gc_content_pct: float,
                         has_direct_terminal_repeats: bool) -> LifestylePrediction:
    """
    YOUR EXISTING HEURISTIC — reproduced here as a fallback so the
    signature matches. Replace the body with your actual current logic
    from app.py if it differs; the important part is that this function
    stays available as a fallback path.
    """
    evidence = []
    lytic_votes = 0

    if genome_length_bp > 60000:
        lytic_votes += 1
        evidence.append(f"Large genome {genome_length_bp/1000:.1f} kb — consistent with lytic lifestyle")

    if gc_content_pct < 45:
        lytic_votes += 1
        evidence.append(f"AT-rich genome GC {gc_content_pct:.1f}% — strongly associated with lytic phages")

    if not has_direct_terminal_repeats:
        evidence.append("No direct terminal repeats detected")
    else:
        lytic_votes -= 1
        evidence.append("Direct terminal repeats detected — associated with temperate phages")

    lifestyle = "Lytic" if lytic_votes >= 1 else "Lysogenic"
    confidence = min(0.6 + 0.12 * abs(lytic_votes), 0.95)

    return LifestylePrediction(
        lifestyle=lifestyle,
        confidence=round(confidence, 3),
        method="heuristic",
        evidence=evidence,
    )


def predict_lifestyle(genome_fasta_path: str, genome_length_bp: int,
                       gc_content_pct: float,
                       has_direct_terminal_repeats: bool) -> LifestylePrediction:
    """
    Single entry point for app.py.

    Tries BACPHLIP first (more accurate, protein-domain-based). Falls
    back to the heuristic if BACPHLIP is unavailable or fails for any
    reason, so a genome submission never hard-fails on this step.

    IMPORTANT for your validation benchmark: log/record `.method` on
    every call during Test 3 so you know whether a result came from
    BACPHLIP or the fallback heuristic — reviewers will ask about
    fallback rate if it's non-trivial.
    """
    try:
        prediction = run_bacphlip(genome_fasta_path)
        logger.info("Lifestyle prediction via BACPHLIP: %s (%.3f)",
                     prediction.lifestyle, prediction.confidence)
        return prediction
    except Exception as exc:
        logger.warning("BACPHLIP failed (%s) — falling back to heuristic", exc)
        prediction = heuristic_lifestyle(genome_length_bp, gc_content_pct,
                                          has_direct_terminal_repeats)
        prediction.evidence.insert(0, f"Fallback: BACPHLIP unavailable ({exc})")
        return prediction
