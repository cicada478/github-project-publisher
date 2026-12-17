import tempfile
import unittest
from pathlib import Path

from test_preflight import make_repository, NOREPLY, preflight, run_git
from test_privacy import GENERIC


class GitReviewTests(unittest.TestCase):
    def test_only_selected_messages(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_repository(root, NOREPLY)
            msg = "API_KEY=" + GENERIC
            run_git(root, "commit", "--allow-empty", "-m", "update", "-m", msg)
            run_git(root, "tag", "-a", "v1", "-m", msg)
            run_git(root, "commit", "--allow-empty", "-m", "clean")
            for ref, expected in [("HEAD", {"commit"}), ("v1", {"commit", "tag"}), ("HEAD~2", set())]:
                meta, findings = preflight.inspect_repository(root, requested_refs=[ref], include_worktree=False)
                self.assertEqual({f.code.split("-")[0] for f in findings if f.severity == "blocker"}, expected)
                self.assertNotIn(GENERIC, repr((meta, findings)))

    def test_alias_and_deleted_worktree_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_repository(root, NOREPLY)
            path = root / ".env"
            path.write_bytes((root / "README.md").read_bytes())
            run_git(root, "add", "-f", ".env")
            run_git(root, "commit", "-m", "fixture")
            path.unlink()
            _, findings = preflight.inspect_repository(root)
            codes = {item.code for item in findings}
            self.assertIn("history-sensitive-filename", codes)
            self.assertIn("staged-sensitive-filename", codes)
            self.assertNotIn("scan-failed", codes)
