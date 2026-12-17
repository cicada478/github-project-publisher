"""Check a private evidence manifest against the action plan. Never performs publication."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import documentation_check
from preflight import git, index_snapshot, publication_ref_oids, worktree_fingerprint, verify_commit
from release_integrity import current_report
from privacy_scan import rules_digest
from report import label
from task_plan import TASKS, plan

AFTER = {"created-commit", "created-tag", "remote-ref-match", "verified-pr", "verified-release",
         "anonymous-access", "remote-asset-digests", "public-update-approval"}
NATIVE = {"committed-refs-and-history": "history", "staged-diff-and-index": "index",
          "draft-privacy": "draft", "file-privacy": "file", "identity": "identity",
          "worktree-index-and-history": "worktree"}


def required(actions, phase):
    result = {}
    for action, names in plan(actions)["required_by_action"].items():
        later = set(AFTER)
        if action in {"public", "verify-assets"}:
            later.discard("remote-asset-digests")
        if action == "staging":
            later.add("fresh-clone")
        result[action] = [name for name in names if phase == "after" or name not in later]
    return result


def read_evidence(directory, record):
    if not isinstance(record, dict) or record.get("status") not in {"passed", "reused"}:
        raise ValueError("Missing successful evidence")
    path = directory / record["path"]
    if path.is_symlink() or not path.is_file():
        raise ValueError("Invalid evidence file")
    data = path.read_bytes()
    if not data.strip() or hashlib.sha256(data).hexdigest() != record["sha256"]:
        raise ValueError("Evidence changed")
    return data


def check_report(report, key, root, directory, record, phase):
    meta = report["metadata"]
    if (report["status"] not in {"review", "no-findings"} or report["counts"]["blocker"]
            or meta["rules_sha256"] != rules_digest() or meta["checks"][key] not in {"passed", "review-required"}):
        raise ValueError("Incomplete or stale scan")
    if meta["checks"][key] == "review-required" and not str(record.get("review") or "").strip():
        raise ValueError("Unresolved warnings")
    if key in {"file", "draft"}:
        paths = record["inputs"]
        if not isinstance(paths, list) or not paths or len(paths) != meta[key + "_count"]:
            raise ValueError("Missing inputs")
        for i, name in enumerate(paths, 1):
            path = directory / name
            if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != meta[f"{key}_{i}_sha256"]:
                raise ValueError("Text changed")
            if key == "file" and label("input", str(path.resolve())) != meta[f"file_{i}_location"]:
                raise ValueError("File location changed")
    elif key == "identity":
        code, address = git(root, "config", "--local", "--get", "user.email")
        if (code or meta["identity_policy"] == "report" or not meta["github_account_verified"] or
                hashlib.sha256(address.strip("<>").casefold().encode()).hexdigest() != meta["identity_fingerprint"]):
            raise ValueError("Identity changed")
        for role in (["COMMITTER"] if meta.get("tag_intent") else ["AUTHOR", "COMMITTER"]):
            rc, raw = git(root, "var", f"GIT_{role}_IDENT")
            if rc or "<" + address.strip("<>").casefold() + ">" not in raw.casefold():
                raise ValueError("Effective identity changed")
    elif key == "index":
        if not meta["staged_content_scanned"] or (phase == "before" and (
                index_snapshot(root)[0] != meta["index_fingerprint"]
                or (git(root, "rev-parse", "--verify", "HEAD")[1] or None) != meta["head"])):
            raise ValueError("Index changed")
    elif key == "history":
        refs = record["refs"]
        if not isinstance(refs, list) or not refs or not all(isinstance(ref, str) and ref for ref in refs) or not meta["history_scanned"]:
            raise ValueError("Missing refs")
        for name, oid in publication_ref_oids(root, refs).items():
            if meta["publication_ref_oids"].get(label("ref", name)) != oid:
                raise ValueError("Ref changed")
    elif key == "worktree":
        code, head = git(root, "rev-parse", "--verify", "HEAD")
        if (not meta["worktree_content_scanned"] or (None if code else head) != meta["head"]
                or worktree_fingerprint(root) != meta["worktree_fingerprint"]
                or index_snapshot(root)[0] != meta["index_fingerprint"]):
            raise ValueError("Partial project audit")
        check_report(report, "index", root, directory, record, phase)
        if meta.get("head"):
            check_report(report, "history", root, directory, record, phase)


def blank(check):
    record = {"status": "not-run", "path": "", "sha256": ""}
    if check in {"draft-privacy", "file-privacy"}:
        record["inputs"] = []
    if check in {"committed-refs-and-history", "worktree-index-and-history"}:
        record["refs"] = ["HEAD"]
    if check in {"created-commit", "created-tag"}:
        record["ref"] = ""
    if check == "readme-structure":
        record.update(profile="general", runnable=True)
    if check == "remote-asset-digests":
        record.update(repository="", tag="", commit="", inputs=[])
    return record


def verify(actions, manifest, root, phase="after", expected_preview=None, *,
           refresh_assets=False, no_release=False, outcomes=None):
    records = json.loads(manifest.read_text(encoding="utf-8-sig"))
    errors = []
    if no_release and ("release" in actions or "verify-assets" in actions):
        raise ValueError("Release is in scope")
    for action, checks in required(actions, phase).items():
        for check in checks:
            try:
                record = records[action][check]
                mode = "program-verified"
                if (no_release and action in {"public", "staging"}
                        and check in {"remote-asset-digests", "asset-content-before-upload"}):
                    if record["status"] != "not-applicable":
                        raise ValueError("Explicit absence required")
                    decision = json.loads(read_evidence(manifest.parent, dict(record, status="passed")))
                    if (decision["action"] != action or decision["releases_in_scope"] != []
                            or not decision["reason"].strip() or not decision["reviewer"].strip()):
                        raise ValueError("Missing Release inventory decision")
                    if outcomes is not None:
                        outcomes[f"{action}/{check}"] = "not-applicable-recorded"
                    continue
                data = read_evidence(manifest.parent, record)
                if check in NATIVE:
                    report = json.loads(data)
                    if check == "identity" and bool(report["metadata"].get("tag_intent")) != (action == "annotated-tag"):
                        raise ValueError("Wrong identity scope")
                    check_report(report, NATIVE[check], root, manifest.parent, record, phase)
                    if check == "committed-refs-and-history" and any(
                            item["code"] == "history-machine-local-path" for item in report["findings"]):
                        # Past disclosures still matter when changing audience or copying a repository.
                        decision = record.get("path_review")
                        if (not isinstance(decision, dict) or decision.get("action") != action
                                or decision.get("report_sha256") != record["sha256"]
                                or decision.get("status") != "cleared"
                                or not all(isinstance(decision.get(k), str) and decision[k].strip()
                                           for k in ("reviewer", "scope", "reason"))):
                            raise ValueError("Unresolved historical path exposure")
                        mode = "program-verified-with-recorded-path-review"
                elif check == "readme-structure":
                    if (type(record["runnable"]) is not bool
                            or documentation_check.check(root, record["runnable"], record["profile"])):
                        raise ValueError("Documentation checks failed")
                elif check == "push-preview":
                    preview = json.loads(data)
                    if preview["status"] != "preview" or not preview["targets"] or not preview["plan_sha256"]:
                        raise ValueError("Invalid preview")
                    if expected_preview is not None and preview["plan_sha256"] != expected_preview:
                        raise ValueError("Different preview")
                elif check == "remote-ref-match":
                    remote = json.loads(data)
                    preview = json.loads(read_evidence(manifest.parent, records[action]["push-preview"]))
                    if (remote["status"] != "verified" or remote["targets"] != preview["targets"]
                            or remote["plan_sha256"] != preview["plan_sha256"]):
                        raise ValueError("Remote result differs from preview")
                elif check in {"created-commit", "created-tag"} and action != "tag":
                    report = json.loads(data)
                    key = "commit" if check == "created-commit" else "tag"
                    check_report(report, "identity", root, manifest.parent, record, phase)
                    oid = publication_ref_oids(root, [record["ref"]])[record["ref"]]
                    if oid not in report["metadata"][f"new_{key}_oids"]:
                        raise ValueError("New object not verified")
                    if key == "commit":
                        def metadata(name):
                            return json.loads(read_evidence(manifest.parent, records[action][name]))["metadata"]
                        before = metadata("staged-diff-and-index")
                        identity = metadata("identity")
                        actual = report["metadata"]
                        if (before["identity_fingerprint"] != actual["identity_fingerprint"]
                                or identity["identity_policy"] != actual["identity_policy"]
                                or before["identity_policy"] != actual["identity_policy"]
                                or actual["checks"]["history"] != "passed"
                                or actual["head"] != oid or publication_ref_oids(root, ["HEAD"])["HEAD"] != oid):
                            raise ValueError("Different commit scope")
                        verify_commit(root, oid, before, metadata("draft-privacy"))
                elif check == "remote-asset-digests":
                    if not refresh_assets or not isinstance(record["inputs"], list):
                        raise ValueError("Fresh asset verification required")
                    previous = json.loads(data)
                    fresh = current_report("gh", record["repository"], record["tag"],
                                           [manifest.parent / p for p in record["inputs"]])
                    if (fresh["status"] not in {"verified", "not-applicable"} or fresh != previous
                            or fresh["commit"] != record["commit"]):
                        raise ValueError("Release or assets changed")
                    if action in {"public", "staging", "release"}:
                        history = records[action]["committed-refs-and-history"]
                        expected = publication_ref_oids(root, history["refs"]).values()
                        if fresh["tag_oid"] not in expected and fresh["commit"] not in expected:
                            raise ValueError("Release target outside approved scope")
                else:
                    mode = "record-only"
                if outcomes is not None:
                    outcomes[f"{action}/{check}"] = ("reused-" if record["status"] == "reused" else "") + mode
            except (ValueError, RuntimeError, TypeError, KeyError, OSError, AttributeError):
                errors.append(f"{action}/{check}")
                if outcomes is not None:
                    outcomes[f"{action}/{check}"] = "missing-or-invalid"
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("actions", nargs="+", choices=sorted(TASKS))
    parser.add_argument("--phase", choices=["before", "after"], default="after")
    parser.add_argument("--repository", type=Path, default=Path("."))
    parser.add_argument("--evidence", type=Path)
    parser.add_argument("--template", action="store_true", help="Print a blank manifest rather than verifying")
    parser.add_argument("--refresh-assets", action="store_true", help="Recheck the approved Release via gh")
    parser.add_argument("--no-release", action="store_true", help="Require recorded absence of Releases in scope")
    args = parser.parse_args()
    if args.template:
        print(json.dumps({a: {c: blank(c) for c in checks}
                          for a, checks in required(args.actions, args.phase).items()}, indent=2))
        return 0
    if not args.evidence:
        parser.error("--evidence required for verification")
    try:
        outcomes = {}
        errors = verify(args.actions, args.evidence, args.repository, args.phase, outcomes=outcomes,
                        refresh_assets=args.refresh_assets, no_release=args.no_release)
    except (ValueError, OSError, TypeError):
        print("Evidence unavailable or malformed.", file=sys.stderr)
        return 2
    print(json.dumps({"phase": args.phase, "status": "blocked" if errors else "evidence-complete",
                      "checks": outcomes, "missing_or_invalid": errors}))
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
