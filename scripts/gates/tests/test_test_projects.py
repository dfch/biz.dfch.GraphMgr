# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

"""Every test project of the solution runs in a gate (feat-25-ci-foundation, REQ-006).

test-unit.sh runs every tests/*.Tests/*.csproj except the architecture tests, and
test-architecture.sh runs the architecture tests. Both print their projects with --list.
These tests compare the lists with the test projects of Biz.Dfch.GraphMgr.slnx, so that a
test project that no gate runs, or that both gates run, is found.
"""

import subprocess
import xml.etree.ElementTree as ElementTree

from conftest import GATES, REPO_ROOT

SOLUTION = REPO_ROOT / "Biz.Dfch.GraphMgr.slnx"


def solution_test_projects() -> set[str]:
    """Return the projects of the solution under tests/ (paths relative to the root, with /)."""
    root = ElementTree.parse(SOLUTION).getroot()
    paths = {element.get("Path", "").replace("\\", "/") for element in root.iter("Project")}
    return {path for path in paths if path.startswith("tests/")}


def listed(script: str) -> list[str]:
    """Return the projects that a gate script prints with --list."""
    result = subprocess.run(
        ["bash", str(GATES / script), "--list"], cwd=REPO_ROOT, capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.split()


def test_solution_has_test_projects() -> None:
    assert len(solution_test_projects()) >= 2


def test_every_solution_test_project_runs_in_a_gate() -> None:
    unit = set(listed("test-unit.sh"))
    architecture = set(listed("test-architecture.sh"))
    missing = solution_test_projects() - unit - architecture
    assert not missing, f"no gate runs these test projects: {sorted(missing)}"


def test_no_test_project_runs_in_both_gates() -> None:
    unit = set(listed("test-unit.sh"))
    architecture = set(listed("test-architecture.sh"))
    assert architecture, "test-architecture.sh lists no project"
    assert not unit & architecture, f"both gates run: {sorted(unit & architecture)}"


def test_every_gate_project_is_in_the_solution() -> None:
    """A gate does not run a project outside the solution (for example a fixture)."""
    projects = set(listed("test-unit.sh")) | set(listed("test-architecture.sh"))
    outside = projects - solution_test_projects()
    assert not outside, f"not in {SOLUTION.name}: {sorted(outside)}"
