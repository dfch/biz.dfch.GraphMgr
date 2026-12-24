# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

"""Tests of the gate check-branch-flow (feat-25-ci-foundation, REQ-014, ACC-010).

The gate reads the base and head ref of a pull request from the event payload of GitHub
Actions, as commit-check does; the tests write such a payload. `main` takes only pull
requests from `release/*`; the other bases are not restricted.
"""

import json
from pathlib import Path

import check_branch_flow
import pytest
from _lib import GateError
from conftest import run_gate

CASES = [
    ("release/0.1", "main", 0),
    ("feat-x", "main", 1),
    ("dev", "main", 1),
    ("release/", "main", 1),
    ("feat-x", "dev", 0),
    ("hotfix-x", "release/0.1", 0),
]


def pull_request_env(tmp_path: Path, head: str, base: str) -> dict[str, str]:
    """Write a pull_request payload as GitHub Actions does; return the environment."""
    path = tmp_path / "event.json"
    payload = {"pull_request": {"base": {"ref": base, "sha": "a" * 40}, "head": {"ref": head, "sha": "b" * 40}}}
    path.write_text(json.dumps(payload), encoding="utf-8")
    return {"GITHUB_EVENT_NAME": "pull_request", "GITHUB_EVENT_PATH": str(path)}


@pytest.mark.parametrize(("head", "base", "code"), CASES, ids=[f"{head}->{base}" for head, base, _ in CASES])
def test_pull_request_event(head: str, base: str, code: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for name, value in pull_request_env(tmp_path, head, base).items():
        monkeypatch.setenv(name, value)
    result = run_gate("check_branch_flow.py")
    assert result.returncode == code, result.stdout
    assert f"pull request {head} -> {base}" in result.stdout
    if code:
        assert "must come from a release/* branch" in result.stdout


@pytest.mark.parametrize(("head", "base", "code"), CASES, ids=[f"{head}->{base}" for head, base, _ in CASES])
def test_simulated_pull_request(head: str, base: str, code: int) -> None:
    result = run_gate("check_branch_flow.py", "--base", base, "--head", head)
    assert result.returncode == code, result.stdout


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


@pytest.mark.parametrize("args", [["--base", "main"], ["--head", "x"], ["--other"], ["--base", "a", "--base", "b"]])
def test_wrong_arguments_are_an_error(args: list[str]) -> None:
    result = run_gate("check_branch_flow.py", *args)
    assert result.returncode == 2, result.stdout


def test_pull_request_event_without_refs_is_an_error(tmp_path: Path) -> None:
    path = tmp_path / "event.json"
    path.write_text(json.dumps({"pull_request": {"base": {"sha": "a" * 40}}}), encoding="utf-8")
    with pytest.raises(GateError):
        check_branch_flow.refs_from_event({"GITHUB_EVENT_NAME": "pull_request", "GITHUB_EVENT_PATH": str(path)})
