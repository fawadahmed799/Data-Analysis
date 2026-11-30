import unittest

from validate import DATA, load_csv, reconcile


class ReconciliationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary, cls.exceptions = reconcile(
            load_csv(DATA / "source_snapshot.csv"),
            load_csv(DATA / "target_snapshot.csv"),
            load_csv(DATA / "change_events.csv"),
        )
        cls.reasons = {row["reason_code"] for row in cls.exceptions}

    def test_counts_and_coverage(self):
        self.assertEqual(self.summary["source_record_count"], 6)
        self.assertEqual(self.summary["target_record_count"], 7)
        self.assertEqual(self.summary["common_key_count"], 5)
        self.assertEqual(self.summary["missing_target_key_count"], 1)
        self.assertEqual(self.summary["target_only_key_count"], 1)

    def test_duplicate_and_field_exceptions_are_reported(self):
        self.assertEqual(self.summary["duplicate_target_key_count"], 1)
        self.assertIn("DUPLICATE_TARGET_KEY", self.reasons)
        self.assertIn("FIELD_MISMATCH", self.reasons)
        self.assertIn("TARGET_NULL", self.reasons)
        self.assertIn("MISSING_TARGET_RECORD", self.reasons)
        self.assertIn("TARGET_ONLY_RECORD", self.reasons)

    def test_event_ledger_covers_insert_update_delete(self):
        self.assertEqual(self.summary["cdc_event_counts"], {
            "DELETE": 1, "INSERT": 1, "UPDATE": 1
        })
        self.assertTrue(self.summary["synthetic_data"])

    def test_decimal_formatting_is_normalized(self):
        self.assertFalse(any(
            row["business_key"] == "1001" and row["reason_code"] == "FIELD_MISMATCH"
            for row in self.exceptions
        ))


if __name__ == "__main__":
    unittest.main()
