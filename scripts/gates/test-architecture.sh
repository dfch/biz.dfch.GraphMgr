#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

# Gate test-architecture: the architecture tests (ArchUnitNET; the layer rules of REQ-002)
# pass (feat-25-ci-foundation, REQ-006). The restore is in locked mode; `dotnet test`
# runs on Microsoft.Testing.Platform (global.json), so the project is given with
# --project. The gate test-unit runs every other test project.
#
# Usage: scripts/gates/test-architecture.sh [--list]
#   --list: print the test project and run nothing.
# Needs the .NET SDK of global.json on the PATH.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

project=tests/Biz.Dfch.GraphMgr.Architecture.Tests/Biz.Dfch.GraphMgr.Architecture.Tests.csproj
if [[ "${1:-}" == "--list" ]]; then
    echo "$project"
    exit 0
elif (($# > 0)); then
    echo "usage: scripts/gates/test-architecture.sh [--list]" >&2
    exit 2
fi

dotnet restore --locked-mode "$project"
dotnet test --project "$project" -c Release --no-restore
