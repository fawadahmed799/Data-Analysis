"""Train-only preprocessing, PCA, logistic regression and scoring branches."""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

from .data import FEATURES


@dataclass
class FittedWorkflow:
    train_ids: pd.Series
    test_ids: pd.Series
    y_train: pd.Series
    y_test: pd.Series
    imputer: SimpleImputer
    scaler: StandardScaler
    pca: PCA
    model: LogisticRegression
    train_scaled: np.ndarray
    test_scaled: np.ndarray
    train_pca: np.ndarray
    test_pca: np.ndarray


def fit_workflow(valid_records: pd.DataFrame, seed: int = 2026) -> FittedWorkflow:
    """Split first; fit imputer, scaler, PCA, and model on training records only."""
    if len(valid_records) < 30:
        raise ValueError("At least 30 valid records are required for the demonstration split")
    if valid_records["target"].nunique() != 2:
        raise ValueError("Training data must include both target classes")
    train, test = train_test_split(
        valid_records, test_size=0.25, random_state=seed, stratify=valid_records["target"]
    )
    x_train = train[FEATURES].astype(float)
    x_test = test[FEATURES].astype(float)
    imputer = SimpleImputer(strategy="median")
    train_imputed = imputer.fit_transform(x_train)
    test_imputed = imputer.transform(x_test)
    scaler = StandardScaler()
    train_scaled = scaler.fit_transform(train_imputed)
    test_scaled = scaler.transform(test_imputed)

    pca = PCA(n_components=0.90, svd_solver="full")
    train_pca = pca.fit_transform(train_scaled)
    test_pca = pca.transform(test_scaled)
    model = LogisticRegression(max_iter=1000, random_state=seed)
    model.fit(train_pca, train["target"].astype(int))
    return FittedWorkflow(
        train_ids=train["record_id"].reset_index(drop=True),
        test_ids=test["record_id"].reset_index(drop=True),
        y_train=train["target"].reset_index(drop=True),
        y_test=test["target"].reset_index(drop=True),
        imputer=imputer,
        scaler=scaler,
        pca=pca,
        model=model,
        train_scaled=train_scaled,
        test_scaled=test_scaled,
        train_pca=train_pca,
        test_pca=test_pca,
    )


def score_classifier(workflow: FittedWorkflow) -> pd.DataFrame:
    probabilities = workflow.model.predict_proba(workflow.test_pca)[:, 1]
    labels = workflow.model.predict(workflow.test_pca)
    return pd.DataFrame({
        "record_id": workflow.test_ids.astype(str),
        "predicted_class": labels.astype(int),
        "score_probability": probabilities.astype(float),
    })


def score_reconstruction(workflow: FittedWorkflow) -> pd.DataFrame:
    reconstructed = workflow.pca.inverse_transform(workflow.test_pca)
    errors = np.mean(np.square(workflow.test_scaled - reconstructed), axis=1)
    return pd.DataFrame({
        "record_id": workflow.test_ids.astype(str),
        "reconstruction_error": errors.astype(float),
    })
