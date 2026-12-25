# biz.dfch.GraphMgr

A manager for a generic, typed node/edge graph. The data is stored as plain-text files (sharded JSONL, one line per entity) that work with version control such as git; GraphMgr does not run git itself, and the user commits at stable states. Access goes through one core library (.NET API), the single write path, which holds the graph in memory; a REST API and an MCP server are planned as thin wrappers over it.

Status: the design is decided (see the accepted decisions in `docs/dec/`). The C# / .NET 10 solution scaffold and the CI gates exist; the implementation has not started.

## Repository layout

- `docs/`: specification documents (managed with specmgr): problem, goals, decisions, requirements, risks, use cases, verification, tasks.
- `docs/txt/`: the perf spike reports (comparison and results) behind the decisions.
- `docs/history/`: the original design discussion (2026-10-10/11), held under the earlier working name "RelMgr". It is a historical record and is left unchanged.
- `diagrams/`: PlantUML use-case, sequence and reference diagrams, with committed renders.
- `.specmgr/feat/`: feature plans.
- `src/`, `tests/`: the C# / .NET 10 solution `Biz.Dfch.GraphMgr.slnx` (the core library and its unit and architecture tests; not implemented yet).
- `scripts/gates/`, `justfile`, `tools/versions.env`: the CI gates and the pinned tool versions. Python is used only for this CI tooling and for specmgr.

## Development

Prerequisites, with the versions of `tools/versions.env`:

- the .NET SDK of `global.json`;
- [uv](https://docs.astral.sh/uv/) (it installs the Python of `.python-version`);
- just: `uv tool install rust-just==<JUST_VERSION>`;
- pre-commit: `uv tool install pre-commit==<PRE_COMMIT_VERSION>`, then `pre-commit install` (commit-msg hook: Conventional Commits);
- Docker (for `check-workflows`, `secret-scan`, `diagrams` and `test-gates`).

Branch model: feature branches go into `dev`; a release goes `dev` -> `release/x.y` -> `main` (tagged `vX.Y.Z`) and back into `dev` ([SOP: Release: Branch Model and Release Procedure](docs/sop/en/97/976e3a47-e729-4f01-9ded-fa5ffa322640-release-branch-model-and-release-procedure.md)).

`just --list` shows the recipes. Each gate is one recipe, and CI runs each gate as its own job with the same `just <gate>`: `.github/workflows/ci.yml` runs every gate except `check-branch-flow`, which `.github/workflows/branch-flow.yml` runs, also when the base of a pull request changes, and except `diagrams`, which is a local gate until PR #30 (issue #22). `branch-flow.yml` uses `pull_request_target`: its workflow and gate come from the default branch, not from the pull request, and the gate reads the current pull request from the REST API. With the target rulesets (feature plan `feat-25-ci-foundation`, `branch-protection.md`), a pull request needs every required check and 1 approving review by a code owner (`.github/CODEOWNERS` has the catch-all `* @dfch`, so every path has one); only the admin can merge without the review (`gh pr merge --merge --admin`), and nobody without the checks. The checks are the ones that the pull request defines, except `check-branch-flow`: a pull request can change a gate of `ci.yml`, which the code owner review covers for everybody but the admin (`branch-protection.md`, "The limits of the controls"). Only the admin creates a `release/*` branch and a `v*` tag. `dev` carries the next version with the suffix `-dev` (now 0.1.0-dev).

| Gate | Checks |
|---|---|
| `validate` | specmgr lint of the specification documents |
| `commit-check` | the commit messages follow Conventional Commits (commits already on a protected branch are skipped) |
| `check-branch-flow` | a pull request into `main` comes from a `release/*` branch of this repository (not from a fork); in CI the current pull request from the REST API |
| `check-pins` | actions pinned to a commit SHA; versions equal to `tools/versions.env` |
| `check-sudo` | no script uses sudo |
| `check-workflows` | the workflow shape and actionlint |
| `workflow-scan` | zizmor |
| `secret-scan` | gitleaks over the git history |
| `reuse-lint` | REUSE Specification 3.3 (`AGPL-3.0-only`) |
| `diagrams` | the PlantUML renders are complete and up to date (a local gate, not a CI job, until PR #30 / issue #22; then a CI job and a required check) |
| `lint-python` | ruff check and format |
| `format-dotnet` | `dotnet format --verify-no-changes` |
| `build` | locked restore and build with warnings as errors |
| `test-unit` | the unit tests |
| `test-architecture` | the architecture tests |
| `test-gates` | each gate passes on good and fails on bad examples |
