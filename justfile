# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

# The one entry point for the gates, locally and in CI (feat-25-ci-foundation,
# REQ-005): each gate is one recipe, each CI job runs exactly one
# `just <recipe>`, and the job name is the gate name. The gate scripts are in
# scripts/gates/; the tool versions are in tools/versions.env.
#
# Install just once: uv tool install rust-just==1.60.0 (JUST_VERSION).

set shell := ["bash", "-euo", "pipefail", "-c"]

# No telemetry and no banner from the .NET SDK and Microsoft.Testing.Platform.
export DOTNET_CLI_TELEMETRY_OPTOUT := "1"
export TESTINGPLATFORM_TELEMETRY_OPTOUT := "1"
export DOTNET_NOLOGO := "1"

# The gate scripts and their tests write no __pycache__/ into the working tree.
export PYTHONDONTWRITEBYTECODE := "1"

# List the recipes.
default:
    @just --list

# specmgr lint (SPECMGR_VERSION) of the tracked documents in docs/ and
# .specmgr/, without docs/history/.

# Gate: every tracked specmgr document is valid.
validate:
    uv run --frozen python scripts/gates/validate.py

# The rule of the commit-msg hook in .pre-commit-config.yaml, for each
# non-merge commit of the range that is not on a protected branch (for a push:
# not on another protected branch). Without a range: the event of GitHub
# Actions, else origin/dev..HEAD.

# Gate: the commit messages of the range follow Conventional Commits.
[positional-arguments]
commit-check *range:
    uv run --frozen python scripts/gates/commit_check.py "$@"

# The branch model of the release SOP: a pull request into main must come from
# release/* of this repository, not from a fork. In GitHub Actions (workflow
# branch-flow.yml, pull_request_target, also on a changed base) it takes the pull
# request number from the event and reads the current pull request from the REST
# API with GITHUB_TOKEN; it fails closed (exit 2) without them. Other events and
# a local run without an event pass. Simulate without a token: --base REF --head
# REF, and optionally --base-repo OWNER/NAME --head-repo OWNER/NAME.

# Gate: a pull request into main comes from a release/* branch of this repository.
[positional-arguments]
check-branch-flow *args:
    uv run --frozen python scripts/gates/check_branch_flow.py "$@"

# Pinned SHAs with a version comment in .github/, and global.json,
# .python-version, the setup action inputs and the text pins equal to
# tools/versions.env.

# Gate: every pin is exact and equal to tools/versions.env.
check-pins:
    uv run --frozen python scripts/gates/check_pins.py

# Checks scripts/, .github/, .specmgr/feat/*/bin/ and the justfile.

# Gate: no script runs a command with sudo.
check-sudo:
    uv run --frozen python scripts/gates/check_sudo.py

# Each job runs exactly `just <job id>`; actionlint with shellcheck in the
# pinned container without network.

# Gate: the workflows are correct and each job runs one gate.
check-workflows:
    uv run --frozen python scripts/gates/check_workflows.py

# zizmor (ZIZMOR_VERSION), offline.

# Gate: the workflows have no security findings.
workflow-scan:
    uv run --frozen python scripts/gates/workflow_scan.py

# gitleaks over the whole git history, in the pinned container without
# network; findings are redacted.

# Gate: no secret in the git history.
secret-scan:
    uv run --frozen python scripts/gates/secret_scan.py

# reuse lint (REUSE_VERSION): every file has its copyright and licence.

# Gate: the repository complies with the REUSE Specification 3.3.
reuse-lint:
    uv run --frozen python scripts/gates/reuse_lint.py

# Renders diagrams/**/*.puml in the pinned PlantUML container and compares the
# result with the committed SVG. A CI job and a required check; after a change
# of a .puml, run `just render-diagrams` and commit the SVGs.

# Gate: the diagram SVGs are complete and up to date.
diagrams:
    uv run --frozen python scripts/gates/diagrams.py

# Render the diagram SVGs again and remove orphaned SVGs (not a gate).
render-diagrams:
    uv run --frozen python scripts/gates/diagrams.py --render

# ruff check and ruff format --check (ruff from uv.lock).

# Gate: the Python files pass ruff.
lint-python:
    scripts/gates/lint-python.sh

# dotnet format --verify-no-changes after a locked restore.

# Gate: the C# code follows .editorconfig.
format-dotnet:
    scripts/gates/format-dotnet.sh

# dotnet restore --locked-mode, then dotnet build -c Release (warnings are
# errors).

# Gate: the solution builds with 0 warnings.
build:
    scripts/gates/build.sh

# Gate: the unit tests pass.
test-unit:
    scripts/gates/test-unit.sh

# Gate: the architecture tests pass.
test-architecture:
    scripts/gates/test-architecture.sh

# pytest in scripts/gates/tests/: check-pins, check-sudo, commit-check,
# check-workflows and the other gate scripts on the good and bad examples in
# scripts/gates/fixtures/, and the architecture rule on a bad fixture assembly.

# Test: each own gate passes on good and fails on bad examples.
test-gates:
    uv run --frozen pytest
