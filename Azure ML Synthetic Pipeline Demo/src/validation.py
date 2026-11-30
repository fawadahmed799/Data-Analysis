"""Schema, record-quality and descriptive-profile checks."""

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from .data import FEATURES, REQUIRED_COLUMNS


@dataclass
class ValidationResult:
    valid_records: pd.DataFrame
    invalid_records: pd.DataFrame
    profile: dict[str, Any]


def validate_dataset(frame: pd.DataFrame) -> ValidationResult:
    """Validate required schema and records; feature nulls are allowed for later imputation."""
    if not isinstance(frame, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame")
    missing_columns = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {', '.join(missing_columns)}")
    if frame.empty:
        raise ValueError("Input dataset is empty")

    work = frame[REQUIRED_COLUMNS].copy()
    reasons: list[list[str]] = [[] for _ in range(len(work))]

    ids = work["record_id"]
    for pos, (idx, value) in enumerate(ids.items()):
        if pd.isna(value) or not str(value).strip():
            reasons[pos].append("MISSING_RECORD_ID")
    duplicate_mask = ids.notna() & ids.duplicated(keep=False)
    for pos, is_duplicate in enumerate(duplicate_mask.to_numpy()):
        if is_duplicate:
            reasons[pos].append("DUPLICATE_RECORD_ID")

    for feature in FEATURES:
        numeric = pd.to_numeric(work[feature], errors="coerce")
        invalid_numeric = work[feature].notna() & numeric.isna()
        for pos, bad in enumerate(invalid_numeric.to_numpy()):
            if bad:
                reasons[pos].append(f"NON_NUMERIC_{feature.upper()}")
        non_finite = numeric.notna() & ~np.isfinite(numeric.astype(float))
        for pos, bad in enumerate(non_finite.to_numpy()):
            if bad:
                reasons[pos].append(f"NON_FINITE_{feature.upper()}")
        work[feature] = numeric

    target = pd.to_numeric(work["target"], errors="coerce")
    bad_target = target.isna() | ~target.isin([0, 1])
    for pos, bad in enumerate(bad_target.to_numpy()):
        if bad:
            reasons[pos].append("INVALID_TARGET")
    work["target"] = target

    reason_text = [";".join(row) for row in reasons]
    invalid_mask = np.array([bool(row) for row in reasons])
    invalid = work.loc[invalid_mask].copy()
    invalid["reason_codes"] = [reason_text[i] for i, bad in enumerate(invalid_mask) if bad]
    valid = work.loc[~invalid_mask].copy()
    if valid.empty:
        raise ValueError("No valid records remain after validation")
    valid["record_id"] = valid["record_id"].astype(str)
    valid["target"] = valid["target"].astype(int)

    distributions: dict[str, Any] = {}
    for feature in FEATURES:
        series = work[feature].replace([np.inf, -np.inf], np.nan)
        distributions[feature] = {
            "count": int(series.count()),
            "missing_count": int(series.isna().sum()),
            "mean": None if series.count() == 0 else float(series.mean()),
            "std": None if series.count() == 0 else float(series.std()),
            "min": None if series.count() == 0 else float(series.min()),
            "max": None if series.count() == 0 else float(series.max()),
        }
    profile = {
        "input_rows": int(len(frame)),
        "valid_rows": int(len(valid)),
        "invalid_rows": int(len(invalid)),
        "missing_feature_values": {
            feature: int(work[feature].isna().sum()) for feature in FEATURES
        },
        "target_distribution_valid_rows": {
            str(int(key)): int(value) for key, value in valid["target"].value_counts().sort_index().items()
        },
        "feature_distributions": distributions,
    }
    return ValidationResult(valid_records=valid, invalid_records=invalid, profile=profile)
