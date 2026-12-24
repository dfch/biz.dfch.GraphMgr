#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

# Gate format-dotnet: the C# code follows .editorconfig (whitespace, code style and
# the naming rules; feat-25-ci-foundation, REQ-006). The restore is in locked mode
# (packages.lock.json), so the gate never changes a lock file.
#
# Usage: scripts/gates/format-dotnet.sh
# Needs the .NET SDK of global.json on the PATH.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

dotnet restore --locked-mode Biz.Dfch.GraphMgr.slnx
dotnet format Biz.Dfch.GraphMgr.slnx --no-restore --verify-no-changes --verbosity minimal
