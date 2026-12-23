# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

"""Tests of the gate commit-check (feat-25-ci-foundation, REQ-006, REQ-009, ACC-003).

The rule comes from the hook conventional-commit of .pre-commit-config.yaml. The tests
check the messages of fixtures/commit-messages.txt with the rule of the gate and with the
real hook (pre-commit must be on the PATH, as in the CI job test-gates), so that the gate
and the hook cannot drift apart. Then they run the script on a range of a temporary git
repository.
"""

import json
import shutil
import subprocess
from pathlib import Path

import commit_check
import pytest
from _lib import GateError
from conftest import FIXTURES, REPO_ROOT, run_gate

CONFIG = REPO_ROOT / ".pre-commit-config.yaml"


def messages() -> list[tuple[str, str]]:
    """Read fixtures/commit-messages.txt: (pass|fail, subject)."""
    result: list[tuple[str, str]] = []
    for line in (FIXTURES / "commit-messages.txt").read_text(encoding="utf-8").splitlines():
        want, _, subject = line.partition("\t")
        if want in ("pass", "fail"):
            result.append((want, subject))
    return result


MESSAGES = messages()


@pytest.mark.parametrize(("want", "subject"), MESSAGES, ids=[subject for _, subject in MESSAGES])
def test_rule_of_the_gate(want: str, subject: str) -> None:
    rule = commit_check.read_rule(CONFIG)
    assert rule.passes(f"{subject}\n\nBody.\n") is (want == "pass")


def git(repo: Path, *args: str) -> str:
    """Run git in a temporary repository, without hooks and signing; return stdout."""
    command = ["git", "-C", str(repo), "-c", "user.name=test", "-c", "user.email=test@example.invalid"]
    command += ["-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false"]
    return subprocess.run([*command, *args], check=True, capture_output=True, text=True).stdout


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A git repository with the pre-commit configuration of this repository and one commit."""
    path = tmp_path / "repo"
    path.mkdir()
    git(path, "init", "-q", "-b", "main")
    shutil.copyfile(CONFIG, path / ".pre-commit-config.yaml")
    git(path, "add", ".pre-commit-config.yaml")
    git(path, "commit", "-q", "-m", "chore: add the hook configuration")
    return path


def test_rule_equals_the_hook(repo: Path, tmp_path: Path) -> None:
    """The real pygrep hook gives the same verdict as the gate for every example."""
    pre_commit = shutil.which("pre-commit")
    assert pre_commit, "pre-commit is not on the PATH (uv tool install pre-commit==PRE_COMMIT_VERSION)"
    rule = commit_check.read_rule(CONFIG)
    message = tmp_path / "message"
    for want, subject in MESSAGES:
        message.write_text(f"{subject}\n\nBody.\n", encoding="utf-8")
        hook = subprocess.run(
            [pre_commit, "run", "--hook-stage", "commit-msg", "--commit-msg-filename", str(message)],
            cwd=repo,
            capture_output=True,
            text=True,
        )
        assert (hook.returncode == 0) is (want == "pass"), f"hook: {subject!r}: {hook.stdout}"
        assert rule.passes(message.read_text(encoding="utf-8")) is (want == "pass"), subject


def test_good_range_passes(repo: Path) -> None:
    git(repo, "commit", "-q", "--allow-empty", "-m", "docs(feat-25): a good message")
    result = run_gate("commit_check.py", "HEAD~1..HEAD", "--config", CONFIG, cwd=repo)
    assert result.returncode == 0, result.stdout
    assert "checked: 1, failed: 0" in result.stdout


def test_range_with_a_bad_commit_fails(repo: Path) -> None:
    git(repo, "commit", "-q", "--allow-empty", "-m", "docs(feat-25): a good message")
    git(repo, "commit", "-q", "--allow-empty", "-m", "A bad message")
    result = run_gate("commit_check.py", "HEAD~2..HEAD", "--config", CONFIG, cwd=repo)
    assert result.returncode == 1, result.stdout
    assert "checked: 2, failed: 1" in result.stdout
    assert "FAIL" in result.stdout and "A bad message" in result.stdout


def test_merge_commit_is_skipped(repo: Path) -> None:
    git(repo, "switch", "-q", "-c", "topic")
    git(repo, "commit", "-q", "--allow-empty", "-m", "fix(feat-25): a change on a topic branch")
    git(repo, "switch", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "--no-edit", "-m", "Merge pull request #1 from user/topic", "topic")
    result = run_gate("commit_check.py", "HEAD~1..HEAD", "--config", CONFIG, cwd=repo)
    assert result.returncode == 0, result.stdout
    assert "checked: 1, failed: 0" in result.stdout


def test_unknown_range_is_an_error(repo: Path) -> None:
    result = run_gate("commit_check.py", "0123456789abcdef..HEAD", "--config", CONFIG, cwd=repo)
    assert result.returncode == 2, result.stdout


def test_message_of_an_unknown_commit_is_an_error(repo: Path) -> None:
    """A failing `git log` is a GateError (exit 2), not an unhandled CalledProcessError."""
    with pytest.raises(GateError, match="git log"):
        commit_check.message_of("0" * 40, repo)


def test_hook_with_other_args_is_an_error(tmp_path: Path) -> None:
    config = tmp_path / ".pre-commit-config.yaml"
    config.write_text(CONFIG.read_text(encoding="utf-8").replace("--negate]", "--negate, --other]"), encoding="utf-8")
    with pytest.raises(GateError):
        commit_check.read_rule(config)


def event(tmp_path: Path, name: str, payload: dict[str, object]) -> dict[str, str]:
    """Write an event payload as GitHub Actions does; return the environment."""
    path = tmp_path / "event.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return {"GITHUB_EVENT_NAME": name, "GITHUB_EVENT_PATH": str(path)}


def test_range_of_a_pull_request(tmp_path: Path) -> None:
    payload = {"pull_request": {"base": {"sha": "a" * 40}, "head": {"sha": "b" * 40}}}
    assert commit_check.range_from_event(event(tmp_path, "pull_request", payload)) == f"{'a' * 40}..{'b' * 40}"


def test_range_of_a_push(tmp_path: Path) -> None:
    payload = {"before": "c" * 40, "after": "d" * 40}
    assert commit_check.range_from_event(event(tmp_path, "push", payload)) == f"{'c' * 40}..{'d' * 40}"


def test_range_of_a_new_branch(tmp_path: Path) -> None:
    payload = {"before": "0" * 40, "after": "d" * 40}
    assert commit_check.range_from_event(event(tmp_path, "push", payload)) == f"{'d' * 40}^!"


def test_range_outside_github_actions() -> None:
    assert commit_check.range_from_event({}) is None


def test_range_of_another_event_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(GateError):
        commit_check.range_from_event(event(tmp_path, "schedule", {}))
