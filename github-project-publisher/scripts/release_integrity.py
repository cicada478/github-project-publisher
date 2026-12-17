#!/usr/bin/env python3
"""Verify local SHA-256 values against every uploaded GitHub Release asset."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from urllib.parse import quote
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from report import label


@dataclass(frozen=True)
class AssetResult:
    name: str
    local_digest: str | None
    remote_digest: str | None
    status: str


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return f"sha256:{digest.hexdigest()}"


def fetch_release(gh: str, repository: str, tag: str) -> dict[str, object]:
    proc = subprocess.run(
        [gh, "api", f"repos/{repository}/releases/tags/{tag}"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0:
        proc = subprocess.run(
            [gh, "api", "--paginate", "--slurp", f"repos/{repository}/releases?per_page=100"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError("GitHub Release metadata could not be read with gh.")
        try:
            pages = json.loads(proc.stdout)
        except json.JSONDecodeError as exc:
            raise RuntimeError("GitHub Release metadata was not valid JSON.") from exc
        if not isinstance(pages, list):
            raise RuntimeError("GitHub Release metadata had an unexpected shape.")
        matches = [
            item
            for page in pages
            if isinstance(page, list)
            for item in page
            if isinstance(item, dict) and item.get("tag_name") == tag
        ]
        if len(matches) != 1:
            raise RuntimeError("The requested GitHub Release could not be identified uniquely.")
        return matches[0]
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("GitHub Release metadata was not valid JSON.") from exc
    if not isinstance(payload, dict):
        raise RuntimeError("GitHub Release metadata had an unexpected shape.")
    return payload


def verify_assets(local_paths: list[Path], release: dict[str, object]) -> list[AssetResult]:
    local_by_name: dict[str, Path] = {}
    for path in local_paths:
        if not path.is_file():
            raise RuntimeError(f"Local asset is not a readable file: {path}")
        if path.name in local_by_name:
            raise RuntimeError(f"Duplicate local asset basename: {path.name}")
        local_by_name[path.name] = path

    raw_assets = release.get("assets")
    if not isinstance(raw_assets, list):
        raise RuntimeError("GitHub Release assets had an unexpected shape.")
    remote_by_name: dict[str, str | None] = {}
    for item in raw_assets:
        if not isinstance(item, dict) or not isinstance(item.get("name"), str) or not item["name"].strip():
            raise RuntimeError("GitHub Release asset metadata was incomplete.")
        name = item["name"]
        if name in remote_by_name:
            raise RuntimeError(f"Duplicate remote asset name: {name}")
        digest = item.get("digest")
        remote_by_name[name] = digest if isinstance(digest, str) else None

    results: list[AssetResult] = []
    for name in sorted(set(local_by_name) | set(remote_by_name)):
        path = local_by_name.get(name)
        local_digest = sha256(path) if path else None
        remote_digest = remote_by_name.get(name)
        if path is None:
            status = "missing-local"
        elif name not in remote_by_name:
            status = "missing-remote"
        elif remote_digest is None:
            status = "missing-remote-digest"
        elif local_digest != remote_digest.lower():
            status = "mismatch"
        else:
            status = "verified"
        results.append(AssetResult(name, local_digest, remote_digest, status))
    return results


def current_report(gh, repository, tag, paths):
    if (not re.fullmatch(r"[\w.-]+/[\w.-]+", repository) or not tag or tag.startswith("-")
            or any(x in tag for x in ("..", "?", "#", "%", "\\")) or any(p.is_symlink() for p in paths)):
        raise ValueError("Invalid asset scope")
    release = fetch_release(gh, repository, tag)
    if release.get("tag_name") != tag or type(release.get("id")) is not int:
        raise ValueError("Incomplete Release identity")
    results = verify_assets(paths, release)
    ids = {item["name"]: item.get("id") for item in release["assets"]}
    if any(type(i) is not int for i in ids.values()) or len(set(ids.values())) != len(ids):
        raise ValueError("Missing asset ID")
    # Resolve the tag, including annotated tags, to its actual commit.
    endpoint = "git/ref/tags/" + quote(tag, safe="/")
    tag_oid = None
    for _ in range(16):
        proc = subprocess.run([gh, "api", f"repos/{repository}/{endpoint}"], capture_output=True)
        if proc.returncode:
            raise ValueError("Cannot verify target commit")
        payload = json.loads(proc.stdout)
        obj = payload.get("object") if isinstance(payload, dict) else None
        if not isinstance(obj, dict) or not isinstance(obj.get("sha"), str) or not re.fullmatch(
                "[0-9a-f]{40}(?:[0-9a-f]{24})?", obj["sha"]):
            raise ValueError("Missing target object")
        tag_oid = tag_oid or obj["sha"]
        if obj.get("type") == "commit":
            commit = obj["sha"]
            break
        if obj.get("type") != "tag":
            raise ValueError("Unsupported tag target")
        endpoint = "git/tags/" + obj["sha"]
    else:
        raise ValueError("Nested tag limit exceeded")
    assets = []
    for item in results:
        digest = item.remote_digest or ""
        safe = replace(item, name=label("asset", item.name),
                       remote_digest=digest.lower() if re.fullmatch(r"sha256:[0-9a-fA-F]{64}", digest) else None)
        assets.append(dict(asdict(safe), asset_id=ids.get(item.name)))
    status = "verified" if assets else "not-applicable"
    if any(a["status"] != "verified" for a in assets):
        status = "blocked"
    return {"repository": label("repo", repository.casefold()), "tag": label("tag", tag),
            "release_id": release["id"], "tag_oid": tag_oid, "commit": commit, "status": status, "assets": assets}


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", help="GitHub repository as OWNER/REPO")
    parser.add_argument("tag", help="Release Tag")
    parser.add_argument("assets", nargs="*", type=Path, help="Every local file uploaded as a Release asset")
    parser.add_argument("--gh", help="Path to the GitHub CLI executable")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args()

    gh = args.gh or shutil.which("gh")
    if not gh:
        print("error: GitHub CLI was not found.", file=sys.stderr)
        return 2
    try:
        report = current_report(gh, args.repository, args.tag, args.assets)
    except (OSError, RuntimeError, ValueError):
        print("error: asset verification incomplete, check inputs, existing Tag and remote access", file=sys.stderr)
        return 2
    status = report["status"]
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(f"Release asset integrity: {status}")
        for item in report["assets"]:
            print(f"[{item['status'].upper()}] {item['name']} local={item['local_digest']} remote={item['remote_digest']}")
    return int(status == "blocked")


if __name__ == "__main__":
    raise SystemExit(main())
