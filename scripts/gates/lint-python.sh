#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

# Gate lint-python: the Python files (the gate scripts and their tests) pass ruff
# (feat-25-ci-foundation, REQ-006). ruff is pinned in uv.lock; [tool.ruff] in
# pyproject.toml selects the files (no Markdown, no specmgr documents).
#
# Usage: scripts/gates/lint-python.sh
# Needs uv on the PATH.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

uv run --frozen ruff check
uv run --frozen ruff format --check
