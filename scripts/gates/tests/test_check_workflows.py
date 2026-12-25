# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

"""Tests of the gates check-workflows and workflow-scan (feat-25-ci-foundation, REQ-005, REQ-006).

The fixtures are in fixtures/workflows/: good.yml passes both gates, and every good*.yml
passes check-workflows (good-pull-request-target.yml: a pull_request_target workflow that
checks out the default branch, Phase 159); each bad-*.yml fails
check-workflows with the text in bad-*.expect.txt (the shape check or actionlint with
shellcheck); scan-bad-*.yml fails workflow-scan (zizmor). fixtures/dependabot/<case>/
holds a dependabot.yml (zizmor knows it by its name): good/ passes workflow-scan, bad-*/
fails it. actionlint runs in Docker and zizmor with uvx, as in the gates.
"""

import shutil
from pathlib import Path

import check_workflows
import pytest
import workflow_scan
from conftest import FIXTURES, run_gate

WORKFLOWS = FIXTURES / "workflows"
DEPENDABOT = FIXTURES / "dependabot"
BAD = sorted(WORKFLOWS.glob("bad-*.yml"))
GOOD = sorted(WORKFLOWS.glob("good*.yml"))


@pytest.mark.parametrize("path", GOOD, ids=[path.name for path in GOOD])
def test_good_workflow_passes(path: Path) -> None:
    result = run_gate("check_workflows.py", path)
    assert result.returncode == 0, result.stdout
    assert "0 problem(s) in the shape" in result.stdout
    assert "actionlint exit code 0" in result.stdout


@pytest.mark.parametrize("path", BAD, ids=[path.name for path in BAD])
def test_bad_workflow_fails(path: Path) -> None:
    expected = path.with_suffix(".expect.txt").read_text(encoding="utf-8").strip()
    result = run_gate("check_workflows.py", path)
    assert result.returncode == 1, result.stdout
    assert expected in result.stdout


TRIGGERS = [
    ({"on": "pull_request_target"}, {"pull_request_target"}),
    ({True: ["push", "pull_request_target"]}, {"push", "pull_request_target"}),
    ({True: {"pull_request_target": {"types": ["edited"]}}}, {"pull_request_target"}),
    ({}, set()),
]


@pytest.mark.parametrize(("data", "expected"), TRIGGERS, ids=["text", "list", "mapping", "none"])
def test_triggers_of(data: dict[object, object], expected: set[str]) -> None:
    assert check_workflows.triggers_of(data) == expected


def test_checkout_rule_applies_only_to_pull_request_target() -> None:
    """A pull_request workflow runs the code of the pull request anyway; the rule is for pull_request_target."""
    job = {
        "steps": [
            {"uses": "actions/checkout@" + "0" * 40, "with": {"ref": "${{ github.head_ref }}"}},
            {"run": "just validate"},
        ]
    }
    assert check_workflows.job_problems("w", "validate", job, {"validate"}) == []
    problems = check_workflows.job_problems("w", "validate", job, {"validate"}, pull_request_target=True)
    assert len(problems) == 2, problems


def test_no_workflows_passes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(check_workflows, "REPO_ROOT", tmp_path)
    assert check_workflows.main([]) == 0
    assert "no workflows" in capsys.readouterr().out


def test_good_workflow_passes_zizmor() -> None:
    result = run_gate("workflow_scan.py", WORKFLOWS / "good.yml")
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize("path", sorted(WORKFLOWS.glob("scan-bad-*.yml")), ids=lambda path: path.name)
def test_bad_workflow_fails_zizmor(path: Path) -> None:
    result = run_gate("workflow_scan.py", path)
    assert result.returncode != 0, result.stdout


def test_no_workflows_passes_zizmor(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(workflow_scan, "REPO_ROOT", tmp_path)
    assert workflow_scan.main([]) == 0
    assert "no workflows" in capsys.readouterr().out


def test_good_dependabot_passes_zizmor() -> None:
    result = run_gate("workflow_scan.py", DEPENDABOT / "good" / "dependabot.yml")
    assert result.returncode == 0, result.stdout


def test_dependabot_without_cooldown_fails_zizmor() -> None:
    result = run_gate("workflow_scan.py", DEPENDABOT / "bad-cooldown" / "dependabot.yml")
    assert result.returncode != 0, result.stdout
    assert "dependabot-cooldown" in result.stdout


def test_gate_scans_the_dependabot_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Without paths the gate also scans .github/dependabot.yml, next to the workflows."""
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    shutil.copyfile(WORKFLOWS / "good.yml", tmp_path / ".github" / "workflows" / "good.yml")
    monkeypatch.setattr(workflow_scan, "REPO_ROOT", tmp_path)
    assert workflow_scan.main([]) == 0
    shutil.copyfile(DEPENDABOT / "bad-cooldown" / "dependabot.yml", tmp_path / ".github" / "dependabot.yml")
    assert workflow_scan.main([]) != 0
