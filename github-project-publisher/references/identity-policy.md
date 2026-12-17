# Git identity policy

Apply this policy only when the workflow will create a commit or annotated Tag, or when the user explicitly requests an identity audit. A read-only audit does not require identity selection or GitHub authentication.

## New commits created by the workflow

Reuse an established repository identity policy when one exists. Otherwise ask once before the first commit:

- **GitHub ID-based noreply (Recommended):** avoids publishing the account's personal address.
- **Personal email:** allowed after warning that Author, Committer, and Tagger metadata is public, durable, cloned, and mirrored.

Recommendation is not consent. Configure the chosen identity at repository scope so Author and Committer agree. For noreply, derive the address from the authenticated account rather than trusting a typed numeric ID:

```sh
ACCOUNT_ID="$(gh api user --jq .id)"
ACCOUNT_LOGIN="$(gh api user --jq .login)"
git config --local user.name "$ACCOUNT_LOGIN"
git config --local user.email "${ACCOUNT_ID}+${ACCOUNT_LOGIN}@users.noreply.github.com"
```

For a new commit, use the selected policy with its final message file. For an annotated Tag, check the target with `--before-tag --committed-only --ref <target> --identity-policy <policy> --draft <message-file>` and verify the resulting Tag before any push.

```sh
python scripts/preflight.py <repository> --staged-only --identity-policy noreply --draft <message-file>
python scripts/preflight.py <repository> --staged-only --identity-policy configured --draft <message-file>
```

The `noreply` policy verifies ownership against `gh api user`. Trusted offline CI may provide both `--expected-github-id` and `--expected-github-login`. Never derive those values from the commits being checked. The `configured` policy accepts the explicitly selected repository-local address and reports its public exposure without printing it.

## Three identity checks

1. Confirm the approved account and repository-local email policy. Keep the address private.
2. Before creation compare effective `git var GIT_AUTHOR_IDENT` and `GIT_COMMITTER_IDENT` emails against that policy in the actual execution environment. Annotated Tags use the committer as tagger. Environment overrides and command options can change attribution.
3. Inspect the resulting object. Run `preflight.py REPO --committed-only --ref refs/heads/BRANCH --new-commit HEAD --identity-policy noreply --format json` or use `--ref refs/tags/VERSION --new-tag refs/tags/VERSION` for an annotation. Substitute the chosen policy. Repeat for all newly created objects. Check actual names, attribution, tree, message and target privately. Stop before exposure if anything differs. A lightweight Tag has no tagger.

## Existing history

Existing Author, Committer, and Tagger identities are provenance. Different contributors, bots, imports, or historical addresses are advisories, not blockers, merely because they differ from the current publisher.

Use `--history-identity-policy strict` only when the user explicitly requests a single-identity or history-anonymization gate. Rewriting history requires separate authorization and must account for signatures, Tags, Releases, forks, clones, and changed commit IDs.

## Result handling

Never print an email address discovered from unrelated history. Report only the commit SHA or Tag ref, role, and privacy category. Record the selected policy once and reuse it while the repository policy and configured identity remain unchanged.
