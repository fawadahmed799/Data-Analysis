"""Component: generate synthetic CSV input."""
import argparse
from pathlib import Path

from src.data import generate_synthetic_data

parser = argparse.ArgumentParser()
parser.add_argument("--output-dir", required=True)
args = parser.parse_args()
out = Path(args.output_dir)
out.mkdir(parents=True, exist_ok=True)
generate_synthetic_data().to_csv(out / "synthetic_input.csv", index=False)
