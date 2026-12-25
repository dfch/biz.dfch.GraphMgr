# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

"""Tests of the gate check-branch-flow (feat-25-ci-foundation, REQ-014, ACC-010).

The gate takes the pull request number and the repository from the event payload of
GitHub Actions and reads the current base and head (refs and repositories) from the REST
API (owner decision G1 of 2026-12-25, Phase 159). The tests write such a payload and serve
the API from a local HTTP server (`fake_api`; $GITHUB_API_URL points to it). By default
the server answers with the `pull_request` object of the payload, so the current state
equals the payload; a test can store another state or an error. `main` takes only pull
requests from `release/*` of its own repository; the other bases are not restricted.
fixtures/branch-flow/ holds full payloads (Phase 158): `edited` events whose base was
changed (`changes.base.ref.from`), and pull requests from a fork; the prefix of the file
name is the expected result (pass-* or fail-*).
"""

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import check_branch_flow
import pytest
from _lib import GateError
from conftest import FIXTURES, run_gate

REPO = "dfch/biz.dfch.GraphMgr"
FORK = "contributor/biz.dfch.GraphMgr"
TOKEN = "test-token"
NUMBER = 7
PAYLOADS = sorted((FIXTURES / "branch-flow").glob("*.json"))
# branch-flow.yml uses pull_request_target since Phase 159; the gate also takes pull_request.
EVENT = "pull_request_target"

CASES = [
    ("release/0.1", "main", 0),
    ("feat-x", "main", 1),
    ("dev", "main", 1),
    ("release/", "main", 1),
    ("feat-x", "dev", 0),
    ("hotfix-x", "release/0.1", 0),
]


class FakeApi:
    """A local stand-in for `GET /repos/{owner}/{repo}/pulls/{number}` of the REST API."""

    def __init__(self) -> None:
        # path -> (HTTP status, body); a path that is not here answers 404.
        self.answers: dict[str, tuple[int, bytes]] = {}
        self.requests: list[tuple[str, str | None]] = []
        api = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                api.requests.append((self.path, self.headers.get("Authorization")))
                status, body = api.answers.get(self.path, (404, b'{"message": "Not Found"}'))
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args: Any) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def serve(self, pull: dict[str, Any] | None, status: int = 200, raw: bytes | None = None) -> None:
        """Answer the pull request NUMBER of REPO with this object (or the raw body)."""
        body = raw if raw is not None else json.dumps(pull).encode("utf-8")
        self.answers[f"/repos/{REPO}/pulls/{NUMBER}"] = (status, body)

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def fake_api(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeApi]:
    """The fake API with $GITHUB_API_URL and $GITHUB_TOKEN set for the gate."""
    api = FakeApi()
    monkeypatch.setenv("GITHUB_API_URL", api.url)
    monkeypatch.setenv("GITHUB_TOKEN", TOKEN)
    yield api
    api.close()


def pull_request(head: str, base: str, head_repo: str | None = REPO) -> dict[str, Any]:
    """A pull request object as the payload and the REST API have it."""
    return {
        "number": NUMBER,
        "base": {"ref": base, "sha": "a" * 40, "repo": {"full_name": REPO}},
        "head": {"ref": head, "sha": "b" * 40, "repo": {"full_name": head_repo} if head_repo else None},
    }


def write_event(tmp_path: Path, payload: dict[str, Any], name: str = EVENT) -> dict[str, str]:
    """Write an event payload as GitHub Actions does; return the environment."""
    path = tmp_path / "event.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return {"GITHUB_EVENT_NAME": name, "GITHUB_EVENT_PATH": str(path)}


def pull_request_env(
    tmp_path: Path, api: FakeApi, head: str, base: str, head_repo: str | None = REPO, name: str = EVENT
) -> dict[str, str]:
    """Write a pull request payload and serve the same pull request from the fake API."""
    pull = pull_request(head, base, head_repo)
    api.serve(pull)
    return write_event(tmp_path, {"number": NUMBER, "pull_request": pull, "repository": {"full_name": REPO}}, name)


def use_env(monkeypatch: pytest.MonkeyPatch, environ: dict[str, str]) -> None:
    for name, value in environ.items():
        monkeypatch.setenv(name, value)


EVENT_NAMES = ["pull_request_target", "pull_request"]


@pytest.mark.parametrize("name", EVENT_NAMES)
@pytest.mark.parametrize(("head", "base", "code"), CASES, ids=[f"{head}->{base}" for head, base, _ in CASES])
def test_pull_request_event(
    head: str, base: str, code: int, name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_api: FakeApi
) -> None:
    use_env(monkeypatch, pull_request_env(tmp_path, fake_api, head, base, name=name))
    result = run_gate("check_branch_flow.py")
    assert result.returncode == code, result.stdout
    assert f"pull request {head} -> {base} (from the REST API, current state)" in result.stdout
    assert fake_api.requests == [(f"/repos/{REPO}/pulls/{NUMBER}", f"Bearer {TOKEN}")]
    if code:
        assert "must come from a release/* branch" in result.stdout


@pytest.mark.parametrize(("head", "base", "code"), CASES, ids=[f"{head}->{base}" for head, base, _ in CASES])
def test_simulated_pull_request(head: str, base: str, code: int, monkeypatch: pytest.MonkeyPatch) -> None:
    """The local simulation needs no API and no token."""
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    result = run_gate("check_branch_flow.py", "--base", base, "--head", head)
    assert result.returncode == code, result.stdout


@pytest.mark.parametrize("path", PAYLOADS, ids=[path.stem for path in PAYLOADS])
def test_event_payload(path: Path, monkeypatch: pytest.MonkeyPatch, fake_api: FakeApi) -> None:
    """The fixture payloads, with the API answering the same pull request as the payload."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    fake_api.serve(payload["pull_request"])
    use_env(monkeypatch, {"GITHUB_EVENT_NAME": EVENT, "GITHUB_EVENT_PATH": str(path)})
    result = run_gate("check_branch_flow.py")
    expected = 0 if path.name.startswith("pass-") else 1
    assert result.returncode == expected, result.stdout


def test_edited_event_checks_the_current_base(monkeypatch: pytest.MonkeyPatch, fake_api: FakeApi) -> None:
    """A base changed from dev to main is checked against main, the base of the pull request now."""
    path = FIXTURES / "branch-flow" / "fail-edited-base-changed-to-main.json"
    fake_api.serve(json.loads(path.read_text(encoding="utf-8"))["pull_request"])
    environ = {"GITHUB_EVENT_NAME": EVENT, "GITHUB_EVENT_PATH": str(path)}
    pull = check_branch_flow.pull_request_from_event({**environ, "GITHUB_API_URL": fake_api.url, "GITHUB_TOKEN": TOKEN})
    assert pull is not None
    assert (pull.base, pull.base_from) == ("main", "dev")
    use_env(monkeypatch, environ)
    result = run_gate("check_branch_flow.py")
    assert result.returncode == 1, result.stdout
    assert "the base was changed from dev to main; the gate checks main" in result.stdout
    assert "must come from a release/* branch" in result.stdout


def test_stale_payload_base_dev_with_current_base_main_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_api: FakeApi
) -> None:
    """G1: the payload says feat-x -> dev, but the base is main now (a re-run after a base change)."""
    use_env(monkeypatch, pull_request_env(tmp_path, fake_api, "feat-x", "dev"))
    fake_api.serve(pull_request("feat-x", "main"))
    result = run_gate("check_branch_flow.py")
    assert result.returncode == 1, result.stdout
    assert "the event payload says feat-x -> dev; the gate checks the current pull request feat-x -> main" in (
        result.stdout
    )
    assert "must come from a release/* branch" in result.stdout


def test_stale_payload_head_repository_is_not_trusted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_api: FakeApi
) -> None:
    """The repositories come from the API too: a payload with the own repository does not hide a fork."""
    use_env(monkeypatch, pull_request_env(tmp_path, fake_api, "release/x", "main"))
    fake_api.serve(pull_request("release/x", "main", head_repo=FORK))
    result = run_gate("check_branch_flow.py")
    assert result.returncode == 1, result.stdout
    assert f"must come from the repository {REPO}, not from {FORK}" in result.stdout


def test_current_base_dev_after_a_payload_base_main_passes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_api: FakeApi
) -> None:
    use_env(monkeypatch, pull_request_env(tmp_path, fake_api, "feat-x", "main"))
    fake_api.serve(pull_request("feat-x", "dev"))
    result = run_gate("check_branch_flow.py")
    assert result.returncode == 0, result.stdout


API_ERRORS = [
    ("not-found", 404, None),
    ("server-error", 500, None),
    ("no-json", 200, b"<html>"),
    ("other-pull-request", 200, json.dumps({"number": NUMBER + 1}).encode("utf-8")),
    ("no-refs", 200, json.dumps({"number": NUMBER, "base": {}, "head": {}}).encode("utf-8")),
]


@pytest.mark.parametrize(("status", "raw"), [(s, r) for _, s, r in API_ERRORS], ids=[i for i, _, _ in API_ERRORS])
def test_api_error_fails_closed(
    status: int, raw: bytes | None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_api: FakeApi
) -> None:
    use_env(monkeypatch, pull_request_env(tmp_path, fake_api, "release/0.1", "main"))
    fake_api.serve(None, status=status, raw=raw if raw is not None else b'{"message": "error"}')
    result = run_gate("check_branch_flow.py")
    assert result.returncode == 2, result.stdout
    assert "ERROR:" in result.stdout


def test_without_a_token_fails_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_api: FakeApi) -> None:
    use_env(monkeypatch, pull_request_env(tmp_path, fake_api, "release/0.1", "main"))
    monkeypatch.delenv("GITHUB_TOKEN")
    result = run_gate("check_branch_flow.py")
    assert result.returncode == 2, result.stdout
    assert "GITHUB_TOKEN is not set" in result.stdout
    assert fake_api.requests == []


def test_unreachable_api_fails_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_api: FakeApi) -> None:
    use_env(monkeypatch, pull_request_env(tmp_path, fake_api, "release/0.1", "main"))
    url = fake_api.url
    fake_api.close()
    monkeypatch.setenv("GITHUB_API_URL", url)
    result = run_gate("check_branch_flow.py")
    assert result.returncode == 2, result.stdout
    assert "failed" in result.stdout


@pytest.mark.parametrize("name", ["pull_request_target", "pull_request", "push"])
def test_event_without_a_payload_fails_closed(name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """S1: a pull request or push event whose payload is missing is an error, not a pass."""
    monkeypatch.setenv("GITHUB_EVENT_NAME", name)
    monkeypatch.delenv("GITHUB_EVENT_PATH", raising=False)
    result = run_gate("check_branch_flow.py")
    assert result.returncode == 2, result.stdout
    assert "GITHUB_EVENT_PATH is not set" in result.stdout


@pytest.mark.parametrize("name", ["pull_request_target", "pull_request", "push"])
@pytest.mark.parametrize("content", ["", "{not json", "[]"], ids=["empty", "broken", "not-an-object"])
def test_unreadable_payload_fails_closed(
    name: str, content: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "event.json"
    path.write_text(content, encoding="utf-8")
    use_env(monkeypatch, {"GITHUB_EVENT_NAME": name, "GITHUB_EVENT_PATH": str(path)})
    result = run_gate("check_branch_flow.py")
    assert result.returncode == 2, result.stdout


def test_missing_payload_file_fails_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    use_env(monkeypatch, {"GITHUB_EVENT_NAME": EVENT, "GITHUB_EVENT_PATH": str(tmp_path / "missing.json")})
    result = run_gate("check_branch_flow.py")
    assert result.returncode == 2, result.stdout


def test_pull_request_event_without_a_number_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_api: FakeApi
) -> None:
    pull = pull_request("release/0.1", "main")
    del pull["number"]
    use_env(monkeypatch, write_event(tmp_path, {"pull_request": pull, "repository": {"full_name": REPO}}))
    result = run_gate("check_branch_flow.py")
    assert result.returncode == 2, result.stdout
    assert "no pull request number" in result.stdout


def test_fork_release_branch_into_main_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_api: FakeApi
) -> None:
    use_env(monkeypatch, pull_request_env(tmp_path, fake_api, "release/x", "main", head_repo=FORK))
    result = run_gate("check_branch_flow.py")
    assert result.returncode == 1, result.stdout
    assert f"must come from the repository {REPO}, not from {FORK}" in result.stdout
    assert "must come from a release/* branch" not in result.stdout


def test_head_without_a_repository_into_main_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_api: FakeApi
) -> None:
    """A deleted fork has `head.repo` null; the gate cannot confirm the repository, so it fails."""
    use_env(monkeypatch, pull_request_env(tmp_path, fake_api, "release/x", "main", head_repo=None))
    result = run_gate("check_branch_flow.py")
    assert result.returncode == 1, result.stdout
    assert "a deleted fork?" in result.stdout


def test_fork_into_dev_passes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_api: FakeApi) -> None:
    use_env(monkeypatch, pull_request_env(tmp_path, fake_api, "feat-x", "dev", head_repo=FORK))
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
    payload = {"ref": "refs/heads/main", "before": "a" * 40, "after": "b" * 40}
    use_env(monkeypatch, write_event(tmp_path, payload, name="push"))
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


def test_invalid_repository_name_is_an_error(tmp_path: Path) -> None:
    payload = {"number": NUMBER, "pull_request": pull_request("x", "main"), "repository": {"full_name": "a/b/../c"}}
    environ = write_event(tmp_path, payload)
    with pytest.raises(GateError, match="no valid repository name"):
        check_branch_flow.pull_request_from_event({**environ, "GITHUB_TOKEN": TOKEN})
