"""Cross-stage regression tests. Git transports use disposable local directories only."""
import base64
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_preflight import NOREPLY, SCRIPTS, make_repository, run_git
import documentation_check
import preflight
import privacy_scan
import push_guard
import release_integrity
import verify_plan

REF = "refs/heads/main"
IDENT = ["--identity-policy", "noreply", "--expected-github-id", "12345678",
         "--expected-github-login", "example-user"]
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII=")


class Formats(unittest.TestCase):
    def scan(self, content, suffix, prefix=""):
        findings = []
        privacy_scan.scan_bytes(content, "example" + suffix, suffix, findings, prefix)
        return findings

    def test_json_layout_and_duplicate_fields(self):
        value = "aa bb cc dd ee"
        key = "pass" + "word"
        for text in [json.dumps({key: value}), '{"' + key + '":\n"' + value + '"}',
                     '{"' + key + '":\n"' + value + '","' + key + '":""}',
                     json.dumps([{"nested": {key: value}}], indent=4)]:
            for role in ("", "staged-", "history-", "draft-", "commit-", "tag-"):
                for encoding in ("utf8", "utf-8-sig", "utf-16"):
                    found = self.scan(text.replace("\n", "\r\n").encode(encoding), ".json", role)
                    self.assertTrue(any(f.severity == "blocker" for f in found))
                    self.assertNotIn(value, str(found))

    def test_yaml_scalar(self):
        key = "pass" + "word: "
        for value in ("aa bb cc dd ee", "'aa bb cc dd ee'", '"aa bb cc dd ee"', ">\n  aa bb\n  cc dd"):
            self.assertTrue(any(f.severity == "blocker" for f in self.scan((key + value).encode(), ".yaml")))
        self.assertFalse(self.scan((key + "  # comment only").encode(), ".yaml"))

    def test_tables(self):
        for ext, sep in ((".csv", ","), (".tsv", "\t")):
            for field, value, expected in [
                    ("ip_address", "127.0.0.1", None), ("email", "user@example.org", None),
                    ("ipAddress", "10.0.0.1", "network"), ("device_address", "device-1", "device"),
                    ("home_address", "private", "personal"), ("phone", "123", "personal")]:
                data = (field + sep + "qty\n" + value + sep + "1").encode()
                codes = [f.code for f in self.scan(data, ext)]
                self.assertEqual(codes, [expected + "-data-columns"] if expected else [])

    def test_ambiguous_assignment_not_reviewable(self):
        field = "api_" + "key=" + "x" * 20
        found = self.scan((field + ", " + field).encode(), ".txt")
        self.assertTrue(found)
        self.assertTrue(all(not f.review_id for f in found))

    def test_invisible_sections(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for text in ["<!-- hidden -->", "<在此填写安装方式>", "<p></p>", "---", "```sh\n\n```"]:
                (root / "README.md").write_text(
                    "# Test\n## Overview\nDemo\n## Quick start\n### Installation\n" + text +
                    "\n### First run\n" + text + "\n### Expected result\n" + text +
                    "\n## Usage\nExample\n## License\nMIT\n", encoding="utf8")
                self.assertIn("missing-installation", documentation_check.check(root))


class Acceptance(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name).resolve()
        self.repo = self.d / "repo"
        self.repo.mkdir()
        make_repository(self.repo, NOREPLY)
        self.manifest = self.d / "manifest"
        self.records = {}

    def git(self, *args):
        run_git(self.repo, *args)

    def scan(self, *args, expected=0):
        proc = subprocess.run([sys.executable, "-B", SCRIPTS / "preflight.py", self.repo,
                               "--format", "json", *args], capture_output=True)
        self.assertEqual(proc.returncode, expected, proc.stderr)
        return json.loads(proc.stdout) if proc.stdout else None

    def record(self, key, data, **kwargs):
        raw = json.dumps(data).encode()
        (self.d / key).write_bytes(raw)
        self.records[key] = dict(status="passed", path=key, sha256=hashlib.sha256(raw).hexdigest(), **kwargs)

    def verify(self, action, phase="after", **kwargs):
        self.manifest.write_text(json.dumps({action: self.records}), encoding="utf8")
        return verify_plan.verify([action], self.manifest, self.repo, phase, **kwargs)

    def test_worktree_changes(self):
        report = self.scan()
        for c in verify_plan.required(["audit"], "after")["audit"]:
            self.record(c, report if c in verify_plan.NATIVE else {"run": True}, refs=["HEAD"])
        outcomes = {}
        self.assertFalse(self.verify("audit", outcomes=outcomes))
        self.assertEqual(outcomes["audit/candidate-validation"], "record-only")
        x = self.repo / "new.txt"
        x.write_bytes(b"added")
        self.assertTrue(self.verify("audit"))
        x.unlink()
        x = self.repo / "README.md"
        x.write_bytes(b"changed")
        self.assertTrue(self.verify("audit"))
        x.unlink()
        self.assertTrue(self.verify("audit"))

    def test_commit_binding(self):
        draft = self.d / "message"
        draft.write_bytes(b"docs: update\n")
        (self.repo / "page").write_bytes(b"original")
        self.git("add", "page")
        before = self.scan("--staged-only", *IDENT, "--draft", draft)
        for c in verify_plan.required(["commit"], "before")["commit"]:
            self.record(c, before if c in verify_plan.NATIVE else {"run": True}, inputs=["message"])
        self.assertFalse(self.verify("commit", "before"))
        self.git("commit", "-F", str(draft))
        after = self.scan("--committed-only", *IDENT, "--new-commit", "HEAD")
        self.record("created-commit", after, ref="HEAD")
        self.assertFalse(self.verify("commit"))
        for field in ("head", "staged_tree_fingerprint"):
            altered = dict(before, metadata=dict(before["metadata"], **{field: "0" * 40}))
            self.record("staged-diff-and-index", altered)
            self.assertIn("commit/created-commit", self.verify("commit"))
        self.record("staged-diff-and-index", before)
        draft.write_bytes(b"docs: changed\n")
        changed = self.scan("--staged-only", *IDENT, "--draft", draft)
        self.record("draft-privacy", changed, inputs=["message"])
        self.assertIn("commit/created-commit", self.verify("commit"))

    def test_binary_history_and_actual_push(self):
        icon = self.repo / "icon.png"
        icon.write_bytes(PNG)
        self.git("add", "icon.png")
        self.git("commit", "-m", "icon")
        self.git("rm", "icon.png")
        self.git("commit", "-m", "remove icon")
        args = ["--committed-only", "--ref", REF, "--strict"]
        pending = self.scan(*args, expected=3)
        self.assertEqual(pending["status"], "incomplete")
        with self.assertRaises(ValueError):
            push_guard.mappings(self.repo, [REF], pending)
        info = next(f["binary"] for f in pending["findings"] if f["binary"])
        self.assertEqual(info["sha256"], hashlib.sha256(PNG).hexdigest())
        review = self.d / "binary.json"
        approval = dict(binary=info, method="known fixture", reviewer="test", residual_risk="fixture only",
                        status="passed")
        review.write_text(json.dumps([approval]), encoding="utf8")
        args += ["--binary-reviews", review]
        report = self.scan(*args)
        self.assertEqual(report["metadata"]["binary_review_count"], 1)
        remote = str(self.d / "bare")
        self.git("init", "--bare", "-q", remote)
        self.git("remote", "set-url", "origin", remote)
        self.git("config", "push.followTags", "true")
        self.git("tag", "-a", "unselected", "-m", "local")
        preview = push_guard.guard(self.repo, "origin", remote, [REF], report)
        for c in verify_plan.required(["push"], "before")["push"]:
            self.record(c, {"push-preview": preview, "committed-refs-and-history": report}.get(c, {"local": True}),
                        refs=[REF])
        self.assertFalse(self.verify("push", "before"))
        result = push_guard.guard(self.repo, "origin", remote, [REF], report, preview["plan_sha256"], self.manifest)
        self.record("remote-ref-match", result)
        self.assertFalse(self.verify("push"))
        self.assertEqual(subprocess.check_output(["git", "-C", remote, "show-ref"]).split()[1::2], [REF.encode()])
        icon.write_bytes(PNG + b"changed")
        self.git("add", "icon.png")
        self.git("commit", "-m", "new image")
        self.scan(*args, expected=3)
        approval["binary"]["size"] += 1
        review.write_text(json.dumps([approval]), encoding="utf8")
        self.scan(*args, expected=2)

    def test_release_refresh(self):
        asset = self.d / "sample.zip"
        asset.write_bytes(b"test")
        commit = "a" * 40
        remote = dict(id=1, tag_name="v1", assets=[dict(id=2, name=asset.name, digest=release_integrity.sha256(asset))])
        with patch.object(release_integrity, "fetch_release", return_value=remote), \
                patch.object(subprocess, "run", return_value=subprocess.CompletedProcess(
                    [], 0, json.dumps({"object": {"type": "commit", "sha": commit}}))):
            report = release_integrity.current_report("gh", "owner/project", "v1", [asset])
            self.record("remote-asset-digests", report, repository="owner/project", tag="v1",
                        inputs=[asset.name], commit=commit)
            self.assertTrue(self.verify("verify-assets"))
            self.assertFalse(self.verify("verify-assets", refresh_assets=True))
            asset.write_bytes(b"different")
            self.assertTrue(self.verify("verify-assets", refresh_assets=True))
            asset.write_bytes(b"test")
            remote["assets"][0]["id"] += 1
            self.assertTrue(self.verify("verify-assets", refresh_assets=True))
            remote["assets"] = []
            self.assertTrue(self.verify("verify-assets", refresh_assets=True))
            empty = release_integrity.current_report("gh", "owner/project", "v1", [])
            self.record("remote-asset-digests", empty, repository="owner/project", tag="v1", inputs=[], commit=commit)
            self.assertFalse(self.verify("verify-assets", refresh_assets=True))
            del remote["assets"]
            self.assertTrue(self.verify("verify-assets", refresh_assets=True))

    def test_annotated_release_target(self):
        tag, commit = "b" * 40, "a" * 40
        responses = [subprocess.CompletedProcess([], 0, json.dumps({"object": {"type": k, "sha": oid}}))
                     for k, oid in [("tag", tag), ("commit", commit)]]
        with patch.object(release_integrity, "fetch_release", return_value=dict(id=1, tag_name="v1", assets=[])), \
                patch.object(subprocess, "run", side_effect=responses):
            report = release_integrity.current_report("gh", "owner/project", "v1", [])
            self.assertEqual((report["tag_oid"], report["commit"]), (tag, commit))

    def test_binary_worktree_and_index(self):
        icon = self.repo / "icon.png"
        icon.write_bytes(PNG)
        for args in ([], ["--staged-only"]):
            if args:
                self.git("add", "icon.png")
            pending = self.scan(*args, expected=3)
            info = next(f["binary"] for f in pending["findings"] if f["binary"])
            approval = dict(binary=info, method="known fixture", reviewer="test",
                            residual_risk="fixture only", status="passed")
            path = self.d / "review"
            path.write_text(json.dumps([approval]), encoding="utf8")
            self.assertEqual(self.scan(*args, "--binary-reviews", path)["metadata"]["binary_review_count"], 1)
        icon.write_bytes(PNG + b"change")
        self.git("add", "icon.png")
        self.scan("--staged-only", "--binary-reviews", path, expected=2)

    def test_history_advisories_need_scoped_decision(self):
        (self.repo / "example.txt").write_bytes(b"C" + b":/Users/Example/demo.txt")
        self.git("add", "example.txt")
        self.git("commit", "-m", "example")
        report = self.scan("--committed-only", "--ref", REF)
        key = "committed-refs-and-history"
        self.record(key, report, refs=[REF])
        self.assertIn("push/" + key, self.verify("push", "before"))
        record = self.records[key]
        record["path_review"] = dict(status="cleared", action="push", reviewer="fixture", reason="synthetic",
                                     scope="isolated test", report_sha256=record["sha256"])
        self.assertNotIn("push/" + key, self.verify("push", "before"))
        self.assertIn("public/" + key, self.verify("public", "before"))
        record["path_review"]["report_sha256"] = "0" * 64
        self.assertIn("push/" + key, self.verify("push", "before"))

    def test_readme_rechecked(self):
        self.record("readme-structure", {"previous": "passed"}, profile="general", runnable=True)
        self.assertIn("readme-check/readme-structure", self.verify("readme-check"))

    def test_no_release_requires_inventory(self):
        for action in ("public", "staging"):
            for c in ("remote-asset-digests", "asset-content-before-upload"):
                self.record(c, {"action": action, "reviewer": "tester", "reason": "empty", "releases_in_scope": []})
                self.records[c]["status"] = "not-applicable"
            key = action + "/remote-asset-digests"
            self.assertIn(key, self.verify(action))
            self.assertNotIn(key, self.verify(action, no_release=True))
            self.records["remote-asset-digests"]["sha256"] = "0" * 64
            self.assertIn(key, self.verify(action, no_release=True))
        with self.assertRaises(ValueError):
            self.verify("release", no_release=True)
