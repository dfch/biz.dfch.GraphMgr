# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

"""Tests of the gate check-branch-flow (feat-25-ci-foundation, REQ-014, ACC-010).

The gate reads the base and head ref and the base and head repository of a pull request
from the event payload of GitHub Actions, as commit-check does; the tests write such a
payload. `main` takes only pull requests from `release/*` of its own repository; the other
bases are not restricted. fixtures/branch-flow/ holds full payloads (Phase 158): `edited`
events whose base was changed (`changes.base.ref.from`), and pull requests from a fork;
the prefix of the file name is the expected result (pass-* or fail-*).
"""

import json
from pathlib import Path

import check_branch_flow
import pytest
from _lib import GateError
from conftest import FIXTURES, run_gate

REPO = "dfch/biz.dfch.GraphMgr"
FORK = "contributor/biz.dfch.GraphMgr"
PAYLOADS = sorted((FIXTURES / "branch-flow").glob("*.json"))

CASES = [
    ("release/0.1", "main", 0),
    ("feat-x", "main", 1),
    ("dev", "main", 1),
    ("release/", "main", 1),
    ("feat-x", "dev", 0),
    ("hotfix-x", "release/0.1", 0),
]


def pull_request_env(tmp_path: Path, head: str, base: str, head_repo: str | None = REPO) -> dict[str, str]:
    """Write a pull_request payload as GitHub Actions does; return the environment."""
    path = tmp_path / "event.json"
    payload = {
        "pull_request": {
            "base": {"ref": base, "sha": "a" * 40, "repo": {"full_name": REPO}},
            "head": {"ref": head, "sha": "b" * 40, "repo": {"full_name": head_repo} if head_repo else None},
        }
    }
    path.write_text(json.dumps(payload), encoding="utf-8")
    return {"GITHUB_EVENT_NAME": "pull_request", "GITHUB_EVENT_PATH": str(path)}


def use_env(monkeypatch: pytest.MonkeyPatch, environ: dict[str, str]) -> None:
    for name, value in environ.items():
        monkeypatch.setenv(name, value)


@pytest.mark.parametrize(("head", "base", "code"), CASES, ids=[f"{head}->{base}" for head, base, _ in CASES])
def test_pull_request_event(head: str, base: str, code: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    use_env(monkeypatch, pull_request_env(tmp_path, head, base))
    result = run_gate("check_branch_flow.py")
    assert result.returncode == code, result.stdout
    assert f"pull request {head} -> {base}" in result.stdout
    if code:
        assert "must come from a release/* branch" in result.stdout


@pytest.mark.parametrize(("head", "base", "code"), CASES, ids=[f"{head}->{base}" for head, base, _ in CASES])
def test_simulated_pull_request(head: str, base: str, code: int) -> None:
    result = run_gate("check_branch_flow.py", "--base", base, "--head", head)
    assert result.returncode == code, result.stdout


@pytest.mark.parametrize("path", PAYLOADS, ids=[path.stem for path in PAYLOADS])
def test_event_payload(path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    use_env(monkeypatch, {"GITHUB_EVENT_NAME": "pull_request", "GITHUB_EVENT_PATH": str(path)})
    result = run_gate("check_branch_flow.py")
    expected = 0 if path.name.startswith("pass-") else 1
    assert result.returncode == expected, result.stdout


def test_edited_event_checks_the_current_base(monkeypatch: pytest.MonkeyPatch) -> None:
    """A base changed from dev to main is checked against main, the base of the payload now."""
    path = FIXTURES / "branch-flow" / "fail-edited-base-changed-to-main.json"
    pull = check_branch_flow.pull_request_from_event(
        {"GITHUB_EVENT_NAME": "pull_request", "GITHUB_EVENT_PATH": str(path)}
    )
    assert pull is not None
    assert (pull.base, pull.base_from) == ("main", "dev")
    use_env(monkeypatch, {"GITHUB_EVENT_NAME": "pull_request", "GITHUB_EVENT_PATH": str(path)})
    result = run_gate("check_branch_flow.py")
    assert result.returncode == 1, result.stdout
    assert "the base was changed from dev to main; the gate checks main" in result.stdout
    assert "must come from a release/* branch" in result.stdout


def test_fork_release_branch_into_main_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    use_env(monkeypatch, pull_request_env(tmp_path, "release/x", "main", head_repo=FORK))
    result = run_gate("check_branch_flow.py")
    assert result.returncode == 1, result.stdout
    assert f"must come from the repository {REPO}, not from {FORK}" in result.stdout
    assert "must come from a release/* branch" not in result.stdout


def test_head_without_a_repository_into_main_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A deleted fork has `head.repo` null; the gate cannot confirm the repository, so it fails."""
    use_env(monkeypatch, pull_request_env(tmp_path, "release/x", "main", head_repo=None))
    result = run_gate("check_branch_flow.py")
    assert result.returncode == 1, result.stdout
    assert "a deleted fork?" in result.stdout


def test_fork_into_dev_passes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    use_env(monkeypatch, pull_request_env(tmp_path, "feat-x", "dev", head_repo=FORK))
    result = run_gate("check_branch_flow.py")
    assert result.returncode == 0, result.stdout


SIMULATED_REPOS = [
    ("release/x", "main", REPO, 0),
    ("release/x", "main", FORK, 1),
    ("feat-x", "main", REPO, 1),
    ("feat-x", "dev", FORK, 0),
]


@pytest.mark.parametrize(
    ("head", "base", "head_repo", "code"),
    SIMULATED_REPOS,
    ids=[f"{repo}:{head}->{base}" for head, base, repo, _ in SIMULATED_REPOS],
)
def test_simulated_pull_request_with_repositories(head: str, base: str, head_repo: str, code: int) -> None:
    args = ["--base", base, "--head", head, "--base-repo", REPO, "--head-repo", head_repo]
    result = run_gate("check_branch_flow.py", *args)
    assert result.returncode == code, result.stdout


def test_simulated_pull_request_without_repositories_is_in_the_base_repository() -> None:
    result = run_gate("check_branch_flow.py", "--base", "main", "--head", "release/0.1")
    assert result.returncode == 0, result.stdout
    assert "the head is in the base repository" in result.stdout


def test_push_event_passes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "event.json"
    path.write_text(json.dumps({"ref": "refs/heads/main", "before": "a" * 40, "after": "b" * 40}), encoding="utf-8")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(path))
    result = run_gate("check_branch_flow.py")
    assert result.returncode == 0, result.stdout
    assert "the event push is not a pull request" in result.stdout


def test_local_run_without_an_event_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_EVENT_NAME", raising=False)
    monkeypatch.delenv("GITHUB_EVENT_PATH", raising=False)
    result = run_gate("check_branch_flow.py")
    assert result.returncode == 0, result.stdout
    assert "no GitHub Actions event" in result.stdout


WRONG_ARGUMENTS = [
    ["--base", "main"],
    ["--head", "x"],
    ["--other"],
    ["--base", "a", "--base", "b"],
    ["--base-repo", "a/b", "--head-repo", "c/d"],
    ["--base", "main", "--head", "x", "--head-repo", "c/d"],
    ["--base", "main", "--head", "x", "--base-repo"],
]


@pytest.mark.parametrize("args", WRONG_ARGUMENTS)
def test_wrong_arguments_are_an_error(args: list[str]) -> None:
    result = run_gate("check_branch_flow.py", *args)
    assert result.returncode == 2, result.stdout


def test_pull_request_event_without_refs_is_an_error(tmp_path: Path) -> None:
    path = tmp_path / "event.json"
    path.write_text(json.dumps({"pull_request": {"base": {"sha": "a" * 40}}}), encoding="utf-8")
    with pytest.raises(GateError):
        check_branch_flow.pull_request_from_event({"GITHUB_EVENT_NAME": "pull_request", "GITHUB_EVENT_PATH": str(path)})
