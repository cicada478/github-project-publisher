"""Shared privacy checks for files, Git objects and publication drafts."""
from __future__ import annotations

import argparse
import codecs
import csv
import hashlib
import json
import re
import stat
import sys
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class Finding:
    severity: str
    code: str
    message: str
    path: str | None = None
    line: int | None = None
    review_id: str | None = None
    binary: dict | None = None


SKIP_DIRS = {".git", ".hg", ".svn", "node_modules", ".venv", "venv", "__pycache__"}
SENSITIVE_NAMES = {
    ".env", ".env.local", ".npmrc", ".pypirc", "credentials.json",
    "service-account.json", "secrets.json", "secrets.yaml", "secrets.yml",
    ".htpasswd", "kubeconfig", "wallet.dat", "id_rsa", "id_ed25519",
}
GENERATED_DIRS = {
    ".cache", ".idea", ".pytest_cache", ".vscode", "coverage", "dist", "build", "target",
}
TEMP_SUFFIXES = {".bak", ".swp", ".temp", ".tmp"}
LOG_DIRS = {"log", "logs", "debug", "dumps", "crash", "crashes", "diagnostics"}
LOG_SUFFIXES = {".log", ".trace", ".dump", ".har"}
TEXT_EXTENSIONS = {
    ".c", ".cc", ".cfg", ".conf", ".cpp", ".cs", ".css", ".csv", ".go",
    ".h", ".hpp", ".html", ".ini", ".java", ".js", ".json", ".jsx", ".kt",
    ".md", ".mjs", ".php", ".properties", ".ps1", ".py", ".rb", ".rs", ".sh",
    ".sql", ".toml", ".ts", ".tsx", ".txt", ".xml", ".yaml", ".yml",
}
SOURCE_EXTENSIONS = {".c", ".cc", ".cpp", ".cs", ".go", ".java", ".js", ".jsx", ".kt", ".php", ".py", ".rb", ".rs", ".ts", ".tsx"}
SECRET_PATTERNS = (
    ("private-key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----(?=\\[rn]|\s|$|[A-Za-z0-9+/])")),
    ("github-token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{60,})\b")),
    ("aws-access-key", re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b")),
    ("slack-token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{20,}\b")),
    ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("stripe-live-key", re.compile(r"\b(?:sk|rk)_live_[0-9A-Za-z]{16,}\b")),
    ("slack-webhook", re.compile(r"https://hooks\.slack\.com/services/[A-Za-z0-9/_-]{20,}")),
    ("credential-in-url", re.compile(
        r"(?i)\b(?:https?|postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis)://[^\s/:@]+:[^\s/@]+@"
    )),
    ("authorization-value", re.compile(
        r"(?i)\b(?:authorization|proxy-authorization)\b\s*[:=]\s*(?:basic|bearer)\s+[A-Za-z0-9._~+/=-]{12,}"
    )),
    ("session-or-cookie", re.compile(
        r"(?i)\b(?:set-cookie)\b\s*[:=]\s*[\"']?[^\s;\"']{12,}"
    )),
    ("secret-in-query", re.compile(
        r"(?i)[?&](?:api[_-]?key|access[_-]?token|auth[_-]?token|password|secret)=[A-Za-z0-9%._~+/=-]{12,}"
    )),
    ("jwt", re.compile(r"(?<![A-Za-z0-9_-])eyJ[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{8,}")),
    ("signed-url", re.compile(r"(?i)[?&](?:x-amz-signature|x-goog-signature|signature|sig)=[a-z0-9%._~+/=-]{12,}")),
    ("provider-key", re.compile(r"(?<![A-Za-z0-9_-])(?:sk-(?:proj-|ant-|svcacct-)?[A-Za-z0-9_-]{20,}|hf_[a-zA-Z0-9]{24,})")),
)
# Keep quoted literals intact, including punctuation. Examine every assignment on a line.
ASSIGNMENT = re.compile(
    r"""(?ix)(?<![a-z0-9_-])(?:[a-z0-9]+[_-])*
    (?:api[_-]?key|client[_-]?secret|access[_-]?token|auth[_-]?token|refresh[_-]?token|
       password|passwd|pwd|token|secret|authorization|session[_-]?id|cookie)
    ["']?\s*[:=]\s*(?:
    (?:os\.getenv|os\.environ\.get)\(\s*["'][^"']+["']\s*,\s*)?
    (?:"([^"\r\n]+)"|'([^'\r\n]+)'|([^\s"',;\])]+))"""
)
REFERENCE = re.compile(
    r"(?:os\.(?:getenv|environ)(?:\.get)?[\[(].*|process\.env\.\w+|"
    r"\$\{\{\s*secrets\.[A-Za-z0-9_]+\s*\}\}|\[REDACTED\]|REDACTED|"
    r"\$\{?\w+\}?|YOUR_(?:API_KEY|API_TOKEN|TOKEN|PASSWORD|SECRET)|<[\w -]+>|[*]+)"
)


def literal_secret(line: str) -> bool:
    for match in ASSIGNMENT.finditer(line):
        quoted, single, bare = match.groups()
        value = (quoted or single or bare).strip()
        # A string ending in an assignment label followed by a variable and another string.
        if ((quoted or single) and match.start() and line[match.start()-1] == line[match.end()-1]
                and re.fullmatch(r"\+\s*[A-Za-z_]\w*\s*\+", value)):
            continue
        if bare and re.fullmatch(r"(?:\{\w+\}|REDACTED)(?:\\[rn])?", bare):
            continue
        if bare == "[REDACTED" and line[match.end():].startswith("]"):
            continue
        if len(value) < 8 or REFERENCE.fullmatch(value):
            continue
        if bare and re.fullmatch(r"(?:settings|config|self|env)(?:\.[A-Za-z_]\w*)+", bare):
            continue
        if bare and (bare.startswith(("os.getenv(", "os.environ[", "os.environ.get("))
                     or bare in {"None", "undefined"}):
            continue
        return True
    return False


EMAIL_PATTERN = re.compile(r"(?<![\w.+-])[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}(?![\w.-])", re.IGNORECASE)
ID_NOREPLY_PATTERN = re.compile(r"^[0-9]+\+[A-Z0-9-]+@users\.noreply\.github\.com$", re.IGNORECASE)
PHONE_CONTEXT_PATTERN = re.compile(
    r"(?i)(?:phone|mobile|telephone|tel|手机号|手机|电话)\s*[:=：]\s*\+?[0-9][0-9() .-]{6,18}[0-9]"
)
ADDRESS_CONTEXT_PATTERN = re.compile(
    r"(?i)(?:home[_ -]?address|billing[_ -]?address|shipping[_ -]?address|住址|家庭地址|账单地址|收货地址)\s*[:=：]\s*\S.{5,}"
)
SSN_CONTEXT_PATTERN = re.compile(r"(?i)(?:ssn|social security(?: number)?)\s*[:=]\s*\d{3}-?\d{2}-?\d{4}")
CVV_CONTEXT_PATTERN = re.compile(r"(?i)(?:cvv|cvc|card[_ -]?security[_ -]?code|安全码)\s*[:=：]\s*\d{3,4}\b")
CHINA_ID_PATTERN = re.compile(r"(?<!\d)(\d{17}[0-9Xx])(?!\d)")
CARD_PATTERN = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")
IBAN_PATTERN = re.compile(r"(?<![A-Z0-9])([A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]){11,30})(?![A-Z0-9])", re.IGNORECASE)
SENSITIVE_LOG_SINK_PATTERN = re.compile(
    r"(?i)\b(?:console\.(?:log|debug|info|warn|error)|(?:log|logger)\.(?:trace|debug|info|warn|warning|error|critical|exception)|print)\s*\([^\n]*(?:api[_-]?key|password|passwd|access[_-]?token|auth(?:orization)?\b|cookie|session|private[_-]?key|card[_ -]?number|cvv|cvc|身份证|手机号)"
)
SAFE_LOG = re.compile(
    r"""(?ix)\s*(?:print|(?:console|log|logger)\.\w+)\s*\(\s*(["'])"""
    r"""(?:password|passwd|api[_-]?key|token|authorization|cookie|session)\s*[:=]\s*"""
    r"""(?:\[REDACTED\]|REDACTED|\*{3,})\1\s*\)\s*;?\s*"""
)
YAML_BLOCK = re.compile(r"""^(\s*)(?:-\s+)?(["']?[\w-]+["']?)\s*:\s*[|>][+-]?\d?\s*(?:#.*)?$""")
MAX_TEXT_SCAN_BYTES = 25 * 1024 * 1024

# Heuristic portability hints, not proof of private data or broken execution.
LOCAL_PATH_PATTERN = re.compile(
    r"(?<![A-Za-z0-9_/:\\])(?:[A-Za-z]:[\\/]+[^\s\"'`<>]+"
    r"|\\\\[a-zA-Z0-9.-]+\\[^\s\"'<>]+"
    r"|/(?:Users|home)/[^\s\"'`<>]+"
    r"|/opt[/][^\s\"'`<>]+"
    r"|/usr/local/(?:bin/(?:python[\w.]*|Rscript|R)|lib/(?:python|R)[^\s\"'`<>]*)"
    r")(?![\w])"
)


def has_machine_local_path(line: str, suffix: str) -> bool:
    line = re.sub(r"(?i)file:///(?=[a-z]:/)|file://(?=/)", " ", line)
    for match in LOCAL_PATH_PATTERN.finditer(line):
        path = re.sub(r"\\+", "/", match.group()).casefold().rstrip("/.,;)")
        # Explicit documentation placeholders are not evidence of a local setup.
        if suffix.lower() in {".md", ".rst", ".txt"} and (
            re.match(r"^[a-z]:/path/to(?:/|$)", path)
            or re.match(r"^(?:[a-z]:/users|/users|/home)/(?:username|yourname|example-user)(?:/|$)", path)
        ):
            continue
        return True
    return False


def is_log_path(relative_path: Path) -> bool:
    name = relative_path.name.lower()
    suffixes = [suffix.lower() for suffix in relative_path.suffixes]
    parts = {part.lower() for part in relative_path.parts[:-1]}
    return bool(parts & LOG_DIRS) or any(suffix in LOG_SUFFIXES for suffix in suffixes) or ".log." in name


def valid_luhn(number: str) -> bool:
    digits = [int(char) for char in number if char.isdigit()]
    if not 13 <= len(digits) <= 19 or len(set(digits)) == 1:
        return False
    total = 0
    parity = len(digits) % 2
    for index, digit in enumerate(digits):
        if index % 2 == parity:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


def valid_china_id(value: str) -> bool:
    if len(value) != 18 or not value[:17].isdigit():
        return False
    weights = (7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2)
    checks = "10X98765432"
    return checks[sum(int(digit) * weight for digit, weight in zip(value[:17], weights)) % 11] == value[-1].upper()


def valid_iban(value: str) -> bool:
    compact = re.sub(r"\s+", "", value).upper()
    if not 15 <= len(compact) <= 34 or not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]+", compact):
        return False
    rearranged = compact[4:] + compact[:4]
    remainder = 0
    for char in rearranged:
        expanded = char if char.isdigit() else str(ord(char) - 55)
        for digit in expanded:
            remainder = (remainder * 10 + int(digit)) % 97
    return remainder == 1


def add_redacted_finding(findings: list[Finding], code: str, rel: str, line: int) -> None:
    findings.append(Finding(
        "blocker", code, "Potential sensitive or private data detected; value intentionally redacted.", rel, line,
    ))


def cargo_checksum_lines(lines: list[str]) -> set[int]:
    """Match only the generated Cargo v3/v4 subset, including on Python 3.10."""
    # Reject unfamiliar layouts as a whole. Never exempt a file or a free-form value.
    checksums = set()
    rows = iter(enumerate(lines, 1))
    header = next((s for _, s in rows if s and not s.startswith("#")), "")
    if header not in {"version = 3", "version = 4"}:
        return set()
    for _, line in rows:
        if not line:
            continue
        if line != "[[package]]":
            return set()
        if not re.fullmatch(r'name = "[A-Za-z0-9_-]+"', next(rows, (0, ""))[1]):
            return set()
        if not re.fullmatch(r'version = "[0-9]+\.[0-9]+\.[0-9]+[-+A-Za-z0-9.]*"', next(rows, (0, ""))[1]):
            return set()
        number, field = next(rows, (0, ""))
        if re.fullmatch(r'source = "registry\+https://[^"\\\s]+"', field):
            number, field = next(rows, (0, ""))
            if not re.fullmatch(r'checksum = "[0-9a-f]{64}"', field):
                return set()
            checksums.add(number)
            _, field = next(rows, (0, ""))
        if field == "dependencies = [":
            for _, dependency in rows:
                if dependency == "]":
                    break
                if not re.fullmatch(r' "[^"\\]+",', dependency):
                    return set()
            else:
                return set()
        elif field:
            return set()
    return checksums


def scan_text_lines(
    lines: Iterable[str],
    rel: str,
    suffix: str,
    findings: list[Finding],
    code_prefix: str = "",
) -> None:
    relative_path = Path(rel)
    if code_prefix in {"history-", "staged-"}:
        relative_path = Path(rel.split(":", 2)[-1])
    log_file = is_log_path(relative_path)
    source_file = suffix.lower() in SOURCE_EXTENSIONS
    config = config_kind(relative_path)
    checksums = set()
    if relative_path.name == "Cargo.lock" and code_prefix in {"", "history-", "staged-", "file-"}:
        lines = list(lines)
        checksums = cargo_checksum_lines(lines)
    for number, line in enumerate(lines, 1):
        if config and LOCAL_ENDPOINT.search(line):
            findings.append(Finding("advisory" if code_prefix == "history-" else "warning",
                                    code_prefix + "local-endpoint", "Review local network address.", rel, number))
        if has_machine_local_path(line, suffix):
            findings.append(Finding(
                "advisory" if code_prefix == "history-" else "warning",
                f"{code_prefix}machine-local-path",
                "Possible machine-specific path; review portability and personal-directory exposure. "
                "Prefer project-relative paths, PATH discovery, or explicit configuration where appropriate. "
                "Value intentionally redacted.",
                rel, number,
            ))
        if literal_secret(line):
            add_redacted_finding(findings, f"{code_prefix}generic-secret-assignment", rel, number)
        for code, pattern in SECRET_PATTERNS:
            if pattern.search(line):
                add_redacted_finding(findings, f"{code_prefix}{code}", rel, number)

        if number not in checksums and any(valid_china_id(match.group(1)) for match in CHINA_ID_PATTERN.finditer(line)):
            add_redacted_finding(findings, f"{code_prefix}personal-id-number", rel, number)
        if number not in checksums and any(valid_luhn(match.group(0)) for match in CARD_PATTERN.finditer(line)):
            add_redacted_finding(findings, f"{code_prefix}payment-card-number", rel, number)
        if any(valid_iban(match.group(1)) for match in IBAN_PATTERN.finditer(line)):
            add_redacted_finding(findings, f"{code_prefix}bank-account-identifier", rel, number)
        if CVV_CONTEXT_PATTERN.search(line):
            add_redacted_finding(findings, f"{code_prefix}payment-security-code", rel, number)
        if source_file and SENSITIVE_LOG_SINK_PATTERN.search(line) and not SAFE_LOG.fullmatch(line):
            add_redacted_finding(findings, f"{code_prefix}sensitive-data-log-sink", rel, number)

        if code_prefix in {"commit-", "tag-", "draft-", "ref-"} and EMAIL_PATTERN.search(line):
            findings.append(Finding("warning", code_prefix + "email", "Review identity in public text.", rel, number))
        if log_file:
            if EMAIL_PATTERN.search(line):
                add_redacted_finding(findings, f"{code_prefix}log-personal-email", rel, number)
            if PHONE_CONTEXT_PATTERN.search(line):
                add_redacted_finding(findings, f"{code_prefix}log-personal-phone", rel, number)
            if ADDRESS_CONTEXT_PATTERN.search(line):
                add_redacted_finding(findings, f"{code_prefix}log-personal-address", rel, number)
            if SSN_CONTEXT_PATTERN.search(line):
                add_redacted_finding(findings, f"{code_prefix}log-personal-id", rel, number)



AGENT_DIRS = {".codex", ".claude", ".cursor", ".continue", ".mcp"}
DEV_DIRS = {".vscode", ".idea", ".aws", ".azure", ".kube", ".ssh", ".jupyter"}
DEV_FILES = {".renviron", ".rhistory", ".rprofile", ".python_history", "pyvenv.cfg",
             ".netrc", ".git-credentials", ".bash_history", ".zsh_history", "settings.local.json"}
SAMPLES = {".env.example", ".env.sample", ".env.template"}
LOCAL_ENDPOINT = re.compile(
    r"(?i)\b(?:localhost|127\.0\.0\.1|10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|"
    r"172\.(?:1[6-9]|2\d|3[01])\.\d+\.\d+|[\w-]+\.(?:local|internal))\b"
)


def config_kind(path: Path) -> str | None:
    parts = {part.lower() for part in path.parts}
    name = path.name.lower()
    if parts & AGENT_DIRS or name in {"mcp.json", ".mcp.json", "claude_desktop_config.json"}:
        return "agent-config"
    if parts & DEV_DIRS or name in DEV_FILES or path.suffix.lower() in {
        ".code-workspace", ".ipynb", ".sqlite", ".sqlite3", ".db", ".har"
    }:
        return "development-config"
    return None


def review_name(name: str, location: str, findings: list[Finding], prefix: str = "") -> None:
    path = Path(name)
    lower = path.name.lower()
    if (lower in SENSITIVE_NAMES or (lower.startswith(".env.") and lower not in SAMPLES)
            or path.suffix.lower() in {".key", ".p12", ".pfx", ".pem", ".jks", ".keystore", ".ovpn"}):
        findings.append(Finding("blocker", prefix + "sensitive-filename",
                                "Inspect possible credentials or private key before publication.", location))
    kind = config_kind(path)
    if kind:
        findings.append(Finding("advisory" if prefix == "history-" else "warning", prefix + kind,
                                "Check shared settings, personal state, local services and embedded data.", location))
    scan_text_lines([name], location, "", findings, prefix + "name-")
    if EMAIL_PATTERN.search(name):
        findings.append(Finding("warning", prefix + "name-email", "Review identity in filename.", location))


def encoding_for(data: bytes) -> str | None:
    if data.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
        return "utf-32"
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return "utf-16"
    sample = data[:4096]
    if b"\0" not in sample:
        return "utf-8-sig"
    for offset, encoding in ((1, "utf-16-le"), (0, "utf-16-be")):
        lane = sample[offset::2]
        if len(lane) >= 3 and lane.count(0) > len(lane) * 0.6 and not sample[1-offset::2].count(0):
            return encoding
    return None


# Keep decoded values intact, including whitespace. Only use the assignment
# grammar to recognize the field name, never to tokenize structured values.
def credential_field(key: str) -> bool:
    return bool(ASSIGNMENT.fullmatch(key.strip() + "=value"))


def structured_secret(value: str) -> bool:
    value = value.strip()
    return len(value) >= 8 and not REFERENCE.fullmatch(value)


YAML_FIELD = re.compile(r"""^\s*(?:-\s+)?["']?([\w-]+)["']?\s*:\s+(.+?)\s*$""")


def yaml_value(raw):
    if raw.startswith('"'):
        try:
            value, end = json.JSONDecoder().raw_decode(raw)
            if not raw[end:].strip() or raw[end:].lstrip().startswith("#"):
                return value
        except ValueError:
            pass
    if raw.startswith("'"):
        match = re.fullmatch(r"'((?:[^']|'')*)'\s*(?:#.*)?", raw)
        if match:
            return match[1].replace("''", "'")
    if raw.startswith(("#", "|", ">", "&", "*", "!", "[", "{", "'", '"')) and raw != "[REDACTED]":
        return None
    return re.split(r"\s+#", raw, maxsplit=1)[0]


def table_field(name):
    name = re.sub(r"([a-z])([A-Z])", r"\1_\2", name)
    name = re.sub(r"[\s-]+", "_", name.strip().lower())
    if re.search(r"(?:^|_)(?:ip|ipv4|ipv6|network|server|host)(?:_address)?$|网络地址", name):
        return "network"
    if re.search(r"(?:^|_)(?:mac|device|hardware)(?:_address)?$|设备地址", name):
        return "device"
    if re.search(r"(?:^|_)(?:e_?mail|phone|mobile|telephone|address)(?:_number|_address|_line_?\d)?$|邮箱|电话|手机|住址", name):
        return "personal"
    return None


class Pairs(list):
    """Retain duplicate JSON fields during review."""


def _scan_bytes(data: bytes, rel: str, suffix: str, findings: list[Finding], prefix: str = "",
               *, require_text: bool = False) -> None:
    encoding = encoding_for(data)
    if encoding is None and not (require_text or suffix.lower() in TEXT_EXTENSIONS):
        findings.append(Finding("advisory", prefix + "binary-uninspected",
                                "Binary content needs format-specific review.", rel))
        return
    try:
        if not encoding:
            raise ValueError
        text = data.decode(encoding)
        if "\0" in text:
            raise ValueError
    except ValueError:
        findings.append(Finding("blocker", prefix + "content-scan-incomplete",
                                "Text encoding is invalid or unsupported.", rel))
        return
    start = len(findings)
    lines = text.splitlines()
    scan_text_lines(lines, rel, suffix, findings, prefix)
    if suffix.lower() in {".yaml", ".yml"} or prefix in {"draft-", "commit-", "tag-"}:
        for index, line in enumerate(lines):
            block = YAML_BLOCK.fullmatch(line)
            if not block:
                field = YAML_FIELD.fullmatch(line)
                if field and credential_field(field[1]) and not field[2].startswith("#"):
                    value = yaml_value(field[2])
                    if value is None:
                        findings.append(Finding("warning", prefix + "yaml-review",
                                                "Review complex YAML field separately.", rel, index + 1))
                    elif structured_secret(value):
                        add_redacted_finding(findings, prefix + "yaml-secret", rel, index + 1)
                continue
            if not credential_field(block[2].strip("'").strip('"')):
                continue
            parts = []
            for pos in range(index + 1, len(lines)):
                child = lines[pos]
                if not child.strip():
                    continue
                if len(child) - len(child.lstrip()) <= len(block[1]):
                    break
                parts.append(child.strip())
            if parts and structured_secret((" " if ">" in line else "\n").join(parts)):
                add_redacted_finding(findings, prefix + "yaml-secret", rel, index + 1)
    if suffix.lower() in {".csv", ".tsv"} and len(lines) > 1:
        try:
            rows = csv.reader(lines, delimiter="\t" if suffix.lower() == ".tsv" else ",")
            columns = [table_field(key) for key in next(rows)]
            kinds = set()
            for row in rows:
                for kind, value in zip(columns, row):
                    value = value.strip()
                    if not kind or not value or value == "[REDACTED]":
                        continue
                    if kind == "network" and value.lower() in {"localhost", "127.0.0.1", "::1"}:
                        continue
                    if kind == "personal" and re.fullmatch(r"[^@ ]+@example\.(?:com|org|net)", value, re.I):
                        continue
                    kinds.add(kind)
            for kind in sorted(kinds):
                findings.append(Finding("warning", prefix + kind + "-data-columns",
                                        "Review " + kind + " data in this table before sharing.", rel, 1))
        except (csv.Error, StopIteration):
            findings.append(Finding("warning", prefix + "table-review", "Check table format and fields.", rel))

    # Inspect decoded JSON strings too, including escaped characters and multiline pairs.
    if (suffix.lower() == ".json" or prefix in {"draft-", "commit-", "tag-"}) and text.lstrip().startswith(("{", "[")):
        try:
            obj = json.loads(text, object_pairs_hook=Pairs)
        except (ValueError, RecursionError):
            if suffix.lower() != ".json":
                return  # Ordinary Markdown can begin with a link or a task list.
            findings.append(Finding("warning", prefix + "json-review",
                                    "Raw text checked. Review nonstandard or invalid JSON separately.", rel))
            return
        # Preserve the established rule code. Replace partial raw matches with
        # one finding per decoded field, retaining raw checks inside string values.
        pending = [obj]
        structured = []
        seen = {f.code for f in findings[start:]}
        while pending:
            item = pending.pop()
            if isinstance(item, Pairs):
                for key, value in item:
                    if credential_field(key) and isinstance(value, (str, int, float)) and structured_secret(str(value)):
                        structured.append(Finding("blocker", prefix + "generic-secret-assignment",
                                                "Review credential in a structured field.", rel))
                    pending.extend((key, value))
            elif isinstance(item, list):
                pending.extend(item)
            elif isinstance(item, str):
                decoded = []
                scan_text_lines(item.splitlines(), rel, suffix, decoded, prefix)
                for f in decoded:
                    if f.code not in seen:
                        findings.append(Finding(f.severity, f.code, f.message, rel))
                        seen.add(f.code)
        if structured:
            findings[start:] = [item for item in findings[start:]
                                if item.code != prefix + "generic-secret-assignment"] + structured


# Only contextual, low-confidence findings can be reviewed individually.
def rules_digest() -> str:
    digest = hashlib.sha256()
    for name in ("privacy_scan.py", "preflight.py", "git_review.py", "report.py"):
        digest.update(hashlib.sha256(Path(__file__).with_name(name).read_bytes()).digest())
    return digest.hexdigest()


REVIEWABLE = {"generic-secret-assignment", "sensitive-data-log-sink", "machine-local-path",
              "local-endpoint", "personal-data-columns", "agent-config", "development-config"}


def scan_bytes(data: bytes, rel: str, suffix: str, findings: list[Finding], prefix: str = "",
               *, require_text: bool = False) -> None:
    start = len(findings)
    _scan_bytes(data, rel, suffix, findings, prefix, require_text=require_text)
    if len(findings) == start:
        return
    digest = hashlib.sha256(data).hexdigest()
    rules = rules_digest()
    source_lines = data.decode(encoding_for(data) or "utf8", errors="replace").splitlines()
    for i in range(start, len(findings)):
        item = findings[i]
        if item.code.removeprefix(prefix) in REVIEWABLE and item.line is not None:
            # A single exception must never clear several assignments on one line.
            if item.code.endswith("generic-secret-assignment") and (
                    item.line > len(source_lines) or len(ASSIGNMENT.findall(source_lines[item.line - 1])) != 1):
                continue
            binding = [rules, item.code, rel, suffix, item.line, digest, i - start]
            review_id = hashlib.sha256(json.dumps(binding).encode()).hexdigest()
            findings[i] = replace(item, review_id=review_id)


def apply_reviews(path: Path | None, findings: list[Finding], metadata: dict) -> None:
    if path is None:
        return
    if path.is_symlink() or not path.is_file():
        raise ValueError("Invalid review file")
    records = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(records, list) or not records:
        raise ValueError("Missing review records")
    approved = set()
    for entry in records:
        if (not isinstance(entry, dict) or set(entry) != {"review_id", "reason", "reviewer"}
                or not all(isinstance(v, str) and v.strip() for v in entry.values())
                or not re.fullmatch("[0-9a-f]{64}", entry["review_id"])
                or entry["review_id"] in approved):
            raise ValueError("Invalid review record")
        approved.add(entry["review_id"])
    if not approved <= {f.review_id for f in findings}:
        raise ValueError("Review no longer matches")
    for i, item in enumerate(findings):
        if item.review_id in approved:
            findings[i] = replace(item, severity="advisory", code="reviewed-" + item.code,
                                  message="Reviewed false positive. Recheck on change.")
    metadata["reviewed_count"] = len(approved)


def is_text_candidate(path: Path) -> bool:
    return (path.suffix.lower() in TEXT_EXTENSIONS or path.name.lower() in {
        "dockerfile", "makefile", "readme", "license", "notice", ".env", ".npmrc", ".pypirc"
    } or path.name.lower().startswith(".env."))


def scan_inputs(paths: Iterable[Path], kind: str, findings: list[Finding], metadata: dict) -> None:
    """Read only explicitly selected text, and bind each result to those exact bytes."""
    if kind not in {"file", "draft"}:
        raise ValueError("Unknown input role")
    metadata[f"{kind}_count"] = 0
    for index, path in enumerate(paths, 1):
        location = f"{kind}:{index}"
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_TEXT_SCAN_BYTES:
            raise ValueError("Expected a regular file within the text limit")
        with path.open("rb") as handle:
            data = handle.read(MAX_TEXT_SCAN_BYTES + 1)
        if len(data) > MAX_TEXT_SCAN_BYTES or len(data) != info.st_size:
            raise ValueError("Input size changed during inspection")
        metadata[f"{kind}_{index}_sha256"] = hashlib.sha256(data).hexdigest()
        metadata[f"{kind}_count"] = index
        start = len(findings)
        if kind == "file":
            metadata[f"file_{index}_location"] = "input-" + hashlib.sha256(str(path.resolve()).encode()).hexdigest()[:12]
        if kind == "draft":
            # A draft's storage path is private and does not form part of its published text.
            # Structured text can span lines or contain escaped keys even in a .txt draft.
            scan_bytes(data, location, ".txt", findings, "draft-", require_text=True)
        else:
            # Preserve context for log, source and environment rules without reporting paths.
            name = path.as_posix()
            if path.is_absolute() or ".." in path.parts:
                # Avoid treating a local drive/home prefix as publishable content.
                parents = [part for part in path.parts[:-1]
                           if part.lower() in AGENT_DIRS | DEV_DIRS | LOG_DIRS]
                name = "/".join([*parents, path.name])
            local: list[Finding] = []
            review_name(name, name, local)
            scan_bytes(data, name, path.suffix, local, require_text=True)
            findings.extend(replace(f, path=location) for f in local)
        for i in range(start, len(findings)):
            item = findings[i]
            if item.review_id:
                key = hashlib.sha256((item.review_id + str(path.absolute())).encode()).hexdigest()
                findings[i] = replace(item, review_id=key)


def main() -> int:
    """Check selected files or public text without Git discovery or external tools."""
    from report import render, check_status
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description=main.__doc__, allow_abbrev=False)
    parser.add_argument("--file", type=Path, action="append", default=[], help="Text file, including name and type")
    parser.add_argument("--draft", type=Path, action="append", default=[], help="Proposed public text only")
    parser.add_argument("--format", choices=("text", "json", "markdown"), default="text")
    parser.add_argument("--strict", action="store_true", help="Fail on warnings too")
    parser.add_argument("--reviews", type=Path, help="Explicit trusted private false-positive records")
    parser.add_argument("--lang", choices=("zh", "en"), default="en")
    args = parser.parse_args()
    if not (args.file or args.draft):
        parser.error("select at least one --file or --draft")
    metadata = {"scope": "selected-text", "worktree_content_scanned": False,
                "staged_content_scanned": False, "history_scanned": False}
    findings: list[Finding] = []
    try:
        scan_inputs(args.file, "file", findings, metadata)
        scan_inputs(args.draft, "draft", findings, metadata)
        if args.reviews and any(
                args.reviews.resolve().is_relative_to(folder)
                for path in args.file + args.draft for folder in path.resolve().parents
                if folder == path.resolve().parent or (folder / ".git").exists()):
            raise ValueError("Keep reviews outside input directories")
        apply_reviews(args.reviews, findings, metadata)
        metadata["rules_sha256"] = rules_digest()
        metadata["checks"] = {
            kind: check_status([f for f in findings if f.path.startswith(kind + ":")])
            if metadata[kind + "_count"] else "not-applicable" for kind in ("file", "draft")
        }
    except (OSError, ValueError):
        print("Selected text check incomplete. Check access, review records, file type and 25 MiB limit.", file=sys.stderr)
        return 2
    return render(metadata, findings, args.format, strict=args.strict, lang=args.lang)


if __name__ == "__main__":
    raise SystemExit(main())
