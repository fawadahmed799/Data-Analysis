"""Output validation, branch merge, audit metadata and local file writing."""

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


def merge_scoring_branches(
    classifier: pd.DataFrame,
    diagnostic: pd.DataFrame,
    run_timestamp: str,
    process_id: str,
) -> pd.DataFrame:
    required_classifier = {"record_id", "predicted_class", "score_probability"}
    required_diagnostic = {"record_id", "reconstruction_error"}
    if not required_classifier.issubset(classifier.columns):
        raise ValueError("Classifier branch is missing required output columns")
    if not required_diagnostic.issubset(diagnostic.columns):
        raise ValueError("Diagnostic branch is missing required output columns")
    if classifier["record_id"].isna().any() or diagnostic["record_id"].isna().any():
        raise ValueError("Scoring branch record_id values cannot be null")
    if classifier["record_id"].duplicated().any() or diagnostic["record_id"].duplicated().any():
        raise ValueError("Each scoring branch must contain unique record_id values")
    if set(classifier["record_id"]) != set(diagnostic["record_id"]):
        raise ValueError("Scoring branches have mismatched record_id coverage")
    probabilities = pd.to_numeric(classifier["score_probability"], errors="coerce").to_numpy(float)
    if not np.isfinite(probabilities).all() or ((probabilities < 0) | (probabilities > 1)).any():
        raise ValueError("score_probability must be finite and within [0, 1]")
    classes = pd.to_numeric(classifier["predicted_class"], errors="coerce")
    if classes.isna().any() or not classes.isin([0, 1]).all():
        raise ValueError("predicted_class must contain only 0 or 1")
    errors = pd.to_numeric(diagnostic["reconstruction_error"], errors="coerce").to_numpy(float)
    if not np.isfinite(errors).all() or (errors < 0).any():
        raise ValueError("reconstruction_error must be finite and non-negative")

    merged = classifier[["record_id", "predicted_class", "score_probability"]].merge(
        diagnostic[["record_id", "reconstruction_error"]],
        on="record_id", how="inner", validate="one_to_one",
    ).sort_values("record_id").reset_index(drop=True)
    merged["run_timestamp_utc"] = run_timestamp
    merged["process_id"] = process_id
    return merged


def write_outputs(
    output_dir: str | Path,
    input_data: pd.DataFrame,
    invalid_records: pd.DataFrame,
    scores: pd.DataFrame,
    profile: dict[str, Any],
    summary: dict[str, Any],
) -> None:
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    input_data.to_csv(destination / "synthetic_input.csv", index=False)
    invalid_records.to_csv(destination / "invalid_records.csv", index=False)
    scores.to_csv(destination / "scores.csv", index=False)
    for name, value in (("quality_profile.json", profile), ("run_summary.json", summary)):
        pd.Series(value).to_json(destination / name, indent=2)
