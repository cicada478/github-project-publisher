# v0.5.1 — 修复 Cargo.lock 隐私误报 / Fix Cargo.lock privacy false positives

[中文](#v051-zh) | [English](#v051-en)

<a id="v051-zh"></a>

## 中文

本次补丁修复了 Rust 项目发布前隐私扫描中的误报。仍支持 Python 3.10 及以上版本，无需安装新依赖。

### 本次更新

#### 🐛 修复

- 扫描工作区、暂存区和 Git 历史时，识别 Cargo.lock v3 和 v4 中符合标准格式的注册表依赖校验值，避免将其中的数字误判为银行卡号或身份证号。
- 其他字段仍接受检查。遇到无法识别的锁文件格式时，扫描器会保留完整检查。

### 验证与升级

新增 4 项回归测试。在实际 Rust 启动器项目中复测，原有的 4 处误报已消除。下载并解压源码后，将其中的 github-project-publisher 子目录更新到本机技能目录，保留自己的本地修改。

<a id="v051-en"></a>

## English

This patch fixes false positives during pre-publication privacy scans of Rust projects. Python 3.10 and later remain supported without new dependencies.

### What's Changed

#### 🐛 Fixes

- Worktree, staged and Git history scans now recognize standard registry checksums in Cargo.lock v3 and v4. Digits inside these checksums no longer trigger payment card or personal ID alerts.
- Other fields remain covered. Unrecognized lockfile layouts receive the full scan.

### Verification and upgrade

Four regression tests were added. Retesting a Rust launcher project confirmed that all four previous false positives were gone. Extract the source archive and update the github-project-publisher subdirectory in your local skills directory, preserving any local edits.

[完整变更 / Full changelog](https://github.com/cicada478/github-project-publisher/compare/v0.5.0...v0.5.1)

---

# v0.5.0 — 发布前隐私审查与统一文档规范 / Pre-publication privacy checks and document standards

[中文](#v050-zh) | [English](#v050-en)

<a id="v050-zh"></a>

## 中文

本版将格式审查和隐私审查写入同一套发布操作手册。项目作者可以核对发布范围、实际执行的检查和仍需判断的风险。现有用户升级前请检查依赖报告字段的自动化脚本。

### 本次更新

#### 🔒 安全

- 为完整项目审查增加 `worktree_fingerprint`。验收重新核对非忽略候选文件的集合、内容、模式和符号链接目标，以及暂存区与 HEAD。新增、替换或删除文件后，旧审查记录不能继续证明当前状态。
- 普通提交验收对照预审暂存区核对实际文件树、父提交、身份策略和完整说明字节。保留首次提交路径，合并提交和改写提交需另行审查。
- 将 Release 证据绑定到仓库、Release ID、Tag 对象、目标提交、附件 ID 与本地和远端 SHA-256。验收显式联网复查，附件变动或查询不完整时暂停。
- 二进制专项复核记录绑定检查范围、规则、路径、字节数、内容摘要及适用的 Git Blob。保留人工复核提示，未覆盖的历史文件仍会阻断。多处赋值不能用一次模糊误报确认整体放行。
- 明确冲突处理顺序。隐私、安全与授权始终优先，其后依次为结果可验证、表达统一、按需执行。报告脱敏、权限和必要检查不得因格式或效率要求而减免。
- 新增 `push_guard.py`。核对单一推送目标、完整引用和预检对象，拒绝镜像与不一致的 URL。以对象 ID 固定来源，关闭自动跟随 Tag 和递归推送子模块。正式推送前重新预演，核对计划摘要及证据，原子、非强制推送后比对远端对象。
- 分别核对仓库配置邮箱、Git 生效的作者与提交者邮箱，以及新对象记录的作者、提交者或附注 Tag 创建者邮箱。新增 `--before-tag`、`--new-commit`、`--new-tag`。既有协作者身份按历史策略处理。
- 在待发布引用的历史文件之外，检查可达提交的标题与正文、选中的附注 Tag 说明、引用名称和历史文件名。相同内容采用过不同文件名时，分别应用对应规则。检查绑定到解析后的对象 ID，扫描过程中引用变化会阻断。
- 新增可重复的 `--draft FILE`，在 Commit、Tag、PR、Release 或报告公开前检查最终草稿，记录 SHA-256。改写正文、标题或自动添加页脚后应重新检查。
- 报告默认隐藏绝对根目录、文件名、分支、引用和附件名称。错误输出不再附带本地文件异常详情。标识可关联，外发前仍需复核。
- 浅克隆历史不完整、必要文本无法解码、对象缺失或草稿不可读时停止。非文本附件仍需单独检查，摘要一致只能确认内容一致。
- 局部检查只对所选输入有效。任务从文案准备扩展到提交、推送或公开时，必须追加对应检查。遇到授权未定、必要检查未完成或风险未排除时，暂停受影响的操作。文件角色、路径、摘要、暂存区指纹、引用对象、身份策略、目标或远端状态变化时，重新验证受影响的部分。

#### ✨ 新增

- 新增 `verify_plan.py` 和验收指南，按操作生成证据模板，分操作前、操作后核对摘要和适用的文件、暂存区、引用、身份、推送结果与附件报告。人工授权和内容判断需另有可信记录。
- 新增中英文审查建议、分范围状态及双语 README 实测示例。`--reviews` 显式读取私有误报复核记录，绑定规则、位置和内容，保留提示，拒绝过期记录。
- 单独审查 Agent、MCP、编辑器、虚拟环境、Notebook、开发记录及常见本地服务地址，区分共享设置与个人状态。
- 新增 Markdown 预检输出和统一报告模板，明确范围与证据、阻断、警告、提示、未验证项和下一步。JSON 增加 `status`、`counts`、消息计数和草稿摘要。
- 新增六类 README 模板、章节适用条件和结构检查脚本。检查标题顺序、必需章节、相对链接、语言互链、命令块与版本差异，支持英文主文档搭配中文译本。
- 在 `SKILL.md` 增加任务决策表，按实际操作列出要查阅的章节、必做检查和结束条件。`task_plan.py` 为组合任务合并所需指南，逐项保留检查要求。例如 `readme-write commit push` 同时覆盖文档、提交和推送。清单仅用于规划，不执行检查、不授予权限。
- `privacy_scan.py` 可在非 Git 目录独立运行。`--file` 检查所选文本及文件名、类型和配置目录，`--draft` 检查拟公开正文。两者可重复或混用，按输入编号记录 SHA-256，支持文本、JSON、Markdown 和 `--strict`。遇到缺失、不可读、符号链接或超限输入会停止，默认报告不包含本地路径。

#### 🐛 修复

- 按解析后的完整字段检查嵌套、重复、转义及换行 JSON 数据。补查 YAML 含空格的常见标量和多行值。复杂 YAML 保留复核要求。CSV、TSV 区分个人联系方式、网络地址和设备地址，减少回环地址与示例邮箱误报。
- README 不再将纯 HTML 注释、空标签、分隔线、空代码块和常见待填写提示视为有效步骤。验收也会用选定项目类型重新检查文档。
- 分开处理不涉及 Release、现有 Release 明确无附件和无法确认附件范围三种情况。公开与暂存任务需要记录清单依据。
- 增补 JSON 中转义的私钥、中文紧邻的密钥和路径、文件 URI、JWT、签名链接、YAML 多行值和表格中的个人信息列。减少配置变量、已脱敏值、CI 引用、拼接标签和日志术语误报。
- 区分未运行、不适用、未完成及检查结果。仅审查提交时隔离无关工作区变化。附件列表缺失或格式异常时停止，只有明确的空列表才视为无附件。
- README 识别未填模板、安装和首次运行缺项、无效本地锚点、双语示例与许可证差异。提供六类 `--profile` 检查，CI 使用 AI Skill 类型。
- 覆盖带服务前缀的密钥赋值、引号包裹的 JSON 键、常见 AI 服务密钥特征和带字面量默认值的环境变量读取。补充 UTF-8 BOM、UTF-16 和带 BOM 的 UTF-32 处理。
- 减少环境变量引用、明确占位符及空白示例配置的误报。示例文件仍扫描内容。工作区已删除的跟踪文件由暂存区和历史检查覆盖。
- README 的预期结果可采用独立小节或带明确标签的行内表述。空白结果小节不再通过检查。

#### 🔄 变更

- 预检及局部扫描新增退出码 `3` 和 `incomplete` 状态。更新调用方以阻止任何非零结果继续发布。验收逐项区分程序比较、人工记录、复用、不适用与缺失或无效证据。历史报告应重新生成。待发布历史中有本机路径提示时，须在对外操作前逐项复核，并记录对应操作、受众、报告摘要和脱敏依据。
- 历史扫描批量读取 Git 对象，同一内容复用读取结果，按路径保留检查。禁用替换对象。自动推送要求完整通过历史检查，未检查的二进制内容、非标准目标或不支持原子推送的环境会停止。
- 保留 `preflight.py` 入口，将 Git 历史、隐私规则、文档检查、报告输出拆为独立模块。发布流程保留暂存区和推送前两次检查、授权边界、私有验证与附件摘要比对。
- 明确程序、Agent 和作者的职责。保留双语 Release 分类与顺序，将模板扩展到 Commit、PR 和报告。重排双语 README，提前展示首次使用和预期结果。
- 在双语 README 中逐项说明隐私优先、表达统一、结果可验证和按需执行。拆分 `writing-guide.md`，按需查阅 `readme-guide.md`、`pr-guide.md` 和 `release-guide.md`。撰写文案、创建对象和实际发布各有明确边界。

#### 📚 文档与维护

- 内部验收规范明确结论的有效范围。补充复核记录、提交说明字节、Release 刷新与不适用操作指南。新增跨阶段回归，包括旧证据失效、真实本地推送与模拟 GitHub 附件响应。
- 将隐私指南迁至 `references/privacy-review.md`，补充 `environment-review.md`。CI 增加 README 检查并编译全部脚本。新增合成凭证、临时仓库、脱敏输出和双语文档回归测试。
- 增加任务组合、公开操作必查项、文件与草稿隔离、无 Git 环境、摘要变化和检查失败的回归测试。测试还会阻止局部检查意外启动子进程或访问网络。

### 升级与版本选择

整体替换 Skill 目录。重新生成私有验收清单。提交说明使用 LF 和末尾换行。二进制专项记录通过 `--binary-reviews` 提供。验收附件时使用 `--refresh-assets`，提前准备已核实的 Tag。确认没有 Release 的暂存或转公开任务可用 `--no-release` 配合清单记录。默认报告根目录改为 `.`，`publication_ref_oids` 的键、文件位置和附件名称改用短标识。依赖原始名称的工具应迁移到对象 ID、摘要和标识。仅在私下定位文件时使用 `--local-paths`。文档检查器可独立运行。

选择 **v0.5.0** 是因为本次引入了成套新功能，并调整了报告接口。进入 **v1.0** 前，建议先验证不同类型项目的漏报与误报，确定命令行、报告字段及模板的兼容承诺和迁移规则。架构调整本身不能证明这些接口已经稳定。

### 验证

本地验证范围见下方共享记录。未创建本版本 Tag，完整比较链接待版本引用核实后补充。

<a id="v050-en"></a>

## English

This version puts privacy and editorial checks in one publishing playbook. Authors can review the candidate, the checks actually run and the decisions still open. Review integrations that consume report fields before upgrading.

### What's Changed

#### 🔒 Security

- Add `worktree_fingerprint` for candidate membership, bytes, modes and link targets. Recheck the worktree, index and HEAD. Reject stale audits after additions, replacements or deletions.
- Compare the actual ordinary commit tree, parent, identity policy and exact message bytes with the reviewed inputs. Support initial commits. Review merges and amends separately.
- Bind Release evidence to repository, Release ID, Tag object, commit, asset IDs and both SHA-256 values. Require a fresh online comparison. Changed assets and incomplete lookups stop acceptance.
- Bind format-specific reviews to scope, rules, path, size, digest and Git Blob where applicable. Keep an advisory per recorded decision. Uncovered history remains incomplete. Prevent one generic exception from clearing multiple assignments.
- Prioritize privacy, safety and authorization over verifiability, consistency and efficiency, in that order. Preserve redaction and required checks in every mode.
- Add `push_guard.py` to check one destination, full refs and reviewed object IDs. Reject mirrors and conflicting URLs. Pin sources, disable implicit Tags and recursive submodule pushes, repeat the preview, check the plan digest and evidence, then compare remote IDs after an atomic non-force push.
- Compare configured email, effective author and committer emails, and the emails actually recorded for authors, committers and taggers. Add `--before-tag`, `--new-commit` and `--new-tag`. Keep existing collaborators under the history policy.
- Inspect reachable commit subjects and bodies, selected annotated Tag messages, ref names and historical filenames alongside file contents. Apply path rules to each alias of a shared Blob. Pin scans to resolved object IDs and stop if refs move during review.
- Repeat `--draft FILE` to check the exact proposed text before creating a commit, Tag, PR, Release or public report. Record SHA-256 and recheck after edits or generated footers.
- Mask repository roots, file, branch, ref and asset names by default. Omit local file exception details from diagnostics. Review even masked reports before sharing because identifiers remain linkable.
- Stop on shallow history, undecodable required text, missing objects or unreadable drafts. Inspect non-text assets separately. Matching digests only establish byte identity.
- Limit each result to its reviewed inputs. When writing expands to a commit, push or public disclosure, add the required checks for that operation. Pause affected actions when authority, required evidence or risks remain unresolved. Recheck affected work when roles, paths, digests, index fingerprints, ref objects, identity policy, destination or remote state change.

#### ✨ Features

- Add `verify_plan.py` and a checklist guide. Generate evidence templates per action and verify digests, applicable files, index, refs, identities, push results and asset reports before or after execution. Human decisions and authorization still need trusted records.
- Add English and Chinese advice, scope-specific states and reproducible examples in both READMEs. Explicit private `--reviews` records bind to rules, locations and content. Retain advisories and reject stale records.
- Review agent, MCP, editor, virtual environment, notebook and development history files and common local endpoints. Distinguish shared settings from personal state.
- Add Markdown preflight output and a report template covering scope, evidence, blockers, warnings, advisories, omissions and next steps. JSON adds `status`, `counts`, message counts and draft digests.
- Add six README profiles, section applicability rules and a checker for required headings, order, relative links, language navigation, command blocks and version differences. English primary documents with Chinese translations are supported.
- The task decision table in `SKILL.md` maps actual operations to relevant sections, required checks and stopping points. `task_plan.py` combines guides while retaining requirements for each action. For example, `readme-write commit push` covers documentation, committing and pushing. The plan neither executes checks nor grants permission.
- Run `privacy_scan.py` outside Git. `--file` includes text, name, type and configuration directory rules. `--draft` checks the proposed text. Repeat or combine flags to get a SHA-256 per numbered input. Text, JSON, Markdown and `--strict` are supported. Missing, unreadable, symlinked or oversized inputs stop the check. Reports omit local paths by default.

#### 🐛 Fixes

- Check full decoded values in nested, duplicate, escaped and multiline JSON fields. Inspect common YAML scalars with spaces and multiline values. Flag complex cases for review. Separate contact, network and device columns in CSV and TSV and reduce loopback and example email false alarms.
- Exclude invisible comments, empty tags, separators, empty code blocks and common prompts from README step completion. Recheck the selected documentation profile at acceptance.
- Separate an out-of-scope Release, an existing Release with no assets and unavailable asset metadata. Require inventory evidence for public conversion and staging.
- Detect escaped private keys in JSON, keys and paths next to Chinese text, file URIs, JWTs, signed URLs, YAML blocks and personal data columns. Reduce false alarms from configuration references, redactions, CI expressions, concatenated labels and logging terminology.
- Distinguish skipped, inapplicable and incomplete checks from completed results. Isolate committed-only scans from unrelated local edits. Reject missing or malformed asset lists. Require an explicit empty list for no assets.
- Check README template remnants, installation and first-run steps, local anchors, translated examples and license mismatches. Support six profiles via `--profile` and use the AI Skill profile in CI.
- Detect provider-prefixed assignments, quoted JSON keys, common AI key patterns and literal fallbacks in environment lookups. Handle UTF-8 BOM, UTF-16 and BOM-marked UTF-32.
- Reduce false alarms on environment references, clear placeholders and empty sample configurations. Sample contents still undergo inspection. Files deleted from the working tree remain covered by index and history checks.
- Accept an explicit inline expected result or a dedicated subsection. Empty result headings no longer pass the README check.

#### 🔄 Changes

- Add exit code `3` and `incomplete` status to preflight and selected scans. Stop on all nonzero results. Distinguish program comparisons, human records, reused evidence, exclusions and missing or invalid items. Regenerate old reports. Review historical machine paths before disclosure and record the action, audience, report digest and redacted rationale.
- Batch Git object reads and reuse content across aliases while checking each path. Disable replacement objects. Guarded pushes require a passed history scan. Uninspected binaries, unsupported destinations and unavailable atomic updates stop the operation.
- Keep the `preflight.py` entry point and separate Git history, privacy, documentation and reporting modules. Retain both publication checks, authorization boundaries, private verification and asset integrity checks.
- Assign distinct responsibilities to scripts, agents and authors. Preserve bilingual Release categories and order. Extend templates to commits, PRs and reports. Move first use and expected results up in both READMEs.
- Document privacy first, consistent writing, verifiable results and work on demand in both READMEs. Split `writing-guide.md` into `readme-guide.md`, `pr-guide.md` and `release-guide.md`. Distinguish writing a draft, creating an object and publishing it.

#### 📚 Docs & Chores

- Define the scope and validity of every decision. Document binary reviews, exact commit messages, Release refreshes and exclusions. Add cross-stage regression coverage for stale evidence, real local pushes and simulated GitHub asset responses.
- Move the privacy guide to `references/privacy-review.md` and add `environment-review.md`. CI checks README structure and compiles all scripts. Add regression tests for synthetic credentials, temporary repositories, masked output and bilingual documentation.
- Add regression coverage for combined tasks, mandatory disclosure checks, file and draft isolation, Git-free execution, digest changes and incomplete checks. Tests also guard against unexpected subprocesses and network access during narrow checks.

### Upgrade and version choice

Replace the entire Skill folder. Regenerate private manifests. Use LF and a final newline for messages. Supply `--binary-reviews` for inspected binaries. Use `--refresh-assets` with an existing verified Tag. For staging or public conversion without Releases use `--no-release` with inventory evidence. The report root is now `.`. Keys of `publication_ref_oids`, file locations and asset names use short labels. Migrate integrations to object IDs, digests and labels. Use `--local-paths` only for private file triage. The documentation checker also runs independently.

**v0.5.0** introduces a coordinated set of features and changes the reporting interface. Before **v1.0**, evaluate false positives and misses across project types and define compatibility and migration commitments for the CLI, report fields and templates. An architectural change alone cannot establish that stability.

### Verification

See the shared local verification record below. The comparison link awaits verification of the release refs. No Tag has been created for this candidate.

### 验证记录 / Verification record

| 项目 / Check | 结果 / Result |
| --- | --- |
| Windows · Python 3.14.7 · 单元测试 / Unit tests | 89 项通过 / 89 passed |
| Skill 结构与双语 README / Skill structure and bilingual README | 通过 / Passed |
| 任务清单与局部检查 / Task plans and selected inputs | 17 种操作，覆盖组合任务与范围隔离 / 17 actions with composition and scope tests |
| 交互语料结构 / Interaction corpus structure | 15 个场景通过 / 15 cases passed |
| 临时克隆中的暂存区与提交草稿 / Index and draft in a temporary clone | 52 个文件，0 阻断，1 项工作区变更警告 / 52 files, 0 blockers, 1 worktree-change warning |
| 临时提交后严格预检 / Strict preflight after a temporary commit | 18 条提交说明，0 阻断，0 警告，34 条历史路径提示 / 18 commit messages, 0 blockers, 0 warnings, 34 historical path advisories |
| 本地裸仓库推送 / Local bare destination | 开启自动跟随 Tag 后只更新已审查主分支 / Only the reviewed main branch updated with automatic Tag following configured |
| 历史读取样本 / History sample | Windows，104 个小型 Blob，仅提交范围，单次 1.34 秒 / Windows, 104 small Blobs, committed-only, single run of 1.34 s |
| 隔离验收 / Isolated acceptance | 提交前后核对、全新克隆、临时 Skill 压缩包完整性通过 / Pre- and post-commit checks, fresh checkout and temporary Skill archive integrity passed |
| 真实模型评估、远端发布、附件上传 / Live model evals, remote publishing, asset upload | 未执行 / Not run |

---

# v0.4.5 — 公开更新前的私有暂存 / Private staging before public updates

[中文](#v045-zh) | [English](#v045-en)

<a id="v045-zh"></a>

## 中文

已公开的项目可以在独立私有仓库验证下一版本。验证通过后，技能会请你确认是否正式发布，正式仓库全程保持公开。

### 本次更新

#### ✨ 新增

- 指定一个获授权的私有暂存仓库，推送候选版本后比对远端提交 SHA，在全新克隆中运行适用检查，并核对已上传的发布附件摘要。
- 确认正式发布后，核验公开的 refs、Release 目标和附件是否与获批候选一致。如果候选提交或附件变化，重新执行受影响的检查并确认发布。暂存仓库默认保留供后续版本复用，删除需要明确授权。

#### 📚 文档与维护

- 中英文 README 分别提供首次公开仓库和私有验证后更新现有公开仓库的提示词。发布标准明确要求在私有暂存流程中验证全新克隆。

### 升级

替换已安装的完整 `github-project-publisher` 文件夹即可升级。本次更新涉及技能指令和文档。

### 验证

本地 33 项单元测试、技能格式检查和 15 个策略场景的语料校验通过。语料校验覆盖结构与场景类别。本轮只做本地验证。

<a id="v045-en"></a>

## English

Existing public projects can verify their next version in a separate private repository. After verification passes, the skill asks for approval to publish the update while the formal repository stays public throughout.

### What's Changed

#### ✨ Features

- Specify an authorized private staging repository. After pushing the candidate, compare the remote commit SHA, run applicable checks from a fresh clone, and verify the digests of any uploaded release assets.
- Once publication is approved, verify the public refs, Release target, and assets against the approved candidate. If the commit or assets change, rerun the affected checks and obtain approval again. The staging repository is retained for reuse by default. Deletion requires explicit authorization.

#### 📚 Docs & Chores

- Both READMEs provide separate prompts for first-time publication and for updating an existing public repository after private verification. The publication standards explicitly require fresh-clone verification for private staging.

### Upgrade

Replace the complete installed `github-project-publisher` folder. This update covers skill instructions and documentation.

### Verification

All 33 unit tests and the skill format check passed locally. The 15-case policy corpus passed its structure and coverage checks. Verification for this draft was local.

**完整变更 / Full Changelog**: [`v0.4.4...v0.4.5`](https://github.com/cicada478/github-project-publisher/compare/v0.4.4...v0.4.5)

---

# v0.4.4 — 分阶段审查与发布指南 / Staged review and publishing guidance

发布日期 / Release date: 2026-10-26
发布类型 / Release type: 稳定版 / Stable

[中文](#v044-zh) | [English](#v044-en)

<a id="v044-zh"></a>

## 中文

v0.4.4 将 Commit 前审查绑定到实际暂存内容，明确不同发布模式的执行边界，并完善双语文案、分类和 Commit 规范。

### 本次更新

#### 🐛 修复

- 新增 `--staged-only`，直接检查暂存 Blob，避免工作区已删除或修正的内容掩盖暂存区中的敏感信息。Commit 前记录 `index_fingerprint`，暂存路径、模式或内容变化后重新检查。
- Commit 与 Push 使用两道独立关卡：提交后对最终计划推送的 refs 及可达历史执行审查，并以 `publication_ref_oids` 绑定候选对象。准备阶段可复用完全相同 Blob 的内容扫描。

#### 🔄 变更

- 只做本地审计时，无需预先确定发布目标或可见性；目标相关检查记为待定。未决选择只暂停依赖答案的工作，继续独立且已授权的检查与准备。
- 新 Commit 在仓库规则允许时采用 `fix(scope): 🐛 description` 等格式，emoji 放在描述开头；保留 Conventional Commits 类型、破坏性标记和已有校验规则。

#### 📚 文档与维护

- README 说明模式分流、参考资料按需读取及适用边界，区分严格执行的检查与可按项目调整的文档组织和情境判断。
- 完善双语 README 互链、Release 同页语言跳转、固定默认 emoji 分类、Full Changelog 及贡献者核实规则；补充带理由和适用边界的发布案例。
- 新增 3 个策略对照场景，语料共 15 个；明确策略问答不等于自动触发、真实工具行为或产物质量验证。开发日志通过 `DEVLOG*.md` 保留本地。

### 升级与验证

替换已安装的完整 `github-project-publisher` 文件夹即可升级。本版本没有新增外部 Python 依赖；暂存区门禁使用 `--staged-only`，最终 Push 门禁继续使用 `--committed-only --ref <ref>`。

- 33 项回归测试已通过；后续发布文档修改另经 2 项文档测试检查。
- 15 个策略场景的结构与覆盖校验、Skill 快速校验通过；未运行真实模型 eval。
- 发布前审查覆盖实际暂存内容与最终发布 refs；路径启发式提示仍需结合用途判断，模式匹配不能证明不存在敏感信息。

<a id="v044-en"></a>

## English

v0.4.4 binds pre-Commit review to actual indexed content, clarifies execution boundaries across publishing modes, and improves bilingual writing, categories, and commit guidance.

### What's Changed

#### 🐛 Fixes

- Adds `--staged-only` to inspect indexed Blobs directly, preventing worktree edits or deletions from hiding sensitive indexed content. Records `index_fingerprint` before Commit and requires a recheck when indexed paths, modes, or content change.
- Uses separate Commit and Push gates: after committing, reviews the final planned refs and reachable history, binding candidates to `publication_ref_oids`. Preparation can reuse content scans for identical Blobs.

#### 🔄 Changes

- Local audits need no predetermined publication target or visibility; target-dependent checks remain pending. Unresolved choices pause only dependent work while independent, authorized checks and preparation continue.
- New commits use forms such as `fix(scope): 🐛 description` when repository policy allows. Emoji starts the description, preserving Conventional Commits types, breaking-change markers, and existing validation rules.

#### 📚 Docs & Chores

- Explains mode selection, references read when needed, and applicability boundaries in both READMEs, distinguishing strict checks from adaptable document organization and contextual decisions.
- Refines bilingual README links, same-page Release language navigation, fixed default emoji categories, Full Changelog links, and verified contributor attribution; adds publishing cases with reasons and boundaries.
- Adds three contrasting policy scenarios for a total of 15. Clarifies that policy answers do not validate automatic activation, actual tool behavior, or artifact quality. Keeps developer journals local through `DEVLOG*.md`.

### Upgrade and verification

Upgrade by replacing the complete installed `github-project-publisher` folder. No external Python dependencies were added. Use `--staged-only` for the index gate and continue using `--committed-only --ref <ref>` for the final Push gate.

- All 33 regression tests passed; subsequent release-document changes were checked with two documentation tests.
- Structure and coverage validation passed for 15 policy scenarios, and Skill quick validation passed. Live model evals were not run.
- Pre-publication review covers indexed content and final publication refs. Heuristic path findings still require contextual review; pattern matching cannot prove the absence of sensitive data.

**完整变更 / Full Changelog**: [`v0.4.3...v0.4.4`](https://github.com/cicada478/github-project-publisher/compare/v0.4.3...v0.4.4)

---

# v0.4.3 — 双语发布说明与分类模板 / Bilingual release notes and category template

发布日期 / Release date: 2026-10-06

发布类型 / Release type: 稳定版 / Stable

## 中文

v0.4.3 完善 Release 文案规范，为项目作者提供可直接复用的中英双语模板，让版本变化更容易阅读和追溯。

### 本次更新

#### 📚 文档与维护

- Release Notes 默认采用简体中文在前、英文在后的结构，两种语言保持事实、影响范围、迁移步骤及验证结果一致；用户可明确指定其他语言安排。
- 新增可裁剪的双语模板，以及“本次更新 / What's Changed”分组规范。分类标题使用适量 emoji，帮助读者快速定位新增、修复、文档、依赖等变化；安全与破坏性变更优先展示。
- 小版本可使用简短列表，省略无关章节；变更条目强调具体行为与用户影响，并按需附有效的 PR、贡献者和完整比较链接。
- 将撰写指南的读取时机覆盖到 Release Notes 的新建与修订，并补充 GitHub CLI Release 作为结构参考。

### 兼容性与升级

本次仅调整 Skill 指令、文档与模板，无脚本、依赖或配置格式变更。覆盖安装 `github-project-publisher` Skill 文件夹即可升级。

### 验证

- 27 项单元测试通过。
- 12 个行为场景的结构与覆盖校验通过；未运行真实模型 eval。
- Skill 快速校验器因本机缺少 PyYAML 未运行完成。

## English

v0.4.3 refines release-writing guidance with a reusable Chinese and English template that makes version changes easier to read and trace.

### What's Changed

#### 📚 Docs & Chores

- Release Notes default to Simplified Chinese followed by English, with equivalent facts, scope, migration steps, and verification results. Users can explicitly request a different language arrangement.
- Adds an adaptable bilingual template and category guidance for “本次更新 / What's Changed”. Restrained emoji headings help readers locate features, fixes, documentation, and dependencies; security and breaking changes take priority.
- Small releases can use short lists and omit irrelevant sections. Entries emphasize concrete behavior and user impact, with valid PR links, contributor credits, and a full comparison link where useful.
- Requires the writing guide when drafting or revising Release Notes and adds a GitHub CLI Release as a structural reference.

### Compatibility and upgrade

This release only changes Skill instructions, documentation, and templates. There are no script, dependency, or configuration-format changes. Upgrade by replacing the installed `github-project-publisher` skill folder.

### Verification

- All 27 unit tests passed.
- Structure and coverage validation passed for 12 behavior cases; live model evals were not run.
- The Skill quick validator could not complete because PyYAML is unavailable in the local Python environment.

**完整变更 / Full changelog:** [v0.4.2...v0.4.3](https://github.com/cicada478/github-project-publisher/compare/v0.4.2...v0.4.3)

---

# GitHub Project Publisher v0.4.2

发布日期 / Release date: `2026-10-05`

发布类型 / Release type: `稳定版 / Stable`

目标分支 / Target branch: `main`; 目标提交由附注标签 / Target commit pinned by annotated tag: `v0.4.2`.

## 中文 Release Notes

新增轻量的机器相关路径检查，帮助发现 Agent 写入的个人目录、数据目录以及 R/Python 安装路径。

- 工作树命中给出警告，候选历史文本命中给出提示；路径本身不构成敏感数据阻断项，不因此要求重写历史。
- 报告只给出位置和问题类型，不回显匹配路径。支持部分文档占位路径豁免，通用系统与容器路径不会一律告警。
- 补充审核指南和中英文说明；CI 预检明确限定到已提交的 HEAD 候选内容。
- 新增 4 项测试，覆盖路径识别、脱敏、误报排除及 R 文件的工作树与历史扫描。

兼容性：无新增依赖或配置要求。路径识别为启发式检查，UNC 网络路径、动态拼接路径及其他安装布局仍需上下文审查。严格模式仍将工作树警告视为失败，必要时审查测试样例等有意保留的路径。

## English Release Notes

Adds lightweight machine-local path checks for personal directories, data locations, and R/Python installations.

- Worktree matches produce warnings; candidate-history matches produce advisories. Paths alone are not sensitive-data blockers and do not justify rewriting history.
- Reports identify the location and category without echoing matched values. Some documentation placeholders are exempt, and conventional system/container paths are not categorically flagged.
- Updates the review guide and both READMEs; CI preflight explicitly scans committed HEAD content.
- Adds four tests covering detection, redaction, false-positive controls, and R worktree/history scanning.

Compatibility: no new dependencies or configuration. Detection is heuristic; UNC paths, assembled paths, and other layouts need contextual review. Strict mode still treats worktree warnings as failures; review intentional fixtures when applicable.

## 验证 / Verification

- 27 项单元测试 / 27 unit tests.
- 12 个行为场景的结构与覆盖校验；不运行真实模型 eval / Structure and coverage checks for 12 behavior cases; no live model eval.
- 不附加上传资产 / No uploaded release assets.

升级方式 / Upgrade: replace the installed `github-project-publisher` skill folder.

[完整变更 / Full changelog](https://github.com/cicada478/github-project-publisher/compare/v0.4.1...v0.4.2)

---

# GitHub Project Publisher v0.4.1

发布日期 / Release date: `2026-10-04`

发布类型 / Release type: `稳定版 / Stable`

目标分支 / Target branch: `main`; 目标提交由附注标签 / Target commit pinned by annotated tag: `v0.4.1`.

## 中文 Release Notes

v0.4.1 小幅改进 GitHub CLI 操作指导，保持个人项目上传流程轻量、独立可用。

- 仓库与 Release 状态查询使用明确的 JSON 字段；Release 创建和查询显式指定目标仓库，减少对当前工作目录的依赖。
- 需要澄清命令、输出或分页时，可参考官方 `gh` Skill 或本机命令帮助；不新增必装依赖，不自动安装或更新其他 Skill。
- 查询完整列表时提醒处理结果上限与 API 分页。现有发布范围、授权和验证要求保持不变。

兼容性：无脚本、配置或数据格式变更。覆盖安装 Skill 文件夹即可升级。

## English Release Notes

v0.4.1 refines GitHub CLI guidance while keeping personal project publication lightweight and self-contained.

- Query repository and Release state with explicit JSON fields, and target the repository explicitly when creating or viewing a Release.
- Consult the optional official `gh` skill or local command help when syntax, output, or pagination needs clarification. No new required dependency or automatic skill installation is introduced.
- Account for result limits and API pagination when complete lists are needed. Publication scope, authorization, and verification requirements remain unchanged.

Compatibility: no script, configuration, or data-format changes. Upgrade by replacing the installed skill folder.

## 验证 / Verification

- 23 项单元测试通过 / All 23 unit tests passed.
- 12 个行为 eval 场景的结构与覆盖校验通过；未运行真实模型 eval / The 12-case behavior corpus passed structure and coverage validation; live model evals were not run.
- 本版本不附加上传资产 / No uploaded release assets are included.

[完整变更 / Full changelog](https://github.com/cicada478/github-project-publisher/compare/v0.4.0...v0.4.1)

---

# GitHub Project Publisher v0.4.0

发布类型：`稳定版 / Stable`

发布日期：`2026-10-04`

版本：`v0.4.0`

目标分支：`main`

目标提交：由附注标签 `v0.4.0` 固定。

## Release 标题

```text
v0.4.0 — Adaptive GitHub publication workflow
```

## 中文 Release Notes

v0.4.0 将 Skill 从偏向单作者、高强度门禁的发布流程扩展为适用于普通项目和协作仓库的风险自适应 GitHub 发布助手。隐私检查仍然是硬门禁，但扫描范围、身份判断、证据复用和外部操作会根据实际候选内容与发布目标执行，减少无关检查和误阻断。

### 新增

- 最终推送门禁支持 `--committed-only --ref REF`，可精确限定将要发布的分支或标签；多个候选引用可重复传入 `--ref`。
- 新增显式的 `--history-identity-policy strict`，在确实需要单身份历史审查时保留严格模式。
- 新增候选引用 OID、历史去重数量和工作树扫描状态等机器可读元数据。
- 新增协作历史、精确引用、仅提交内容、大型无扩展名文本、扫描去重及旧秘密保留等测试覆盖。

### 变更

- 既有 Author、Committer、Tagger、Bot 和导入历史默认作为来源信息报告，不再因为不同于当前发布者而阻断普通协作仓库。
- 只读审计默认使用报告模式，无需 GitHub 登录；工作流创建的新提交和附注标签仍执行经过账户核验的身份策略。
- 大型无扩展名历史文本不再静默跳过；符号链接按链接本身检查，不跟随到仓库外部。
- 新建且最终准备公开的仓库继续使用 Private-first 和最终公开确认；既有仓库保留原有可见性与协作流程。
- 默认 Skill 提示改为只读审计，不再隐含授权创建仓库或上传内容。
- 工作树中与候选历史完全相同的已跟踪 Blob 只扫描一次；已修改文件仍同时检查工作树内容与旧候选历史。
- 检查证据绑定候选 ref OID、身份策略、相关配置、资产、目标和远端状态；输入未改变时可以安全复用。
- 身份、交互、敏感数据和发布规则收敛到各自的权威参考文件，减少上下文冗余和规则漂移。

### 兼容性说明

- 没有破坏性配置、命令行或数据格式变更；原有默认调用方式继续有效。
- 普通协作历史不再因作者身份不同而失败。需要原有单身份约束的工作流应显式启用严格历史身份策略。
- 二进制、图片、压缩包、加密内容、专有格式和跨变量拼接的秘密仍需人工或领域工具复核。

### 验证

- 23 项 Python 标准库单元测试通过。
- 12 个行为 eval 场景的结构与覆盖校验通过。
- Skill 元数据、UI 配置、本地 Markdown 链接和 `git diff --check` 通过。
- 最终提交引用执行敏感信息与 GitHub noreply 身份门禁，结果为 0 个 blocker。
- 本版本不上传用户提供的 Release 资产；SHA-256 资产门禁记录为不适用。

### 安装或升级

将 `github-project-publisher` 目录复制到项目级或用户级 `.codex\skills` 目录，覆盖旧版本后重新打开任务或重启 Codex。

---

## English Release Notes

v0.4.0 expands the Skill from a strict, single-author-oriented gate into a risk-adaptive GitHub publication assistant for routine projects and collaborative repositories. Privacy checks remain hard gates, while scan scope, identity handling, evidence reuse, and external operations now follow the actual publication candidate and destination.

### Added

- A final `--committed-only --ref REF` gate that scopes publication checks to the exact branches or tags being pushed, with repeatable `--ref` arguments for multiple candidates.
- An explicit `--history-identity-policy strict` mode for workflows that genuinely require single-identity history review.
- Machine-readable candidate ref OIDs, history deduplication counts, and worktree-scan state.
- Test coverage for collaborative history, exact ref scoping, committed-only publication, large extensionless text, scan deduplication, and retained historical secrets.

### Changed

- Existing Authors, Committers, Taggers, bots, and imported history are provenance by default instead of failures merely because they differ from the current publisher.
- Read-only audits default to report-only identity handling without GitHub authentication; workflow-created commits and annotated tags still use account-verified identity gates.
- Large extensionless historical text is no longer silently skipped, and symbolic links are inspected without following targets outside the repository.
- Private-first remains required for newly created destinations whose final state is public, while existing repositories retain their visibility and collaboration workflow.
- The default Skill prompt is audit-only and no longer implies authorization to create a repository or upload content.
- Tracked worktree content identical to a candidate-history Blob is scanned once; modified files still cause both worktree content and prior candidate history to be checked.
- Evidence is tied to candidate ref OIDs, identity policy, relevant configuration, assets, destination, and remote state, allowing safe reuse while inputs remain unchanged.
- Identity, interaction, sensitive-data, and publication rules now live in focused authoritative references, reducing context duplication and policy drift.

### Compatibility

- There are no breaking configuration, command-line, or data-format changes; existing default invocations remain valid.
- Collaborative history no longer fails solely because contributors use different identities. Workflows that require the previous single-identity constraint should explicitly enable strict history identity review.
- Binaries, images, archives, encrypted content, proprietary formats, and secrets assembled across variables still require manual or domain-specific review.

### Verification

- All 23 Python standard-library unit tests pass.
- The 12-case behavior eval corpus passes structure and coverage validation.
- Skill metadata, UI configuration, local Markdown links, and `git diff --check` pass.
- The final committed ref passes sensitive-data and GitHub noreply identity gates with zero blockers.
- This release has no user-supplied Release assets; the SHA-256 asset gate is recorded as not applicable.

### Install or upgrade

Copy the `github-project-publisher` directory into a project- or user-scoped `.codex\skills` directory, replacing the previous version, then reopen the task or restart Codex.

---

# GitHub Project Publisher v0.3.1

发布类型：`稳定版 / Stable`

发布日期：`2026-10-02`

版本：`v0.3.1`

目标分支：`main`

目标提交：由附注标签 `v0.3.1` 固定。

## Release 标题

```text
v0.3.1 — Verifiable privacy and interaction gates
```

## 中文 Release Notes

v0.3.1 将原有“规范驱动”的发布流程补强为可自动验证的安全门禁：敏感信息检查现在覆盖可达 Git 历史，noreply 身份必须属于当前 GitHub 账户，结构化选项卡同时受语义条件和宿主运行能力约束，并新增行为 eval 与持续集成。本补丁版同时修复 GitHub Actions 标签事件中轻量标签引用被误判为 Tagger 元数据损坏的问题。

### 新增

- 自动枚举并扫描全部可达 Git 历史文本 Blob。即使敏感值已经从当前工作树删除，只要仍存在于可达历史中，就会阻止提交和发布。
- 通过 `gh api user` 核验 GitHub ID 型 noreply 地址的账户归属；仅满足地址格式但属于其他账户的身份不再通过。
- 为无网络 CI 增加可信账户参数 `--expected-github-id` 与 `--expected-github-login`，并支持通过 `--gh` 指定 GitHub CLI 路径。
- 新增 10 个 Skill 行为 eval 场景，覆盖直接与隐式触发、负向触发、不完整输入、结构化选项、二元确认、自由文本、宿主权限、自动检查和阻断行为。
- 新增结构化 eval 结果 Schema 和可选的 `codex exec` 只读行为测试执行器。
- 新增 GitHub Actions：普通 push/PR 执行确定性测试和语料校验；手动工作流可在显式启用并配置凭证后运行真实 Codex 行为 eval。
- 新增 Skill 元数据、UI 配置和 Markdown 相对链接测试。

### 变更

- 选项卡规则改为双重门禁：只有存在尚未解决的实质决策时才满足语义门禁；只有当前回合真实提供 `request_user_input` 或等价工具时才满足运行时门禁。
- 当 `request_user_input` 可用且决策条件满足时，Skill 必须调用该工具，不得用 Markdown 模拟卡片；工具不可用时必须停在变更边界，且不得声称 Skill 能自行开启 Plan 模式。
- Git 身份策略允许用户在结构化决策后选择个人邮箱，但会警告其永久暴露在公开 Git 元数据中；未获批准的其他身份仍然阻断。
- 预检增加历史 Blob 数量、已扫描历史文本数量和 GitHub 账户验证状态等机器可读元数据。
- `.tmp`、本地行为 eval 输出及其他测试残留被排除在发布集合之外。
- README 中英文版补充运行模式、选项卡条件、历史扫描、账户核验、行为 eval 和 CI 使用说明。

### 安全性

- 删除当前文件不再被视为清除历史泄露；可达历史中的高置信敏感模式会以完全脱敏的位置报告阻断发布。
- 任一历史对象无法枚举、读取或完成必要扫描时，流程按检查失败处理并阻断发布。
- noreply 验证从“格式正确”提升为“格式正确且与已认证账户 ID/登录名一致”。

### 兼容性说明

- 默认 noreply 策略现在会阻断属于其他 GitHub 账户的 noreply Author、Committer 或附注 Tag Tagger；这是更严格的身份归属检查。
- 个人邮箱模式仍只允许明确选择的仓库级邮箱，以及属于已核验账户的 noreply 地址。
- 历史扫描会增加大型仓库的预检时间；二进制、图片、压缩包、加密内容和专有格式仍需领域工具或人工复核。
- 选项卡是否可显示仍取决于 Codex 宿主、当前模式、版本和账户能力；Skill 只能在工具可用时调用，不能自行注入界面控件。
- GitHub Actions 标签事件可能把当前标签检出为无 Tagger 的轻量引用；预检现在正确跳过其 Tagger 检查，同时继续严格检查真正的附注标签。

### 验证

- 16 项 Python 标准库单元测试通过。
- 10 个行为 eval 场景的结构与覆盖校验通过。
- Skill 元数据、UI 配置与本地 Markdown 相对链接检查通过。
- `git diff --check` 通过。
- 干净临时仓库严格预检通过：0 个 blocker、0 个 warning。
- 当前仓库的可达提交 Author/Committer、附注 Tag Tagger 与 GitHub 认证账户归属检查通过。
- 本版本不上传用户提供的 Release 资产；SHA-256 资产门禁记录为不适用。

### 安装或升级

将 `github-project-publisher` 目录复制到项目级或用户级 `.codex\skills` 目录，覆盖旧版本后重新打开任务或重启 Codex。

```text
$github-project-publisher 检查当前项目，完善 README 和 Release 文案，并准备发布到 GitHub。
```

---

## English Release Notes

v0.3.1 turns the existing policy-driven publication workflow into a more verifiable safety gate. Sensitive-data review now covers reachable Git history, noreply identities must belong to the current GitHub account, structured choices are constrained by both decision semantics and runtime capability, and the project now includes behavioral evals and continuous integration. This patch also fixes a false malformed-Tagger finding when GitHub Actions exposes a tag-event checkout as a lightweight tag ref.

### Added

- Automatic enumeration and scanning of every reachable historical text blob. A sensitive value removed from the working tree still blocks publication while it remains in reachable history.
- GitHub account ownership verification for ID-based noreply addresses through `gh api user`; a syntactically valid address owned by another account no longer passes.
- Trusted CI parameters `--expected-github-id` and `--expected-github-login`, plus `--gh` for an explicit GitHub CLI path.
- Ten behavioral eval cases covering direct and implicit activation, negative activation, incomplete input, structured choices, binary confirmation, free-form input, host permission, automatic checks, and blocker behavior.
- A structured eval result schema and an optional read-only `codex exec` behavior runner.
- GitHub Actions for deterministic push/PR checks, with opt-in authenticated live Codex evals available through manual dispatch.
- Tests for Skill metadata, UI configuration, and local Markdown links.

### Changed

- Option cards now use two gates: an unresolved consequential choice must pass the semantic gate, and `request_user_input` or an equivalent tool must actually be available for the runtime gate.
- When structured input is available and the decision test passes, the Skill must call it instead of imitating a card in Markdown. When unavailable, the workflow stops before mutation and does not claim that the Skill can enable Plan mode.
- Git identity may use a personal email only after a structured choice and durable-public-metadata warning; other unapproved identities remain blockers.
- Machine-readable preflight metadata now records historical blob coverage and GitHub account verification state.
- Temporary files, local eval artifacts, and test residue are excluded from the publication set.
- Both READMEs now document runtime interaction constraints, history scanning, account verification, behavior evals, and CI.

### Security

- Removing a value from the current file no longer counts as remediating historical exposure; high-confidence matches in reachable history block publication with fully redacted location-only reporting.
- Failure to enumerate, read, or complete required scanning of a historical object blocks publication.
- Noreply verification now requires both valid syntax and an account ID/login match.

### Compatibility

- The default noreply policy now blocks Author, Committer, or annotated Tag tagger identities owned by another GitHub account, even when their noreply syntax is valid.
- Personal-email mode permits only the explicitly selected repository-local address and the verified account's noreply identity.
- Historical scanning can increase preflight time for large repositories. Binaries, images, archives, encrypted content, and proprietary formats still require manual or domain-specific review.
- Card rendering remains dependent on the Codex host, current mode, version, and account capabilities. The Skill can call an available tool but cannot inject unavailable UI controls.
- GitHub Actions may expose the current tag-event ref as a lightweight tag without Tagger metadata. Preflight now skips Tagger validation for that ref while continuing to validate genuine annotated tags strictly.

### Verification

- All 16 Python standard-library unit tests pass.
- The ten-case behavior eval corpus passes structure and coverage validation.
- Skill metadata, UI configuration, and local Markdown link checks pass.
- `git diff --check` passes.
- Strict preflight passes in a clean temporary repository with zero blockers and zero warnings.
- Reachable commit Author/Committer identities, annotated Tag taggers, and GitHub account ownership checks pass.
- This release has no user-supplied Release assets; the SHA-256 asset gate is recorded as not applicable.

### Install or upgrade

Copy the `github-project-publisher` directory into a project- or user-scoped `.codex\skills` directory, replacing the previous version, then reopen the task or restart Codex.

```text
$github-project-publisher Audit this project, draft the README and Release text, and prepare it for GitHub publication.
```
