# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

"""Gate check-branch-flow: a pull request into `main` comes from a `release/*` branch (Phase 157).

The branch model (owner decision 1 of 2026-12-24; the release SOP): feature branches are
merged into `dev`; a release branch `release/x.y` is created from `dev` and merged into
`main`; `main` only ever receives merges from `release/*`. The rulesets cannot restrict
the head branch of a pull request, so this gate does it as a required check:

* a `pull_request` event (GitHub Actions, $GITHUB_EVENT_PATH): if the base ref is `main`,
  the head ref must start with `release/` (and have a name after it); otherwise the gate
  fails. Pull requests into `dev`, `release/*` or another branch are not restricted;
* any other event (for example `push`), and a local run without an event: the gate passes
  with a message, because there is no pull request to check;
* `--base REF --head REF`: simulate a pull request locally (both are needed; they take
  precedence over the event).

Usage: uv run --frozen python scripts/gates/check_branch_flow.py [--base REF --head REF]
"""

import json
import os
from pathlib import Path

from _lib import EXIT_ERROR, EXIT_FAIL, EXIT_PASS, GateError, main_wrapper

PROTECTED_BASE = "main"
RELEASE_PREFIX = "release/"
USAGE = "usage: check_branch_flow.py [--base REF --head REF]"


def refs_from_event(environ: dict[str, str]) -> tuple[str, str] | None:
    """Return (base ref, head ref) of a pull_request event, or None for another event or no event."""
    event_name, event_path = environ.get("GITHUB_EVENT_NAME"), environ.get("GITHUB_EVENT_PATH")
    if not event_name or not event_path:
        return None
    if event_name != "pull_request":
        return None
    try:
        event = json.loads(Path(event_path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise GateError(f"cannot read the event payload {event_path}: {error}") from error
    pull = event.get("pull_request") or {}
    base, head = (pull.get("base") or {}).get("ref"), (pull.get("head") or {}).get("ref")
    if not base or not head:
        raise GateError("the pull_request event has no base.ref or head.ref")
    return base, head


def is_release_branch(ref: str) -> bool:
    """Return True for `release/<name>` with a non-empty name."""
    return ref.startswith(RELEASE_PREFIX) and len(ref) > len(RELEASE_PREFIX)


def allowed(base: str, head: str) -> bool:
    """Return True if a pull request from head into base follows the branch model."""
    return base != PROTECTED_BASE or is_release_branch(head)


def main(argv: list[str]) -> int:
    options: dict[str, str] = {}
    rest = list(argv)
    while rest:
        item = rest.pop(0)
        if item in ("--base", "--head") and rest and item not in options:
            options[item] = rest.pop(0)
        else:
            print(USAGE)
            return EXIT_ERROR
    if len(options) == 1:
        print(USAGE)
        return EXIT_ERROR

    if options:
        refs: tuple[str, str] | None = (options["--base"], options["--head"])
        source = "the arguments"
    else:
        refs = refs_from_event(dict(os.environ))
        source = "the pull_request event"
    if refs is None:
        event_name = os.environ.get("GITHUB_EVENT_NAME")
        what = f"the event {event_name} is not a pull request" if event_name else "no GitHub Actions event"
        print(f"check-branch-flow: {what}; nothing to check (use --base REF --head REF to simulate a pull request)")
        return EXIT_PASS

    base, head = refs
    print(f"check-branch-flow: pull request {head} -> {base} (from {source})")
    if allowed(base, head):
        rule = f"{base} takes only {RELEASE_PREFIX}* branches" if base == PROTECTED_BASE else f"{base} is unrestricted"
        print(f"ok    {head} -> {base} ({rule})")
        return EXIT_PASS
    print(f"FAIL  {head} -> {base}: a pull request into {PROTECTED_BASE} must come from a {RELEASE_PREFIX}* branch")
    print(
        "Feature and fix branches go into dev; a release goes dev -> release/x.y -> main "
        "(SOP Release: Branch Model and Release Procedure)."
    )
    return EXIT_FAIL


if __name__ == "__main__":
    main_wrapper(main)
