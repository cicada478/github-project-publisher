"""Exercise the action checklist and local-only entry points with synthetic inputs."""
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from test_preflight import SCRIPTS
from test_privacy import VALUE
import documentation_check
import privacy_scan
from task_plan import TASKS, plan


class TaskPlanTests(unittest.TestCase):
    def test_narrow_reviews_do_not_expand(self):
        self.assertEqual(plan(["readme-check"])["guides"], ["references/readme-guide.md"])
        for action, only in (
            ("readme-check", "readme-structure"), ("file", "file-privacy"),
            ("draft", "draft-privacy"), ("verify-assets", "remote-asset-digests"),
        ):
            self.assertEqual(plan([action])["required_by_action"], {action: (only,)})

    def test_all_public_drafts_need_privacy_without_publication(self):
        for action in ("commit-text", "pr-text", "release-text"):
            checks = plan([action])["required_by_action"][action]
            self.assertIn("draft-privacy", checks)
            self.assertTrue(set(checks).isdisjoint({"identity", "destination-and-visibility",
                                                    "committed-refs-and-history", "remote-asset-digests"}))

    def test_combined_actions_retain_each_gate(self):
        actions = ["readme-write", "commit", "push", "push"]
        result = plan(actions)
        self.assertEqual(result["mode"], "plan-only")
        self.assertEqual(result["guides"].count("references/privacy-review.md"), 1)
        checks = result["required_by_action"]
        self.assertEqual(list(checks), actions[:3])
        self.assertTrue({"readme-structure", "file-privacy"} <= set(checks["readme-write"]))
        self.assertTrue({"staged-diff-and-index", "identity", "draft-privacy"} <= set(checks["commit"]))
        self.assertTrue({"committed-refs-and-history", "remote-ref-match"} <= set(checks["push"]))

    def test_exposure_never_uses_a_text_only_check(self):
        for action in ("push", "pr", "release", "staging", "public"):
            checks = plan([action])["required_by_action"][action]
            self.assertTrue({"authority", "destination-and-visibility",
                             "committed-refs-and-history", "candidate-validation"} <= set(checks))
            if action in {"pr", "release"}:
                self.assertIn("draft-privacy", checks)
            if action in {"release", "public", "staging"}:
                self.assertIn("asset-content-before-upload", checks)
                self.assertIn("remote-asset-digests", checks)
        self.assertTrue({"visibility-approval", "fresh-clone"} <= set(TASKS["public"].checks))
        self.assertIn("public-update-approval", TASKS["staging"].checks)
        self.assertTrue({"identity", "draft-privacy"} <= set(TASKS["annotated-tag"].checks))
        self.assertNotIn("identity", TASKS["tag"].checks)

    def test_no_implicit_actions_or_missing_guides(self):
        for actions in ([], ["push", "unknown"]):
            with self.assertRaises(ValueError):
                plan(actions)
        manual = (SCRIPTS.parent / "SKILL.md").read_text(encoding="utf8")
        for action in TASKS:
            self.assertIn(chr(96) + action + chr(96), manual)
            for guide in plan([action])["guides"]:
                self.assertTrue((SCRIPTS.parent / guide).is_file(), guide)


class LocalOnlyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.file = self.root / "private-note.txt"
        self.file.write_text("ready", encoding="utf8")

    def invoke(self, module, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(sys, "argv", ["check", *map(str, args)]), \
                patch("subprocess.Popen", side_effect=AssertionError("Unexpected subprocess")), \
                patch("socket.socket", side_effect=AssertionError("Unexpected network access")), \
                redirect_stdout(stdout), redirect_stderr(stderr):
            code = module.main()
        for value in (self.root.name, self.file.name, VALUE):
            self.assertNotIn(value, stdout.getvalue() + stderr.getvalue())
        return code, stdout.getvalue()

    def test_readme_format_ignores_unrelated_files(self):
        self.file.write_text(VALUE, encoding="utf8")
        (self.root / "README.md").write_text(
            "# Demo\n## Overview\nDemo\n## Usage\nRead\n## License\nMIT\n", encoding="utf8")
        code, _ = self.invoke(documentation_check, self.root, "--non-runnable")
        self.assertEqual(code, 0)
        code, _ = self.invoke(documentation_check, self.root)
        self.assertEqual(code, 1)

    def test_selected_files_only_and_digest_invalidation(self):
        other = self.root / ".env"
        other.write_text(VALUE, encoding="utf8")
        code, raw = self.invoke(privacy_scan, "--file", self.file, "--format", "json")
        self.assertEqual(code, 0)
        first = json.loads(raw)["metadata"]
        self.assertEqual(first["file_1_sha256"], hashlib.sha256(self.file.read_bytes()).hexdigest())
        self.assertFalse(first["history_scanned"])
        self.file.write_text("changed", encoding="utf8")
        code, raw = self.invoke(privacy_scan, "--file", self.file, "--draft", other, "--format", "json")
        self.assertEqual(code, 1)
        self.assertNotEqual(first["file_1_sha256"], json.loads(raw)["metadata"]["file_1_sha256"])
        self.assertIn("draft-provider-key", raw)

    def test_file_rules_and_private_draft_storage(self):
        agent = self.root / ".codex"
        agent.mkdir()
        config = agent / "config.toml"
        config.write_text('url = "http://localhost:8080"', encoding="utf8")
        code, raw = self.invoke(privacy_scan, "--file", config, "--strict")
        self.assertEqual(code, 1)
        self.assertIn("agent-config", raw)
        self.assertIn("local-endpoint", raw)
        self.assertNotIn("config.toml", raw)
        self.assertEqual(self.invoke(privacy_scan, "--draft", config, "--strict")[0], 0)

    def test_structured_draft_and_markdown(self):
        self.file.write_text('{"api\\u005fkey":\n"' + "a" * 24 + '"}', encoding="utf8")
        self.assertEqual(self.invoke(privacy_scan, "--draft", self.file)[0], 1)
        self.file.write_text("[Overview](#overview)", encoding="utf8")
        self.assertEqual(self.invoke(privacy_scan, "--draft", self.file, "--strict")[0], 0)

    def test_incomplete_inputs_fail(self):
        for path in (self.root, self.root / "absent"):
            self.assertEqual(self.invoke(privacy_scan, "--draft", path)[0], 2)
        with patch.object(privacy_scan, "MAX_TEXT_SCAN_BYTES", 2):
            self.assertEqual(self.invoke(privacy_scan, "--file", self.file)[0], 2)
        self.file.write_bytes(b"\xff\xfeA")
        self.assertEqual(self.invoke(privacy_scan, "--draft", self.file)[0], 3)
        with patch.object(Path, "lstat", return_value=os.stat_result((0o120777,) + (0,) * 9)):
            self.assertEqual(self.invoke(privacy_scan, "--file", self.file)[0], 2)

    def test_cli_without_git_or_repository(self):
        result = subprocess.run(
            [sys.executable, "-B", SCRIPTS / "privacy_scan.py", "--draft", self.file,
             "--file", self.file, "--format", "markdown"], env=dict(os.environ, PATH=""),
            cwd=self.root, capture_output=True, encoding="utf8")
        self.assertEqual(result.returncode, 0)
        self.assertIn("Selected text only", result.stdout)
        self.assertIn("draft_1_sha256", result.stdout)
        self.assertNotIn(self.file.name, result.stdout)
