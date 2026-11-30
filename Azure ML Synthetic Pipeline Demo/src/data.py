"""Create reproducible synthetic records with generic fields only."""

import numpy as np
import pandas as pd

FEATURES = ["feature_1", "feature_2", "feature_3", "feature_4", "feature_5"]
REQUIRED_COLUMNS = ["record_id", *FEATURES, "target"]


def generate_synthetic_data(n_samples: int = 600, seed: int = 2026) -> pd.DataFrame:
    """Generate synthetic correlated features, labels, missingness and two invalid rows."""
    if n_samples < 60:
        raise ValueError("n_samples must be at least 60 to support a stable train/test split")
    rng = np.random.default_rng(seed)
    latent = rng.normal(size=(n_samples, 3))
    noise = rng.normal(scale=0.35, size=(n_samples, 5))
    matrix = np.column_stack([
        latent[:, 0] + noise[:, 0],
        0.75 * latent[:, 0] + 0.55 * latent[:, 1] + noise[:, 1],
        latent[:, 1] + noise[:, 2],
        0.65 * latent[:, 1] + 0.55 * latent[:, 2] + noise[:, 3],
        latent[:, 2] + noise[:, 4],
    ])
    probability = 1.0 / (1.0 + np.exp(-1.3 * (latent[:, 0] - 0.45 * latent[:, 1])))
    target = rng.binomial(1, probability).astype(int)
    frame = pd.DataFrame(matrix, columns=FEATURES)
    frame.insert(0, "record_id", [f"SYN-{i:05d}" for i in range(n_samples)])
    frame["target"] = target

    # Missing feature values are expected input-quality cases; training medians impute them.
    for feature in FEATURES:
        missing_rows = rng.choice(n_samples, size=max(1, n_samples // 100), replace=False)
        frame.loc[missing_rows, feature] = np.nan

    # Deterministic examples for invalid-record validation (not used for model training).
    frame.loc[0, "feature_3"] = np.inf
    frame.loc[1, "target"] = 2
    return frame[REQUIRED_COLUMNS]
