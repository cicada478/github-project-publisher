# README structure and review

Keep a fixed information order and stable section names. Select applicable content by project type and omit irrelevant sections. Preserve an explicit house style and record any mapping. Use one language per README. Replace every instruction with verified facts. Keep the opening to a name, optional language switch, one concrete sentence and any critical constraint. Put first use before design details.

Start with [general](../templates/readme/general.md) or select [CLI](../templates/readme/cli.md), [library](../templates/readme/library.md), [application](../templates/readme/application.md), [AI Skill](../templates/readme/ai-skill.md) or [research](../templates/readme/research.md). For mixed projects, use the main reader task and cover secondary workflows under Usage.

| 中文 | English | Include when |
| --- | --- | --- |
| ✨ 项目简介 | Overview | Always, including scope |
| 📸 效果展示 | Demo | Useful and safe visual or output available |
| 🚀 快速开始 | Quick start | Runnable or installable project. Use 环境要求 / Prerequisites, 安装 / Installation, 首次运行 / First run and 预期结果 / Expected result as applicable. Always include an observable result under the designated third-level heading or an explicit inline label |
| 📖 使用方法 | Usage | Always, using the selected project profile |
| ⚙️ 配置说明 | Configuration | Any configurable inputs |
| 📁 项目结构 | Project structure | Multiple components need navigation |
| 🛠️ 开发与测试 | Development and testing | Development or validation workflow exists |
| ⚠️ 注意事项与局限性 | Limitations | Material constraints or safety issues |
| 🤝 参与贡献 | Contributing | Contribution route exists |
| 📄 开源许可 | License | Always, including missing or proprietary status |
| 🙏 致谢 | Acknowledgements | Verified credits or citations |

Use the same icons in both languages unless the project omits icons. Run the documentation checker and review applicability, factual equivalence and first-run results manually.

### Style rules

- Prefer falsifiable, specific claims over promotional adjectives.
- Keep terminology consistent with code and UI.
- Use relative repository links and fenced blocks with the correct language identifier.
- Never put live credentials in examples; use unmistakable placeholders such as `YOUR_API_TOKEN`.
- Avoid screenshots for information that changes frequently or must be accessible/searchable.
- Do not claim cross-platform support unless tested or otherwise evidenced.
- Treat benchmark numbers as incomplete without workload, environment, method, sample count, baseline, and date/revision.

### Bilingual README organization

When maintaining Chinese and English READMEs, keep one complete document per language and reciprocal language links near the title. Preserve the repository's existing default language and filenames; this project uses Chinese `README.md` and English `README.en.md`. Do not rename files merely to match a reference project.

Update both versions for changes to capabilities, installation, commands, defaults, limitations, and project status. Keep technical facts equivalent and preserve literal commands, flags, versions, and identifiers; write natural prose for each audience rather than alternating translations sentence by sentence. Link to the matching language of supporting documentation when available. Audience-specific support links may differ when verified, but do not silently omit a functional limitation or change the supported workflow in one language.

The [English](https://github.com/deepseek-ai/deepseek-harness/blob/master/README.md) and [Chinese](https://github.com/deepseek-ai/deepseek-harness/blob/master/README.zh.md) DeepSeek Harness READMEs illustrate separate complete documents, reciprocal navigation, equivalent run commands, and localized supporting links. Reuse these organization choices, not its product claims, installation commands, support channels, or file naming as universal requirements.

## Finish the requested review

Choose `--profile general|cli|library|application|ai-skill|research` to match the template. Check CLI options and exit codes, library calls and errors, app startup and health, Skill invocation and permissions, or research data and metrics as applicable. For runnable projects provide distinct, populated Installation, First run and Expected result steps within Quick start. Remove template instructions, check local fragments and reconcile examples, versions and license statements across languages. Keyword and link checks cannot prove usability or legal accuracy.

For structure only, run `python scripts/documentation_check.py <repository>`. Use `--non-runnable` only for reference material. Review the findings against the repository's own conventions and report any exceptions. End the task here unless another action is requested. Keep paths and source lines private.

For writing, also verify facts, examples, links and limitations against the project. Run first use when authorized and safe or mark it unverified. Apply `python scripts/privacy_scan.py --file <README>` to each final language version. Record which inputs were checked. Any later commit or push requires its own check.
