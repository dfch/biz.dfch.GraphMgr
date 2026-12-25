# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

"""Gate check-branch-flow: a pull request into `main` comes from a `release/*` branch of this repository.

The branch model (owner decision 1 of 2026-12-24; the release SOP): feature branches are
merged into `dev`; a release branch `release/x.y` is created from `dev` and merged into
`main`; `main` only ever receives merges from `release/*`. The rulesets cannot restrict
the head branch of a pull request, so this gate does it as a required check (Phase 157).
Anybody can open a pull request, not only the owner (owner decisions 1 and 2 of Phase 158):

* a pull request event (`pull_request_target`, which the workflow branch-flow.yml uses
  since Phase 159, or `pull_request`): the gate does not trust the stored event payload
  (owner decision G1 of 2026-12-25, Phase 159). It takes only the pull request number and
  the repository from the payload ($GITHUB_EVENT_PATH) and reads the CURRENT state of the
  pull request from the REST API (`GET /repos/{owner}/{repo}/pulls/{number}`, with
  $GITHUB_TOKEN, at $GITHUB_API_URL; stdlib urllib, no new dependency). A re-run of an old
  job therefore checks the base of today, not the base of the event. If the base ref is
  `main`, the head ref must start with `release/` (and have a name after it), and the head
  repository (`head.repo.full_name`) must be the base repository (`base.repo.full_name`);
  a fork branch named `release/x` fails, and so does a head without a repository (a
  deleted fork). Pull requests into `dev`, `release/*` or another branch are not
  restricted. For the activity type `edited` with a changed base, `changes.base.ref.from`
  is the old base and is only printed;
* the gate fails closed (exit 2): a pull request or push event whose payload is missing or
  unreadable, a pull request event without a number or repository, no $GITHUB_TOKEN, a
  network error, an answer other than HTTP 200, or an answer without the refs;
* a push event and any other event, and a local run without an event: the gate passes with
  a message, because there is no pull request to check;
* `--base REF --head REF`: simulate a pull request locally, without the API and without a
  token (both are needed; they take precedence over the event). Without `--base-repo` and
  `--head-repo` the simulated head is in the base repository; with both (OWNER/NAME) the
  repositories are compared as for an event.

Usage: uv run --frozen python scripts/gates/check_branch_flow.py
  [--base REF --head REF [--base-repo OWNER/NAME --head-repo OWNER/NAME]]
"""

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, NamedTuple

from _lib import EXIT_ERROR, EXIT_FAIL, EXIT_PASS, GateError, main_wrapper

PROTECTED_BASE = "main"
RELEASE_PREFIX = "release/"
OPTIONS = ("--base", "--head", "--base-repo", "--head-repo")
USAGE = "usage: check_branch_flow.py [--base REF --head REF [--base-repo OWNER/NAME --head-repo OWNER/NAME]]"
# The events of a pull request. branch-flow.yml uses pull_request_target (Phase 159).
PULL_REQUEST_EVENTS = ("pull_request", "pull_request_target")
# The events whose payload the gate must be able to read, or it fails closed (exit 2).
PAYLOAD_EVENTS = (*PULL_REQUEST_EVENTS, "push")
DEFAULT_API_URL = "https://api.github.com"
API_VERSION = "2022-11-28"
API_TIMEOUT_SECONDS = 30
REPOSITORY_PATTERN = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")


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


def read_event(environ: dict[str, str]) -> tuple[str, dict[str, Any]] | None:
    """Return the event name and payload, or None outside GitHub Actions.

    A pull request or push event without a readable payload is a GateError (fail closed,
    review finding S1 of Phase 159). The payload of another event is not needed.
    """
    event_name, event_path = environ.get("GITHUB_EVENT_NAME"), environ.get("GITHUB_EVENT_PATH")
    if not event_name:
        return None
    if event_name not in PAYLOAD_EVENTS:
        return event_name, {}
    if not event_path:
        raise GateError(f"the event {event_name} has no payload: GITHUB_EVENT_PATH is not set")
    try:
        event = json.loads(Path(event_path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise GateError(f"cannot read the event payload {event_path}: {error}") from error
    if not isinstance(event, dict):
        raise GateError(f"the event payload {event_path} is not a JSON object")
    return event_name, event


def pull_request_number(event: dict[str, Any]) -> int:
    """Return the number of the pull request of a pull request event payload."""
    number = _get(event, "pull_request", "number") or event.get("number")
    if not isinstance(number, int) or isinstance(number, bool) or number <= 0:
        raise GateError("the pull request event has no pull request number")
    return number


def repository_of(event: dict[str, Any], environ: dict[str, str]) -> str:
    """Return OWNER/NAME of the base repository: the payload, else $GITHUB_REPOSITORY."""
    name = _get(event, "repository", "full_name") or environ.get("GITHUB_REPOSITORY")
    if not isinstance(name, str) or not REPOSITORY_PATTERN.fullmatch(name):
        raise GateError(f"the pull request event has no valid repository name: {name!r}")
    return name


def fetch_pull_request(repository: str, number: int, environ: dict[str, str]) -> dict[str, Any]:
    """Return the current pull request from the REST API; every failure is a GateError (fail closed)."""
    token = environ.get("GITHUB_TOKEN")
    if not token:
        raise GateError("GITHUB_TOKEN is not set; the gate needs it to read the current pull request")
    api_url = (environ.get("GITHUB_API_URL") or DEFAULT_API_URL).rstrip("/")
    url = f"{api_url}/repos/{repository}/pulls/{number}"
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": API_VERSION,
            "User-Agent": "check-branch-flow",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=API_TIMEOUT_SECONDS) as response:
            status, body = response.status, response.read()
    except urllib.error.HTTPError as error:
        raise GateError(f"GET {url} failed with HTTP {error.code}") from error
    except (urllib.error.URLError, OSError) as error:
        raise GateError(f"GET {url} failed: {error}") from error
    if status != 200:
        raise GateError(f"GET {url} answered HTTP {status}, not 200")
    try:
        result = json.loads(body)
    except ValueError as error:
        raise GateError(f"GET {url} answered with no JSON: {error}") from error
    if not isinstance(result, dict) or result.get("number") != number:
        raise GateError(f"GET {url} answered with no pull request {number}")
    return result


def pull_request_from_event(environ: dict[str, str]) -> PullRequest | None:
    """Return the current pull request of a pull request event, or None for another event or no event."""
    found = read_event(environ)
    if found is None or found[0] not in PULL_REQUEST_EVENTS:
        return None
    event = found[1]
    current = fetch_pull_request(repository_of(event, environ), pull_request_number(event), environ)
    base, head = _get(current, "base", "ref"), _get(current, "head", "ref")
    if not base or not head:
        raise GateError("the pull request of the REST API has no base.ref or head.ref")
    stored = _get(event, "pull_request", "base", "ref"), _get(event, "pull_request", "head", "ref")
    if stored != (base, head):
        print(
            f"check-branch-flow: the event payload says {stored[1]} -> {stored[0]}; "
            f"the gate checks the current pull request {head} -> {base}"
        )
    return PullRequest(
        base=base,
        head=head,
        base_repo=_get(current, "base", "repo", "full_name"),
        head_repo=_get(current, "head", "repo", "full_name"),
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
        source = "the REST API, current state"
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
