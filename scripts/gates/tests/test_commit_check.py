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
    found = commit_check.event_range(event(tmp_path, "pull_request", payload))
    assert found == (f"{'a' * 40}..{'b' * 40}", None)


def test_range_of_a_pull_request_target(tmp_path: Path) -> None:
    payload = {"pull_request": {"base": {"sha": "a" * 40}, "head": {"sha": "b" * 40}}}
    found = commit_check.event_range(event(tmp_path, "pull_request_target", payload))
    assert found == (f"{'a' * 40}..{'b' * 40}", None)


def test_range_of_a_push(tmp_path: Path) -> None:
    payload = {"ref": "refs/heads/dev", "before": "c" * 40, "after": "d" * 40}
    found = commit_check.event_range(event(tmp_path, "push", payload))
    assert found == (f"{'c' * 40}..{'d' * 40}", "refs/remotes/origin/dev")


def test_range_of_a_new_branch(tmp_path: Path) -> None:
    payload = {"ref": "refs/heads/release/0.1", "before": "0" * 40, "after": "d" * 40}
    found = commit_check.event_range(event(tmp_path, "push", payload))
    assert found == ("d" * 40, "refs/remotes/origin/release/0.1")


def test_pushed_ref_comes_from_github_ref_first(tmp_path: Path) -> None:
    payload = {"ref": "refs/heads/dev", "before": "c" * 40, "after": "d" * 40}
    environ = {**event(tmp_path, "push", payload), "GITHUB_REF": "refs/heads/release/0.1"}
    found = commit_check.event_range(environ)
    assert found is not None and found.pushed_ref == "refs/remotes/origin/release/0.1"


@pytest.mark.parametrize("ref", [None, "refs/tags/v0.1.0", "refs/heads/"], ids=["none", "tag", "empty"])
def test_push_without_a_branch_ref_is_an_error(ref: str | None, tmp_path: Path) -> None:
    payload: dict[str, object] = {"before": "c" * 40, "after": "d" * 40}
    if ref is not None:
        payload["ref"] = ref
    with pytest.raises(GateError, match="no branch ref"):
        commit_check.event_range(event(tmp_path, "push", payload))


def test_range_outside_github_actions() -> None:
    assert commit_check.event_range({}) is None


def test_range_of_another_event_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(GateError):
        commit_check.event_range(event(tmp_path, "schedule", {}))


@pytest.mark.parametrize("name", ["pull_request", "pull_request_target", "push"])
def test_event_without_a_payload_fails_closed(name: str, repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """S1: a pull request or push event without its payload is an error, not the default range."""
    monkeypatch.setenv("GITHUB_EVENT_NAME", name)
    monkeypatch.delenv("GITHUB_EVENT_PATH", raising=False)
    result = run_gate("commit_check.py", "--config", CONFIG, cwd=repo)
    assert result.returncode == 2, result.stdout
    assert "GITHUB_EVENT_PATH is not set" in result.stdout


@pytest.mark.parametrize("name", ["pull_request", "pull_request_target", "push"])
@pytest.mark.parametrize("content", [None, "", "{not json", "[]"], ids=["missing", "empty", "broken", "not-an-object"])
def test_unreadable_payload_fails_closed(
    name: str, content: str | None, repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "event.json"
    if content is not None:
        path.write_text(content, encoding="utf-8")
    monkeypatch.setenv("GITHUB_EVENT_NAME", name)
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(path))
    result = run_gate("commit_check.py", "--config", CONFIG, cwd=repo)
    assert result.returncode == 2, result.stdout


# The commits already on a protected branch (origin/dev, origin/main, origin/release/*) are
# skipped (owner decision 3 of 2026-12-24, Task 157.100). The temporary repository has no
# remote; `git update-ref refs/remotes/origin/<branch>` makes the remote-tracking refs that
# a checkout with `fetch-depth: 0` has in CI.


def commit(repo: Path, message: str) -> str:
    """Make an empty commit; return its SHA."""
    git(repo, "commit", "-q", "--allow-empty", "-m", message)
    return git(repo, "rev-parse", "HEAD").strip()


def test_bad_commit_already_on_dev_is_skipped(repo: Path) -> None:
    base = git(repo, "rev-parse", "HEAD").strip()
    commit(repo, "A bad old message")
    git(repo, "update-ref", "refs/remotes/origin/dev", "HEAD")
    commit(repo, "docs(feat-25): a new good message")
    result = run_gate("commit_check.py", f"{base}..HEAD", "--config", CONFIG, cwd=repo)
    assert result.returncode == 0, result.stdout
    assert "protected refs (their commits are skipped): origin/dev" in result.stdout
    assert "checked: 1, failed: 0" in result.stdout
    assert "A bad old message" not in result.stdout


def test_bad_new_commit_on_a_pull_request_branch_fails(repo: Path) -> None:
    git(repo, "update-ref", "refs/remotes/origin/dev", "HEAD")
    git(repo, "switch", "-q", "-c", "feat-x")
    commit(repo, "docs(feat-x): a good message")
    commit(repo, "A bad new message")
    result = run_gate("commit_check.py", "origin/dev..HEAD", "--config", CONFIG, cwd=repo)
    assert result.returncode == 1, result.stdout
    assert "checked: 2, failed: 1" in result.stdout
    assert "FAIL" in result.stdout and "A bad new message" in result.stdout


def test_first_release_pull_request_to_main_passes(repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """release/0.1 -> main: main is far behind, the old bad commit is on origin/dev (the first release)."""
    main = git(repo, "rev-parse", "HEAD").strip()
    git(repo, "update-ref", "refs/remotes/origin/main", main)
    commit(repo, "Import GraphMgr design and specs from RelMgr")
    for number in range(3):
        commit(repo, f"docs(feat-{number}): a good message")
    git(repo, "update-ref", "refs/remotes/origin/dev", "HEAD")
    git(repo, "switch", "-q", "-c", "release/0.1")
    head = commit(repo, "build(release): set the version to 0.1.0")
    git(repo, "update-ref", "refs/remotes/origin/release/0.1", head)
    payload = {"pull_request": {"base": {"sha": main, "ref": "main"}, "head": {"sha": head, "ref": "release/0.1"}}}
    for name, value in event(tmp_path, "pull_request", payload).items():
        monkeypatch.setenv(name, value)
    result = run_gate("commit_check.py", "--config", CONFIG, cwd=repo)
    assert result.returncode == 0, result.stdout
    assert "origin/dev, origin/main, origin/release/0.1" in result.stdout
    assert "checked: 0, failed: 0" in result.stdout
    assert "nothing to check" in result.stdout


def use_event(monkeypatch: pytest.MonkeyPatch, environ: dict[str, str], ref: str | None = None) -> None:
    """Set the event of GitHub Actions; for a push also GITHUB_REF (CI sets its own value)."""
    for name, value in environ.items():
        monkeypatch.setenv(name, value)
    if ref is None:
        monkeypatch.delenv("GITHUB_REF", raising=False)
    else:
        monkeypatch.setenv("GITHUB_REF", ref)


def test_push_range_already_on_another_protected_branch_passes(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A push to main (a release merge) whose commits are all on origin/dev has nothing to check."""
    before = git(repo, "rev-parse", "HEAD").strip()
    commit(repo, "A bad old message")
    after = commit(repo, "docs(feat-25): a good message")
    git(repo, "update-ref", "refs/remotes/origin/dev", after)
    git(repo, "update-ref", "refs/remotes/origin/main", after)
    use_event(monkeypatch, event(tmp_path, "push", {"before": before, "after": after}), "refs/heads/main")
    result = run_gate("commit_check.py", "--config", CONFIG, cwd=repo)
    assert result.returncode == 0, result.stdout
    assert "push to origin/main; its own ref is not used to skip commits" in result.stdout
    assert "protected refs (their commits are skipped): origin/dev\n" in result.stdout
    assert "checked: 0, failed: 0" in result.stdout


def test_push_to_dev_after_a_merge_checks_the_merged_commits(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A merge into dev: the commits of the feature branch are checked again (they passed in the pull request)."""
    before = git(repo, "rev-parse", "HEAD").strip()
    git(repo, "update-ref", "refs/remotes/origin/main", before)
    git(repo, "switch", "-q", "-c", "feat-x")
    commit(repo, "docs(feat-x): a good message")
    commit(repo, "fix(feat-x): another good message")
    git(repo, "switch", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "--no-edit", "-m", "Merge pull request #2 from user/feat-x", "feat-x")
    after = git(repo, "rev-parse", "HEAD").strip()
    git(repo, "update-ref", "refs/remotes/origin/dev", after)
    use_event(monkeypatch, event(tmp_path, "push", {"before": before, "after": after}), "refs/heads/dev")
    result = run_gate("commit_check.py", "--config", CONFIG, cwd=repo)
    assert result.returncode == 0, result.stdout
    assert "protected refs (their commits are skipped): origin/main\n" in result.stdout
    assert "checked: 2, failed: 0" in result.stdout


def test_push_creating_a_release_branch_from_the_dev_tip_passes(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """SOP step 2: release/x from the dev tip; every commit of the new-branch range `after` is on origin/dev."""
    commit(repo, "A bad old message")
    tip = commit(repo, "docs(feat-25): the dev tip")
    git(repo, "update-ref", "refs/remotes/origin/dev", tip)
    git(repo, "update-ref", "refs/remotes/origin/release/x", tip)
    payload = {"ref": "refs/heads/release/x", "before": "0" * 40, "after": tip}
    use_event(monkeypatch, event(tmp_path, "push", payload), "refs/heads/release/x")
    result = run_gate("commit_check.py", "--config", CONFIG, cwd=repo)
    assert result.returncode == 0, result.stdout
    assert f"range {tip}, 0 non-merge commit(s)" in result.stdout
    assert "protected refs (their commits are skipped): origin/dev\n" in result.stdout
    assert "checked: 0, failed: 0" in result.stdout


def test_push_creating_a_release_branch_with_a_bad_new_commit_fails(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Probe T5: the admin creates release/x whose tip is a new, unchecked commit; its own ref must not hide it."""
    git(repo, "update-ref", "refs/remotes/origin/dev", "HEAD")
    git(repo, "switch", "-q", "-c", "release/x")
    tip = commit(repo, "A bad new message on the release branch")
    git(repo, "update-ref", "refs/remotes/origin/release/x", tip)
    payload = {"ref": "refs/heads/release/x", "before": "0" * 40, "after": tip}
    use_event(monkeypatch, event(tmp_path, "push", payload), "refs/heads/release/x")
    result = run_gate("commit_check.py", "--config", CONFIG, cwd=repo)
    assert result.returncode == 1, result.stdout
    assert "checked: 1, failed: 1" in result.stdout
    assert "A bad new message on the release branch" in result.stdout


def test_push_creating_a_release_branch_checks_every_new_commit(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Task 159.150: release/x created with 2 new commits; the lower (older) one is bad and is named."""
    commit(repo, "A bad old message")
    git(repo, "update-ref", "refs/remotes/origin/dev", "HEAD")
    git(repo, "switch", "-q", "-c", "release/x")
    bad = commit(repo, "A bad new message below the tip")
    tip = commit(repo, "docs(feat-25): a good new message at the tip")
    git(repo, "update-ref", "refs/remotes/origin/release/x", tip)
    payload = {"ref": "refs/heads/release/x", "before": "0" * 40, "after": tip}
    use_event(monkeypatch, event(tmp_path, "push", payload), "refs/heads/release/x")
    result = run_gate("commit_check.py", "--config", CONFIG, cwd=repo)
    assert result.returncode == 1, result.stdout
    assert f"range {tip}, 2 non-merge commit(s)" in result.stdout
    assert "checked: 2, failed: 1" in result.stdout
    assert f"FAIL  {bad[:12]} A bad new message below the tip" in result.stdout
    assert "A bad old message" not in result.stdout


def test_push_creating_a_release_branch_with_good_new_commits_passes(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Task 159.150: release/x created with 2 new good commits; both are checked."""
    git(repo, "update-ref", "refs/remotes/origin/dev", "HEAD")
    git(repo, "switch", "-q", "-c", "release/x")
    commit(repo, "build(release): a good new message")
    tip = commit(repo, "docs(feat-25): another good new message")
    git(repo, "update-ref", "refs/remotes/origin/release/x", tip)
    payload = {"ref": "refs/heads/release/x", "before": "0" * 40, "after": tip}
    use_event(monkeypatch, event(tmp_path, "push", payload), "refs/heads/release/x")
    result = run_gate("commit_check.py", "--config", CONFIG, cwd=repo)
    assert result.returncode == 0, result.stdout
    assert "checked: 2, failed: 0" in result.stdout


def test_first_push_of_a_branch_without_another_protected_ref_checks_the_whole_history(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Task 159.150, fail closed: the first push of dev in a new repository checks every commit."""
    commit(repo, "A bad old message")
    tip = commit(repo, "docs(feat-25): a good message")
    git(repo, "update-ref", "refs/remotes/origin/dev", tip)
    payload = {"ref": "refs/heads/dev", "before": "0" * 40, "after": tip}
    use_event(monkeypatch, event(tmp_path, "push", payload), "refs/heads/dev")
    result = run_gate("commit_check.py", "--config", CONFIG, cwd=repo)
    assert result.returncode == 1, result.stdout
    assert "protected refs (their commits are skipped): none found" in result.stdout
    assert "checked: 3, failed: 1" in result.stdout


def test_push_to_a_release_branch_with_a_bad_new_commit_fails(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An update of an existing release/x (before..after) whose new commit is on no other protected branch."""
    git(repo, "update-ref", "refs/remotes/origin/dev", "HEAD")
    before = git(repo, "rev-parse", "HEAD").strip()
    tip = commit(repo, "A bad new message")
    git(repo, "update-ref", "refs/remotes/origin/release/x", tip)
    payload = {"ref": "refs/heads/release/x", "before": before, "after": tip}
    use_event(monkeypatch, event(tmp_path, "push", payload), "refs/heads/release/x")
    result = run_gate("commit_check.py", "--config", CONFIG, cwd=repo)
    assert result.returncode == 1, result.stdout
    assert "checked: 1, failed: 1" in result.stdout


def test_pull_request_keeps_the_full_exclusion(repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A pull request event uses every protected ref, also the ref of its own head branch."""
    base = git(repo, "rev-parse", "HEAD").strip()
    git(repo, "update-ref", "refs/remotes/origin/main", base)
    head = commit(repo, "A bad message already on release/x")
    git(repo, "update-ref", "refs/remotes/origin/release/x", head)
    payload = {"pull_request": {"base": {"sha": base}, "head": {"sha": head}}}
    use_event(monkeypatch, event(tmp_path, "pull_request", payload))
    result = run_gate("commit_check.py", "--config", CONFIG, cwd=repo)
    assert result.returncode == 0, result.stdout
    assert "origin/main, origin/release/x" in result.stdout
    assert "checked: 0, failed: 0" in result.stdout


def test_pull_request_whose_base_is_not_in_the_clone_fails_closed(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """G6: a base SHA that the clone does not have stops the gate (exit 2), it does not pass."""
    head = commit(repo, "docs(feat-25): a good message")
    payload = {"pull_request": {"base": {"sha": "e" * 40}, "head": {"sha": head}}}
    use_event(monkeypatch, event(tmp_path, "pull_request", payload))
    result = run_gate("commit_check.py", "--config", CONFIG, cwd=repo)
    assert result.returncode == 2, result.stdout


@pytest.mark.parametrize("name", ["dev-x", "releases/x", "release-x", "mainline", "feature/dev"])
def test_refs_that_only_look_protected_do_not_match(name: str, repo: Path) -> None:
    """G6: only origin/dev, origin/main and origin/release/<name> are protected."""
    commit(repo, "A bad message")
    git(repo, "update-ref", f"refs/remotes/origin/{name}", "HEAD")
    assert commit_check.protected_refs(repo) == []
    result = run_gate("commit_check.py", "HEAD~1..HEAD", "--config", CONFIG, cwd=repo)
    assert result.returncode == 1, result.stdout
    assert "protected refs (their commits are skipped): none found" in result.stdout


def test_without_protected_refs_every_commit_is_checked(repo: Path) -> None:
    commit(repo, "A bad message")
    result = run_gate("commit_check.py", "HEAD~1..HEAD", "--config", CONFIG, cwd=repo)
    assert result.returncode == 1, result.stdout
    assert "protected refs (their commits are skipped): none found" in result.stdout
    assert "checked: 1, failed: 1" in result.stdout


def test_protected_ref_without_its_commit_is_left_out(repo: Path) -> None:
    """A ref whose commit is not in the clone (as in a shallow clone) does not stop the gate."""
    commit(repo, "docs(feat-25): a good message")
    git(repo, "update-ref", "refs/remotes/origin/release/0.1", "HEAD")
    refs = repo / ".git" / "refs" / "remotes" / "origin" / "release"
    (refs / "0.1").write_text("f" * 40 + "\n", encoding="utf-8")
    result = run_gate("commit_check.py", "HEAD~1..HEAD", "--config", CONFIG, cwd=repo)
    assert result.returncode == 0, result.stdout
    assert "refs/remotes/origin/release/0.1 left out" in result.stdout
    assert "checked: 1, failed: 0" in result.stdout
