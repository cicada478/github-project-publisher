import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_preflight import make_repository, NOREPLY, SCRIPTS, run_git
from test_privacy import VALUE


class ReportTests(unittest.TestCase):
    def test_cli_outputs_and_draft(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_repository(root, NOREPLY)
            run_git(root, "branch", "-m", "personal-branch")
            draft = root / "private-name.txt"
            draft.write_text(VALUE, encoding="utf8")
            for fmt in ("text", "json", "markdown"):
                result = subprocess.run([sys.executable, "-B", SCRIPTS / "preflight.py", root,
                                         "--format", fmt, "--draft", draft], capture_output=True, encoding="utf8")
                self.assertEqual(result.returncode, 1)
                for hidden in (root.name, draft.name, "personal-branch", VALUE):
                    self.assertNotIn(hidden, result.stdout + result.stderr)
                self.assertIn("draft-provider-key", result.stdout)
                if fmt == "markdown":
                    self.assertIn("\n## Unverified\n", result.stdout)
                    self.assertIn("draft_1_sha256", result.stdout)
                if fmt == "json":
                    self.assertEqual(json.loads(result.stdout)["status"], "blocked")
