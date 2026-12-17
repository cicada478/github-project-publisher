# GitHub Project Publisher

简体中文 · [English](README.en.md)

一个给 Codex 用的 GitHub 发布操作手册。它在提交和推送前检查可能泄露的隐私，并用统一格式整理 README、Commit、PR 和 Release。

## ✨ 项目简介

**即使是熟悉 Git 的工程师，面对复杂发布也会查阅操作手册。** 代码里的个人目录已经删掉，提交说明却可能原样引用了那条路径。工作区里的密钥已经替换，暂存区里可能还是旧文件。

模型越熟练，越能理解不同项目的上下文。每次发布要检查的对象、时间点和停止条件，仍然值得明确写下来。手册可以详尽，处理具体问题时只需翻到相关章节。

### 四个设计原则

1. **隐私优先**。在内容离开本机前，说明哪些文件、历史和文案将被公开，哪些已经检查，哪些风险还没排除。公开范围和身份披露由项目作者决定。
2. **表达统一**。技术说明文采用稳定的阅读顺序。README、Commit、PR、Release 和审查报告各有固定结构。统一章节名称，按项目类型选择适用内容，允许省略无关章节。
3. **结果可验证**。重要结论应能追溯到文件、Git 对象、实际测试或远端记录。报告区分已验证、未验证与不适用，便于作者复核。
4. **按需执行**。根据任务查阅相关章节，运行必要检查，复用输入未变的有效结果。范围缩小时可以省去无关操作，涉及隐私、安全和授权的必查项始终保留。

当前源码为 **v0.5.0**，详见[双语版本记录](RELEASE_NOTES.md#v050-zh)。已发布的下载包见 [GitHub Releases](https://github.com/cicada478/github-project-publisher/releases)。

发生冲突时，**隐私、安全与授权始终排第一**，其次是结果可验证、表达统一，最后才是按需执行。

## 📸 效果展示

**暂缓发布。** 用一份两行的虚构配置文件实测，发现 1 项阻断和 1 项警告。以下摘录保留行号和建议，省略摘要。

| 位置 | 风险 | 怎么处理 |
| --- | --- | --- |
| 第 1 行 · 必须处理 | 疑似直接写入密钥或密码 | 改用环境变量，并核实凭证是否已经公开。 |
| 第 2 行 · 建议处理 | 发现本机路径 | 请核对个人目录，优先使用项目相对路径。 |

在源码根目录运行 `python evals/demo_review.py zh` 可复现。返回码 1 表示如期拦截。只检查临时文件，暂存区和历史尚未检查。

## 🚀 快速开始

### 环境要求

使用支持本地 Skill 的 Codex、Git 和 Python 3.10 或更高版本。脚本只依赖 Python 标准库。在线身份核验、仓库操作和 Release 附件验证还需要相应权限和已认证的 GitHub CLI。

### 安装

从源码或发布包中取出完整的 `github-project-publisher/` 目录，放入用户级 `~/.codex/skills/`，或宿主已配置的项目级技能目录。确认 `SKILL.md` 直接位于该目录内，重新打开任务。升级时请整体替换，保留个人定制的备份。

### 首次运行

在目标项目中向 Codex 发送以下指令。

```text
$github-project-publisher 只读审查当前项目的隐私和 README 格式，给出报告，不修改文件，不上传。
```

### 预期结果

报告会列出候选范围、阻断项、警告、提示、未验证事项和下一步。比如，即使工作区已经清理，暂存区仍含疑似密钥时，报告也应要求暂缓提交，并标出对应规则和脱敏位置。只读审查不会创建仓库或推送。

## 📖 使用方法

| 目标 | 在 `$github-project-publisher` 后输入 |
| --- | --- |
| 只读审查 | 检查准备上传的内容和历史，列出风险，不改文件。 |
| 本地整理 | 按 CLI 模板整理双语 README，修复可安全处理的问题，不提交、不上传。 |
| 首次公开 | 发布到新的 OWNER/REPO，先私有上传并验证，再请我确认是否公开。 |
| 更新公开项目 | 先在指定的私有暂存仓库验证，等我确认后再更新正式仓库。 |
| 发布版本 | 核实版本范围，准备双语说明，检查附件内容，按授权发布并核对远端摘要。 |

### 谁负责什么

| 角色 | 职责 |
| --- | --- |
| Python 程序 | 读取实际暂存内容、Git 对象和草稿，匹配敏感特征，核对文档结构、指纹与附件摘要。 |
| AI 模型 | 判断配置能否共享，检查日志与二进制材料，核实文档表述，解释误报，记录未验证事项。 |
| 项目作者 | 决定公开范围、身份披露、许可和具有破坏性的历史操作。已授权的常规步骤无需反复确认。 |

### 两次检查分别保护什么

1. **Commit 前**检查暂存区和拟提交的完整说明，记录 `index_fingerprint`。暂存内容变化后重新检查。
2. **Push 前**检查每个待推送引用的实际对象、可达历史、提交说明和所选附注 Tag 正文，记录 `publication_ref_oids`。提交后必须针对新对象重新检查。无关本地分支和 stash 默认不纳入。

PR、Release 以及准备公开的报告也要在发送前检查最终文本。新仓库转公开前和私有暂存验证时，需在全新克隆中核实内容。推送后比对远端对象，附件上传前审内容，上传后核对摘要。详见[发布手册](github-project-publisher/references/publishing-runbook.md)。

### 如何确定要查哪一部分

Agent 根据请求和实际操作匹配 [任务决策表](github-project-publisher/SKILL.md#task-decision-table)。只查 README 格式时，检查章节、链接和双语一致性即可。要改写 README，还需核实内容并扫描最终文件。若随后要求提交并推送，则追加身份、暂存区、提交说明、历史和远端核验。

以下命令分别检查一个文件、一份拟公开文案，以及列出组合任务的必查项。在本仓库根目录运行，草稿路径请换成实际文件。

```sh
python github-project-publisher/scripts/privacy_scan.py --file README.md
python github-project-publisher/scripts/privacy_scan.py --draft ../message.txt
python github-project-publisher/scripts/task_plan.py readme-write commit push
```

前两条命令只读指定文本，无需 Git 或 GitHub 登录。`--file` 还会检查文件名、类型及配置目录，`--draft` 只检查草稿正文。两个参数都可重复使用。第三条命令只生成清单，执行结果另行验证。

单文件检查只能说明本次选中的内容。提交前核对暂存区指纹，推送前核对实际引用和目标。文件、草稿、配置或远端状态变化时，重新执行受影响的检查。必要检查缺失、失败或无法确认仍然有效时，暂停相关操作。

### 如何验收

[验收清单](github-project-publisher/references/verification.md)将操作前的条件与操作后的结果分开。`verify_plan.py` 检查缺项、证据摘要和对应输入。授权、权属和人工判断仍需核实。创建对象时依次核对仓库配置、Git 实际生效身份、写入新对象的身份。推送前用 `push_guard.py` 预演，按已审查的对象 ID 推送，再比对远端。历史未完整检查时停止。

验收时会重新计算工作区文件清单与内容指纹。普通提交还要核对实际文件树、父提交、身份和说明原文。报告分别标明程序核验、人工记录、证据复用和不适用事项。清单完整不代表已经获得发布授权。历史路径提示需按目标受众[单独复核](github-project-publisher/references/verification.md#historical-path-review)。

遇到历史图片等二进制文件时，先按[专项复核步骤](github-project-publisher/references/privacy-review.md#binary-evidence)检查内容和元数据。确认文件摘要、Git 对象和复核范围后，使用 `--binary-reviews FILE` 重新预检。未覆盖的文件仍会暂停发布。

### 独立使用脚本

在本仓库根目录运行。以下用 `.` 表示目标仓库，检查其他项目时换成它的根目录。最后两行分别用于已准备好草稿的提交和计划推送的分支。

```sh
python github-project-publisher/scripts/preflight.py . --format markdown
python github-project-publisher/scripts/documentation_check.py . --profile ai-skill
python github-project-publisher/scripts/preflight.py . --staged-only --identity-policy noreply --draft ../commit.txt
python github-project-publisher/scripts/preflight.py . --committed-only --ref refs/heads/main
```

## ⚙️ 配置说明

| 参数 | 用途 |
| --- | --- |
| `--lang zh/en`、`--reviews FILE` | 切换报告语言，或显式提供仓库外的[逐项误报复核记录](github-project-publisher/references/privacy-review.md#triage-without-disclosing-data)。 |
| `--profile` | 按项目类型补查关键信息，如 CLI 的退出码或 Skill 的权限边界。 |
| `--format text/json/markdown` | 预检默认输出文本。JSON 便于集成，Markdown 是待补充人工判断的报告。 |
| `--draft FILE`、`--ref REF` | 可重复传入，分别检查公开草稿和待推送引用。默认引用为 HEAD。 |
| `--local-paths` | 私下排查时显示相对位置。默认以短标识替代文件、分支和引用名称，根目录显示为 `.`。 |
| `--strict` | 警告也导致预检失败。阻断返回 1，运行错误返回 2，必要检查未完成返回 3。返回 0 仍需阅读复核提示。 |
| `--identity-policy` | 默认 `report`。创建提交时按[身份策略](github-project-publisher/references/identity-policy.md)选择 `noreply` 或 `configured`。已有协作者身份默认保留。 |
| `--non-runnable` | 仅用于文档检查，允许纯资料项目省略快速开始。 |

## 📁 项目结构

- [SKILL.md](github-project-publisher/SKILL.md) 说明何时审查、何时停止以及何时需要授权。
- [审查规则](github-project-publisher/references/privacy-review.md)和[环境配置清单](github-project-publisher/references/environment-review.md)覆盖凭证、个人数据、Agent、MCP 与开发环境。
- [六类 README 模板](github-project-publisher/templates/readme)覆盖通用、CLI、程序库、应用、AI Skill 和科研项目。按任务查阅 [README 指南](github-project-publisher/references/readme-guide.md)、[PR 指南](github-project-publisher/references/pr-guide.md)或 [Release 指南](github-project-publisher/references/release-guide.md)。
- [Commit](github-project-publisher/templates/commit.md)、[PR](github-project-publisher/templates/pull-request.md)、[双语 Release](github-project-publisher/templates/release.md) 和[审查报告](github-project-publisher/templates/audit-report.md)各有独立模板。
- [脚本](github-project-publisher/scripts)执行检查，[测试](github-project-publisher/tests)使用合成数据和临时仓库复现问题。

## 🛠️ 开发与测试

```sh
python -m unittest discover -s github-project-publisher/tests -v
python evals/run_skill_evals.py
```

第二条命令校验 15 个交互场景的结构和覆盖范围。真实模型评估需单独启用，见[评估说明](evals/README.md)。CI 运行文档检查和测试，推送后的 CI 无法替代上传前的本地检查。

核验已上传附件时列出所有本地文件。无附件时省略文件参数，结果应为 `not-applicable`。

```sh
python github-project-publisher/scripts/release_integrity.py OWNER/REPO TAG dist/asset.zip
```

附件验收需要已存在的 Tag，并通过 `verify_plan.py --refresh-assets` 联网重新核对 Release、目标提交、附件集合和摘要。只有在确认暂存或转公开范围内没有任何 Release 时，才能记录依据并使用 `--no-release`。查询失败不能视为无附件。

## ⚠️ 注意事项与局限性

- 预检需要实际执行，不会自动安装 Git 钩子。模式匹配会漏报或误报。真实凭证一旦进入历史，应先撤销或轮换，再决定如何清理。请按[安全策略](SECURITY.md)私下报告。
- 每个文本文件、Blob 和草稿的扫描上限为 25 MiB。超限文本、无法解码的必要文本和不完整的浅克隆历史会阻断。图片、数据库、压缩包、加密内容和子模块需要单独核查。
- 报告标识和对象摘要仍可关联到原始内容。分享前需复核，尤其不要直接转发本地诊断输出。
- 文档脚本检查默认 Markdown 章节、常见相对链接、双语互链、命令块和版本号。项目已有规范优先，命令能否运行、翻译是否等义仍需验证。

## 📄 开源许可

本项目采用 [MIT 许可证](LICENSE)。目标仓库的许可由其权利人决定。
