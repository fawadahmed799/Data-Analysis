import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import Mock, patch

import checker


class AvailabilityCheckerTests(unittest.TestCase):
    def test_up_response_is_reported(self):
        response = Mock()
        response.getcode.return_value = 200
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        with patch("checker.urllib.request.urlopen", return_value=response) as urlopen:
            result = checker.check_endpoint({
                "id": "ok", "category": "Demo", "url": "https://example.com"
            })
        self.assertEqual(result["status"], "UP")
        self.assertEqual(result["http_status"], 200)
        self.assertEqual(urlopen.call_args.kwargs["timeout"], checker.DEFAULT_TIMEOUT_SECONDS)

    def test_http_error_is_down(self):
        error = urllib.error.HTTPError("https://example.com", 503, "Unavailable", {}, None)
        with patch("checker.urllib.request.urlopen", side_effect=error):
            result = checker.check_endpoint({
                "id": "unavailable", "category": "Demo", "url": "https://example.com"
            })
        self.assertEqual(result["status"], "DOWN")
        self.assertEqual(result["http_status"], 503)

    def test_connection_error_is_error(self):
        with patch("checker.urllib.request.urlopen", side_effect=urllib.error.URLError("offline")):
            result = checker.check_endpoint({
                "id": "offline", "category": "Demo", "url": "https://example.com"
            })
        self.assertEqual(result["status"], "ERROR")
        self.assertIsNone(result["http_status"])

    def test_timeout_is_error(self):
        with patch("checker.urllib.request.urlopen", side_effect=TimeoutError("timed out")):
            result = checker.check_endpoint({
                "id": "slow", "category": "Demo", "url": "https://example.com"
            })
        self.assertEqual(result["status"], "ERROR")

    def test_config_and_category_selection(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "checks.json"
            path.write_text(json.dumps({"checks": [
                {"id": "a", "category": "One", "url": "https://example.com"},
                {"id": "b", "category": "Two", "url": "https://example.org"},
            ]}), encoding="utf-8")
            checks = checker.load_config(path)
        self.assertEqual([x["id"] for x in checker.select_checks(checks, category="two")], ["b"])
        self.assertEqual([x["id"] for x in checker.select_checks(checks, check_ids=["a"])], ["a"])

    def test_invalid_scheme_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "http or https"):
            checker.load_config_from_data({"checks": [
                {"id": "bad", "category": "Demo", "url": "file:///etc/passwd"}
            ]})


if __name__ == "__main__":
    unittest.main()
