import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.data import FEATURES, generate_synthetic_data
from src.modeling import fit_workflow, score_classifier, score_reconstruction
from src.output import merge_scoring_branches
from src.run_pipeline import run
from src.validation import validate_dataset


class SyntheticPipelineTests(unittest.TestCase):
    def test_generator_is_reproducible_and_schema_validation_reports_invalid_rows(self):
        first = generate_synthetic_data(seed=17)
        second = generate_synthetic_data(seed=17)
        pd.testing.assert_frame_equal(first, second)
        checked = validate_dataset(first)
        self.assertEqual(len(checked.valid_records) + len(checked.invalid_records), len(first))
        self.assertEqual(len(checked.invalid_records), 2)
        self.assertTrue(checked.invalid_records["reason_codes"].str.len().gt(0).all())
        self.assertGreater(sum(checked.profile["missing_feature_values"].values()), 0)
        self.assertEqual(len(checked.valid_records), len(first) - 2)

    def test_missing_schema_and_bad_inputs_fail_explicitly(self):
        with self.assertRaisesRegex(ValueError, "Missing required columns"):
            validate_dataset(pd.DataFrame({"record_id": ["x"]}))
        with self.assertRaisesRegex(ValueError, "empty"):
            validate_dataset(generate_synthetic_data().iloc[0:0])
        with self.assertRaisesRegex(ValueError, "at least 60"):
            generate_synthetic_data(n_samples=20)

    def test_duplicate_ids_and_invalid_feature_values_are_flagged(self):
        frame = generate_synthetic_data(n_samples=100)
        frame.loc[4, "record_id"] = frame.loc[3, "record_id"]
        frame.loc[5, "feature_1"] = "not-a-number"
        checked = validate_dataset(frame)
        reasons = ";".join(checked.invalid_records["reason_codes"])
        self.assertIn("DUPLICATE_RECORD_ID", reasons)
        self.assertIn("NON_NUMERIC_FEATURE_1", reasons)

    def test_preprocessing_is_train_only_and_pca_shapes_are_consistent(self):
        checked = validate_dataset(generate_synthetic_data())
        workflow = fit_workflow(checked.valid_records)
        self.assertTrue(set(workflow.train_ids).isdisjoint(set(workflow.test_ids)))
        self.assertEqual(workflow.train_pca.shape[1], workflow.pca.n_components_)
        self.assertEqual(workflow.test_pca.shape, (len(workflow.test_ids), workflow.pca.n_components_))
        self.assertGreaterEqual(workflow.pca.explained_variance_ratio_.sum(), 0.90 - 1e-10)
        self.assertEqual(len(workflow.imputer.statistics_), len(FEATURES))
        self.assertEqual(len(workflow.scaler.mean_), len(FEATURES))
        self.assertEqual(workflow.train_pca.shape[0], len(workflow.train_ids))

    def test_scoring_outputs_are_valid_and_merge_preserves_traceability(self):
        checked = validate_dataset(generate_synthetic_data())
        workflow = fit_workflow(checked.valid_records)
        classifier = score_classifier(workflow)
        diagnostic = score_reconstruction(workflow)
        self.assertEqual(len(classifier), len(workflow.test_ids))
        self.assertTrue(classifier["score_probability"].between(0, 1).all())
        self.assertTrue(classifier["predicted_class"].isin([0, 1]).all())
        self.assertTrue(np.isfinite(diagnostic["reconstruction_error"]).all())
        merged = merge_scoring_branches(classifier, diagnostic, "2026-01-01T00:00:00+00:00", "test-run")
        self.assertEqual(set(merged["record_id"]), set(workflow.test_ids))
        self.assertEqual(len(merged), len(workflow.test_ids))
        self.assertEqual(set(merged["process_id"]), {"test-run"})

    def test_merge_rejects_mismatched_duplicate_and_invalid_scores(self):
        classifier = pd.DataFrame({"record_id": ["a", "b"], "predicted_class": [0, 1], "score_probability": [0.2, 0.8]})
        diagnostic = pd.DataFrame({"record_id": ["a", "c"], "reconstruction_error": [0.1, 0.2]})
        with self.assertRaisesRegex(ValueError, "mismatched"):
            merge_scoring_branches(classifier, diagnostic, "time", "pid")
        duplicate = pd.concat([classifier, classifier.iloc[[0]]], ignore_index=True)
        with self.assertRaisesRegex(ValueError, "unique"):
            merge_scoring_branches(duplicate, diagnostic, "time", "pid")
        bad_probability = classifier.copy()
        bad_probability.loc[0, "score_probability"] = 1.2
        matching_diagnostic = pd.DataFrame({"record_id": ["a", "b"], "reconstruction_error": [0.1, 0.2]})
        with self.assertRaisesRegex(ValueError, "within \[0, 1\]"):
            merge_scoring_branches(bad_probability, matching_diagnostic, "time", "pid")

    def test_end_to_end_writes_expected_outputs(self):
        with tempfile.TemporaryDirectory() as folder:
            summary = run(folder)
            expected = {
                "synthetic_input.csv", "invalid_records.csv", "scores.csv",
                "quality_profile.json", "run_summary.json",
            }
            self.assertTrue(expected.issubset({path.name for path in Path(folder).iterdir()}))
            self.assertTrue(summary["synthetic_data"])
            scores = pd.read_csv(Path(folder) / "scores.csv")
            self.assertIn("record_id", scores.columns)
            self.assertIn("run_timestamp_utc", scores.columns)
            self.assertIn("process_id", scores.columns)


if __name__ == "__main__":
    unittest.main()
