# Pull request review

## Prepare a draft

1. Identify the intended base and head. Inspect the proposed diff and project conventions. Use the repository PR template when present, otherwise use [the default template](../templates/pull-request.md).
2. Explain the problem and user-visible outcome. Summarize the changes, tests actually run, remaining risks and migration steps. Use verified issue links. Mark omitted validation explicitly.
3. Check the exact title and body with `python scripts/privacy_scan.py --draft <title-file> --draft <body-file>`. Review attachments, logs, screenshots and generated links for private data. Do not quote detected values or private paths.

For a draft request, return the reviewed draft and stop. Do not push or create a PR.

## Open or update a PR

Confirm authority, destination, visibility, base, head and the complete diff. Check the committed refs that will be disclosed, including reachable history. A required push has its own [publication checks](publishing-runbook.md#verify-destination-and-candidate). Recheck edited text and any changed candidate before disclosure. Creating a draft PR also transmits content.

After submission verify the URL, target repository, base, head commit and draft status. Report the observed result and any remaining checks.
