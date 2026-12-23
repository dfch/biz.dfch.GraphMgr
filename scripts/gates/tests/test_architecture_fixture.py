# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

"""The architecture rules of REQ-002 fail on a bad fixture (feat-25-ci-foundation, ACC-003).

fixtures/architecture/ holds two .NET projects that are not in Biz.Dfch.GraphMgr.slnx:

* Biz.Dfch.GraphMgr.Architecture.BadFixture: a type in Biz.Dfch.GraphMgr.Core.Fixture
  that calls a type in Biz.Dfch.GraphMgr.Rest.Fixture (the forbidden dependency), and a
  type in Biz.Dfch.GraphMgr.Mcp.Fixture that does not depend on the core library;
* Biz.Dfch.GraphMgr.Architecture.FixtureTests: compiles LayerRules.cs and
  SolutionArchitecture.cs of the architecture tests from source and checks that each rule,
  CoreMustNotDependOnWrappers and WrappersMustDependOnCore, throws FailedArchRuleException
  on the bad fixture and passes on the core library.

So neither the solution build nor SolutionArchitecture of `just test-architecture` sees the
bad fixture. The fixtures have no NuGet lock file (fixtures/Directory.Build.props), so the
restore is not in locked mode; the versions come from the root Directory.Packages.props.
"""

import shutil
import subprocess

from conftest import FIXTURES, REPO_ROOT

PROJECT = (
    FIXTURES
    / "architecture"
    / "Biz.Dfch.GraphMgr.Architecture.FixtureTests"
    / "Biz.Dfch.GraphMgr.Architecture.FixtureTests.csproj"
)


def dotnet(*args: str) -> subprocess.CompletedProcess[str]:
    """Run the .NET SDK in the root of the repository (global.json)."""
    executable = shutil.which("dotnet")
    assert executable, "the .NET SDK (dotnet) is not on the PATH"
    return subprocess.run(
        [executable, *args], cwd=REPO_ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    )


def test_layer_rules_fail_on_bad_fixture() -> None:
    restore = dotnet("restore", str(PROJECT))
    assert restore.returncode == 0, restore.stdout
    result = dotnet("test", "--project", str(PROJECT), "-c", "Release", "--no-restore")
    assert result.returncode == 0, result.stdout
    assert "failed: 0" in result.stdout and "succeeded: 4" in result.stdout, result.stdout


def test_bad_fixture_is_not_in_the_solution() -> None:
    solution = (REPO_ROOT / "Biz.Dfch.GraphMgr.slnx").read_text(encoding="utf-8")
    assert "Fixture" not in solution
