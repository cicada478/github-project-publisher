"""Check the default README structure without printing source lines or link targets."""
import argparse
import re
from pathlib import Path
from urllib.parse import unquote

SECTIONS = [
    ("项目简介", "overview"), ("效果展示", "demo"), ("快速开始", "quick start"),
    ("使用方法", "usage"), ("配置说明", "configuration"), ("项目结构", "project structure"),
    ("开发与测试", "development and testing"), ("注意事项与局限性", "limitations"),
    ("参与贡献", "contributing"), ("开源许可", "license"), ("致谢", "acknowledgements"),
]
ORDER = {name: index for index, pair in enumerate(SECTIONS) for name in pair}
FENCE = re.compile(r"^ {0,3}(~~~+|\x60{3,})(.*)$")
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")


# Profiles supplement the common structure. Review semantic claims separately.
PROFILES = {
    "general": {},
    "cli": {"parameters": r"参数|选项|options?|arguments?|--\w", "exit-code": r"退出码|退出状态|返回码|exit (?:code|status)"},
    "library": {"api": r"\bapi\b|调用|function", "returns": r"返回|returns?", "errors": r"异常|错误|exceptions?|errors?"},
    "application": {"start": r"启动|start|launch", "health": r"健康|访问|health|open|visit|status"},
    "ai-skill": {"invocation": r"\$[\w-]+|调用|invoke|invocation", "permissions": r"权限|授权|permission|authori[sz]",
                 "boundaries": r"限制|局限|边界|limitations?|boundaries"},
    "research": {"data": r"数据来源|数据集|dataset|data source", "reproduction": r"复现|reproduc",
                 "metrics": r"评估|指标|metric|evaluation"},
}
LICENSE = re.compile(r"(?i)(?<![\w-])(?:MIT|Apache[- ]?2(?:\.0)?|(?:A|L)?GPL[- ]?v?[23](?:\.0)?|BSD-[23]-Clause|MPL-2\.0|ISC)(?![a-z0-9-])")
PLACEHOLDER = re.compile(r"(?i)<(?:项目名称|project name)>|\{\{\s*(?:project_name|项目名称)\s*\}\}|"
                         r"^\s*(?:TODO|TBD|待补充|给出可复现的安装步骤|说明成功时可观察到的输出或状态)[。.!]?\s*$")


def anchors(lines):
    found = set()
    for line in lines:
        found.update(re.findall(r"""(?i)<(?:a|span|h[1-6])\b[^>]*?\b(?:id|name)=["']([^"']+)["']""", line))
        heading = re.match(r"^#{1,6}\s+(.+)", line)
        if heading:
            text = LINK.sub(lambda m: m[0].split("](")[0][1:], heading[1])
            slug = re.sub(r"[^\w -]", "", text.lower().strip()).replace(" ", "-")
            name = slug
            number = 0
            while name in found:
                number += 1
                name = f"{slug}-{number}"
            found.add(name)
    return found


def without_comments(source):
    return re.sub(r"<!--.*?(?:-->|\Z)", lambda m: "\n" * m[0].count("\n"), source, flags=re.S)


def meaningful(line):
    text = re.sub(r"</?[A-Za-z][^<>]*>", "", line).strip()
    return bool(text and not re.fullmatch(r"[-=*_~\s|.·…]+", text))


def visible_lines(text):
    fence = None
    for line in text.splitlines():
        match = FENCE.match(line)
        if fence:
            if match and match[1].startswith(fence) and not match[2].strip():
                fence = None
        elif match:
            fence = match[1]
        else:
            yield line


def inspect(path: Path, runnable: bool, profile="general", *, template=False):
    errors, sections, commands, links = [], [], [], set()
    source = without_comments(path.read_text(encoding="utf-8-sig"))
    fragments = []
    license_lines = []
    setup_steps = set()
    step = None
    examples = []
    fence = None
    command = False
    title = False
    result = False
    result_section = False
    current = None
    content = set()
    prose = []
    for number, line in enumerate(source.splitlines(), 1):
        match = FENCE.match(line)
        if fence:
            if meaningful(line) and not match:
                if step:
                    setup_steps.add(step)
                if current is not None:
                    content.add(current)
                if command:
                    examples.append((language, line.strip()))
            if result_section and meaningful(line) and not match:
                result = True
            if match and match[1].startswith(fence) and not match[2].strip():
                fence = None
            elif command and line.strip() and not line.lstrip().startswith("#"):
                commands.append(line.strip())
            continue
        if match:
            fence = match[1]
            language = match[2].strip().lower()
            command = language in {"bash", "sh", "shell", "powershell", "cmd", "console", "python",
                                   "py", "javascript", "js", "typescript", "ts", "r", "ruby", "go", "rust", "java"}
            continue
        if not template and re.fullmatch(r"(?i)\s*<(?:在此|请填写|待填写|insert |fill in |enter ).*?>\s*", line):
            errors.append(f"line {number} unfinished-template")
            continue
        if not meaningful(line):
            continue
        prose.append(line)
        if not template and PLACEHOLDER.search(line):
            errors.append(f"line {number} unfinished-template")
        if line.startswith("#"):
            step = None
            if current == 2 and line.startswith("### "):
                step = {"安装": "installation", "installation": "installation",
                        "首次运行": "first-run", "first run": "first-run"}.get(line[4:].strip().casefold())
        elif step and line.strip():
            setup_steps.add(step)
        if current == 9 and not line.startswith("## "):
            license_lines.append(line)
        if line.startswith("# ") and line[2:].strip():
            title = True
        if line.startswith("## "):
            name = re.sub(r"^[^\w]+", "", line[3:]).strip().casefold()
            current = ORDER.get(name)
            if current is None:
                errors.append(f"line {number} unknown-section")
            else:
                sections.append(current)
        elif current is not None and line.strip() and not line.startswith("#"):
            content.add(current)
        if line.startswith("#"):
            result_section = current == 2 and line.strip().casefold() in {"### 预期结果", "### expected result"}
        elif current == 2 and line.strip():
            label = line.strip().replace("**", "")
            inline = re.match(r"(?i)^(?:预期结果|expected result)\s*[:：]\s*(.*)", label)
            if result_section or (inline and meaningful(inline[1])):
                result = True
        for target in LINK.findall(line):
            if target.startswith(("https://", "http://", "mailto:")):
                continue
            filename, _, fragment = target.partition("#")
            link = unquote(filename)
            if not link:
                if fragment:
                    fragments.append((number, path, unquote(fragment)))
                continue
            if Path(link).is_absolute() or Path(link).drive:
                errors.append(f"line {number} invalid-local-link")
                continue
            links.add(link.removeprefix("./"))
            local = (path.parent / link).resolve()
            if not local.is_relative_to(path.parent.resolve()) or not local.exists():
                errors.append(f"line {number} invalid-local-link")
            elif fragment and local.suffix.lower() == ".md":
                fragments.append((number, local, unquote(fragment)))
    index = {path.resolve(): anchors(prose)}
    for number, document, fragment in fragments:
        target = document.resolve()
        if target not in index:
            index[target] = anchors(visible_lines(target.read_text(encoding="utf-8-sig")))
        if fragment not in index[target]:
            errors.append(f"line {number} invalid-anchor")
    for key, pattern in PROFILES[profile].items():
        if not re.search(pattern, source, re.I):
            errors.append("profile-missing-" + key)
    if fence:
        errors.append("unclosed-fence")
    if not title:
        errors.append("missing-title")
    required = {0, 3, 9}
    if runnable:
        required.add(2)
        for key in sorted({"installation", "first-run"} - setup_steps):
            errors.append("missing-" + key)
        if not result:
            errors.append("missing-expected-result")
    for index in sorted(required - set(sections)):
        errors.append("missing-" + SECTIONS[index][1].replace(" ", "-"))
    if set(sections) - content:
        errors.append("empty-section")
    if sections != sorted(set(sections)):
        errors.append("section-order-or-duplicate")
    versions = set(re.findall(r"\bv?\d+\.\d+\.\d+\b", "\n".join(prose)))
    licenses = {name.casefold().replace(" ", "-") for name in LICENSE.findall("\n".join(license_lines))}
    return errors, sections, commands, versions, links, licenses, examples


def check(root: Path, runnable=True, profile="general") -> list[str]:
    main = root / "README.md"
    errors, sections, commands, versions, links, licenses, snippets = inspect(main, runnable, profile)
    for other in sorted(root.glob("README.*.md")):
        if not re.fullmatch(r"README\.(en|zh(?:[-_](?:CN|Hans))?)\.md", other.name, re.I):
            continue
        extra, translated, examples, releases, reverse, other_licenses, other_snippets = inspect(other, runnable, profile)
        errors.extend(other.name.split(".")[1] + " " + error for error in extra)
        if other.name not in links or main.name not in reverse:
            errors.append("missing-language-link")
        if sections != translated:
            errors.append("section-mismatch")
        if licenses != other_licenses:
            errors.append("license-mismatch")
        if commands != examples or snippets != other_snippets:
            errors.append("command-mismatch")
        if versions != releases:
            errors.append("version-mismatch")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path, nargs="?", default=Path("."))
    parser.add_argument("--non-runnable", action="store_true", help="Allow omission of quick start")
    parser.add_argument("--profile", choices=sorted(PROFILES), default="general")
    args = parser.parse_args()
    try:
        errors = check(args.repository, not args.non_runnable, args.profile)
    except (OSError, ValueError, RuntimeError):
        print("README check incomplete. Check file access, paths and UTF-8 encoding.")
        return 2
    for error in errors:
        print(error)
    print(f"README checks: {len(errors)} issue(s)")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
