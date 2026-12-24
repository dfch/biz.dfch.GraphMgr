#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

# Gate test-unit: the unit tests (xUnit v3) pass (feat-25-ci-foundation, REQ-006).
# It runs every test project tests/*.Tests/*.csproj except
# Biz.Dfch.GraphMgr.Architecture.Tests, which the gate test-architecture runs, so a new
# unit test project is tested without a change here. The restore is in locked mode;
# `dotnet test` runs on Microsoft.Testing.Platform (global.json), so each project is
# given with --project. A test (scripts/gates/tests/test_test_projects.py) checks that
# every test project of Biz.Dfch.GraphMgr.slnx is run by test-unit or test-architecture.
#
# Usage: scripts/gates/test-unit.sh [--list]
#   --list: print the test projects, one per line, and run nothing.
# Needs the .NET SDK of global.json on the PATH.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

architecture=tests/Biz.Dfch.GraphMgr.Architecture.Tests/Biz.Dfch.GraphMgr.Architecture.Tests.csproj
projects=()
for project in tests/*.Tests/*.csproj; do
    if [[ -f "$project" && "$project" != "$architecture" ]]; then
        projects+=("$project")
    fi
done
if ((${#projects[@]} == 0)); then
    echo "test-unit: no unit test project in tests/*.Tests/" >&2
    exit 2
fi

if [[ "${1:-}" == "--list" ]]; then
    printf '%s\n' "${projects[@]}"
    exit 0
elif (($# > 0)); then
    echo "usage: scripts/gates/test-unit.sh [--list]" >&2
    exit 2
fi

for project in "${projects[@]}"; do
    echo "test-unit: $project"
    dotnet restore --locked-mode "$project"
    dotnet test --project "$project" -c Release --no-restore
done
echo "test-unit: ${#projects[@]} project(s) passed"
