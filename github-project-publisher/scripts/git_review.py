"""Read reachable Git objects without checking out candidate revisions."""
import subprocess
from contextlib import contextmanager
from pathlib import Path

from privacy_scan import Finding, MAX_TEXT_SCAN_BYTES, scan_bytes


def historical_names(root: Path, refs: list[str]) -> dict[str, set[str]]:
    """rev-list emits one path per object. Recover aliases for path-dependent rules."""
    proc = subprocess.run(
        ["git", "--no-replace-objects", "-C", str(root), "log", "--format=", "--raw", "--no-abbrev", "--root",
         "--no-renames", "--no-ext-diff", "-m", "-z", *refs, "--"], capture_output=True)
    records = proc.stdout.split(b"\0")
    if proc.returncode or records[-1] or len(records) % 2 != 1:
        raise RuntimeError("Historical path enumeration failed")
    names: dict[str, set[str]] = {}
    for i in range(0, len(records) - 1, 2):
        fields = records[i].split()
        if len(fields) != 5:
            raise RuntimeError("Malformed historical path entry")
        if fields[1] == b"000000":
            continue
        if fields[1] == b"160000":
            continue  # Gitlinks point outside the reachable superproject object set.
        oid = fields[3].decode("ascii")
        names.setdefault(oid, set()).add(records[i + 1].decode("utf-8", errors="replace"))
    return names


def history_blob_entries(root: Path, refs: list[str]) -> list[tuple[str, str, int]]:
    if not refs:
        return []
    proc = subprocess.run(["git", "--no-replace-objects", "-C", str(root), "rev-list", "--objects", "--no-object-names", *refs, "--"],
                          capture_output=True, encoding="utf-8", errors="replace")
    code, output = proc.returncode, proc.stdout
    if code != 0:
        raise RuntimeError("git rev-list failed; historical objects could not be enumerated")
    objects = output.splitlines()
    if not objects:
        return []
    proc = subprocess.run(
        ["git", "--no-replace-objects", "-C", str(root), "cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)"],
        input="\n".join(objects) + "\n",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError("git cat-file failed; historical objects could not be classified")
    classifications = proc.stdout.splitlines()
    if len(classifications) != len(objects):
        raise RuntimeError("historical object classification was incomplete")
    names = historical_names(root, refs)
    entries: list[tuple[str, str, int]] = []
    seen: set[str] = set()
    for requested_sha, row in zip(objects, classifications):
        parts = row.split()
        if len(parts) != 3 or parts[0] != requested_sha or parts[1] not in {"blob", "commit", "tree", "tag"}:
            raise RuntimeError("Historical object missing or malformed")
        if parts[1] != "blob" or requested_sha in seen:
            continue
        try:
            size = int(parts[2])
        except ValueError as exc:
            raise RuntimeError("historical blob size was invalid") from exc
        seen.add(requested_sha)
        if requested_sha not in names:
            raise RuntimeError("Missing historical path for blob")
        for name in sorted(names[requested_sha]):
            entries.append((requested_sha, name, size))
    return entries



def scan_messages(root: Path, oids: list[str], findings: list[Finding], metadata: dict) -> None:
    """Use raw objects so message delimiters cannot forge a second record."""
    metadata.update(commit_message_count=0, tag_message_count=0)
    if not oids:
        return
    command = ["git", "--no-replace-objects", "-C", str(root)]
    shallow = subprocess.run(command + ["rev-parse", "--is-shallow-repository"], capture_output=True)
    if shallow.returncode or shallow.stdout.strip() != b"false":
        raise RuntimeError("Complete publication history is required")
    revs = subprocess.run(command + ["rev-list", *oids, "--"], capture_output=True)
    if revs.returncode:
        raise RuntimeError("Cannot enumerate commit messages")
    queue = list(dict.fromkeys(oids + revs.stdout.decode("ascii").splitlines()))
    seen = set()
    with subprocess.Popen(command + ["cat-file", "--batch"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        try:
            while queue:
                oid = queue.pop()
                if oid in seen:
                    continue
                seen.add(oid)
                proc.stdin.write(oid.encode("ascii") + b"\n")
                proc.stdin.flush()
                header = proc.stdout.readline().split()
                if len(header) != 3 or header[0] != oid.encode() or not header[2].isdigit():
                    raise RuntimeError("Git message object missing")
                kind = header[1].decode("ascii")
                size = int(header[2])
                if kind not in {"tag", "commit"} or size > MAX_TEXT_SCAN_BYTES:
                    raise RuntimeError("Unsupported or oversized message object")
                raw = proc.stdout.read(size)
                if len(raw) != size or proc.stdout.read(1) != b"\n" or b"\n\n" not in raw:
                    raise RuntimeError("Git message truncated")
                fields, _, body = raw.partition(b"\n\n")
                if kind == "tag":
                    queue.append(fields.splitlines()[0].removeprefix(b"object ").decode("ascii"))
                scan_bytes(body, f"{kind}:{oid[:12]}", ".txt", findings, kind + "-", require_text=True)
                metadata[kind + "_message_count"] += 1
        except BaseException:
            proc.kill()
            raise
        finally:
            proc.stdin.close()
    if proc.returncode:
        raise RuntimeError("Git message inspection failed")


@contextmanager
def blob_reader(root: Path):
    """Use one binary-safe Git process per scan. Entries are grouped by Blob ID."""
    with subprocess.Popen(["git", "--no-replace-objects", "-C", str(root), "cat-file", "--batch"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        previous, data = None, None

        def read(oid: str, size: int) -> bytes:
            nonlocal previous, data
            if oid != previous:
                proc.stdin.write(oid.encode("ascii") + b"\n")
                proc.stdin.flush()
                header = proc.stdout.readline().split()
                if header != [oid.encode("ascii"), b"blob", str(size).encode("ascii")]:
                    raise RuntimeError("Blob classification changed or object missing")
                data = proc.stdout.read(size)
                if len(data) != size or proc.stdout.read(1) != b"\n":
                    raise RuntimeError("Truncated Blob")
                previous = oid
            return data

        try:
            yield read
        except BaseException:
            proc.kill()
            raise
        finally:
            proc.stdin.close()
    if proc.returncode:
        raise RuntimeError("Batch Blob inspection failed")
