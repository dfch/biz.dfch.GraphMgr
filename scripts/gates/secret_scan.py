# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

"""Gate secret-scan: no secret (token, key, password) in any commit of the git history (REQ-006).

gitleaks scans every commit of the history (`gitleaks git`), in the pinned container
GITLEAKS_IMAGE of tools/versions.env, without network. Findings are printed redacted.
Git-ignored files are never in the history and are not scanned. CI must check out the
full history (`fetch-depth: 0`).

The repository is mounted read-only. In a git worktree, .git is a file that points to the
git folder of the main clone; that folder is mounted at the same path, so git in the
container finds it. Git in the container belongs to another user than the files, so the
repository is marked as a safe directory.

Usage: uv run --frozen python scripts/gates/secret_scan.py
"""

import subprocess
from pathlib import Path

from _lib import EXIT_ERROR, REPO_ROOT, GateError, docker_command, main_wrapper, repo_versions, run, version


def git_common_dir() -> Path:
    """Return the git folder that holds the objects (the main clone's .git for a worktree)."""
    try:
        output = subprocess.run(
            ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
            cwd=REPO_ROOT,
            check=True,
            capture_output=True,
            text=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError) as error:
        raise GateError(f"cannot find the git folder: {error}") from error
    return Path(output.strip())


def main(argv: list[str]) -> int:
    if argv:
        print("usage: secret_scan.py")
        return EXIT_ERROR
    image = version(repo_versions(), "GITLEAKS_IMAGE")
    docker = docker_command()
    mounts = ["-v", f"{REPO_ROOT}:{REPO_ROOT}:ro"]
    common = git_common_dir()
    if not common.is_relative_to(REPO_ROOT):
        mounts += ["-v", f"{common}:{common}:ro"]
    command = [
        *docker,
        "run",
        "--rm",
        "--network",
        "none",
        *mounts,
        "-e",
        "GIT_CONFIG_COUNT=1",
        "-e",
        "GIT_CONFIG_KEY_0=safe.directory",
        "-e",
        "GIT_CONFIG_VALUE_0=*",
        image,
        "git",
        str(REPO_ROOT),
        "--no-banner",
        "--redact",
        "--exit-code",
        "1",
    ]
    return run(command)


if __name__ == "__main__":
    main_wrapper(main)
