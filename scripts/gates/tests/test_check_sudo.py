# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

"""Tests of the gate check-sudo (feat-25-ci-foundation, REQ-006, ACC-003)."""

from pathlib import Path

import pytest
from conftest import FIXTURES, run_gate

SUDO = FIXTURES / "sudo"
BAD = sorted(SUDO.glob("bad-*"))


def test_good_example_passes() -> None:
    result = run_gate("check_sudo.py", SUDO / "good.sh")
    assert result.returncode == 0, result.stdout
    assert "checked: 1 files, failed: 0" in result.stdout


@pytest.mark.parametrize("path", BAD, ids=[path.name for path in BAD])
def test_bad_example_fails(path: Path) -> None:
    result = run_gate("check_sudo.py", path)
    assert result.returncode == 1, result.stdout
    assert f"sudo: {path}:" in result.stdout


def test_repository_passes() -> None:
    """The default file set (scripts/, .github/, .specmgr/feat/*/bin/, justfile) without the fixtures."""
    result = run_gate("check_sudo.py")
    assert result.returncode == 0, result.stdout
    assert "fixtures" not in result.stdout
