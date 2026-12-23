# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

"""Gate reuse-lint: the repository complies with the REUSE Specification 3.3 (REQ-006, owner decision Q3).

Each file has its copyright and licence (AGPL-3.0-only), in a header comment or in an
annotation of REUSE.toml, and each licence has its text in LICENSES/. The tool is
reuse REUSE_VERSION of tools/versions.env, with uvx. reuse needs a module to detect the
encoding of a file; the extra `charset-normalizer` is pure Python, so the gate does not
need libmagic.

reuse skips the files that .gitignore ignores. It lists the files of untracked folders
too, so a local run before a commit also checks new files (and can report build output
inside a new, untracked project folder; it is gone once the folder is tracked).

Usage: uv run --frozen python scripts/gates/reuse_lint.py
"""

import os

from _lib import EXIT_ERROR, REPO_ROOT, main_wrapper, repo_versions, run, version


def main(argv: list[str]) -> int:
    if argv:
        print("usage: reuse_lint.py")
        return EXIT_ERROR
    reuse = version(repo_versions(), "REUSE_VERSION")
    # reuse prints symbols that a Windows console code page cannot show.
    os.environ["PYTHONUTF8"] = "1"
    return run(["uvx", "--quiet", "--from", f"reuse[charset-normalizer]=={reuse}", "reuse", "lint"], cwd=REPO_ROOT)


if __name__ == "__main__":
    main_wrapper(main)
