import tempfile
import unittest
from pathlib import Path

from codebuilder.core import (
    PROVIDER_DEFAULTS, chat_completion, list_project_files, safe_project_path,
    search_project_files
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

    def test_search_project_files_finds_case_insensitive_matches(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "src").mkdir()
            (root / "src" / "main.py").write_text("print('Hello World')\\n", encoding="utf-8")
            (root / "notes.txt").write_text("nothing here\\nHELLO again\\n", encoding="utf-8")
            (root / ".git").mkdir()
            (root / ".git" / "secret.txt").write_text("hello", encoding="utf-8")
            results = search_project_files(root, "hello")
            self.assertEqual([item[0] for item in results], ["notes.txt", "src/main.py"])
            self.assertEqual(results[0][1], 2)

    def test_search_project_files_handles_empty_query_and_limit(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "a.txt").write_text("match\\nmatch\\n", encoding="utf-8")
            self.assertEqual(search_project_files(root, ""), [])
            self.assertEqual(len(search_project_files(root, "match", max_results=1)), 1)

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
