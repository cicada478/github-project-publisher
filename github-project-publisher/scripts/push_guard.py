"""Preview an exact non-force push. Apply only with a matching approved preview digest."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

from preflight import publication_ref_oids
from privacy_scan import rules_digest, scan_text_lines
from verify_plan import verify
from report import label


def run(root, *args):
    proc = subprocess.run(["git", "--no-replace-objects", "-C", str(root), *args],
                          capture_output=True, encoding="utf8", errors="strict")
    if proc.returncode:
        raise ValueError("Git rejected the operation")
    return proc.stdout.rstrip("\n")


def destination(root, remote, expected):
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", remote):
        raise ValueError("Invalid remote")
    if not (re.fullmatch(r"(?:https://github\.com/|git@github\.com:)[\w.-]+/[\w.-]+", expected)
            or (Path(expected).is_absolute() and Path(expected).is_dir())):
        raise ValueError("Use the exact approved GitHub URL or a local test repository")
    for options in (["--all"], ["--push", "--all"]):
        if run(root, "remote", "get-url", *options, remote).splitlines() != [expected]:
            raise ValueError("Mismatched or multiple remote URLs")
    # Reject a configured mirror even when the actual push uses a literal URL.
    mirror = subprocess.run(["git", "-C", str(root), "config", "--bool", "--get",
                             f"remote.{remote}.mirror"], capture_output=True)
    if mirror.returncode != 1 and (mirror.returncode != 0 or mirror.stdout.strip() != b"false"):
        raise ValueError("Unexpected mirror configuration")
    # A literal URL can still be rewritten for pushes even with an explicit remote pushurl.
    rewrites = subprocess.run(["git", "-C", str(root), "config", "--null", "--get-regexp",
                               r"^url\..*\.pushinsteadof$"], capture_output=True)
    if rewrites.returncode not in (0, 1) or any(
            expected.encode().startswith(entry.partition(b"\n")[2])
            for entry in rewrites.stdout.split(b"\0") if entry):
        raise ValueError("Unexpected push rewrite")
    if run(root, "ls-remote", "--get-url", expected) != expected:
        raise ValueError("Unexpected URL rewrite")


def remote_objects(root, url, refs):
    rows = run(root, "ls-remote", "--refs", url, *refs)
    result = {}
    for row in rows.splitlines():
        oid, name = row.split("\t")
        if name not in refs or name in result or not re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", oid):
            raise ValueError("Invalid remote evidence")
        result[name] = oid
    return result


def mappings(root, specs, report):
    expected = {}
    for spec in specs:
        source, _, target = spec.partition(":")
        target = target if ":" in spec else source
        for ref in (source, target):
            if not ref.startswith(("refs/heads/", "refs/tags/")):
                raise ValueError("Use full branch or Tag names")
            run(root, "check-ref-format", ref)
            issues = []
            scan_text_lines([ref], "ref", "", issues, "ref-")
            if issues:
                raise ValueError("Review sensitive ref name")
        if target in expected or source.split("/")[1] != target.split("/")[1]:
            raise ValueError("Ambiguous mapping")
        expected[target] = source
    meta = report["metadata"]
    if (not expected or not report.get("status") in {"review", "no-findings"}
            or report["counts"]["blocker"] or meta["checks"]["history"] != "passed"
            or meta["rules_sha256"] != rules_digest()
            or not meta["history_scanned"] or meta["worktree_content_scanned"] or meta["staged_content_scanned"]
            or any(f["severity"] == "blocker" for f in report["findings"])):
        raise ValueError("Require a complete committed-only report")
    oids = publication_ref_oids(root, list(expected.values()))
    for ref, oid in oids.items():
        if meta["publication_ref_oids"].get(label("ref", ref)) != oid:
            raise ValueError("Missing or stale evidence for ref")
    return {target: oids[source] for target, source in expected.items()}


def check_porcelain(output, expected):
    seen = {}
    for row in output.splitlines():
        if row == "Done" or row.startswith("To "):
            continue
        flag, spec, _ = row.split("\t", 2)
        source, target = spec.split(":")
        if flag not in (" ", "=", "*") or target in seen:
            raise ValueError("Unexpected push status")
        seen[target] = source
    if seen != expected:
        raise ValueError("Push scope differs from reviewed set")


def guard(root, remote, url, specs, report, apply=None, evidence=None):
    destination(root, remote, url)
    wanted = mappings(root, specs, report)
    previous = remote_objects(root, url, wanted)
    args = ["push", "--no-follow-tags", "--recurse-submodules=no", "--porcelain", "--atomic"]
    # Pin both ends. Moving a local ref cannot substitute a new source object.
    targets = [url, *(f"{oid}:{name}" for name, oid in wanted.items())]
    check_porcelain(run(root, *args, "--dry-run", *targets), wanted)
    inputs = [remote, url, specs, previous, wanted, report]
    digest = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
    result = {"status": "preview", "plan_sha256": digest,
              "targets": {label("ref", k): v for k, v in wanted.items()}}
    if apply is not None:
        if not evidence or verify(["push"], evidence, root, "before", digest):
            raise ValueError("Missing push evidence")
        if apply != digest:
            raise ValueError("Plan changed")
        destination(root, remote, url)
        if mappings(root, specs, report) != wanted or remote_objects(root, url, wanted) != previous:
            raise ValueError("Inputs changed")
        check_porcelain(run(root, *args, *targets), wanted)
        if remote_objects(root, url, wanted) != wanted:
            raise ValueError("Remote verification failed")
        result["status"] = "verified"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("repository", type=Path)
    parser.add_argument("--remote", default="origin")
    parser.add_argument("--url", required=True, help="Approved credential-free destination")
    parser.add_argument("--ref", action="append", required=True, help="Full source[:destination]")
    parser.add_argument("--report", required=True, type=Path, help="Trusted committed-only JSON")
    parser.add_argument("--apply-plan", help="Execute only after authorization and a matching preview")
    parser.add_argument("--evidence", type=Path, help="Required push checklist for execution")
    args = parser.parse_args()
    try:
        report = json.loads(args.report.read_text(encoding="utf-8-sig"))
        result = guard(args.repository, args.remote, args.url, args.ref, report, args.apply_plan, args.evidence)
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, AttributeError):
        print("Push blocked or unverified. Check scope, evidence and remote state before retrying.", file=sys.stderr)
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
