#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

# Gate build: the solution restores in locked mode (packages.lock.json) and builds
# in Release with 0 warnings: Directory.Build.props sets TreatWarningsAsErrors
# (feat-25-ci-foundation, REQ-001, REQ-006).
#
# Usage: scripts/gates/build.sh
# Needs the .NET SDK of global.json on the PATH.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

dotnet restore --locked-mode Biz.Dfch.GraphMgr.slnx
dotnet build Biz.Dfch.GraphMgr.slnx -c Release --no-restore
