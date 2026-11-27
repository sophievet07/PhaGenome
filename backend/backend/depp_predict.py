"""
depp_predict.py

Depolymerase prediction for phage proteins, using DePP
(DamianJM/Depolymerase-Predictor, MIT License, added by the authors
after direct correspondence — see conversation notes).

Cite: Magill DJ, Skvortsov TA. "DePolymerase Predictor (DePP): a
machine learning tool for the targeted identification of phage
depolymerases." BMC Bioinformatics. 2023;24:208.
https://doi.org/10.1186/s12859-023-05341-w

IMPORTANT — one correctness fix applied to the vendored code (not
present in the original repo): Biopython's ProteinAnalysis
.get_amino_acids_percent() (deprecated, returns fractions 0-1) was
replaced with the current .amino_acids_percent property, which
returns PERCENTAGES (0-100) — a 100x scale difference. The fix
divides by 100 to preserve the 0-1 scale the bundled TrainingSet.csv
and trained model expect; without this, predictions would run
without error but be silently wrong.

Architecture note: DePP trains a fresh Random Forest from the bundled
TrainingSet.csv on every call (not a pre-trained/cached model) — this
was confirmed to take ~7-8 seconds regardless of how many proteins are
being scored in that same call (the training cost dominates; scoring
additional proteins is nearly free). This is fast enough for a live,
synchronous endpoint, unlike taxMyPhage.

REQUIRES: DePP_CLI's utils/ modules (data_processing.py with the fix
above, depolymerase_prediction.py) and TrainingSet.csv, bundled at
DEPP_DIR.
"""

import os
import sys
import tempfile
import uuid

DEPP_DIR = "/app/depp"
TRAINING_SET_PATH = os.path.join(DEPP_DIR, "TrainingSet.csv")

# Make DePP's utils importable regardless of caller's working directory
if DEPP_DIR not in sys.path:
    sys.path.insert(0, DEPP_DIR)


def predict_depolymerases(protein_fasta_path: str) -> list:
    """
    Runs DePP on a protein multi-FASTA file. Returns a list of dicts,
    one per protein: {protein_id, depolymerase_probability}.
    """
    from utils.data_processing import read_fasta, calculate_protein_parameters, generate_dataframe
    from utils.depolymerase_prediction import train_model, predict_depolymerases as depp_predict

    protein_records = read_fasta(protein_fasta_path)
    if not protein_records:
        return []

    protein_parameters = [
        calculate_protein_parameters(record) for record in protein_records
    ]
    protein_df = generate_dataframe(protein_parameters)

    model = train_model(TRAINING_SET_PATH)
    results_df = depp_predict(protein_df, model)

    return [
        {
            "protein_id": row["name"],
            "depolymerase_probability": round(float(row["Probability_DePol"]), 4),
        }
        for _, row in results_df.iterrows()
    ]
