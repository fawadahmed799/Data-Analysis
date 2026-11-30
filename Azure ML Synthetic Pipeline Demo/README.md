# Azure ML synthetic data preparation and scoring demo

> **Sanitized public portfolio demonstration.** This project uses only generated synthetic records and generic field names. It is inspired by my experience working with Azure Machine Learning Designer and notebook/pipeline workflows, data preparation, PCA-based processing, model training and scoring, Python and R components, output validation, and Azure Blob Storage. It is not a copy of a production pipeline, contains no organizational data or implementation details, and was not deployed for an employer.

## Case study

Analytical workflows often combine data preparation, dimensionality reduction, model scoring, validation, and output handling. Reproducible inputs and explicit checks help make those stages reviewable and traceable, particularly when work is split between pipeline components or scoring branches.

In my professional work, I worked with Azure Machine Learning Designer and notebook/pipeline workflows, including data preparation, PCA-based processing, training and scoring, Python and R components, output validation, and Azure Blob Storage. The local project below is a separate, deliberately small demonstration; it does not represent the exact production model, data, architecture, outputs, or deployment process.

## Data flow

```mermaid
flowchart LR
    A[Fixed-seed synthetic records] --> B[Schema, missingness and validity checks]
    B -->|invalid rows| I[Invalid-row CSV and quality profile]
    B -->|valid rows| C[Train / held-out split]
    C --> D[Train-only median imputation and scaling]
    D --> E[PCA: retain at least 90% training variance]
    E --> F[Logistic regression demo model]
    E --> G[PCA reconstruction diagnostic branch]
    F --> H[Validate and merge by record ID]
    G --> H
    H --> J[Audit metadata and local CSV outputs]
    J -. conceptual object-storage destination only .-> K[Cloud object storage; not connected]
```

## Local workflow

1. Generate 600 deterministic synthetic records with five correlated numeric features, a binary demonstration label, stable record IDs, missing feature values, and two deliberate invalid examples.
2. Validate required columns, IDs, numeric values, target domain, missing values, and basic feature distributions. Invalid rows are excluded from model fitting and written separately with reason codes. Missing feature values are allowed and imputed using medians learned only from training data.
3. Split valid records into train and held-out sets using a fixed seed and stratification. Fit median imputation and standard scaling on training records only.
4. Fit PCA on training data, retaining at least 90% of the variance available in the scaled training sample. Report the resulting component count and explained variance.
5. Fit a transparent **logistic regression demonstration model** on PCA features; score held-out records and produce class probabilities.
6. In a separate scoring branch, compute per-record PCA reconstruction error. Validate branch outputs and merge one-to-one by `record_id` so identity and score traceability are retained.
7. Add a UTC run timestamp and generated process ID, then write synthetic input, invalid records, merged scores, and a summary to local CSV/JSON files.

The local output folder is conceptually analogous to a cloud object-storage destination such as a blob container. This code only writes to the local filesystem; it does not connect to Azure or upload anything.

## Requirements and exact run steps

Python 3.10 or later is recommended. From the repository root:

```bash
cd "Azure ML Synthetic Pipeline Demo"
python -m venv .venv
```

Activate the virtual environment:

```bash
# macOS / Linux
source .venv/bin/activate

# Windows PowerShell
.venv\Scripts\Activate.ps1
```

Install and run:

```bash
python -m pip install -r requirements.txt
python -m src.run_pipeline --output-dir output
python -m unittest discover -s tests -v
```

Expected output files: `synthetic_input.csv`, `invalid_records.csv`, `scores.csv`, `quality_profile.json`, and `run_summary.json` under `output/`. The command prints a compact synthetic-run summary. Re-running with the same package versions and seed reproduces the generated data and train/test split; process ID and run timestamp are intentionally new audit values on each run.

### Optional Azure ML SDK v2 graph example

The default workflow does not require the Azure ML SDK. To build a local pipeline job specification (without submitting it):

```bash
python -m pip install -r requirements-azure.txt
python azure_ml_v2_pipeline.py --output azure_pipeline.yml
```

The script uses placeholder workspace/subscription resource values only as metadata and calls `dump()` to create a YAML specification. It does **not** create an MLClient, authenticate, submit a job, create resources, or deploy. Review the generated YAML and adapt the environment and component settings in an authorized Azure workspace before any separate real use. The graph demonstrates synthetic generation, a preparation/PCA/model scoring component, and a merge/output component. Actual cloud execution is outside this portfolio demo.

## Tests

The standard-library `unittest` suite uses generated data and temporary directories only. It checks schema and invalid-record handling, preprocessing fit behavior, PCA output shape, model/scoring result validity, branch merge and traceability, and invalid inputs. Tests make no network or Azure calls.

## Model limitations and interpretation

PCA is unsupervised and maximizes variance, not predictive usefulness; a lower-variance direction can still matter to a target, and transformed components are less directly interpretable than original features. Logistic regression is selected for clarity, not because it is the model used in professional work. Held-out metrics are calculated only against labels generated by this synthetic process and are not production accuracy claims. Reconstruction error is a descriptive diagnostic, not a validated anomaly detector. No business impact, cloud performance, accuracy, cost, or deployment outcome is claimed.

## Synthetic data and privacy note

All rows, feature values, identifiers, labels, run IDs, and outputs are generated locally from a fixed seed. Generic names such as `feature_1` and `target` are used. No client/employer names, real records, internal table or column names, endpoints, workspace details, credentials, or copied production code are present. Synthetic output should never be interpreted as a result from an employer's systems.
