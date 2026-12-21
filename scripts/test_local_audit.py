"""Offline regression tests. See README for the live Ollama check."""
import json
import unittest
from unittest.mock import patch

import local_audit


class AuditTests(unittest.TestCase):
    record = {"pair_id": "pair", "retracted_title": "Example",
              "contexts": [{"before": "", "sentence": "The effect doubled [→1].", "after": ""}]}

    def classify(self, stance="neutral", quote="effect doubled", reason="stop"):
        content = json.dumps({"stance": stance, "use": "specific", "quote": quote})
        response = {"model": "local", "done": True, "done_reason": reason,
                    "message": {"content": content}, "prompt_eval_count": 60, "eval_count": 12}
        with patch.object(local_audit, "ollama", return_value=response):
            return local_audit.classify_context(self.record, 0, "local")

    def test_citation_and_quote(self):
        row = self.classify()
        self.assertEqual(row["label"], "substantive")
        self.assertTrue(row["quote_ok"])
        row = self.classify("disputed", "made up")
        self.assertEqual(row["label"], "aware")
        self.assertFalse(row["quote_ok"])

    def test_unusable_replies(self):
        with self.assertRaises(ValueError):
            self.classify("unsure")
        with self.assertRaises(ValueError):
            self.classify(reason="length")

    def test_remote_tag_rejected(self):
        remote = {"name": "remote", "details": {"format": "gguf"}, "remote_model": "cloud"}
        with patch.object(local_audit, "ollama", return_value={"models": [remote]}):
            with self.assertRaises(ValueError):
                local_audit.local_digest("remote")


if __name__ == "__main__":
    unittest.main()
