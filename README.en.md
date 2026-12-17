# GitHub Project Publisher

[简体中文](README.md) · English

A GitHub publishing playbook for Codex. It checks for privacy risks before commits and pushes and gives READMEs, commits, pull requests and releases a consistent structure.

## ✨ Overview

**Even experienced engineers consult a playbook for a complicated release.** You remove a home directory from the code, then quote the original path in the commit message. Or you replace a key in the working tree while the index still contains the old file.

A capable model can interpret project context. Written procedures still matter because every release has its own inputs, checkpoints and stopping conditions. A comprehensive manual should let the reader go straight to the relevant section.

### Four design principles

1. **Privacy first.** Before anything leaves the machine, identify what will be disclosed, what has been checked and which risks remain. The author controls publication scope and identity disclosure.
2. **Consistent writing.** Give READMEs, commits, PRs, releases and reports predictable structures. Use stable section names and order, choose content by project type and omit irrelevant sections.
3. **Verifiable results.** Support important claims with files, Git objects, actual test results or remote records. Distinguish verified, unverified and inapplicable items.
4. **Work on demand.** Consult the relevant sections, run required checks and reuse valid results for unchanged inputs. Narrow tasks can skip unrelated work while retaining every applicable privacy, safety and authorization check.

This source tree targets **v0.5.0**. See the [bilingual version notes](RELEASE_NOTES.md#v050-en) and [published downloads](https://github.com/cicada478/github-project-publisher/releases).

When goals conflict, **privacy, safety and authorization come first**, followed by verifiable results, consistent expression and on-demand execution.

## 📸 Demo

**Publication blocked.** A scan of a fictional two-line configuration returned one blocker and one warning. This excerpt omits digests.

| Location | Risk | First action |
| --- | --- | --- |
| Line 1 · Blocker | Possible hardcoded credential | Move it to secure configuration and check exposure. |
| Line 2 · Warning | Possible machine-specific path | Check personal directory exposure and prefer a project-relative path. |

Run `python evals/demo_review.py en` from the source root. Exit 1 indicates the expected block. Only the temporary file was checked. The index and history remain unverified.

## 🚀 Quick start

### Prerequisites

Use Codex with local Skill support, Git and Python 3.10 or later. The scripts use the Python standard library. Online identity checks, repository operations and Release asset verification also need appropriate permissions and an authenticated GitHub CLI.

### Installation

Copy the complete `github-project-publisher/` directory from the source or release package into `~/.codex/skills/` or the project skill directory configured by your host. Check that `SKILL.md` is directly inside the copied directory and reopen the task. Back up customizations before replacing the entire folder during upgrades.

### First run

Open the target project and ask Codex to run a read-only review.

```text
$github-project-publisher Audit privacy and README structure in this project. Report findings without changing files or uploading anything.
```

### Expected result

The report lists scope, blockers, warnings, advisories, unverified items and next steps. If a suspected key remains staged after the working copy was cleaned, expect a blocked commit with a rule and a masked location. A read-only review neither creates a repository nor pushes changes.

## 📖 Usage

| Goal | Prompt after `$github-project-publisher` |
| --- | --- |
| Audit | Inspect the upload candidate and its history. Report risks without changing files. |
| Prepare locally | Use the CLI template for bilingual READMEs. Apply safe fixes without committing or uploading. |
| First public upload | Create OWNER/REPO privately, upload and verify it, then ask before making it public. |
| Update a public project | Verify the update in the designated private staging repository and wait for my approval before publishing. |
| Release | Verify the version range, prepare bilingual notes, inspect assets, publish as authorized and compare remote digests. |

### Responsibilities

| Role | Responsibility |
| --- | --- |
| Python | Read actual index entries, Git objects and drafts. Match sensitive patterns and verify document structure, fingerprints and asset digests. |
| AI agent | Assess shared configuration, inspect logs and binaries, verify documentation claims, explain false positives and record omitted checks. |
| Project author | Decide disclosure, identity, licensing and destructive history changes. Routine steps within existing authorization need no repeated approval. |

### Two publication checks

1. **Before committing**, inspect the index and complete proposed message. Record `index_fingerprint` and rerun if the index changes.
2. **Before pushing**, check the actual objects, reachable history, commit messages and selected annotated Tag bodies for every intended ref. Record `publication_ref_oids`. A new commit requires a new check. Unrelated local branches and stashes are out of scope by default.

Check final PR and Release text and any public reports before sending. Verify a fresh clone before making a new repository public and when using private staging. Compare remote objects after pushing. Inspect asset contents before upload and verify digests afterward. See the [publishing runbook](github-project-publisher/references/publishing-runbook.md).

### Choosing the checks

The agent maps the request and actual operations to the [task decision table](github-project-publisher/SKILL.md#task-decision-table). A README structure review covers headings, links and bilingual consistency. A rewrite also requires checking claims and scanning final files. A subsequent commit and push add identity, index, message, history and remote verification.

Run these examples from the repository root. Substitute your own draft path. The commands check a file, check proposed public text and list the requirements for a combined task, respectively.

```sh
python github-project-publisher/scripts/privacy_scan.py --file README.md
python github-project-publisher/scripts/privacy_scan.py --draft ../message.txt
python github-project-publisher/scripts/task_plan.py readme-write commit push
```

The first two commands read only selected text and require neither Git nor a GitHub login. `--file` includes name, type and configuration directory checks. `--draft` checks only the proposed text. Repeat either flag as needed. The third command produces a checklist only. Verify execution separately.

A file check covers only its selected inputs. Confirm the index fingerprint before committing and the exact refs and destination before pushing. Recheck affected work after files, drafts, configuration or remote state change. Pause dependent operations when a required check is missing, failed or no longer verifiable.

### Final verification

The [evidence checklist](github-project-publisher/references/verification.md) separates prerequisites from results. `verify_plan.py` checks for missing records, changed digests and relevant inputs. Confirm authorization, rights and human decisions separately. Compare configured, effective and recorded identities. Use `push_guard.py` to preview, push pinned object IDs and verify remote results. Incomplete history checks stop the push.

Verification recomputes the candidate file set and worktree fingerprint. For ordinary commits it checks the actual tree, parent, identity and exact message. Reports separate program comparisons, human records, reused evidence and inapplicable items. Checklist completion alone grants no permission. [Review historical paths](github-project-publisher/references/verification.md#historical-path-review) for the intended audience.

For images and other binary files in history, [inspect the actual content and metadata](github-project-publisher/references/privacy-review.md#binary-evidence). Match the digest, Git object and scope, then rerun preflight with `--binary-reviews FILE`. Unreviewed files keep publication on hold.

### Standalone scripts

Run from this repository's root. Replace `.` with the target repository root as needed. The last two commands assume an existing message draft and an intended branch respectively.

```sh
python github-project-publisher/scripts/preflight.py . --format markdown
python github-project-publisher/scripts/documentation_check.py . --profile ai-skill
python github-project-publisher/scripts/preflight.py . --staged-only --identity-policy noreply --draft ../commit.txt
python github-project-publisher/scripts/preflight.py . --committed-only --ref refs/heads/main
```

## ⚙️ Configuration

| Option | Purpose |
| --- | --- |
| `--lang zh/en`, `--reviews FILE` | Choose report language or explicitly supply [private finding reviews](github-project-publisher/references/privacy-review.md#triage-without-disclosing-data) outside the repository. |
| `--profile` | Check project-specific details such as CLI exit codes or Skill permissions. |
| `--format text/json/markdown` | Text is the preflight default. Use JSON for integrations or Markdown for a report that needs contextual review. |
| `--draft FILE`, `--ref REF` | Repeat for multiple public drafts or intended refs. The default ref is HEAD. |
| `--local-paths` | Show relative locations for private triage. By default files, branches and refs use short labels and the root is `.`. |
| `--strict` | Fail preflight on warnings too. Blockers return 1, execution errors 2, and incomplete required scans 3. Exit 0 may still require review. |
| `--identity-policy` | Defaults to `report`. Choose `noreply` or `configured` for new commits under the [identity policy](github-project-publisher/references/identity-policy.md). Existing contributor identities are preserved by default. |
| `--non-runnable` | Documentation checker only. Allow reference material to omit Quick start. |

## 📁 Project structure

- [SKILL.md](github-project-publisher/SKILL.md) defines when to review, stop or seek authorization.
- [Privacy rules](github-project-publisher/references/privacy-review.md) and the [environment checklist](github-project-publisher/references/environment-review.md) cover credentials, personal data, agents, MCP and development tools.
- [Six README templates](github-project-publisher/templates/readme) cover general projects, CLIs, libraries, applications, AI Skills and research. Consult the [README guide](github-project-publisher/references/readme-guide.md), [PR guide](github-project-publisher/references/pr-guide.md) or [Release guide](github-project-publisher/references/release-guide.md) as needed.
- [Commit](github-project-publisher/templates/commit.md), [PR](github-project-publisher/templates/pull-request.md), [bilingual Release](github-project-publisher/templates/release.md) and [audit report](github-project-publisher/templates/audit-report.md) templates cover the rest of the workflow.
- [Scripts](github-project-publisher/scripts) run checks. [Tests](github-project-publisher/tests) reproduce cases with synthetic data and temporary repositories.

## 🛠️ Development and testing

```sh
python -m unittest discover -s github-project-publisher/tests -v
python evals/run_skill_evals.py
```

The second command checks structure and coverage for 15 interaction scenarios. Live model evaluations require a separate opt-in. See the [evaluation guide](evals/README.md). CI runs documentation checks and tests. Post-push CI cannot replace local pre-upload checks.

List every local file when verifying uploaded assets. Omit file arguments when there are no assets and expect `not-applicable`.

```sh
python github-project-publisher/scripts/release_integrity.py OWNER/REPO TAG dist/asset.zip
```

Asset acceptance requires an existing Tag. Use `verify_plan.py --refresh-assets` to compare the current Release, target commit, attachment set and digests online. Only use `--no-release` after recording an empty Release inventory for staging or public conversion. A failed lookup cannot establish absence.

## ⚠️ Limitations

- Run the checks explicitly. The Skill installs no Git hooks. Pattern matching can miss sensitive content or flag safe material. Revoke or rotate exposed credentials before deciding how to repair history. Report issues privately under the [security policy](SECURITY.md).
- Each text file, Blob and draft has a 25 MiB scan limit. Oversized text, undecodable required text and incomplete shallow history block the check. Images, databases, archives, encrypted data and submodules need separate inspection.
- Report labels and object digests can be correlated with original content. Review reports before sharing and keep local diagnostics private.
- The documentation checker examines default Markdown sections, common relative links, reciprocal language links, command blocks and versions. Existing project conventions take precedence. Verify that commands work and translations carry the same meaning.

## 📄 License

This project uses the [MIT License](LICENSE). Each target repository's rights holder chooses its license.
