"""Run the full synthetic workflow and write local, traceable outputs."""

import argparse
import json
import os
import uuid
from datetime import datetime, timezone

from sklearn.metrics import accuracy_score

from .data import generate_synthetic_data
from .modeling import fit_workflow, score_classifier, score_reconstruction
from .output import merge_scoring_branches, write_outputs
from .validation import validate_dataset


def run(output_dir: str, seed: int = 2026) -> dict:
    raw = generate_synthetic_data(seed=seed)
    validation = validate_dataset(raw)
    workflow = fit_workflow(validation.valid_records, seed=seed)
    classifier = score_classifier(workflow)
    diagnostic = score_reconstruction(workflow)
    run_timestamp = datetime.now(timezone.utc).isoformat()
    process_id = uuid.uuid4().hex
    scores = merge_scoring_branches(classifier, diagnostic, run_timestamp, process_id)
    summary = {
        "synthetic_data": True,
        "seed": seed,
        "input_rows": len(raw),
        "valid_rows": len(validation.valid_records),
        "invalid_rows": len(validation.invalid_records),
        "train_rows": len(workflow.train_ids),
        "held_out_rows": len(workflow.test_ids),
        "model": "LogisticRegression (demonstration only)",
        "pca_components_selected": int(workflow.pca.n_components_),
        "pca_explained_variance_ratio_sum": float(workflow.pca.explained_variance_ratio_.sum()),
        "held_out_synthetic_label_accuracy": float(accuracy_score(workflow.y_test, classifier["predicted_class"])),
        "scored_rows": len(scores),
        "run_timestamp_utc": run_timestamp,
        "process_id": process_id,
        "output_destination": "local filesystem only; no cloud connection",
    }
    write_outputs(output_dir, raw, validation.invalid_records, scores, validation.profile, summary)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default="output", help="Local directory for CSV and JSON outputs")
    parser.add_argument("--seed", type=int, default=2026, help="Synthetic-data and split random seed")
    args = parser.parse_args()
    summary = run(args.output_dir, args.seed)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
