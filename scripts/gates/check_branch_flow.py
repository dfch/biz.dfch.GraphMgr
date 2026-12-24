# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

"""Gate check-branch-flow: a pull request into `main` comes from a `release/*` branch of this repository.

The branch model (owner decision 1 of 2026-12-24; the release SOP): feature branches are
merged into `dev`; a release branch `release/x.y` is created from `dev` and merged into
`main`; `main` only ever receives merges from `release/*`. The rulesets cannot restrict
the head branch of a pull request, so this gate does it as a required check (Phase 157).
Anybody can open a pull request, not only the owner (owner decisions 1 and 2 of Phase 158):

* a `pull_request` event (GitHub Actions, $GITHUB_EVENT_PATH; workflow branch-flow.yml):
  if the base ref is `main`, the head ref must start with `release/` (and have a name
  after it), and the head repository (`pull_request.head.repo.full_name`) must be the
  base repository (`pull_request.base.repo.full_name`); a fork branch named `release/x`
  fails, and so does a head without a repository (a deleted fork). Otherwise the gate
  fails. Pull requests into `dev`, `release/*` or another branch are not restricted.
  The gate always reads the current base of the payload: for the activity type `edited`
  with a changed base, `changes.base.ref.from` is the old base and is only printed;
* any other event (for example `push`), and a local run without an event: the gate passes
  with a message, because there is no pull request to check;
* `--base REF --head REF`: simulate a pull request locally (both are needed; they take
  precedence over the event). Without `--base-repo` and `--head-repo` the simulated head
  is in the base repository; with both (OWNER/NAME) the repositories are compared as for
  an event.

Usage: uv run --frozen python scripts/gates/check_branch_flow.py
  [--base REF --head REF [--base-repo OWNER/NAME --head-repo OWNER/NAME]]
"""

import json
import os
from pathlib import Path
from typing import Any, NamedTuple

from _lib import EXIT_ERROR, EXIT_FAIL, EXIT_PASS, GateError, main_wrapper

PROTECTED_BASE = "main"
RELEASE_PREFIX = "release/"
OPTIONS = ("--base", "--head", "--base-repo", "--head-repo")
USAGE = "usage: check_branch_flow.py [--base REF --head REF [--base-repo OWNER/NAME --head-repo OWNER/NAME]]"


class PullRequest(NamedTuple):
    """The facts of one pull request that the gate checks."""

    base: str
    head: str
    # The full names (OWNER/NAME) of the repositories; None if unknown.
    base_repo: str | None
    head_repo: str | None
    # False only for a local simulation without repositories: the head is in the base repository.
    check_repos: bool
    # The base before an `edited` event that changed it; None otherwise.
    base_from: str | None = None


def _get(data: Any, *keys: str) -> Any:
    """Return data[key1][key2]..., or None if a level is missing or null."""
    for key in keys:
        if not isinstance(data, dict):
            return None
        data = data.get(key)
    return data


def pull_request_from_event(environ: dict[str, str]) -> PullRequest | None:
    """Return the pull request of a pull_request event, or None for another event or no event."""
    event_name, event_path = environ.get("GITHUB_EVENT_NAME"), environ.get("GITHUB_EVENT_PATH")
    if not event_name or not event_path:
        return None
    if event_name != "pull_request":
        return None
    try:
        event = json.loads(Path(event_path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise GateError(f"cannot read the event payload {event_path}: {error}") from error
    pull = _get(event, "pull_request")
    base, head = _get(pull, "base", "ref"), _get(pull, "head", "ref")
    if not base or not head:
        raise GateError("the pull_request event has no base.ref or head.ref")
    return PullRequest(
        base=base,
        head=head,
        base_repo=_get(pull, "base", "repo", "full_name"),
        head_repo=_get(pull, "head", "repo", "full_name"),
        check_repos=True,
        base_from=_get(event, "changes", "base", "ref", "from"),
    )


def is_release_branch(ref: str) -> bool:
    """Return True for `release/<name>` with a non-empty name."""
    return ref.startswith(RELEASE_PREFIX) and len(ref) > len(RELEASE_PREFIX)


def problems_of(pull: PullRequest) -> list[str]:
    """Return why a pull request does not follow the branch model (empty if it does)."""
    if pull.base != PROTECTED_BASE:
        return []
    found: list[str] = []
    if not is_release_branch(pull.head):
        found.append(f"a pull request into {PROTECTED_BASE} must come from a {RELEASE_PREFIX}* branch")
    if pull.check_repos and (not pull.head_repo or pull.head_repo != pull.base_repo):
        head_repo = pull.head_repo or "an unknown repository (a deleted fork?)"
        found.append(
            f"a pull request into {PROTECTED_BASE} must come from the repository {pull.base_repo or '(unknown)'}, "
            f"not from {head_repo}"
        )
    return found


def parse_arguments(argv: list[str]) -> dict[str, str] | None:
    """Return the options, or None if the arguments are wrong."""
    options: dict[str, str] = {}
    rest = list(argv)
    while rest:
        item = rest.pop(0)
        if item not in OPTIONS or not rest or item in options:
            return None
        options[item] = rest.pop(0)
    has = {name: name in options for name in OPTIONS}
    if has["--base"] != has["--head"] or has["--base-repo"] != has["--head-repo"]:
        return None
    if has["--base-repo"] and not has["--base"]:
        return None
    return options


def main(argv: list[str]) -> int:
    options = parse_arguments(argv)
    if options is None:
        print(USAGE)
        return EXIT_ERROR

    if options:
        check_repos = "--base-repo" in options
        pull: PullRequest | None = PullRequest(
            base=options["--base"],
            head=options["--head"],
            base_repo=options.get("--base-repo"),
            head_repo=options.get("--head-repo"),
            check_repos=check_repos,
        )
        source = "the arguments" if check_repos else "the arguments; the head is in the base repository"
    else:
        pull = pull_request_from_event(dict(os.environ))
        source = "the pull_request event"
    if pull is None:
        event_name = os.environ.get("GITHUB_EVENT_NAME")
        what = f"the event {event_name} is not a pull request" if event_name else "no GitHub Actions event"
        print(f"check-branch-flow: {what}; nothing to check (use --base REF --head REF to simulate a pull request)")
        return EXIT_PASS

    print(f"check-branch-flow: pull request {pull.head} -> {pull.base} (from {source})")
    if pull.check_repos:
        print(f"      head repository {pull.head_repo or '(none)'}, base repository {pull.base_repo or '(none)'}")
    if pull.base_from:
        print(f"      the base was changed from {pull.base_from} to {pull.base}; the gate checks {pull.base}")
    problems = problems_of(pull)
    if not problems:
        if pull.base == PROTECTED_BASE:
            rule = f"{pull.base} takes only {RELEASE_PREFIX}* branches of its own repository"
        else:
            rule = f"{pull.base} is unrestricted"
        print(f"ok    {pull.head} -> {pull.base} ({rule})")
        return EXIT_PASS
    for problem in problems:
        print(f"FAIL  {pull.head} -> {pull.base}: {problem}")
    print(
        "Feature and fix branches go into dev; a release goes dev -> release/x.y -> main, all in this repository "
        "(SOP Release: Branch Model and Release Procedure)."
    )
    return EXIT_FAIL


if __name__ == "__main__":
    main_wrapper(main)
