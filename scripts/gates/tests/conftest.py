# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

"""Shared helpers of the gate tests (`just test-gates`; feat-25-ci-foundation, ACC-003, ACC-004).

The gate scripts are not a package, so this file puts scripts/gates/ on sys.path; the
tests import a gate module directly or start it as a script, as `just` does.
"""

import subprocess
import sys
from pathlib import Path

GATES = Path(__file__).resolve().parents[1]
FIXTURES = GATES / "fixtures"
REPO_ROOT = GATES.parents[1]

if str(GATES) not in sys.path:
    sys.path.insert(0, str(GATES))


def run_gate(script: str, *args: str | Path, cwd: Path = REPO_ROOT) -> subprocess.CompletedProcess[str]:
    """Start a gate script with the Python of the test run; return the result with stdout and stderr merged."""
    return subprocess.run(
        [sys.executable, str(GATES / script), *map(str, args)],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
