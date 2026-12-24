# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

"""Bad fixtures of the gates lint-python, build and format-dotnet (feat-25-ci-foundation, Task 140.120).

The gates run a tool with the settings of the repository. These tests show that the
settings make the tool fail on bad code:

* lint-python: ruff with [tool.ruff] of pyproject.toml (a copy in a temporary folder,
  because the repository excludes scripts/gates/fixtures/ from ruff);
* build: Directory.Build.props turns a compiler warning into an error;
* format-dotnet: .editorconfig makes `dotnet format --verify-no-changes` fail on code that
  builds without a warning.

The .NET fixtures in fixtures/dotnet/ are not in Biz.Dfch.GraphMgr.slnx. They have no NuGet
lock file (fixtures/Directory.Build.props), so the restore is not in locked mode.
"""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import FIXTURES, REPO_ROOT

PYTHON = FIXTURES / "python"
DOTNET = FIXTURES / "dotnet"


def ruff(folder: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run ruff of the test environment (uv.lock) in a folder."""
    return subprocess.run(
        [sys.executable, "-m", "ruff", *args], cwd=folder, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    )


@pytest.fixture
def python_folder(tmp_path: Path) -> Path:
    """A folder with pyproject.toml of the repository and the Python fixtures."""
    shutil.copyfile(REPO_ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    for path in PYTHON.glob("*.py"):
        shutil.copyfile(path, tmp_path / path.name)
    return tmp_path


def test_ruff_passes_on_good_python(python_folder: Path) -> None:
    assert ruff(python_folder, "check", "good.py").returncode == 0
    assert ruff(python_folder, "format", "--check", "good.py").returncode == 0


def test_ruff_check_fails_on_bad_python(python_folder: Path) -> None:
    result = ruff(python_folder, "check", "bad_lint.py")
    assert result.returncode == 1, result.stdout
    assert "F401" in result.stdout


def test_ruff_format_fails_on_bad_python(python_folder: Path) -> None:
    result = ruff(python_folder, "format", "--check", "bad_format.py")
    assert result.returncode == 1, result.stdout


def dotnet(*args: str) -> subprocess.CompletedProcess[str]:
    """Run the .NET SDK in the root of the repository (global.json)."""
    executable = shutil.which("dotnet")
    assert executable, "the .NET SDK (dotnet) is not on the PATH"
    return subprocess.run(
        [executable, *args], cwd=REPO_ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    )


def project(name: str) -> str:
    """Restore a fixture project (no lock file); return the path of its project file."""
    path = DOTNET / name / f"{name}.csproj"
    restore = dotnet("restore", str(path))
    assert restore.returncode == 0, restore.stdout
    return str(path)


def test_build_fails_on_a_warning() -> None:
    result = dotnet("build", project("Biz.Dfch.GraphMgr.Fixture.BadBuild"), "-c", "Release", "--no-restore")
    assert result.returncode != 0, result.stdout
    assert "error CS0219" in result.stdout


def test_format_fails_on_unformatted_code_that_builds() -> None:
    path = project("Biz.Dfch.GraphMgr.Fixture.BadFormat")
    build = dotnet("build", path, "-c", "Release", "--no-restore")
    assert build.returncode == 0, build.stdout
    result = dotnet("format", path, "--no-restore", "--verify-no-changes")
    assert result.returncode != 0, result.stdout
    assert "WHITESPACE" in result.stdout
