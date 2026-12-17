"""Regression tests use synthetic names and local repositories only."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_preflight import NOREPLY, SCRIPTS, make_repository, run_git
from test_privacy import GENERIC, VALUE
import documentation_check
import preflight
import privacy_scan
import push_guard
import release_integrity
import verify_plan


class TempCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.repo = self.root / "candidate"
        self.repo.mkdir()

    def cli(self, name, *args):
        return subprocess.run([sys.executable, "-B", SCRIPTS / name, *args],
                              capture_output=True, encoding="utf-8")


class PrivacyRegressionTests(TempCase):
    def scan(self, content, suffix=".txt"):
        found = []
        privacy_scan.scan_bytes(content.encode(), "input" + suffix, suffix, found)
        return {f.code for f in found}

    def test_json_pem(self):
        marker = "-----BEGIN " + "PRIVATE KEY-----"
        body = json.dumps({"private_key": marker + "\n" + GENERIC + "\n"})
        self.assertIn("private-key", self.scan(body, ".json"))
        self.assertIn("private-key", self.scan(body.replace("BEGIN", "BEG\\u0049N"), ".json"))

    def test_concatenated_label(self):
        label = '"api_' + 'key: "'
        self.assertFalse(self.scan(label + ' + variable + " suffix"', ".py"))
        self.assertIn("generic-secret-assignment", self.scan(label + GENERIC + '"', ".py"))

    def test_yaml_blocks(self):
        for indicator in ("|", "|-", ">+", ">"):
            text = "api_key: " + indicator + "\n  " + GENERIC + "\n"
            self.assertIn("yaml-secret", self.scan(text, ".yaml"))
        self.assertFalse(self.scan("description: |\n  Normal documentation", ".yml"))

    def test_jwt_and_signed_links(self):
        self.assertIn("jwt", self.scan("令牌eyJ" + ".".join([GENERIC] * 3)))
        for param in ("X-Amz-Signature", "sig", "X-Goog-Signature"):
            self.assertIn("signed-url", self.scan("https://example.invalid/?" + param + "=" + GENERIC))

    def test_chinese_and_uri(self):
        self.assertIn("provider-key", self.scan("密钥是" + VALUE))
        for prefix in ("路径是", "file:///"):
            self.assertIn("machine-local-path", self.scan(prefix + "C" + ":/Users/ExamplePrivate/project"))
        self.assertIn("machine-local-path", self.scan("file:///" + "home/person/example"))
        self.assertNotIn("machine-local-path", self.scan("https://example.invalid/home/private"))

    def test_contact_columns(self):
        self.assertIn("personal-data-columns", self.scan("email,phone\ncustomer@example.invalid,123", ".csv"))
        self.assertNotIn("personal-data-columns", self.scan("name,price\nhello,42", ".csv"))

    def test_safe_expressions_and_actual_logging(self):
        for line in ("api_key = settings.api_key", 'print("authentication succeeded")',
                     'logger.' + 'info("password=[REDACTED]")', 'api_key = "[REDACTED]"',
                     'OPENAI_API_KEY: $' + '{{secrets.OPENAI_API_KEY}}'):
            self.assertEqual(self.scan(line, ".py"), set())
        self.assertIn("sensitive-data-log-sink", self.scan("logger." + "info(password)", ".py"))
        self.assertIn("generic-secret-assignment", self.scan("api_key = settings.api_key, password=" + GENERIC))

    def test_review_binding_and_no_high_confidence_exemption(self):
        source = self.repo / "file.ini"
        source.write_text("api_" + "key=" + GENERIC, encoding="utf8")
        args = ("privacy_scan.py", "--format", "json", "--file", source)
        result = self.cli(*args)
        self.assertEqual(result.returncode, 1)
        item = json.loads(result.stdout)["findings"][0]
        self.assertTrue(item["review_id"])
        review = self.root / "review.json"
        review.write_text(json.dumps([{"review_id": item["review_id"], "reason": "test fixture",
                                       "reviewer": "private reviewer"}]), encoding="utf8")
        result = self.cli(*args, "--reviews", review)
        self.assertEqual(result.returncode, 0)
        self.assertNotIn("private reviewer", result.stdout)
        source.write_text(source.read_text(encoding="utf8") + "\n", encoding="utf8")
        self.assertNotEqual(self.cli(*args, "--reviews", review).returncode, 0)
        source.write_text(VALUE, encoding="utf8")
        self.assertIsNone(json.loads(self.cli(*args).stdout)["findings"][0]["review_id"])

    def test_localized_redaction(self):
        path = self.repo / "never-print.ini"
        path.write_text("api_" + "key=" + GENERIC, encoding="utf8")
        result = self.cli("privacy_scan.py", "--file", path, "--lang", "zh")
        self.assertEqual(result.returncode, 1)
        self.assertIn("暂缓发布", result.stdout)
        self.assertIn("环境变量", result.stdout)
        for secret in (GENERIC, path.name, self.root.name):
            self.assertNotIn(secret, result.stdout)


class GitSafetyTests(TempCase):
    def setUp(self):
        super().setUp()
        make_repository(self.repo, NOREPLY)

    def test_effective_and_created_identity(self):
        options = dict(identity_policy="noreply", approved_noreply=NOREPLY)
        env = dict(os.environ, GIT_AUTHOR_EMAIL="sample@example.invalid",
                   GIT_COMMITTER_EMAIL="sample@example.invalid")
        with patch.object(preflight, "git", wraps=preflight.git) as git:
            real = git._mock_wraps
            def resolve(root, *args):
                if args[0] == "var":
                    return 0, "Example <sample@example.invalid> 123 +0000"
                return real(root, *args)
            git.side_effect = resolve
            _, items = preflight.inspect_repository(self.repo, staged_only=True, **options)
            self.assertTrue({"effective-author-mismatch", "effective-committer-mismatch"}
                            <= {f.code for f in items if f.severity == "blocker"})
        for args in (["commit", "--allow-empty", "-m", "test"], ["tag", "-a", "v-test", "-m", "test"]):
            subprocess.run(["git", "-C", self.repo, *args], env=env, check=True, capture_output=True)
        _, old = preflight.inspect_repository(self.repo, requested_refs=["v-test"], include_worktree=False)
        self.assertFalse([f for f in old if f.severity == "blocker"])
        _, new = preflight.inspect_repository(self.repo, requested_refs=["v-test"], include_worktree=False,
                                              new_commits=["HEAD"], new_tags=["v-test"], **options)
        self.assertTrue({"new-author-mismatch", "new-committer-mismatch", "new-tagger-mismatch"}
                        <= {f.code for f in new if f.severity == "blocker"})

    def test_unrelated_work_and_incomplete_index(self):
        (self.repo / "other.txt").write_text(VALUE, encoding="utf8")
        result = self.cli("preflight.py", self.repo, "--strict", "--committed-only", "--ref", "main")
        self.assertEqual(result.returncode, 0)
        with patch.object(preflight, "index_snapshot", side_effect=RuntimeError("test")):
            meta, findings = preflight.inspect_repository(self.repo, staged_only=True)
            self.assertEqual(meta["checks"]["index"], "incomplete")
            self.assertFalse(meta["staged_content_scanned"])
            self.assertTrue(any(f.severity == "blocker" for f in findings))

    def test_scoped_push_and_stale_oid(self):
        name = "refs/heads/main"
        raw = self.cli("preflight.py", self.repo, "--committed-only", "--ref", name, "--format", "json")
        data = json.loads(raw.stdout)
        targets = push_guard.mappings(self.repo, [name], data)
        self.assertEqual(list(targets), [name])
        run_git(self.repo, "commit", "--allow-empty", "-m", "changed")
        with self.assertRaises(ValueError):
            push_guard.mappings(self.repo, [name], data)

    def test_guard_rejects_extra_updates_and_pins_source(self):
        source = "a" * 40
        ref = "refs/heads/main"
        ok = f"*\t{source}:{ref}\t[new branch]\n"
        push_guard.check_porcelain(ok, {ref: source})
        for output in ("", ok + ok, ok.replace(source, "b" * 40), ok + ok.replace(ref, "refs/tags/extra")):
            with self.assertRaises(ValueError):
                push_guard.check_porcelain(output, {ref: source})
        preview = f"To local\n{ok}Done\n"
        with patch.object(push_guard, "destination"), patch.object(push_guard, "remote_objects", return_value={}), \
                patch.object(push_guard, "mappings", return_value={ref: source}), \
                patch.object(push_guard, "run", return_value=preview) as run:
            result = push_guard.guard(self.repo, "origin", "local", [ref], {})
            self.assertIn("--no-follow-tags", run.call_args.args)
            self.assertIn("--dry-run", run.call_args.args)
            with self.assertRaises(ValueError):
                push_guard.guard(self.repo, "origin", "local", [ref], {}, result["plan_sha256"])

    def test_multiple_push_urls_block_before_transport(self):
        run_git(self.repo, "remote", "set-url", "--push", "--add", "origin", "https://github.com/other/repo.git")
        with self.assertRaises(ValueError):
            push_guard.destination(self.repo, "origin", "https://github.com/example/project.git")

    def test_batch_keeps_alias_checks(self):
        for i in range(8):
            (self.repo / f"file-{i}").write_text(str(i), encoding="utf8")
        run_git(self.repo, "add", ".")
        run_git(self.repo, "commit", "-m", "fixtures")
        with patch("subprocess.Popen", wraps=subprocess.Popen) as start:
            meta, findings = preflight.inspect_repository(self.repo, include_worktree=False)
            self.assertFalse([f for f in findings if f.severity == "blocker"])
            batches = [a for a in start.call_args_list if "--batch" in a.args[0]]
            self.assertEqual(len(batches), 2)
            self.assertEqual(meta["history_blob_count"], 11)


class EvidenceTests(TempCase):
    def test_missing_assets(self):
        self.assertEqual(release_integrity.verify_assets([], {"assets": []}), [])
        for data in ({}, {"assets": None}, {"assets": [None]}):
            with self.assertRaises(RuntimeError):
                release_integrity.verify_assets([], data)

    def test_selected_evidence_and_changes(self):
        path = self.root / "draft.txt"
        path.write_bytes(b"draft")
        report = self.cli("privacy_scan.py", "--draft", path, "--format", "json")
        raw = report.stdout.encode()
        (self.root / "proof").write_bytes(raw)
        record = {"status": "passed", "path": "proof", "inputs": ["draft.txt"],
                  "sha256": hashlib.sha256(raw).hexdigest()}
        manifest = self.root / "evidence.json"
        manifest.write_text(json.dumps({"draft": {"draft-privacy": record}}), encoding="utf8")
        self.assertFalse(verify_plan.verify(["draft"], manifest, self.repo))
        self.assertTrue(verify_plan.verify(["push"], manifest, self.repo))
        path.write_bytes(b"changed")
        self.assertTrue(verify_plan.verify(["draft"], manifest, self.repo))

    def test_phases(self):
        self.assertIn("push-preview", verify_plan.required(["push"], "before")["push"])
        self.assertNotIn("remote-ref-match", verify_plan.required(["push"], "before")["push"])
        self.assertIn("remote-ref-match", verify_plan.required(["push"], "after")["push"])

    def test_docs_completion_and_bilingual_facts(self):
        path = self.repo / "README.md"
        path.write_bytes((SCRIPTS.parent / "templates/readme/cli.md").read_bytes())
        self.assertTrue(any("unfinished-template" in e for e in documentation_check.check(self.repo)))
        source = ("# Example\n[English](README.en.md)\n## Overview\nDemo\n## Quick start\n"
                  "### Expected result\nOK\n## Usage\n[more](#missing)\n~~~python\nprint(1)\n~~~\n## License\nMIT\n")
        path.write_text(source, encoding="utf8")
        (self.repo / "README.en.md").write_text(source.replace("README.en.md", "README.md")
            .replace("MIT", "GPL-3.0").replace("print(1)", "print(2)"), encoding="utf8")
        errors = documentation_check.check(self.repo, profile="cli")
        self.assertTrue({"missing-installation", "missing-first-run", "command-mismatch", "license-mismatch",
                         "profile-missing-exit-code"} <= set(errors))
        self.assertTrue(any("invalid-anchor" in e for e in errors))
