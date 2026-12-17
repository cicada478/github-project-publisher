"""Default reports use stable opaque labels, never absolute repository paths."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, replace

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from privacy_scan import Finding


def check_status(items: list[Finding]) -> str:
    if any("incomplete" in f.code or f.code.endswith(("scan-failed", "uninspected")) for f in items):
        return "incomplete"
    if any(f.severity == "blocker" for f in items):
        return "failed"
    return "review-required" if any(f.severity == "warning" for f in items) else "passed"


def label(kind: str, value: str) -> str:
    return kind + "-" + hashlib.sha256(value.encode("utf-8")).hexdigest()[:12]


def location(value: str | None, local: bool) -> str | None:
    if not value or re.fullmatch(r"(?:commit|tag):[a-f0-9]{12,64}|(?:file|draft|ref):[0-9]+", value):
        return value
    match = re.match(r"((?:history|staged):[a-f0-9]{12}:|staged:)", value)
    prefix = match[0] if match else ""
    name = value[len(prefix):]
    if local and name.isprintable():
        from privacy_scan import EMAIL_PATTERN, scan_text_lines
        if EMAIL_PATTERN.search(name):
            return prefix + label("file", name)
        issues = []
        scan_text_lines([name], "name", "", issues)
        if not issues and not name.startswith(("/", "\\\\")):
            return value
    return prefix + label("file", name)


ZH = {
    "generic-secret-assignment": "疑似直接写入密钥或密码。改用环境变量，并核实凭证是否已经公开。",
    "machine-local-path": "发现本机路径。请核对个人目录，优先使用项目相对路径。",
    "agent-config": "发现 Agent 配置。请分开保存共享规则与个人设置。",
    "development-config": "发现开发环境文件。请核对用户设置和本地数据。",
    "personal-data-columns": "表格可能含个人联系方式。请检查授权并移除私人记录。",
    "sensitive-data-log-sink": "日志可能输出敏感字段。请核对实际输出并在记录前脱敏。",
    "git-email-account-mismatch": "提交邮箱与已核验的账号不符。请核对当前 Git 身份。",
    "dirty-worktree": "工作区有变更。请核对本次选中的提交范围。",
    "local-endpoint": "配置中含本地服务地址。请确认是否可以共享。",
    "signed-url": "疑似带签名的访问链接。请移除授权参数。",
    "private-key": "疑似私钥材料。请停止发布并核实是否需要轮换。",
    "jwt": "疑似身份令牌。请移除并核实是否已经泄露。",
    "missing-readme": "缺少根目录 README。请补充项目说明。",
    "missing-license": "未发现许可证。请由权利人说明授权范围。",
    "missing-gitignore": "未找到忽略规则。请核对本地文件和构建产物。",
    "network-data-columns": "表格含网络地址，请核对内部网络信息。",
    "device-data-columns": "表格含设备地址，请核对可识别设备的信息。",
    "binary-reviewed": "已记录该内容的专项复核，请保留对应证据。",
    "binary-uninspected": "二进制文件尚未核查。请使用对应格式工具检查。",
}
STATUS_ZH = {"incomplete": "未完成", "not-applicable": "不适用", "not-run": "未执行",
             "review-required": "需复核", "passed": "已通过", "failed": "发现阻断项",
             "blocked": "暂缓发布", "review": "需复核", "no-findings": "本次范围内无发现"}


def explain(item, lang):
    code = item.code
    if code.startswith("reviewed-"):
        return "已按精确记录复核为误报，内容变化后需重审。" if lang == "zh" else item.message
    for prefix in ("history-", "staged-", "draft-", "commit-", "tag-", "ref-", "name-"):
        code = code.removeprefix(prefix)
    if lang != "zh":
        if code == "generic-secret-assignment":
            return "Possible hardcoded credential. Move it to secure configuration and check exposure."
        return item.message
    if code == "yaml-secret":
        return "YAML 字段可能直接包含凭证，请改用安全配置。"
    if code in ZH:
        return ZH[code]
    if "mismatch" in code or "email" in code or "identity" in code:
        return "请核对实际作者、提交者或标签创建者的身份与公开授权。"
    if "incomplete" in code or "failed" in code:
        return "检查未完成。请核对访问权限、文件大小、编码及 Git 对象后重试。"
    if item.severity == "blocker":
        return "发现发布风险。请按规则编号核对内容，涉及凭证时先撤销或轮换。"
    return "请按规则编号复核该项目的公开范围及必要性。"


def render(metadata: dict, findings: list[Finding], fmt: str, local=False, strict=False, lang="en") -> int:
    selected = metadata.get("scope") == "selected-text"
    meta = dict(metadata)
    if not selected:
        meta["root"] = "."
    if meta.get("branch"):
        meta["branch"] = label("branch", meta["branch"])
    meta["publication_refs"] = [label("ref", ref) for ref in meta.get("publication_refs", [])]
    meta["publication_ref_oids"] = {label("ref", ref): oid for ref, oid in
                                    meta.get("publication_ref_oids", {}).items()}
    safe = [replace(f, path=location(f.path, local)) for f in findings]
    safe = [replace(f, message=explain(f, lang)) for f in safe]
    counts = {level: sum(f.severity == level for f in safe) for level in ("blocker", "warning", "advisory")}
    blocked = counts["blocker"] or (strict and counts["warning"])
    incomplete = "incomplete" in meta.get("checks", {}).values()
    status = "incomplete" if incomplete else "blocked" if blocked else "review" if safe else "no-findings"
    zh = lang == "zh"
    if fmt != "json" and zh:
        print("# GitHub 发布审查报告" if fmt == "markdown" else "GitHub 发布审查报告")
        print("\n结论", STATUS_ZH[status], f"（阻断 {counts['blocker']}，警告 {counts['warning']}，提示 {counts['advisory']}）")
        if incomplete:
            print("\n有检查未完成，补查前请暂停相关操作。")
        elif blocked:
            print("\n请先处理阻断项或严格模式下的警告，修复后重查受影响的内容。")
        elif safe:
            print("\n请逐项确认公开范围，记录复核理由。")
        else:
            print("\n仅代表本次检查范围。发布前仍需核实授权与未验证事项。")
        if fmt == "markdown":
            print("\n## 检查范围")
        print("范围", "仅所选文本，未检查仓库历史与暂存区" if selected else "仓库预检")
        if local:
            print("仅供本地排查，请勿转发。")
        if meta.get("reviewed_count") or meta.get("binary_review_count"):
            print("已记录误报复核", meta.get("reviewed_count", 0), "项，二进制专项复核", meta.get("binary_review_count", 0), "项。")
        labels = {"index": "暂存区", "worktree": "工作区", "history": "历史与提交说明",
                  "identity": "身份", "file": "文件", "draft": "草稿"}
        for key, state in meta.get("checks", {}).items():
            print("-", labels.get(key, key), STATUS_ZH.get(state, state))
        if fmt == "markdown":
            print("\n<details><summary>查看复核凭据</summary>\n")
        for key in ("index_fingerprint", "publication_ref_oids", "rules_sha256"):
            if meta.get(key):
                print("-", key, meta[key])
        for key, value in meta.items():
            if key.startswith(("file_", "draft_")) and key.endswith("_sha256"):
                print("-", key, value)
        if fmt == "markdown":
            print("\n</details>")
        for level, heading in (("blocker", "必须处理"), ("warning", "建议处理"), ("advisory", "提示")):
            print("\n" + ("## " if fmt == "markdown" else "") + f"{heading}（{counts[level]}）")
            for f in safe:
                if f.severity == level:
                    where = (f.path or ".") + (f" 第 {f.line} 行" if f.line else "")
                    print(f"- {where} · {f.code} · {f.message}")
        print("\n未验证项包括实际运行行为、权利归属、二进制内容和远端结果，请按任务另行核实。")
        return 3 if incomplete else int(bool(blocked))
    if fmt == "json":
        print(json.dumps({"status": status, "counts": counts, "metadata": meta,
                          "findings": [asdict(f) for f in safe]}, ensure_ascii=False, indent=2))
    elif fmt == "markdown":
        print("# Selected text review" if selected else "# GitHub publication review")
        print("\n**Automated check**", status)
        print("\n## Scope and evidence")
        if selected:
            print("- Selected text only. Repository, index and history were not checked.")
        else:
            print("- Worktree", meta["worktree_content_scanned"], "· Index", meta["staged_content_scanned"])
        for key, state in meta.get("checks", {}).items():
            print("-", key, state)
        for key in ("index_fingerprint", "commit_message_count", "tag_message_count", "file_count", "draft_count"):
            if key in meta:
                print("-", key, meta[key])
        for ref, oid in meta["publication_ref_oids"].items():
            print("-", ref, oid)
        for key, value in meta.items():
            if key.endswith("_sha256"):
                print("-", key, value)
        for level in counts:
            print(f"\n## {level.title()} ({counts[level]})")
            for f in safe:
                if f.severity == level:
                    where = (f.path or ".") + (f":{f.line}" if f.line else "")
                    print(f"- {f.code} at [{where}] — {f.message}")
        print("\n## Unverified")
        print("Project behavior, documentation accuracy, binary contents, rights and remote state require separate review.")
        print("\n## Next steps")
        print("Resolve blockers, review warnings and rerun affected checks before disclosure.")
    else:
        for key, state in meta.get("checks", {}).items():
            print(key, state)
        print("Result", status)
        print_text(meta, safe)
    return 3 if incomplete else int(bool(blocked))


def print_text(metadata: dict[str, object], findings: list[Finding]) -> None:
    counts = {level: sum(item.severity == level for item in findings) for level in ("blocker", "warning", "advisory")}
    if metadata.get("scope") == "selected-text":
        print("Selected text only. Repository, index and history were not checked.")
    else:
        print(f"Repository: {metadata['root']}")
        print(f"Git: {metadata['is_git_repository']}  Branch: {metadata.get('branch')}  HEAD: {metadata.get('head')}")
        print(f"Candidate files: {metadata['candidate_file_count']}  Worktree changes: {metadata.get('worktree_change_count', 'n/a')}")
    if "index_fingerprint" in metadata:
        print(f"Index fingerprint: {metadata['index_fingerprint']}")
    for ref, oid in metadata.get("publication_ref_oids", {}).items():
        print(f"Publication ref: {ref} {oid}")
    for key, value in metadata.items():
        if key.endswith("_sha256"):
            print(key, value)
    print(f"Findings: {counts['blocker']} blocker(s), {counts['warning']} warning(s), {counts['advisory']} advisory item(s)")
    for item in findings:
        location = ""
        if item.path:
            location = f" {item.path}"
            if item.line:
                location += f":{item.line}"
        print(f"[{item.severity.upper()}] {item.code}{location} - {item.message}")
