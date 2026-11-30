"""Component: merge two scored branches and attach generic audit metadata."""
import argparse
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from src.output import merge_scoring_branches

parser = argparse.ArgumentParser()
parser.add_argument("--input-dir", required=True)
parser.add_argument("--output-dir", required=True)
args = parser.parse_args()
source = Path(args.input_dir)
out = Path(args.output_dir)
out.mkdir(parents=True, exist_ok=True)
merged = merge_scoring_branches(
    pd.read_csv(source / "classifier_branch.csv"),
    pd.read_csv(source / "diagnostic_branch.csv"),
    datetime.now(timezone.utc).isoformat(),
    uuid.uuid4().hex,
)
merged.to_csv(out / "scores.csv", index=False)
