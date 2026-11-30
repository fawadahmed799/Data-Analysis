"""Component: validate input, fit on train, and emit two held-out scoring branches."""
import argparse
from pathlib import Path

import pandas as pd

from src.modeling import fit_workflow, score_classifier, score_reconstruction
from src.validation import validate_dataset

parser = argparse.ArgumentParser()
parser.add_argument("--input-dir", required=True)
parser.add_argument("--output-dir", required=True)
args = parser.parse_args()
source = Path(args.input_dir) / "synthetic_input.csv"
result = validate_dataset(pd.read_csv(source))
out = Path(args.output_dir)
out.mkdir(parents=True, exist_ok=True)
workflow = fit_workflow(result.valid_records)
score_classifier(workflow).to_csv(out / "classifier_branch.csv", index=False)
score_reconstruction(workflow).to_csv(out / "diagnostic_branch.csv", index=False)
result.invalid_records.to_csv(out / "invalid_records.csv", index=False)
