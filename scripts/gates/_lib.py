# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

"""Shared code of the gate scripts in scripts/gates/ (feat-25-ci-foundation, Phase 140).

Do not run this file. The gate scripts import it; Python puts the folder of the started
script on sys.path, so `import _lib` works with `uv run --frozen python scripts/gates/<x>.py`.

Exit codes of every gate script: 0 pass, 1 at least one finding, 2 the gate cannot decide
(a file is missing or wrong, a tool is missing).
"""

import os
import re
import shutil
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml

# The root of the repository: scripts/gates/_lib.py -> the folder two levels up.
REPO_ROOT = Path(__file__).resolve().parents[2]
VERSIONS_FILE = Path("tools") / "versions.env"

EXIT_PASS = 0
EXIT_FAIL = 1
EXIT_ERROR = 2

# The environment of a Python tool started with uvx (specmgr, zizmor, reuse): these tools
# print symbols that a Windows console code page cannot show. run() merges it with os.environ.
UTF8_ENV = {"PYTHONUTF8": "1"}


class GateError(Exception):
    """A file or a tool is missing or wrong, so the gate cannot decide (exit code 2)."""


def read_versions(path: Path) -> dict[str, str]:
    """Read tools/versions.env: lines `KEY=value`, empty lines and comment lines (`#`).

    The file is the single source of the tool versions (REQ-004). A line in another form
    stops the gate, so that a typo cannot hide a version.
    """
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        raise GateError(f"cannot read {path}: {error}") from error
    result: dict[str, str] = {}
    for number, line in enumerate(lines, start=1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = re.fullmatch(r"([A-Z][A-Z0-9_]*)=([^\s\"']+)", line)
        if not match:
            raise GateError(f"{path}, line {number}: the form is not KEY=value (no spaces, no quotes)")
        if match.group(1) in result:
            raise GateError(f"{path}, line {number}: {match.group(1)} is twice in the file")
        result[match.group(1)] = match.group(2)
    return result


def version(versions: dict[str, str], key: str) -> str:
    """Return one value of tools/versions.env, or stop the gate if the key is missing."""
    if key not in versions:
        raise GateError(f"{key} is not in {VERSIONS_FILE}")
    return versions[key]


def repo_versions() -> dict[str, str]:
    """Read tools/versions.env of this repository."""
    return read_versions(REPO_ROOT / VERSIONS_FILE)


class UniqueKeyLoader(yaml.SafeLoader):
    """A YAML loader that stops for a key that is twice in one mapping.

    PyYAML keeps the last value of a key that is twice in a mapping; with this loader a
    second `run:` or `uses:` in a step cannot hide the first one.
    """

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Any, Any]:
        keys: set[Any] = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=deep)
            if key in keys:
                raise yaml.constructor.ConstructorError(
                    None, None, f"the key {key!r} is twice in one mapping", key_node.start_mark
                )
            keys.add(key)
        return super().construct_mapping(node, deep)


def load_yaml(path: Path) -> Any:
    """Read one YAML document with UniqueKeyLoader."""
    try:
        return yaml.load(path.read_text(encoding="utf-8"), Loader=UniqueKeyLoader)
    except (OSError, yaml.YAMLError) as error:
        raise GateError(f"{path}: cannot read the YAML: {error}") from error


def workflow_files(root: Path) -> list[Path]:
    """Return the workflow files (*.yml, *.yaml) in <root>/.github/workflows/, sorted."""
    directory = root / ".github" / "workflows"
    if not directory.is_dir():
        return []
    return sorted([*directory.glob("*.yml"), *directory.glob("*.yaml")])


def action_files(root: Path) -> list[Path]:
    """Return the local actions <root>/.github/actions/*/action.y(a)ml, sorted."""
    directory = root / ".github" / "actions"
    if not directory.is_dir():
        return []
    return sorted([*directory.glob("*/action.yml"), *directory.glob("*/action.yaml")])


def git_files(patterns: Sequence[str], *, untracked: bool = False, cwd: Path = REPO_ROOT) -> list[str]:
    """Return the files that git knows for the pathspecs, relative to the root, sorted.

    With untracked=True the list also has the untracked files that .gitignore does not
    ignore, so that a local run checks a new file before its commit.
    """
    command = ["git", "ls-files", "-z", "--cached"]
    if untracked:
        command += ["--others", "--exclude-standard"]
    command += ["--", *patterns]
    try:
        output = subprocess.run(command, cwd=cwd, check=True, capture_output=True).stdout
    except (OSError, subprocess.CalledProcessError) as error:
        raise GateError(f"`{' '.join(command)}` failed: {error}") from error
    return sorted({name for name in output.decode("utf-8").split("\0") if name})


def docker_command() -> list[str]:
    """Return the command that starts Docker, or stop the gate if Docker is not usable."""
    docker = shutil.which("docker")
    if docker is None:
        raise GateError("Docker not found (the gate runs a pinned container)")
    probe = subprocess.run([docker, "info"], capture_output=True)
    if probe.returncode != 0:
        raise GateError("Docker is installed, but `docker info` fails (is the daemon running?)")
    return [docker]


def run(
    command: Sequence[str], *, cwd: Path = REPO_ROOT, env: dict[str, str] | None = None, shown: int | None = None
) -> int:
    """Run a command with the output on the console; return its exit code.

    The command is echoed first; with shown=N only its first N words (for a long file list).
    env: variables to set for the command only, on top of os.environ (for example UTF8_ENV).
    """
    words = list(command) if shown is None else [*command[:shown], f"<{len(command) - shown} more>"]
    print(f"+ {' '.join(words)}", flush=True)
    merged = None if env is None else {**os.environ, **env}
    try:
        return subprocess.run(list(command), cwd=cwd, env=merged).returncode
    except OSError as error:
        raise GateError(f"cannot start {command[0]}: {error}") from error


def main_wrapper(main: Any) -> None:
    """Run main(argv) and exit with its code; a GateError exits with 2."""
    try:
        code = main(sys.argv[1:])
    except GateError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        code = EXIT_ERROR
    sys.exit(code)
