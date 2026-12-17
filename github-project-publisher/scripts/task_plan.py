"""List required reviews for explicit actions. No repository access or publication."""
import argparse
import json
from dataclasses import dataclass


@dataclass(frozen=True)
class Task:
    guides: tuple[str, ...]
    checks: tuple[str, ...]


PRIVACY = ("privacy-review",)
PUBLICATION = PRIVACY + ("standards", "publishing-runbook")
DESTINATION = ("authority", "destination-and-visibility")
REFS = ("committed-refs-and-history", "candidate-validation")
ASSETS = ("asset-content-before-upload", "remote-asset-digests")
TASKS = {
    "readme-check": Task(("readme-guide",), ("readme-structure",)),
    "readme-write": Task(("readme-guide",) + PRIVACY,
                         ("readme-structure", "first-use-and-claims", "file-privacy")),
    "file": Task(PRIVACY, ("file-privacy",)),
    "draft": Task(PRIVACY, ("draft-privacy",)),
    "commit-text": Task(("commit-conventions",) + PRIVACY, ("commit-format", "draft-privacy")),
    "pr-text": Task(("pr-guide",) + PRIVACY, ("pr-diff-and-claims", "draft-privacy")),
    "release-text": Task(("release-guide",) + PRIVACY, ("release-range-and-notes", "draft-privacy")),
    "audit": Task(("standards", "privacy-review", "environment-review"),
                  ("worktree-index-and-history", "candidate-validation", "repository-quality")),
    "commit": Task(("commit-conventions", "identity-policy") + PRIVACY,
                   ("commit-format", "identity", "staged-diff-and-index", "draft-privacy",
                    "candidate-validation", "created-commit")),
    "tag": Task(PRIVACY, ("tag-name-and-target", "created-tag")),
    "annotated-tag": Task(("identity-policy",) + PRIVACY,
                          ("identity", "tag-name-and-target", "draft-privacy", "created-tag")),
    "push": Task(PUBLICATION, DESTINATION + REFS + ("push-preview", "remote-ref-match",)),
    "pr": Task(("pr-guide",) + PUBLICATION, DESTINATION + REFS +
               ("pr-diff-and-claims", "draft-privacy", "verified-pr")),
    "release": Task(("release-guide",) + PUBLICATION, DESTINATION + REFS +
                    ("release-range-and-notes", "draft-privacy") + ASSETS + ("verified-release",)),
    "verify-assets": Task(("publishing-runbook",), ("remote-asset-digests",)),
    "public": Task(PUBLICATION, DESTINATION + REFS + ASSETS +
                   ("all-visible-content", "fresh-clone", "visibility-approval", "anonymous-access")),
    "staging": Task(PUBLICATION, DESTINATION + REFS + ASSETS +
                    ("private-target", "push-preview", "remote-ref-match", "fresh-clone", "public-update-approval")),
}


def plan(actions: list[str]) -> dict:
    """Combine requirements, preserving per-action scope even for shared check names."""
    if not actions or any(action not in TASKS for action in actions):
        raise ValueError("Select one or more known actions")
    guides = dict.fromkeys(guide for action in actions for guide in TASKS[action].guides)
    return {
        "mode": "plan-only",
        "conditional": {a: "Inventory Releases first. For none in scope, document absence and use --no-release."
                        for a in actions if a in {"public", "staging"}},
        "guides": [f"references/{guide}.md" for guide in guides],
        "required_by_action": {action: TASKS[action].checks for action in actions},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("actions", nargs="+", choices=sorted(TASKS))
    args = parser.parse_args()
    print(json.dumps(plan(args.actions), indent=2))


if __name__ == "__main__":
    main()
