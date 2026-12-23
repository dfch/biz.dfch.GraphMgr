# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

"""Gate workflow-scan: the workflows, local actions and Dependabot have no security findings of zizmor (REQ-006).

zizmor (ZIZMOR_VERSION of tools/versions.env, with uvx) finds for example template
injection, too wide permissions and credentials kept after the checkout, and in
.github/dependabot.yml a missing cooldown. It runs offline, so it uses only the audits
that need no GitHub API. .github/zizmor.yml configures it (given with --config, so that it
also applies to paths outside .github/).

Without workflows and local actions the gate passes with the message "no workflows": the
CI workflow is added in Phase 150 of feat-25-ci-foundation.

Usage: uv run --frozen python scripts/gates/workflow_scan.py [path ...]
  Without paths: .github/workflows/, .github/actions/ and .github/dependabot.y(a)ml of the
  repository. zizmor knows a Dependabot file by its name (dependabot.yml or .yaml).
"""

import os

from _lib import EXIT_PASS, REPO_ROOT, action_files, main_wrapper, repo_versions, run, version, workflow_files

DEPENDABOT = (".github/dependabot.yml", ".github/dependabot.yaml")


def main(argv: list[str]) -> int:
    if argv:
        paths = argv
    else:
        if not workflow_files(REPO_ROOT) and not action_files(REPO_ROOT):
            print("workflow-scan: no workflows and no local actions in .github/ (nothing to scan yet)")
            return EXIT_PASS
        paths = [p for p in (".github/workflows", ".github/actions") if (REPO_ROOT / p).is_dir()]
        paths += [p for p in DEPENDABOT if (REPO_ROOT / p).is_file()]
    zizmor = version(repo_versions(), "ZIZMOR_VERSION")
    # zizmor prints symbols that a Windows console code page cannot show.
    os.environ["PYTHONUTF8"] = "1"
    command = ["uvx", "--quiet", f"zizmor=={zizmor}", "--offline"]
    config = REPO_ROOT / ".github" / "zizmor.yml"
    if config.is_file():
        command += ["--config", str(config)]
    return run([*command, *paths], cwd=REPO_ROOT)


if __name__ == "__main__":
    main_wrapper(main)
