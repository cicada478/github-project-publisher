# Final evidence checklist

Keep trusted evidence outside the candidate in a private directory. Write UTF-8 JSON, with no credentials or raw logs. Generate an after template once. Fill the relevant entries before each action, verify them, then add the result and run the after check. For combined work, finish dependent actions in order. Use separate manifests for different destinations or repeated operations.

```sh
python scripts/verify_plan.py push --template > PRIVATE/checks.json
python scripts/verify_plan.py push --phase before --repository REPO --evidence PRIVATE/checks.json
python scripts/verify_plan.py push --phase after --repository REPO --evidence PRIVATE/checks.json
```

Replace `push` with the applicable action or actions from `task_plan.py`. Never redirect a template over completed records. Each entry requires `status` of `passed` or `reused`, the evidence file `path` relative to the manifest, and `sha256` of its exact bytes. For example, calculate the digest privately with `python -c "import hashlib,pathlib,sys; print(hashlib.sha256(pathlib.Path(sys.argv[1]).read_bytes()).hexdigest())" FILE`. Use only checks whose scope and inputs remain valid.

| Check | Required file and additional fields |
| --- | --- |
| file-privacy, draft-privacy | JSON from the selected scan. List original file paths in `inputs` in the same order within each role. Paths are relative to the manifest. |
| identity, staged-diff-and-index | Use the staged-only report with the selected identity policy and one exact message draft. Inspect the diff separately. |
| committed-refs-and-history, worktree-index-and-history | Preflight JSON and `refs` array with exact source names used during scanning. Use full branch or Tag names for pushes. Recheck changed worktrees. |
| created-commit, created-tag (annotated) | Post-creation preflight JSON per identity policy. Set `ref` to the object to verify. Record lightweight Tag target comparison separately. |
| push-preview, remote-ref-match | JSON from the preview and verified apply respectively. Use the same preview digest. For staging also fill the push entries for the private destination. |
| remote-asset-digests | JSON from `release_integrity.py --format json`. Provide `repository`, `tag`, expected full `commit` and `inputs` (paths to every local attachment). See the scope rules below. |
| readme-structure | Save the check output and select `profile` and Boolean `runnable`. The verifier reruns the current documentation check. |
| Other checks | Private record of the actual decision or test, scope, authority, date and evidence. State the reason for any inapplicable content check. |

For review-required scans add a nonempty `review` explaining the resolution. The push guard additionally requires a passed history check. For a staging task, defer public-update approval until private verification. For a Release with uploads, verify asset digests after uploading to draft and **before** making it public.

Exit 0 means the required evidence files and supported comparisons passed, 1 lists missing or invalid checks, and 2 indicates malformed invocation or unreadable manifest. A digest detects changes since recording. It cannot authenticate records, prove authorization, judge human decisions or detect every environmental change. Reconfirm context, approvals, remote state and unverified items independently. Never publish a manifest.

## Revalidate each stage

- An audit recomputes the candidate file set, contents, modes, link targets, index and HEAD. Store evidence outside the candidate. Recheck after changes.
- For a normal single-parent commit or first commit, prepare the final message with LF endings and a final newline. Use the same file with `git commit --cleanup=verbatim -F FILE`. The after check compares exact bytes, parent, author and committer policy, and the complete tracked tree including modes against the reviewed index. Generated footers and other edits require another review. This path does not approve merges or amends.
- Use `--refresh-assets` only after checking the manifest and authorizing GitHub access. It reads the current Release and peels its Tag to the target commit through `gh`, rehashes local files and compares asset IDs, names and digests. The Tag must exist. For publication, include the Tag or its target in the reviewed refs. Run per Release and keep all results for the visibility review. Without a refresh the asset check remains blocked.
- If public conversion or staging exposes no Releases, first verify the full inventory including drafts. For both asset checks set `status` to `not-applicable` and bind a private JSON decision with `action` (public or staging), `releases_in_scope` equal to `[]`, `reason` and `reviewer`. Pass `--no-release` explicitly. This option cannot clear a Release or verify-assets task. Existing Releases with zero attachments still require a fresh response with an empty asset list. Failed discovery leaves the check open.

Results identify `program-verified` comparisons, `record-only` evidence, `reused-` entries, `not-applicable-recorded` decisions and `missing-or-invalid` items. Verify human decisions and contextual facts yourself. A stale or failed comparison always stops the affected action.

## Historical path review

If the committed history report contains `history-machine-local-path`, resolve every path privately before exposure. A prior publication alone does not authorize further disclosure. Stop if any real path remains unresolved. For the exact approved audience, add `path_review` within `committed-refs-and-history`. Record `action`, `report_sha256` matching the evidence file, `status` of `cleared`, `reviewer`, `scope` (destination and audience), and a safe `reason`. Never include the original path. Repeat the decision when the audience, destination, action or report changes. `program-verified-with-recorded-path-review` records the presence of that decision, not its truth.
