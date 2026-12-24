# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

"""Tests of the gate check-pins (feat-25-ci-foundation, REQ-004, ACC-003, ACC-004).

fixtures/pins/good/ is a small repository whose pins all equal its tools/versions.env.
Each folder in fixtures/pins/bad/ holds one or more files that replace the files of the
good tree, and expect.txt with the text of the expected finding.
"""

import re
import shutil
from pathlib import Path

import pytest
from conftest import FIXTURES, REPO_ROOT, run_gate

GOOD = FIXTURES / "pins" / "good"
BAD = sorted(path for path in (FIXTURES / "pins" / "bad").iterdir() if path.is_dir())
# The files and folders of the repository that check-pins reads (ACC-004 uses a copy).
REPO_PARTS = (
    "tools/versions.env",
    "global.json",
    ".python-version",
    ".pre-commit-config.yaml",
    "justfile",
    ".github",
    "scripts",
)


def tree(tmp_path: Path, overlay: Path | None = None) -> Path:
    """Copy the good tree to a temporary folder, then the files of an overlay over it."""
    root = tmp_path / "repo"
    shutil.copytree(GOOD, root)
    if overlay is not None:
        for source in overlay.rglob("*"):
            if source.is_file() and source.name != "expect.txt":
                target = root / source.relative_to(overlay)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
    return root


def repo_copy(tmp_path: Path) -> Path:
    """Copy the parts of this repository that check-pins reads (no fixtures, no build output)."""
    root = tmp_path / "repo"
    ignore = shutil.ignore_patterns("fixtures", "__pycache__", "bin", "obj", ".pytest_cache")
    for part in REPO_PARTS:
        source = REPO_ROOT / part
        if source.is_dir():
            shutil.copytree(source, root / part, ignore=ignore)
        elif source.is_file():
            (root / part).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, root / part)
    return root


def bump(value: str) -> str:
    """Return the version with its last number plus one (10.0.116 -> 10.0.117)."""
    head, last = re.fullmatch(r"(.*?)([0-9]+)", value).groups()
    return f"{head}{int(last) + 1}"


def set_version(root: Path, key: str, value: str) -> None:
    """Change one value of tools/versions.env in a tree, and nothing else."""
    path = root / "tools" / "versions.env"
    text, count = re.subn(rf"(?m)^{key}=.*$", f"{key}={value}", path.read_text(encoding="utf-8"))
    assert count == 1, f"{key} is not in {path}"
    path.write_text(text, encoding="utf-8")


def version_keys(root: Path) -> list[str]:
    """Return the *_VERSION keys of tools/versions.env of a tree."""
    text = (root / "tools" / "versions.env").read_text(encoding="utf-8")
    return re.findall(r"(?m)^([A-Z_]+_VERSION)=", text)


def test_good_tree_passes(tmp_path: Path) -> None:
    result = run_gate("check_pins.py", "--root", tree(tmp_path))
    assert result.returncode == 0, result.stdout
    assert "failed: 0" in result.stdout


@pytest.mark.parametrize("overlay", BAD, ids=[path.name for path in BAD])
def test_bad_overlay_fails(tmp_path: Path, overlay: Path) -> None:
    expected = (overlay / "expect.txt").read_text(encoding="utf-8").strip()
    result = run_gate("check_pins.py", "--root", tree(tmp_path, overlay))
    assert result.returncode == 1, result.stdout
    assert expected in result.stdout


@pytest.mark.parametrize("key", version_keys(GOOD))
def test_lone_version_change_fails_on_good_tree(tmp_path: Path, key: str) -> None:
    """ACC-004 on the fixture tree: every *_VERSION has a counterpart, so a lone change fails."""
    root = tree(tmp_path)
    versions = dict(re.findall(r"(?m)^([A-Z_]+)=(.*)$", (root / "tools" / "versions.env").read_text(encoding="utf-8")))
    set_version(root, key, bump(versions[key]))
    result = run_gate("check_pins.py", "--root", root)
    assert result.returncode == 1, result.stdout
    assert key in result.stdout


def test_tree_without_github_passes(tmp_path: Path) -> None:
    """No workflow and no setup action yet: the gate compares the rest and passes."""
    root = tree(tmp_path)
    shutil.rmtree(root / ".github")
    result = run_gate("check_pins.py", "--root", root)
    assert result.returncode == 0, result.stdout
    assert "nothing to compare" in result.stdout


def test_repository_passes(tmp_path: Path) -> None:
    result = run_gate("check_pins.py", "--root", repo_copy(tmp_path))
    assert result.returncode == 0, result.stdout


# The *_VERSION keys that this repository repeats outside tools/versions.env, and each file
# that repeats it. SPECMGR_VERSION, REUSE_VERSION and ZIZMOR_VERSION have no copy: the gate
# scripts read them from tools/versions.env.
REPEATED: dict[str, tuple[str, ...]] = {
    "DOTNET_SDK_VERSION": ("global.json",),
    "PYTHON_VERSION": (".python-version",),
    "UV_VERSION": (".github/actions/setup/action.yml",),
    "JUST_VERSION": (".github/actions/setup/action.yml", "justfile"),
    "PRE_COMMIT_VERSION": (".github/actions/setup/action.yml", ".pre-commit-config.yaml"),
}


@pytest.mark.parametrize("key", sorted(REPEATED))
def test_lone_version_change_fails_on_repository(tmp_path: Path, key: str) -> None:
    """ACC-004 on the files of this repository: each file that repeats the version reports it."""
    root = repo_copy(tmp_path)
    versions = dict(re.findall(r"(?m)^([A-Z_]+)=(.*)$", (root / "tools" / "versions.env").read_text(encoding="utf-8")))
    set_version(root, key, bump(versions[key]))
    result = run_gate("check_pins.py", "--root", root)
    assert result.returncode == 1, result.stdout
    for where in REPEATED[key]:
        assert any(where in line and key in line for line in result.stdout.splitlines()), (where, result.stdout)


def test_missing_global_json_is_an_error(tmp_path: Path) -> None:
    root = tree(tmp_path)
    (root / "global.json").unlink()
    result = run_gate("check_pins.py", "--root", root)
    assert result.returncode == 2, result.stdout
