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

Commits that are already on a protected branch are skipped too (owner decision 3 of
2026-12-24, Phase 157): every commit on `origin/dev`, `origin/main` or `origin/release/*`
was checked when its pull request was merged. The commits that are checked are
`git rev-list --no-merges <range> --not <protected refs>`. So the first release pull
request `release/0.1` -> `main` does not check again the two commits that predate the rule
(`Initial commit`, `Import GraphMgr design and specs from RelMgr`). A protected ref that
does not exist (no `release/*` branch yet) or whose commit is not in the clone (a shallow
clone) is left out; the gate prints the refs it used. In CI the job checks out with
`fetch-depth: 0`, which fetches all branches (actions/checkout README: "0 indicates all
history for all branches and tags"), so the refs exist there.

A push event does not trust the pushed branch itself (Phase 159, from probe T5 of
2026-12-25): the admin can create a `release/*` branch whose tip is a commit that no pull
request checked. So for a push the exclusion is every protected ref EXCEPT the ref that is
pushed ($GITHUB_REF, else the `ref` of the payload, mapped to `origin/<branch>`). A push run
on `dev`, `main` or `release/**` therefore checks the commits that are new relative to the
OTHER protected branches: a release branch created from the `dev` tip has nothing to check;
a release branch that carries a new commit has it checked; a merge into `dev` checks again
the commits of the merged feature branch, which already passed in their pull request. Pull
request events and explicit ranges keep the full exclusion.

A push that creates a branch (payload `before` is 40 zeros) checks every new commit, not
only the tip (owner decision 1 of 2026-12-25, Task 159.150): the range is `<after>` alone,
so the commits are `git rev-list --no-merges <after> --not <every protected ref except the
pushed ref>`, with the same exclusion as other pushes. A `release/x` created from the `dev`
tip has 0 commits to check; a `release/x` created with two or more new, unchecked commits
has all of them checked. If no protected ref other than the pushed one exists (for example
the very first push of `dev` in a new repository), the whole history of `<after>` is
checked. This is deliberate: it is the fail-closed choice.

The range:

* the argument, for example `origin/dev..HEAD` or `<base>..<head>`;
* without an argument in GitHub Actions: from the event payload ($GITHUB_EVENT_PATH):
  `pull_request` (and `pull_request_target`) -> `<base sha>..<head sha>`; `push` ->
  `<before>..<after>`, or `<after>` (every commit not on another protected branch) for a
  new branch. So the workflow step is only `just commit-check`, with no expression and no
  shell in the workflow. A pull request or push event whose payload is missing or unreadable stops the
  gate (exit 2; fail closed, review finding S1 of Phase 159), and so does a base or head
  commit that is not in the clone;
* else `origin/dev..HEAD`.

A range with no commit left to check passes, with a message.

Usage: uv run --frozen python scripts/gates/commit_check.py [range] [--config FILE]
"""

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any, NamedTuple

from _lib import EXIT_ERROR, EXIT_FAIL, EXIT_PASS, REPO_ROOT, GateError, load_yaml, main_wrapper

HOOK_ID = "conventional-commit"
DEFAULT_RANGE = "origin/dev..HEAD"
NULL_SHA = "0" * 40
# The protected branches, as remote-tracking refs (git for-each-ref patterns: a pattern
# matches the ref itself or every ref below it up to a slash).
PROTECTED_PATTERNS = ["refs/remotes/origin/dev", "refs/remotes/origin/main", "refs/remotes/origin/release/"]
# The events of a pull request; ci.yml uses pull_request.
PULL_REQUEST_EVENTS = ("pull_request", "pull_request_target")
BRANCH_PREFIX = "refs/heads/"
REMOTE_PREFIX = "refs/remotes/origin/"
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


class EventRange(NamedTuple):
    """The range of a GitHub Actions event, and the remote-tracking ref of a pushed branch."""

    revision_range: str
    # refs/remotes/origin/<branch> for a push event; None for a pull request.
    pushed_ref: str | None = None


def pushed_ref_of(event: dict[str, Any], environ: dict[str, str]) -> str:
    """Return refs/remotes/origin/<branch> of the branch of a push event ($GITHUB_REF, else the payload)."""
    ref = environ.get("GITHUB_REF") or event.get("ref")
    if not isinstance(ref, str) or not ref.startswith(BRANCH_PREFIX) or len(ref) == len(BRANCH_PREFIX):
        raise GateError(f"the push event has no branch ref (GITHUB_REF or `ref`): {ref!r}")
    return REMOTE_PREFIX + ref.removeprefix(BRANCH_PREFIX)


def event_range(environ: dict[str, str]) -> EventRange | None:
    """Return the range of a GitHub Actions event, or None outside GitHub Actions."""
    event_name, event_path = environ.get("GITHUB_EVENT_NAME"), environ.get("GITHUB_EVENT_PATH")
    if not event_name:
        return None
    if not event_path:
        raise GateError(f"the event {event_name} has no payload: GITHUB_EVENT_PATH is not set")
    try:
        event = json.loads(Path(event_path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise GateError(f"cannot read the event payload {event_path}: {error}") from error
    if not isinstance(event, dict):
        raise GateError(f"the event payload {event_path} is not a JSON object")
    if event_name in PULL_REQUEST_EVENTS:
        pull = event.get("pull_request") or {}
        base, head = (pull.get("base") or {}).get("sha"), (pull.get("head") or {}).get("sha")
        if not base or not head:
            raise GateError(f"the {event_name} event has no base.sha or head.sha")
        return EventRange(f"{base}..{head}")
    if event_name == "push":
        before, after = event.get("before"), event.get("after")
        if not after:
            raise GateError("the push event has no `after`")
        # A new branch: GitHub sends 40 zeros as `before`; check every commit of `after` that is
        # not on another protected branch (Task 159.150; the exclusion is applied in main).
        revision_range = after if not before or before == NULL_SHA else f"{before}..{after}"
        return EventRange(revision_range, pushed_ref_of(event, environ))
    raise GateError(f"commit-check has no range for the event {event_name}; give the range as an argument")


def git_output(args: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    """Run git without check; return the result with text output."""
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)


def protected_refs(cwd: Path) -> list[str]:
    """Return the existing refs of the protected branches whose commit is in the clone, sorted.

    A missing ref is simply not listed; a ref whose commit is missing (a shallow clone) is
    left out with a note, so that `git rev-list --not` cannot fail on it.
    """
    listed = git_output(["for-each-ref", "--format=%(refname)", *PROTECTED_PATTERNS], cwd)
    if listed.returncode != 0:
        raise GateError(f"git for-each-ref failed: {listed.stderr.strip()}")
    result: list[str] = []
    for ref in sorted(listed.stdout.split()):
        if git_output(["rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"], cwd).returncode == 0:
            result.append(ref)
        else:
            print(f"commit-check: protected ref {ref} left out (its commit is not in the clone)")
    return result


def commits(revision_range: str, cwd: Path, exclude: list[str] | None = None) -> list[str]:
    """Return the non-merge commits of the range that are not reachable from `exclude`, oldest first."""
    command = ["rev-list", "--reverse", "--no-merges", revision_range]
    if exclude:
        command += ["--not", *exclude]
    result = git_output(command, cwd)
    if result.returncode != 0:
        raise GateError(f"git rev-list {revision_range} failed: {result.stderr.strip()}")
    return result.stdout.split()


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
    found = None if positional else event_range(dict(os.environ))
    revision_range = positional[0] if positional else found.revision_range if found else DEFAULT_RANGE
    cwd = Path.cwd()
    protected = protected_refs(cwd)
    if found is not None and found.pushed_ref is not None:
        # A push does not trust the pushed branch itself (Phase 159).
        protected = [ref for ref in protected if ref != found.pushed_ref]
        pushed = found.pushed_ref.removeprefix("refs/remotes/")
        print(f"commit-check: push to {pushed}; its own ref is not used to skip commits")
    names = ", ".join(ref.removeprefix("refs/remotes/") for ref in protected) or "none found"
    print(f"commit-check: protected refs (their commits are skipped): {names}")
    shas = commits(revision_range, cwd, protected)
    print(f"commit-check: range {revision_range}, {len(shas)} non-merge commit(s) not on a protected branch")
    if not shas:
        print("commit-check: nothing to check; every commit of the range is already on a protected branch")
        print("checked: 0, failed: 0")
        return EXIT_PASS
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
