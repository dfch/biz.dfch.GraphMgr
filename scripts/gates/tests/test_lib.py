# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

"""Tests of the shared code of the gates (feat-25-ci-foundation, REQ-004)."""

from pathlib import Path

import pytest
from _lib import GateError, load_yaml, read_versions, repo_versions


def test_repository_versions_file_is_readable() -> None:
    versions = repo_versions()
    assert versions["DOTNET_SDK_VERSION"]
    assert "@sha256:" in versions["ACTIONLINT_IMAGE"]


@pytest.mark.parametrize("line", ["UV_VERSION = 0.13.17", 'UV_VERSION="0.13.17"', "uv_version=0.13.17", "UV_VERSION="])
def test_versions_file_with_a_wrong_line_is_an_error(tmp_path: Path, line: str) -> None:
    path = tmp_path / "versions.env"
    path.write_text(f"# comment\n\n{line}\n", encoding="utf-8")
    with pytest.raises(GateError):
        read_versions(path)


def test_versions_file_with_a_key_twice_is_an_error(tmp_path: Path) -> None:
    path = tmp_path / "versions.env"
    path.write_text("UV_VERSION=1.0\nUV_VERSION=1.1\n", encoding="utf-8")
    with pytest.raises(GateError):
        read_versions(path)


def test_yaml_with_a_key_twice_is_an_error(tmp_path: Path) -> None:
    path = tmp_path / "x.yml"
    path.write_text("steps:\n  - run: just validate\n    run: echo hidden\n", encoding="utf-8")
    with pytest.raises(GateError):
        load_yaml(path)
