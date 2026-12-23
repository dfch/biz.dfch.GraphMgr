# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

"""Gate commit-check: the commit messages of a range follow Conventional Commits (REQ-006, REQ-009).

The rule has one source: the pygrep hook `conventional-commit` in .pre-commit-config.yaml.
This script reads its `entry` (the regular expression) and its `args` and applies them as
pre-commit's pygrep does: `--multiline` searches the whole message with re.MULTILINE and
re.DOTALL, and `--negate` fails a message that does not match. Other args stop the gate
(exit 2), so that the hook and the gate cannot drift apart.

Merge commits are skipped (`git rev-list --no-merges`): GitHub writes their messages
("Merge pull request #N ...") and they do not follow Conventional Commits. The range is
resolved first, so an unknown commit (for example after a force push) fails the gate.

The range:

* the argument, for example `origin/dev..HEAD` or `<base>..<head>`;
* without an argument in GitHub Actions: from the event payload ($GITHUB_EVENT_PATH):
  `pull_request` -> `<base sha>..<head sha>`; `push` -> `<before>..<after>`, or only the
  pushed commit (`<after>^!`) for a new branch. So the workflow step is only
  `just commit-check`, with no expression and no shell in the workflow;
* else `origin/dev..HEAD`. The whole history is never checked: its first two commits
  predate the rule.

Usage: uv run --frozen python scripts/gates/commit_check.py [range] [--config FILE]
"""

import json
import os
import re
import subprocess
from pathlib import Path

from _lib import EXIT_ERROR, EXIT_FAIL, EXIT_PASS, REPO_ROOT, GateError, load_yaml, main_wrapper

HOOK_ID = "conventional-commit"
DEFAULT_RANGE = "origin/dev..HEAD"
NULL_SHA = "0" * 40
# The pygrep args that this script implements.
SUPPORTED_ARGS = {"--multiline", "--negate", "--ignore-case"}


class HookRule:
    """The rule of a pygrep commit-msg hook: a pattern and whether a match passes or fails."""

    def __init__(self, entry: str, args: list[str]) -> None:
        unknown = set(args) - SUPPORTED_ARGS
        if unknown:
            raise GateError(f"the hook {HOOK_ID} has pygrep args that commit_check.py does not implement: {unknown}")
        if "--multiline" not in args:
            raise GateError(f"the hook {HOOK_ID} must use --multiline (it checks the subject with \\A)")
        flags = re.MULTILINE | re.DOTALL
        if "--ignore-case" in args:
            flags |= re.IGNORECASE
        self.pattern = re.compile(entry, flags)
        self.negate = "--negate" in args

    def passes(self, message: str) -> bool:
        """Return True if pre-commit's pygrep hook would pass the message."""
        found = self.pattern.search(message) is not None
        return found if self.negate else not found


def read_rule(config: Path) -> HookRule:
    """Read the hook `conventional-commit` of .pre-commit-config.yaml."""
    data = load_yaml(config)
    hooks = [
        hook
        for repo in (data or {}).get("repos", [])
        for hook in (repo or {}).get("hooks", [])
        if isinstance(hook, dict) and hook.get("id") == HOOK_ID
    ]
    if len(hooks) != 1:
        raise GateError(f"{config}: expected exactly one hook with the id {HOOK_ID}, found {len(hooks)}")
    hook = hooks[0]
    if hook.get("language") != "pygrep" or "commit-msg" not in (hook.get("stages") or []):
        raise GateError(f"{config}: the hook {HOOK_ID} must be a pygrep hook of the stage commit-msg")
    entry, args = hook.get("entry"), hook.get("args") or []
    if not isinstance(entry, str) or not all(isinstance(arg, str) for arg in args):
        raise GateError(f"{config}: the hook {HOOK_ID} has no text entry or args")
    return HookRule(entry, args)


def range_from_event(environ: dict[str, str]) -> str | None:
    """Return the range of a GitHub Actions event, or None outside GitHub Actions."""
    event_name, event_path = environ.get("GITHUB_EVENT_NAME"), environ.get("GITHUB_EVENT_PATH")
    if not event_name or not event_path:
        return None
    try:
        event = json.loads(Path(event_path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise GateError(f"cannot read the event payload {event_path}: {error}") from error
    if event_name == "pull_request":
        pull = event.get("pull_request") or {}
        base, head = (pull.get("base") or {}).get("sha"), (pull.get("head") or {}).get("sha")
        if not base or not head:
            raise GateError("the pull_request event has no base.sha or head.sha")
        return f"{base}..{head}"
    if event_name == "push":
        before, after = event.get("before"), event.get("after")
        if not after:
            raise GateError("the push event has no `after`")
        # A new branch: GitHub sends 40 zeros as `before`; check only the pushed commit.
        return f"{after}^!" if not before or before == NULL_SHA else f"{before}..{after}"
    raise GateError(f"commit-check has no range for the event {event_name}; give the range as an argument")


def commits(revision_range: str, cwd: Path) -> list[str]:
    """Return the non-merge commits of the range, oldest first."""
    try:
        output = subprocess.run(
            ["git", "rev-list", "--reverse", "--no-merges", revision_range],
            cwd=cwd,
            check=True,
            capture_output=True,
            text=True,
        ).stdout
    except subprocess.CalledProcessError as error:
        raise GateError(f"git rev-list {revision_range} failed: {error.stderr.strip()}") from error
    return output.split()


def message_of(sha: str, cwd: Path) -> str:
    """Return the full message of a commit; a git error stops the gate (exit 2)."""
    try:
        return subprocess.run(
            ["git", "log", "-1", "--format=%B", sha], cwd=cwd, check=True, capture_output=True, text=True
        ).stdout
    except subprocess.CalledProcessError as error:
        raise GateError(f"git log {sha} failed: {error.stderr.strip()}") from error


def main(argv: list[str]) -> int:
    config = REPO_ROOT / ".pre-commit-config.yaml"
    positional: list[str] = []
    rest = list(argv)
    while rest:
        item = rest.pop(0)
        if item == "--config" and rest:
            config = Path(rest.pop(0))
        elif item.startswith("-"):
            print("usage: commit_check.py [range] [--config FILE]")
            return EXIT_ERROR
        else:
            positional.append(item)
    if len(positional) > 1:
        print("usage: commit_check.py [range] [--config FILE]")
        return EXIT_ERROR

    rule = read_rule(config)
    revision_range = positional[0] if positional else range_from_event(dict(os.environ)) or DEFAULT_RANGE
    cwd = Path.cwd()
    shas = commits(revision_range, cwd)
    print(f"commit-check: range {revision_range}, {len(shas)} non-merge commit(s)")
    failed = 0
    for sha in shas:
        message = message_of(sha, cwd)
        subject = message.splitlines()[0] if message else ""
        if rule.passes(message):
            print(f"ok    {sha[:12]} {subject}")
        else:
            print(f"FAIL  {sha[:12]} {subject}")
            failed += 1
    print(f"checked: {len(shas)}, failed: {failed}")
    if failed:
        print(
            "A subject must be `type(scope)!: subject` or `type: subject` "
            "(.pre-commit-config.yaml, hook conventional-commit)."
        )
        return EXIT_FAIL
    return EXIT_PASS


if __name__ == "__main__":
    main_wrapper(main)
