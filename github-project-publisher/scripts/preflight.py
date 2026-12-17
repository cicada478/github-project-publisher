#!/usr/bin/env python3
"""Conservative, read-only GitHub publication preflight for local repositories."""

from __future__ import annotations

import argparse
import hashlib
import os
import json
import stat
from dataclasses import replace
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Iterable

from privacy_scan import (
    Finding, GENERATED_DIRS, ID_NOREPLY_PATTERN, MAX_TEXT_SCAN_BYTES, SKIP_DIRS, TEMP_SUFFIXES,
    apply_reviews, rules_digest, encoding_for, is_log_path, is_text_candidate, review_name, scan_bytes, scan_inputs, scan_text_lines,
)
from report import check_status, render
from git_review import blob_reader, history_blob_entries, scan_messages


def git(root: Path, *args: str) -> tuple[int, str]:
    proc = subprocess.run(
        ["git", "--no-replace-objects", "-C", str(root), *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, encoding="utf-8", errors="replace", check=False,
    )
    return proc.returncode, (proc.stdout if "-z" in args else proc.stdout.strip())


def is_id_noreply(value: str) -> bool:
    return bool(ID_NOREPLY_PATTERN.fullmatch(value.strip().strip("<>")))


def normalized_email(value: str) -> str:
    return value.strip().strip("<>").casefold()


def expected_noreply(github_id: str, github_login: str) -> str:
    if not github_id.isdigit() or not re.fullmatch(r"[A-Za-z0-9-]+", github_login):
        raise ValueError("GitHub account identity had an invalid ID or login shape.")
    return f"{github_id}+{github_login}@users.noreply.github.com"


def resolve_expected_noreply(
    gh_option: str | None,
    github_id: str | None,
    github_login: str | None,
) -> tuple[str | None, str | None]:
    if bool(github_id) != bool(github_login):
        return None, "Both --expected-github-id and --expected-github-login are required together."
    if github_id and github_login:
        try:
            return expected_noreply(github_id, github_login), None
        except ValueError as exc:
            return None, str(exc)

    gh = gh_option or shutil.which("gh")
    if not gh:
        return None, "GitHub CLI was not found; authenticated account ownership could not be verified."
    proc = subprocess.run(
        [gh, "api", "user", "--jq", "[.id,.login] | @tsv"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0:
        return None, "The authenticated GitHub account could not be resolved with gh."
    parts = proc.stdout.strip().split("\t")
    if len(parts) != 2:
        return None, "GitHub account metadata had an unexpected shape."
    try:
        return expected_noreply(parts[0], parts[1]), None
    except ValueError as exc:
        return None, str(exc)


def is_approved_email(
    value: str,
    configured_email: str,
    identity_policy: str,
    approved_noreply: str | None,
) -> bool:
    if is_id_noreply(value):
        return approved_noreply is None or normalized_email(value) == normalized_email(approved_noreply)
    return (
        identity_policy == "configured"
        and bool(configured_email)
        and normalized_email(value) == normalized_email(configured_email)
    )


def check_created_identities(root, findings, metadata, new_commits, new_tags, tag_intent):
    """Separate authoring identities from the provenance of existing contributors."""
    if not (new_commits or new_tags or tag_intent or metadata["identity_policy"] != "report"):
        return
    code, expected = git(root, "config", "--local", "--get", "user.email")
    if code or not expected or metadata["identity_policy"] == "report":
        findings.append(Finding("blocker", "identity-policy-required", "Select a verified identity policy."))
        return
    expected = normalized_email(expected)
    metadata["tag_intent"] = tag_intent or bool(new_tags and not new_commits)
    metadata["identity_fingerprint"] = hashlib.sha256(expected.encode()).hexdigest()
    roles = ["COMMITTER"] if tag_intent else ["AUTHOR", "COMMITTER"]
    if tag_intent or not (new_commits or new_tags):
        for role in roles:
            code, raw = git(root, "var", "GIT_" + role + "_IDENT")
            match = re.search(r"<([^<>]+)> \d+ [+-]\d{4}$", raw)
            if code or not match or normalized_email(match[1]) != expected:
                findings.append(Finding("blocker", "effective-" + role.lower() + "-mismatch",
                                        "Effective Git identity differs from the approved address. Review overrides."))
    for kind, requested in (("commit", new_commits), ("tag", new_tags)):
        verified = []
        for ref in requested:
            oid = publication_ref_oids(root, [ref])[ref]
            code, actual = git(root, "cat-file", "-t", oid)
            if code or actual != kind:
                raise RuntimeError("Expected a new commit or annotated Tag object")
            code, raw = git(root, "cat-file", kind, oid)
            fields = raw.partition("\n\n")[0].splitlines()
            roles = ["author", "committer"] if kind == "commit" else ["tagger"]
            for role in roles:
                lines = [line for line in fields if line.startswith(role + " ")]
                match = re.search(r"<([^<>]+)> \d+ [+-]\d{4}$", lines[0]) if len(lines) == 1 else None
                if code or not match or normalized_email(match[1]) != expected:
                    findings.append(Finding("blocker", f"new-{role}-mismatch",
                                            "New object's identity differs from the approved address.",
                                            kind + ":" + oid[:12]))
            verified.append(oid)
        metadata[f"new_{kind}_oids"] = verified


def scan_git_identities(
    root: Path,
    findings: list[Finding],
    metadata: dict[str, object],
    identity_policy: str,
    history_identity_policy: str,
    approved_noreply: str | None,
    account_error: str | None,
    publication_refs: list[str],
) -> None:
    code, configured_email = git(root, "config", "--local", "--get", "user.email")
    metadata["identity_policy"] = identity_policy
    metadata["github_account_verified"] = approved_noreply is not None
    if identity_policy != "report" and approved_noreply is None:
        findings.append(Finding(
            "blocker", "github-account-unverified",
            account_error or "Authenticated GitHub account ownership could not be verified.",
            "github-account",
        ))
    metadata["local_noreply_configured"] = code == 0 and is_id_noreply(configured_email)
    if code != 0 or not configured_email:
        severity = "advisory" if identity_policy == "report" else "blocker"
        findings.append(Finding(
            severity, "git-email-not-configured",
            "Repository-local Git email is missing; configure an identity before creating a publication commit.",
            "git-config:user.email",
        ))
    elif identity_policy == "report" and not is_id_noreply(configured_email):
        findings.append(Finding(
            "warning", "git-email-public",
            "The repository-local Git email is a personal address and will be public in new commit metadata; value intentionally redacted.",
            "git-config:user.email",
        ))
    elif identity_policy == "noreply" and not is_id_noreply(configured_email):
        findings.append(Finding(
            "blocker", "git-email-not-noreply",
            "Repository-local Git email is not an ID-based GitHub noreply address; value intentionally redacted.",
            "git-config:user.email",
        ))
    elif identity_policy != "report" and is_id_noreply(configured_email) and approved_noreply and normalized_email(configured_email) != normalized_email(approved_noreply):
        findings.append(Finding(
            "blocker", "git-email-account-mismatch",
            "Repository-local noreply email does not belong to the authenticated GitHub account; value intentionally redacted.",
            "git-config:user.email",
        ))
    elif identity_policy == "configured" and not is_id_noreply(configured_email):
        findings.append(Finding(
            "warning", "git-email-public",
            "The selected repository-local Git email will be public in Git metadata; value intentionally redacted.",
            "git-config:user.email",
        ))

    if publication_refs:
        code, history = git(root, "log", *publication_refs, "--format=%H%x09%ae%x09%ce")
    else:
        code, history = 0, ""
    if code != 0:
        findings.append(Finding("blocker", "git-identity-scan-failed", "Commit identity metadata could not be inspected."))
    commit_count = 0
    if code == 0:
        for row in history.splitlines():
            if not row:
                continue
            parts = row.split("\t")
            if len(parts) != 3:
                findings.append(Finding("blocker", "git-identity-scan-incomplete", "Unexpected commit identity metadata format."))
                continue
            commit_count += 1
            sha, author_email, committer_email = parts
            author_approved = is_approved_email(author_email, configured_email, identity_policy, approved_noreply)
            committer_approved = is_approved_email(committer_email, configured_email, identity_policy, approved_noreply)
            if not author_approved:
                severity = "blocker" if history_identity_policy == "strict" else "advisory"
                findings.append(Finding(
                    severity, "commit-author-email-outside-current-policy",
                    "Existing commit Author identity differs from the current publication identity; this is normal in collaborative history. Value intentionally redacted.",
                    f"commit:{sha}",
                ))
            if not committer_approved:
                severity = "blocker" if history_identity_policy == "strict" else "advisory"
                findings.append(Finding(
                    severity, "commit-committer-email-outside-current-policy",
                    "Existing commit Committer identity differs from the current publication identity; this is normal in collaborative history. Value intentionally redacted.",
                    f"commit:{sha}",
                ))
    metadata["commit_identity_count"] = commit_count

    selected_tags: set[str] = set()
    for ref in publication_refs:
        code, canonical = git(root, "rev-parse", "--symbolic-full-name", ref)
        if code == 0 and canonical.startswith("refs/tags/"):
            selected_tags.add(canonical)
    annotated_count = 0
    for selected_tag in sorted(selected_tags):
        code, tags = git(
            root, "for-each-ref", "--format=%(refname)%09%(objecttype)%09%(taggeremail)", selected_tag,
        )
        if code != 0:
            findings.append(Finding("blocker", "git-tag-identity-scan-failed", "Tag identity metadata could not be inspected.", selected_tag))
            continue
        for row in tags.splitlines():
            if not row:
                continue
            parts = row.split("\t")
            # GitHub Actions can materialize the checked-out tag ref as a
            # lightweight ref to the workflow's commit. Because git() removes
            # trailing whitespace, its empty tagger field leaves two columns.
            # Lightweight tags have no Tagger identity to validate.
            if len(parts) == 2 and parts[1] != "tag":
                continue
            if len(parts) != 3:
                findings.append(Finding("blocker", "git-tag-identity-scan-incomplete", "Unexpected Tag identity metadata format.", selected_tag))
                continue
            refname, object_type, tagger_email = parts
            if object_type != "tag":
                continue
            annotated_count += 1
            if not is_approved_email(tagger_email, configured_email, identity_policy, approved_noreply):
                severity = "blocker" if history_identity_policy == "strict" else "advisory"
                findings.append(Finding(
                    severity, "tagger-email-outside-current-policy",
                    "Existing annotated Tag identity differs from the current publication identity; value intentionally redacted.",
                    refname,
                ))
    metadata["annotated_tag_identity_count"] = annotated_count


def candidate_files(root: Path, is_git: bool) -> list[Path]:
    if is_git:
        code, output = git(root, "ls-files", "--cached", "--others", "--exclude-standard", "-z")
        if code == 0:
            code, removed = git(root, "ls-files", "--deleted", "-z")
            if code == 0:
                deleted = set(removed.split("\0"))
                return [root / item for item in output.split("\0") if item and item not in deleted]
        raise RuntimeError("git ls-files failed; the publication set could not be enumerated")
    files: list[Path] = []
    for current, dirs, names in os.walk(root):
        dirs[:] = [name for name in dirs if name not in SKIP_DIRS]
        files.extend(Path(current) / name for name in names)
    return files


def candidate_ref_paths(root: Path, refs: list[str]) -> set[str]:
    paths: set[str] = set()
    for ref in refs:
        code, output = git(root, "ls-tree", "-r", "--name-only", "-z", ref)
        if code != 0:
            raise RuntimeError("publication ref paths could not be enumerated")
        paths.update(item.replace("\\", "/") for item in output.split("\0") if item)
    return paths


def relative(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)


def publication_refs(root: Path, requested_refs: Iterable[str] | None) -> list[str]:
    requested = list(requested_refs or [])
    if not requested:
        code, _ = git(root, "rev-parse", "--verify", "HEAD^{commit}")
        return ["HEAD"] if code == 0 else []
    resolved: list[str] = []
    for ref in requested:
        if ref.startswith("-") or not ref.strip():
            raise RuntimeError("Invalid publication ref")
        code, _ = git(root, "rev-parse", "--verify", "--end-of-options", f"{ref}^{{object}}")
        if code != 0:
            raise RuntimeError("publication ref could not be resolved")
        resolved.append(ref)
    return resolved


def publication_ref_oids(root: Path, refs: Iterable[str]) -> dict[str, str]:
    resolved: dict[str, str] = {}
    for ref in refs:
        code, oid = git(root, "rev-parse", "--verify", "--end-of-options", f"{ref}^{{object}}")
        if code != 0 or not oid:
            raise RuntimeError("publication ref could not be resolved")
        resolved[ref] = oid
    return resolved


def worktree_equivalent_blobs(root: Path, files: Iterable[Path]) -> dict[str, str]:
    candidate_paths = {relative(root, path) for path in files}
    code, staged = git(root, "ls-files", "--stage", "-z")
    if code != 0:
        return {}
    tracked: dict[str, str] = {}
    for row in staged.split("\0"):
        if not row or "\t" not in row:
            continue
        fields, path = row.split("\t", 1)
        parts = fields.split()
        normalized = path.replace("\\", "/")
        if len(parts) >= 3 and parts[2] == "0" and normalized in candidate_paths:
            tracked[normalized] = parts[1]

    code, changed = git(root, "diff-files", "--name-only", "-z")
    if code != 0:
        return {}
    unsafe = {path.replace("\\", "/") for path in changed.split("\0") if path}

    code, flags = git(root, "ls-files", "-v", "-z")
    if code != 0:
        return {}
    for row in flags.split("\0"):
        if len(row) >= 3 and row[0].islower() and row[1] == " ":
            unsafe.add(row[2:].replace("\\", "/"))

    return {path: oid for path, oid in tracked.items() if path not in unsafe}


def blob_prefix(root: Path, sha: str, limit: int = 4096) -> bytes | None:
    proc = subprocess.Popen(
        ["git", "--no-replace-objects", "-C", str(root), "cat-file", "blob", sha],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    try:
        assert proc.stdout is not None
        data = proc.stdout.read(limit) or None
    finally:
        if proc.stdout is not None:
            proc.stdout.close()
        proc.kill()
        proc.wait()
    return data


def scan_history_content(
    root: Path,
    findings: list[Finding],
    metadata: dict[str, object],
    refs: list[str],
    worktree_blobs: dict[str, str] | None = None,
    *,
    entries: list[tuple[str, str, int]] | None = None,
    scope: str = "history",
) -> None:
    entries = history_blob_entries(root, refs) if entries is None else entries
    scanned = 0
    deduplicated = 0
    equivalent = worktree_blobs or {}
    if entries:
        with blob_reader(root) as read_blob:
            for sha, path_text, size in sorted(entries):
                if path_text and equivalent.get(path_text) == sha:
                    deduplicated += 1
                    continue
                display_path = path_text or "<pathless-blob>"
                historical_location = f"{scope}:{sha[:12]}:{display_path}"
                path = Path(display_path)
                review_name(display_path, historical_location, findings, f"{scope}-")
                text_like = is_text_candidate(path)
                if size >= 100 * 1024 * 1024:
                    findings.append(Finding(
                        "blocker", f"{scope}-oversize-file",
                        "A candidate Git blob is at least 100 MiB; verify current GitHub limits or use Git LFS when appropriate.",
                        historical_location,
                    ))
                if size > MAX_TEXT_SCAN_BYTES:
                    prefix = blob_prefix(root, sha)
                    if prefix is None:
                        findings.append(Finding(
                            "blocker", f"{scope}-content-scan-incomplete",
                            "A candidate Git blob could not be classified for content scanning.",
                            historical_location,
                        ))
                    elif text_like or encoding_for(prefix):
                        findings.append(Finding(
                            "blocker", f"{scope}-content-scan-incomplete",
                            f"Candidate text-like blob exceeds the {MAX_TEXT_SCAN_BYTES // (1024 * 1024)} MiB scan limit.",
                            historical_location,
                        ))
                    else:
                        findings.append(Finding(
                            "warning", f"{scope}-large-binary-uninspected",
                            "Large candidate binary content was not pattern-scanned; verify it with format-appropriate tooling if it will be published.",
                            historical_location,
                        ))
                        if size < 100 * 1024 * 1024:
                            with subprocess.Popen(["git", "--no-replace-objects", "-C", str(root),
                                                   "cat-file", "blob", sha], stdout=subprocess.PIPE,
                                                  stderr=subprocess.DEVNULL) as proc:
                                digest = file_digest(proc.stdout)
                            if proc.returncode:
                                raise RuntimeError("Cannot hash binary")
                            findings[-1] = replace(findings[-1], binary=binary_info(historical_location, size, digest, sha))
                    continue
                data = read_blob(sha, size)
                if text_like or encoding_for(data):
                    scanned += 1
                offset = len(findings)
                scan_bytes(data, historical_location, path.suffix, findings, f"{scope}-", require_text=text_like)
                if len(findings) > offset and findings[-1].code.endswith("binary-uninspected"):
                    info = binary_info(historical_location, size, hashlib.sha256(data).hexdigest(), sha)
                    findings[-1] = replace(findings[-1], binary=info)
    metadata[f"{scope}_blob_count"] = len(entries)
    metadata["historical_text_blob_count" if scope == "history" else "staged_text_blob_count"] = scanned
    metadata[f"deduplicated_{scope}_blob_count"] = deduplicated


def index_snapshot(root: Path) -> tuple[str, list[tuple[str, str, int]], set[str]]:
    """Read the complete index, including files absent or different in the worktree."""
    code, output = git(root, "ls-files", "--stage", "-z")
    if code != 0:
        raise RuntimeError("Git index could not be enumerated")
    objects: list[tuple[str, str]] = []
    paths: set[str] = set()
    for row in output.split("\0"):
        if not row:
            continue
        fields, separator, path = row.partition("\t")
        parts = fields.split()
        if not separator or len(parts) != 3 or parts[2] != "0":
            raise RuntimeError("Git index is malformed or contains unresolved conflicts")
        mode, oid, _ = parts
        paths.add(path)
        if mode == "160000":
            raise RuntimeError("Indexed submodule content requires a separate candidate review")
        if mode not in {"100644", "100755", "120000"}:
            raise RuntimeError("Git index contains an unsupported entry mode")
        objects.append((oid, path))
    proc = subprocess.run(
        ["git", "--no-replace-objects", "-C", str(root), "cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)"],
        input="".join(oid + "\n" for oid, _ in objects),
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )
    rows = proc.stdout.splitlines()
    if proc.returncode != 0 or len(rows) != len(objects):
        raise RuntimeError("Indexed blobs could not be classified completely")
    entries: list[tuple[str, str, int]] = []
    for (oid, path), row in zip(objects, rows):
        parts = row.split()
        if len(parts) != 3 or parts[0] != oid or parts[1] != "blob" or not parts[2].isdigit():
            raise RuntimeError("Indexed blob could not be read or classified")
        entries.append((oid, path, int(parts[2])))
    fingerprint = hashlib.sha256(output.encode("utf-8")).hexdigest()
    return fingerprint, entries, paths


def file_digest(handle):
    digest = hashlib.sha256()
    for chunk in iter(lambda: handle.read(1024 * 1024), b""):
        digest.update(chunk)
    return digest.hexdigest()


def worktree_fingerprint(root, files=None):
    files = candidate_files(root, True) if files is None else files
    digest = hashlib.sha256()
    for path in sorted(files, key=lambda p: relative(root, p)):
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode):
            content = hashlib.sha256(os.fsencode(os.readlink(path))).hexdigest()
        elif stat.S_ISREG(info.st_mode):
            with path.open("rb") as handle:
                content = file_digest(handle)
        else:
            raise RuntimeError("Unsupported candidate entry")
        digest.update(json.dumps([relative(root, path), info.st_mode, content]).encode())
    return digest.hexdigest()


def indexed_tree(root):
    # Compare canonical mode/path/object tuples without writing trees during an audit.
    code, output = git(root, "ls-files", "--stage", "-z")
    if code:
        raise RuntimeError("Index unavailable")
    entries = []
    for row in output.split("\0"):
        if row:
            fields, path = row.split("\t", 1)
            mode, oid, stage = fields.split()
            if stage != "0":
                raise RuntimeError("Unmerged index")
            entries.append((path, mode, oid))
    return tree_fingerprint(entries)


def tree_fingerprint(entries):
    return hashlib.sha256(json.dumps(sorted(entries)).encode()).hexdigest()


def verify_commit(root, oid, before, draft):
    def read(*args):
        proc = subprocess.run(["git", "--no-replace-objects", "-C", str(root), *args], capture_output=True)
        if proc.returncode:
            raise ValueError("Commit unavailable")
        return proc.stdout

    headers, sep, message = read("cat-file", "commit", oid).partition(b"\n\n")
    parents = [line[7:].decode("ascii") for line in headers.splitlines() if line.startswith(b"parent ")]
    if not sep or parents != ([before["head"]] if before["head"] else []):
        raise ValueError("Unexpected commit parent")
    entries = []
    for row in read("ls-tree", "-r", "-z", oid).split(b"\0"):
        if row:
            fields, path = row.split(b"\t", 1)
            mode, kind, blob = fields.decode("ascii").split()
            if kind != "blob":
                raise ValueError("Unexpected entry type")
            entries.append((path.decode("utf8"), mode, blob))
    if tree_fingerprint(entries) != before["staged_tree_fingerprint"]:
        raise ValueError("Unexpected commit tree")
    if draft["draft_count"] != 1 or hashlib.sha256(message).hexdigest() != draft["draft_1_sha256"]:
        raise ValueError("Unexpected commit message")


def binary_info(rel, size, sha256, oid=None):
    suffix = Path(rel).suffix.lower()
    binding = [rules_digest(), rel, size, sha256, oid]
    return {"id": hashlib.sha256(json.dumps(binding).encode()).hexdigest(),
            "sha256": sha256, "size": size, "blob": oid,
            "type": suffix if suffix in {".png", ".jpg", ".jpeg", ".gif", ".pdf", ".zip", ".webp"} else "other"}


def apply_binary_reviews(path, findings, metadata):
    pending = {f.binary["id"]: f.binary for f in findings if f.binary}
    metadata["binary_review_count"] = 0
    if not path:
        return
    if path.is_symlink() or not path.is_file():
        raise ValueError("Invalid review input")
    records = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(records, list) or not records:
        raise ValueError("Missing review records")
    approved = set()
    for item in records:
        if (not isinstance(item, dict) or item.get("status") != "passed"
                or not all(isinstance(item.get(k), str) and item[k].strip()
                           for k in ("reviewer", "method", "residual_risk"))
                or not isinstance(item.get("binary"), dict)):
            raise ValueError("Incomplete binary review")
        key = item["binary"].get("id")
        if not isinstance(key, str) or key in approved or pending.get(key) != item["binary"]:
            raise ValueError("Stale binary evidence")
        approved.add(key)
    for i, finding in enumerate(findings):
        if finding.binary and finding.binary["id"] in approved:
            findings[i] = replace(finding, code="binary-reviewed", severity="advisory",
                                  message="Format-specific review recorded for these bytes.")
    metadata["binary_review_count"] = len(approved)


def scan_content(root: Path, files: Iterable[Path], findings: list[Finding]) -> None:
    for path in files:
        try:
            size = path.lstat().st_size
        except OSError:
            findings.append(Finding("blocker", "scan-failed", "Could not inspect file metadata", relative(root, path)))
            continue

        rel = relative(root, path)
        if size >= 100 * 1024 * 1024:
            findings.append(Finding("blocker", "oversize-file", "File is at least 100 MiB.", rel))
        elif size >= 50 * 1024 * 1024:
            findings.append(Finding("warning", "large-file", "File is at least 50 MiB; verify current GitHub limits or LFS intent.", rel))

        relative_path = Path(rel)
        lower_parts = {part.lower() for part in relative_path.parts}
        log_file = is_log_path(relative_path)
        review_name(rel, rel, findings)
        if lower_parts & (GENERATED_DIRS - {".idea", ".vscode"}):
            findings.append(Finding("warning", "generated-path", "Generated, cache, or editor path appears publishable; verify intent and ignore rules.", rel))
        if path.suffix.lower() in TEMP_SUFFIXES:
            findings.append(Finding("warning", "temporary-file", "Temporary or backup file appears publishable; remove it or document its intent.", rel))
        if log_file:
            findings.append(Finding("warning", "log-artifact", "Log or diagnostic artifact appears publishable; verify that inclusion is necessary.", rel))

        if path.is_symlink():
            try:
                target = os.readlink(path)
                scan_text_lines([target], rel, path.suffix, findings)
            except OSError:
                findings.append(Finding("blocker", "scan-failed", "Could not inspect symbolic link", rel))
            continue
        try:
            with path.open("rb") as handle:
                if size > MAX_TEXT_SCAN_BYTES:
                    if is_text_candidate(path) or encoding_for(handle.read(4096)):
                        findings.append(Finding("blocker", "content-scan-incomplete",
                                                "Text exceeds the scan limit.", rel))
                    else:
                        findings.append(Finding("warning", "large-binary-uninspected",
                                                "Review large binary separately.", rel))
                        if size < 100 * 1024 * 1024:
                            handle.seek(0)
                            findings[-1] = replace(findings[-1], binary=binary_info(rel, size, file_digest(handle)))
                    continue
                data = handle.read()
                offset = len(findings)
                scan_bytes(data, rel, path.suffix, findings, require_text=is_text_candidate(path))
                if len(findings) > offset and findings[-1].code == "binary-uninspected":
                    findings[-1] = replace(findings[-1], binary=binary_info(rel, size, hashlib.sha256(data).hexdigest()))
        except OSError:
            findings.append(Finding("blocker", "scan-failed", "Could not read file.", rel))


def inspect_repository(
    root: Path,
    identity_policy: str = "report",
    history_identity_policy: str = "report",
    approved_noreply: str | None = None,
    account_error: str | None = None,
    requested_refs: Iterable[str] | None = None,
    include_worktree: bool = True,
    staged_only: bool = False,
    new_commits: Iterable[str] = (),
    new_tags: Iterable[str] = (),
    tag_intent: bool = False,
    groups: dict | None = None,
) -> tuple[dict[str, object], list[Finding]]:
    new_commits, new_tags = list(new_commits), list(new_tags)
    if staged_only:
        include_worktree = False
    findings: list[Finding] = []
    code, top = git(root, "rev-parse", "--show-toplevel")
    is_git = code == 0
    if is_git and Path(top).resolve() != root.resolve():
        raise RuntimeError("Specify the repository root for a complete audit")
    metadata: dict[str, object] = {"root": ".", "is_git_repository": is_git}

    checks = metadata["checks"] = {
        "index": "incomplete" if staged_only or include_worktree else "not-applicable",
        "worktree": "incomplete" if include_worktree else "not-applicable",
        "history": "not-applicable" if staged_only else "incomplete",
    }
    if not is_git:
        findings.append(Finding("blocker", "not-git-repository", "No Git repository was detected."))
    else:
        try:
            refs = [] if staged_only else publication_refs(root, requested_refs)
        except RuntimeError as exc:
            findings.append(Finding("blocker", "publication-ref-invalid", str(exc), "git-ref"))
            refs = []
        metadata["publication_refs"] = refs
        try:
            metadata["publication_ref_oids"] = publication_ref_oids(root, refs)
        except RuntimeError as exc:
            findings.append(Finding("blocker", "publication-ref-invalid", str(exc), "git-ref"))
            metadata["publication_ref_oids"] = {}
        for i, ref in enumerate(refs, 1):
            scan_text_lines([ref], f"ref:{i}", "", findings, "ref-")
        pinned = list(metadata["publication_ref_oids"].values())
        code, branch = git(root, "branch", "--show-current")
        metadata["branch"] = branch if code == 0 and branch else None
        if branch and "HEAD" in refs:
            scan_text_lines([branch], "git-branch", "", findings, "ref-")
        code, head = git(root, "rev-parse", "--verify", "HEAD")
        metadata["head"] = head if code == 0 else None
        code, status = git(root, "status", "--porcelain=v1",
                           "--untracked-files=all" if include_worktree or staged_only else "--untracked-files=no")
        if code != 0:
            findings.append(Finding("blocker", "git-status-failed", "Git status could not be inspected."))
        changed = [line for line in status.splitlines() if line] if code == 0 else []
        metadata["worktree_change_count"] = len(changed)
        if changed:
            findings.append(Finding("warning" if include_worktree or staged_only else "advisory", "dirty-worktree", f"Worktree contains {len(changed)} changed or untracked path(s)."))
        code, remotes = git(root, "remote", "-v")
        metadata["remotes_configured"] = bool(remotes) if code == 0 else False
        if code != 0:
            findings.append(Finding("blocker", "git-remote-check-failed", "Git remotes could not be inspected."))
        elif not remotes:
            findings.append(Finding("advisory", "no-remote", "No Git remote is configured."))
        files = candidate_files(root, is_git) if include_worktree else []
        if include_worktree:
            metadata["worktree_fingerprint"] = worktree_fingerprint(root, files)
        equivalent_blobs = worktree_equivalent_blobs(root, files) if include_worktree else {}
        index_paths: set[str] = set()
        if include_worktree or staged_only:
            try:
                first = len(findings)
                fingerprint, entries, index_paths = index_snapshot(root)
                metadata["index_fingerprint"] = fingerprint
                if staged_only:
                    metadata["staged_tree_fingerprint"] = indexed_tree(root)
                scan_history_content(
                    root, findings, metadata, [], equivalent_blobs,
                    entries=entries, scope="staged",
                )
                for _, path_text, _ in entries:
                    path = Path(path_text)
                    if {part.lower() for part in path.parts} & (GENERATED_DIRS - {".vscode", ".idea"}) or path.suffix.lower() in TEMP_SUFFIXES or is_log_path(path):
                        findings.append(Finding("warning", "staged-artifact", "Indexed generated, temporary, or diagnostic artifact requires inclusion review.", f"staged:{path_text}"))
                code, final_index = git(root, "ls-files", "--stage", "-z")
                if code != 0 or hashlib.sha256(final_index.encode("utf-8")).hexdigest() != fingerprint:
                    raise RuntimeError("Git index changed during scanning; rerun the commit gate")
                checks["index"] = check_status(findings[first:])
                if groups is not None:
                    groups["index"] = findings[first:]
            except RuntimeError as exc:
                findings.append(Finding("blocker", "staged-content-scan-incomplete", str(exc), "git-index"))
        first = len(findings)
        scan_git_identities(
            root, findings, metadata, identity_policy, history_identity_policy,
            approved_noreply, account_error, refs,
        )
        check_created_identities(root, findings, metadata, new_commits, new_tags, tag_intent)
        checks["identity"] = check_status(findings[first:])
        try:
            first = len(findings)
            scan_messages(root, pinned, findings, metadata)
            scan_history_content(root, findings, metadata, pinned, equivalent_blobs)
            if publication_ref_oids(root, refs) != metadata["publication_ref_oids"]:
                raise RuntimeError("Publication refs changed during review")
            if pinned:
                checks["history"] = check_status(findings[first:])
                if groups is not None:
                    groups["history"] = findings[first:]
            elif not requested_refs and not metadata.get("head"):
                checks["history"] = "not-applicable"
        except RuntimeError as exc:
            findings.append(Finding(
                "blocker", "history-content-scan-failed",
                f"Reachable Git history could not be scanned completely: {exc}",
                "git-history",
            ))

    if not is_git:
        files = candidate_files(root, is_git) if include_worktree else []
    if is_git and staged_only:
        names = {name.lower() for name in index_paths}
        metadata["candidate_file_count"] = len(index_paths)
    elif is_git and not include_worktree:
        try:
            ref_paths = candidate_ref_paths(root, pinned)
        except RuntimeError as exc:
            checks["history"] = "incomplete"
            findings.append(Finding("blocker", "publication-ref-paths-failed", str(exc), "git-ref"))
            ref_paths = set()
        names = {name.lower() for name in ref_paths}
        metadata["candidate_file_count"] = len(ref_paths)
    else:
        names = {relative(root, path).lower() for path in files}
        metadata["candidate_file_count"] = len(files)
    if not any(name in names for name in {"readme", "readme.md", "readme.rst", "readme.txt"}):
        findings.append(Finding("blocker", "missing-readme", "No root README was found."))
    if ".gitignore" not in names:
        findings.append(Finding("warning", "missing-gitignore", "No root .gitignore was found; verify that generated and local files are excluded."))
    if not any(name in names for name in {"license", "license.md", "license.txt", "copying"}):
        findings.append(Finding("warning", "missing-license", "No license file was found; do not infer permission to reuse the code."))

    first = len(findings)
    scan_content(root, files, findings)
    if include_worktree:
        if is_git and worktree_fingerprint(root) != metadata["worktree_fingerprint"]:
            raise RuntimeError("Worktree changed during scan")
        checks["worktree"] = check_status(findings[first:])
        if groups is not None:
            groups["worktree"] = findings[first:]
    for key, label in (("worktree", "worktree_content_scanned"), ("index", "staged_content_scanned"),
                       ("history", "history_scanned")):
        metadata[label] = checks[key] in {"passed", "failed", "review-required"}
    rank = {"blocker": 0, "warning": 1, "advisory": 2}
    findings.sort(key=lambda item: (rank[item.severity], item.path or "", item.line or 0, item.code))
    return metadata, findings


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", nargs="?", default=".", help="Repository path (default: current directory)")
    parser.add_argument("--format", choices=("text", "json", "markdown"), default="text")
    parser.add_argument(
        "--identity-policy",
        choices=("report", "noreply", "configured"),
        default="report",
        help="Report current identity without blocking (default), require authenticated noreply, or allow the selected repository-local email.",
    )
    parser.add_argument(
        "--history-identity-policy",
        choices=("report", "strict"),
        default="report",
        help="Report collaborative historical identities (default), or require every historical identity to match the selected policy.",
    )
    parser.add_argument(
        "--ref", action="append", dest="refs",
        help="Publication ref to scan; repeat for multiple refs. Defaults to HEAD rather than every local ref.",
    )
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--committed-only", action="store_true",
        help="Scan selected committed refs without treating current worktree and untracked content as publication candidates.",
    )
    modes.add_argument(
        "--staged-only", action="store_true",
        help="Scan the exact index snapshot before committing, excluding worktree, untracked files, and existing history.",
    )
    parser.add_argument("--gh", help="Path to the GitHub CLI executable used to resolve the authenticated account")
    parser.add_argument("--expected-github-id", help="Expected numeric GitHub account ID; use with --expected-github-login")
    parser.add_argument("--expected-github-login", help="Expected GitHub login; use with --expected-github-id")
    parser.add_argument("--strict", action="store_true", help="Return failure when warnings exist")
    parser.add_argument("--draft", type=Path, action="append", default=[],
                        help="Also check a local public-text draft, repeat for multiple drafts")
    parser.add_argument("--local-paths", action="store_true",
                        help="Include reviewed relative locations for private local triage only")
    parser.add_argument("--new-commit", action="append", default=[], help="Verify actual new author and committer")
    parser.add_argument("--new-tag", action="append", default=[], help="Verify actual new annotated Tagger")
    parser.add_argument("--before-tag", action="store_true", help="Check effective Tagger before creation")
    parser.add_argument("--binary-reviews", type=Path, help="Trusted private format-specific reviews")
    parser.add_argument("--reviews", type=Path, help="Approved private records outside the repository")
    parser.add_argument("--lang", choices=("zh", "en"), default="en")
    args = parser.parse_args()
    if (args.new_commit or args.new_tag or args.before_tag) and args.identity_policy == "report":
        parser.error("New objects require an explicit identity policy")
    if (args.new_commit or args.new_tag) and not args.committed_only:
        parser.error("Verify new objects using --committed-only")
    if args.new_commit or args.new_tag:
        args.refs = list(dict.fromkeys((args.refs or []) + args.new_commit + args.new_tag))
    if args.staged_only and args.refs:
        parser.error("--staged-only cannot be combined with --ref")
    root = Path(args.repository).expanduser().resolve()
    if not root.is_dir():
        print("error: repository path is not a directory", file=sys.stderr)
        return 2
    if bool(args.expected_github_id) != bool(args.expected_github_login):
        print("error: --expected-github-id and --expected-github-login are required together", file=sys.stderr)
        return 2
    try:
        if args.identity_policy == "report" and not any((args.expected_github_id, args.expected_github_login)):
            approved_noreply, account_error = None, None
        else:
            approved_noreply, account_error = resolve_expected_noreply(
                args.gh, args.expected_github_id, args.expected_github_login,
            )
        groups = {}
        metadata, findings = inspect_repository(
            root,
            identity_policy=args.identity_policy,
            history_identity_policy=args.history_identity_policy,
            approved_noreply=approved_noreply,
            account_error=account_error,
            requested_refs=args.refs,
            include_worktree=not (args.committed_only or args.staged_only),
            staged_only=args.staged_only, new_commits=args.new_commit, new_tags=args.new_tag,
            tag_intent=args.before_tag, groups=groups,
        )
        if any(p and p.resolve().is_relative_to(root) for p in (args.reviews, args.binary_reviews)):
            raise ValueError("Keep approvals outside the candidate")
        metadata["rules_sha256"] = rules_digest()
        first = len(findings)
        scan_inputs(args.draft, "draft", findings, metadata)
        metadata["checks"]["draft"] = check_status(findings[first:]) if args.draft else "not-applicable"
        groups["draft"] = findings[first:]
        positions = {id(item): i for i, item in enumerate(findings)}
        apply_reviews(args.reviews, findings, metadata)
        apply_binary_reviews(args.binary_reviews, findings, metadata)
        if args.reviews or args.binary_reviews:
            for name, items in groups.items():
                if items and metadata["checks"][name] in {"failed", "review-required", "incomplete"}:
                    metadata["checks"][name] = check_status([findings[positions[id(item)]] for item in items])
                    if name in {"index", "worktree", "history"}:
                        field = {"index": "staged_content_scanned", "worktree": "worktree_content_scanned",
                                 "history": "history_scanned"}[name]
                        metadata[field] = metadata["checks"][name] != "incomplete"
    except (OSError, RuntimeError, ValueError):
        print("error: preflight incomplete, check Git access, draft inputs and review records", file=sys.stderr)
        return 2

    return render(metadata, findings, args.format, args.local_paths, args.strict, args.lang)


if __name__ == "__main__":
    raise SystemExit(main())
