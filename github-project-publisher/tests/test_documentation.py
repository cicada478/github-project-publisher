from __future__ import annotations

import re
import unittest
import tempfile
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "github-project-publisher"
sys.path.insert(0, str(SKILL / "scripts"))
import documentation_check

LINK_PATTERN = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


class SkillPackageTests(unittest.TestCase):
    def test_skill_frontmatter_and_ui_metadata(self) -> None:
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"))
        frontmatter = text.split("---", 2)[1]
        self.assertIn("name: github-project-publisher", frontmatter)
        self.assertRegex(frontmatter, r"(?m)^description: \S")

        ui = (SKILL / "agents" / "openai.yaml").read_text(encoding="utf-8")
        self.assertIn("$github-project-publisher", ui)
        self.assertIn("allow_implicit_invocation: true", ui)
        self.assertIn("make no changes or uploads", ui)

        self.assertIn("--committed-only --ref", text)
        identity = (SKILL / "references" / "identity-policy.md").read_text(encoding="utf-8")
        self.assertIn("--history-identity-policy strict", identity)
        self.assertIn("Existing Author, Committer, and Tagger identities are provenance", identity)

    def test_templates_follow_order(self):
        templates = SKILL / "templates/readme"
        for profile in ("general", "application", "cli", "ai-skill", "library", "research"):
            errors, *_ = documentation_check.inspect(templates / (profile + ".md"), True, template=True)
            self.assertEqual(errors, [], profile)

    def test_observable_result_requires_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for result in ("### Expected result\nOK", "**预期结果**：显示 OK", "Expected result: OK",
                           "### Expected result\n~~~text\nOK\n~~~", "### Expected result"):
                text = f"# Demo\n## Overview\nCLI\n## Quick start\nRun\n{result}\n## Usage\nRun\n## License\nMIT\n"
                (root / "README.md").write_text(text, encoding="utf8")
                self.assertEqual("missing-expected-result" in documentation_check.check(root),
                                 result == "### Expected result")

    def test_detect_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            zh = "# Demo\n\n## Overview\nv0.1.0\n## Usage\n~~~sh\nrun demo\n~~~\n## License\nMIT\n"
            (root / "README.md").write_text(zh, encoding="utf8")
            self.assertFalse(documentation_check.check(root, False))
            self.assertIn("missing-quick-start", documentation_check.check(root))
            en = zh.replace("demo", "other").replace("v0.1.0", "v0.2.0")
            (root / "README.en.md").write_text(en + "## Overview\n[link](missing)\n", encoding="utf8")
            errors = documentation_check.check(root, False)
            for code in ("missing-language-link", "en section-order-or-duplicate",
                         "version-mismatch", "command-mismatch", "section-mismatch"):
                self.assertIn(code, errors)
            self.assertTrue(any("invalid-local-link" in error for error in errors))

    def test_english_primary_with_chinese_translation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            text = "# CLI\n[中文](README.zh-CN.md)\n## Overview\nCLI\n## Usage\n~~~sh\nrun cli\n~~~\n## License\nMIT\n"
            (root / "README.md").write_text(text, encoding="utf8")
            translation = root / "README.zh-CN.md"
            translation.write_text(text.replace("run cli", "run missing"), encoding="utf8")
            self.assertEqual(set(documentation_check.check(root, False)),
                             {"missing-language-link", "command-mismatch"})
            translation.write_text(text.replace("README.zh-CN.md", "README.md"), encoding="utf8")
            self.assertEqual(documentation_check.check(root, False), [])

    def test_local_markdown_links_resolve(self) -> None:
        markdown_files = [ROOT / "README.md", ROOT / "README.en.md", ROOT / "RELEASE_NOTES.md"]
        markdown_files.extend(SKILL.rglob("*.md"))
        markdown_files.extend((ROOT / "evals").glob("*.md"))
        missing: list[str] = []
        for document in markdown_files:
            text = document.read_text(encoding="utf-8")
            for target in LINK_PATTERN.findall(text):
                if target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                path_text = target.split("#", 1)[0].replace("%20", " ")
                if path_text and not (document.parent / path_text).resolve().exists():
                    missing.append(f"{document.relative_to(ROOT)} -> {target}")
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
