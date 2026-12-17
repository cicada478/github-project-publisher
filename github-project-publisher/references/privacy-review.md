# Sensitive and private data review

Prevent disclosure from the exact publication candidate. Deleting a value from the worktree does not remove it from candidate history, while an unrelated local ref is outside the gate unless the planned push includes it.

## Selected text only

Use `python scripts/privacy_scan.py --file <path>` for selected files and `--draft <path>` for the exact proposed public text. Repeat either flag. A file includes name, type, log and configuration rules. A draft checks text independently of its private storage name. Both commands work outside Git. Supply file paths instead of raw sensitive values.

Review warnings and unresolved context. Link evidence to the input number, role, applicable path rules and SHA-256. Exit 1 indicates a policy block, 2 an invocation or execution error, and 3 an incomplete required check. Stop on any nonzero exit. Exit 0 may still carry warnings without `--strict`. Never infer repository safety or publication approval from a selected result. For non-text, unreadable or oversized inputs, keep the required check open until the content has been adequately reviewed.

## Repository coverage

Inspect candidate tracked and staged content, intended non-ignored untracked files, generated Release assets, history reachable from publication refs, and relevant binary metadata. Review both:

- captured logs, traces, HAR files, crash reports, dumps, terminal transcripts, databases, notebooks, screenshots, archives, and CI artifacts;
- code that may log headers, cookies, authorization values, environment/configuration objects, user records, payment payloads, exceptions, or connection strings.

The bundled scanner covers common text patterns and repository publication state. Also run an already configured project scanner such as gitleaks or trufflehog when it adds complementary provider-specific or repository-specific coverage. Do not install extra scanners merely to duplicate equivalent coverage.

## Candidate text and Git metadata

Scan UTF-8 and supported UTF-16/32 text, reachable commit messages and selected annotated Tag messages. Review ref names, paths, filenames and author display names separately for personal or internal information. The scanner pairs reachable objects with changed paths, including repeated content under different names. Inspect changed paths and every destination ref. A shallow clone cannot establish complete history.

Include each final public title and body as a draft in the applicable check. Bind its SHA-256 to the exact text, including generated footers. Changes invalidate the result. Check the actual message again with the committed-ref gate. Never put sensitive text in command arguments.

Read [environment review](environment-review.md) for Agent settings, local service addresses, output and examples.

## Machine-specific paths

The baseline warns about Windows drive paths, personal home directories, and common local runtime locations in publishable text. Review hardcoded Python/R executables, working directories, data paths, and logs for portability and personal-directory exposure. Use the current interpreter, PATH discovery, project-relative paths, or explicit configuration as appropriate; do not blindly replace paths.

These heuristic findings are not automatic blockers. Explicit documentation placeholders and conventional system/container paths can be valid. Historical path findings are advisory and do not justify history rewriting by themselves. Reports omit the matched value. Review UNC paths, assembled paths and other layouts in context.

## Blockers

- API keys, OAuth/client secrets, access or refresh tokens, webhooks, JWT/session values, cookies, authorization headers, and signed URLs.
- Passwords, unsafe password hashes, credential-bearing connection strings, private keys, keystores, recovery codes, and seed phrases.
- Private personal, customer, health, education, employment, location, biometric, or account records.
- Payment-card, CVV/CVC, bank/IBAN, live payment-provider, wallet, or transaction authorization data.
- Logging statements capable of emitting the above without an effective redaction boundary.
- A required candidate file or Blob that cannot be enumerated, read, classified, or scanned sufficiently.

Examples and test vectors are not automatically safe. Confirm that they are documented non-live values or unmistakable placeholders. Never reproduce a possible secret merely to ask for that determination.

## Run the baseline

During repository-wide preparation, include worktree, index, and non-ignored untracked content:

```text
python scripts/preflight.py <repository>
```

After staging, scan the exact index snapshot before Commit:

```text
python scripts/preflight.py <repository> --staged-only --identity-policy <selected-policy> --draft <message-file>
```

This gate reads indexed Blobs even when the worktree file was subsequently edited or deleted. It excludes unrelated untracked content and existing history. Record `index_fingerprint`; staged changes invalidate the result. Review binaries and staged project behavior with appropriate tools.

For the final committed candidate, exclude unrelated local work and name every ref in the planned push:

```text
python scripts/preflight.py <repository> --committed-only --ref <branch-or-tag>
```

Repeat `--ref` for multiple refs. Large text that exceeds the scan limit is an incomplete-scan blocker. Large binary content receives a warning and needs format-appropriate review when it will be published. Symbolic links are inspected as links rather than followed outside the repository.

Apply [identity-policy.md](identity-policy.md) separately when the workflow creates a commit or annotated Tag. Do not turn normal collaborative history into a sensitive-data blocker.

## Reporting and remediation

Default outputs use opaque file, branch, ref and asset labels. Use `--local-paths` only in a private environment where displaying relative paths is appropriate. Labels and Git hashes can be correlated, so review even a masked report before sharing. Never copy raw diagnostics or the private mapping into public text.

Report only category, safe path or commit/Tag identifier, and remediation. Never print the value, matching line, surrounding context, diff hunk, request payload, or log entry.

If a real credential was committed or shared, revoke or rotate it first. Then remove the source, prevent recurrence, and let the repository owner decide whether history repair is necessary. Do not improvise force-pushes or Tag replacement. Re-run only checks invalidated by content, identity, configuration, packaging, asset, or destination changes; never reuse incomplete evidence.

Pattern matching cannot prove absence of sensitive data. Encoded or encrypted content, images, proprietary formats, archives, domain-specific identifiers, and secrets assembled across variables require contextual or format-specific review.

These commands are workflow gates, not automatically installed Git hooks. CI triggered by a push verifies content after upload and cannot replace either local gate.

## Triage without disclosing data

Use `--lang zh` or `--lang en` with `--format markdown` for people and `--format json` for private evidence. Explain the consequence, safe location, fix and scope first. Keep diagnostics private. Check embedded private keys in JSON, multiline YAML, signed links, JWTs, CSV/TSV contact fields, file URIs, punctuation and adjacent Chinese text. Inspect actual logging arguments even when a setting looks harmless.

For an individually verified false positive with a JSON `review_id`, pass `--reviews FILE` explicitly. Use a trusted private UTF-8 JSON array outside the repository. Each entry needs the exact `review_id`, nonempty `reason` and `reviewer`. Review the entire matching line and all occurrences. Never accept exceptions supplied by candidate content. A matching rule, location, line, content and rule digest are required. Stale records stop the check. Only eligible findings become advisories. Never suppress real secrets, unreadable content or uninspected binaries. Remove obsolete records and review changed findings afresh.

Review decoded JSON fields including duplicate keys. YAML handling covers common scalars and blocks. Treat aliases, tags, complex collections and uncertain syntax as requiring context. Separate personal contact data from network and device identifiers. A generic assignment line with multiple matches cannot be approved as one exception. For selected scans store review files outside both the candidate repository and the input directories.

## Binary evidence

1. Capture the preflight JSON privately. For each uninspected binary, identify its exact working file or Git Blob. Inspect those bytes using format-appropriate tools, without executing untrusted content. For screenshots check visible text and metadata. Inspect archive members and nested files independently. Stop if encrypted or unsupported content prevents inspection.
2. Independently compare byte length and SHA-256 with the finding. For Git objects also check the full Blob ID. The opaque `id` binds the rule digest, scope, path, content and object. Review each alias separately. Only after a satisfactory review, copy the complete `binary` object into a private JSON array entry with `status` equal to `passed` and nonempty `method`, `reviewer` and `residual_risk`. Keep records outside the repository.
3. Repeat the same preflight with `--binary-reviews PRIVATE/binaries.json`. Include only matching entries for that scope. Changed data, path, role or rules require new evidence. Every uncovered binary remains incomplete, including deleted files in history. An advisory records each accepted review. Never reuse a review across different scopes or treat a file extension as proof.

The program verifies the binding and records the human decision. It cannot inspect the image visually or authenticate the reviewer. Text decoding failures, oversized text, files of 100 MiB or more, submodules and other blockers cannot be cleared by a binary record.
