import tempfile
import unittest
from pathlib import Path

from codebuilder.core import (
    PROVIDER_DEFAULTS, chat_completion, list_project_files, safe_project_path
)


class CoreTests(unittest.TestCase):
    def test_safe_path_inside_project(self):
        with tempfile.TemporaryDirectory() as folder:
            result = safe_project_path(folder, "src/main.js")
            self.assertEqual(result, Path(folder).resolve() / "src" / "main.js")

    def test_rejects_parent_traversal(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):
                safe_project_path(folder, "../outside.txt")

    def test_lists_project_files_and_skips_git(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "index.html").write_text("ok", encoding="utf-8")
            (root / ".git").mkdir()
            (root / ".git" / "config").write_text("ignored", encoding="utf-8")
            self.assertEqual(list_project_files(root), ["index.html"])

    def test_provider_defaults_are_configured(self):
        self.assertEqual(
            set(PROVIDER_DEFAULTS),
            {"OpenAI", "Google Gemini", "Ollama (Local)"}
        )
        self.assertFalse(PROVIDER_DEFAULTS["Ollama (Local)"]["requires_key"])

    def test_missing_endpoint_is_reported_before_network_request(self):
        with self.assertRaisesRegex(ValueError, "API base URL"):
            chat_completion("", "", "model", [], provider="OpenAI")

    def test_unsupported_provider_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unsupported AI provider"):
            chat_completion("http://localhost", "", "model", [], provider="Unknown")


if __name__ == "__main__":
    unittest.main()
