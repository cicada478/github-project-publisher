import json
import tempfile
import unittest
from pathlib import Path

from test_preflight import make_repository, NOREPLY, preflight, run_git

VALUE = "sk-" + "proj-" + "x" * 64
GENERIC = "abc" * 9


class PrivacyTests(unittest.TestCase):
    def test_credentials(self):
        for text in (
            'OPENAI_API_' + 'KEY="' + VALUE + '"', json.dumps({"api_" + "key": GENERIC}),
            'service_client_sec' + 'ret: ' + GENERIC, 'api' 'Key = ' + GENERIC,
            'message ' + VALUE, json.dumps({"Authorization": "Bearer " + GENERIC}),
            'pass' 'word = "p@ssword' + GENERIC + '"',
            'api_' 'key = os.getenv("KEY", "' + GENERIC + '")',
        ):
            findings = []
            preflight.scan_text_lines([text], "settings", "", findings)
            self.assertTrue(any(f.severity == "blocker" for f in findings))
            self.assertNotIn(GENERIC, str(findings))
            self.assertNotIn(VALUE, str(findings))

    def test_references(self):
        for text in ('api_key = os.getenv("OPENAI_API_KEY")', 'api_key = process.env.KEY',
                     'token = $' + '{TOKEN}', 'api_key = YOUR_API_KEY', 'password = os.environ["PASS"]'):
            findings = []
            preflight.scan_text_lines([text], "example.py", ".py", findings)
            self.assertFalse(findings)

    def test_encodings(self):
        for encoding in ("utf-8-sig", "utf-16", "utf-16-be", "utf-16-le", "utf-32"):
            findings = []
            preflight.scan_bytes(("API_" "KEY=" + GENERIC).encode(encoding), "config", "", findings)
            self.assertIn("generic-secret-assignment", {f.code for f in findings})
        findings = []
        preflight.scan_bytes(b"\xff\xfeA", "config.ini", ".ini", findings)
        self.assertIn("content-scan-incomplete", {f.code for f in findings})

    def test_multiline_json_and_escaped_key(self):
        data = ('{"api\\u005fkey":\n"' + GENERIC + '"}').encode()
        findings = []
        preflight.scan_bytes(data, "config.json", ".json", findings)
        self.assertIn("generic-secret-assignment", {f.code for f in findings})

    def test_config_and_sample(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_repository(root, NOREPLY)
            (root / ".env.example").write_text("OPENAI_API_KEY=\n", encoding="utf8")
            (root / ".codex").mkdir()
            (root / ".codex/config.toml").write_text('url="http://localhost:8080"', encoding="utf8")
            _, findings = preflight.inspect_repository(root)
            self.assertFalse(any(f.severity == "blocker" for f in findings))
            self.assertIn("agent-config", {f.code for f in findings})
            (root / ".env.example").write_text("API_" "KEY=" + GENERIC, encoding="utf-16")
            run_git(root, "add", ".")
            _, findings = preflight.inspect_repository(root, staged_only=True)
            self.assertIn("staged-generic-secret-assignment", {f.code for f in findings})
            self.assertIn("staged-agent-config", {f.code for f in findings})
            self.assertIn("staged-local-endpoint", {f.code for f in findings})
            run_git(root, "commit", "-m", "fixture")
            _, findings = preflight.inspect_repository(root, include_worktree=False)
            self.assertIn("history-generic-secret-assignment", {f.code for f in findings})
            self.assertIn("history-local-endpoint", {f.code for f in findings})
