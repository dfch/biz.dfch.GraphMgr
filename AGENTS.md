# AGENTS.md

## Project state

- Early stage: the system is **not implemented yet**. The design is specified in `docs/`, but the storage design is under revision (see Spike below).
- C# / .NET 10 solution `Biz.Dfch.GraphMgr.slnx`: `src/Biz.Dfch.GraphMgr.Core` (empty core library, the future single write path), `tests/Biz.Dfch.GraphMgr.Core.Tests` (xUnit v3) and `tests/Biz.Dfch.GraphMgr.Architecture.Tests` (ArchUnitNET). SDK pinned in `global.json`; central package management (`Directory.Packages.props`); NuGet lock files restored in locked mode; warnings are errors. The test runner is Microsoft.Testing.Platform: `dotnet test --solution <slnx>` or `dotnet test --project <csproj>`.
- Python (CPython 3.14.11 via uv, `.python-version`) is only for CI tooling: the gate scripts in `scripts/gates/` and specmgr. `pyproject.toml` is a non-package tools project (`[tool.uv] package = false`, dev group: ruff, pytest, PyYAML); `uv.lock` is committed. There is no Python package.
- `tools/versions.env` is the single source of the tool versions (.NET SDK, Python, uv, just, pre-commit, specmgr, reuse, zizmor, container images by digest). `global.json`, `.python-version`, `.pre-commit-config.yaml` and `.github/actions/setup` repeat some of them; change a version in all of them in the same commit (`just check-pins` fails otherwise).
- CI runs one job per gate; each job runs exactly `just <gate>`, the same command as locally. `.github/workflows/ci.yml` has every gate except `check-branch-flow`, which is in `.github/workflows/branch-flow.yml` (it also runs when the base of a pull request changes, activity type `edited`), and except `diagrams` (see below). Every `uses:` is pinned to a full commit SHA with a `# <owner>/<name> <tag>` comment; tools the jobs need go into `.github/actions/setup`.
- Working branch is `dev` (`origin/HEAD`, the integration branch). Remote: `github.com/dfch/biz.dfch.GraphMgr`. Branch model (SOP `976e3a47`, "Release: Branch Model and Release Procedure"): feature branches are created from `dev` and merged into `dev` by pull request; a release branch `release/x.y` is created from `dev`, takes only stabilization fixes and the version bump, and is merged into `main` (tag `vX.Y.Z` on the merge commit) and back into `dev`; hotfixes go into the existing `release/x.y`. `main` only receives merges from `release/*` and is never merged into `dev`. Every merge is a merge commit by pull request, never squash or a direct push. The target rulesets (`.specmgr/feat/feat-25-ci-foundation/branch-protection.md`) require the checks for everybody, the admin included, and 1 approving review by a code owner (`.github/CODEOWNERS` has the catch-all `* @dfch`, so every path has one) that only the admin can bypass.

## Commands

- Install the tools once (versions from `tools/versions.env`): the .NET SDK of `global.json`, uv, `uv tool install rust-just==<JUST_VERSION>`, `uv tool install pre-commit==<PRE_COMMIT_VERSION>`, then `pre-commit install` (installs the commit-msg hook). Docker is needed for `check-workflows`, `secret-scan`, `diagrams` and `test-gates`.
- `just --list` shows the recipes. Gates: `validate`, `commit-check [range]` (default `origin/dev..HEAD`; commits already on `origin/dev`, `origin/main` or `origin/release/*` are skipped), `check-branch-flow` (a pull request into `main` must come from `release/*` of this repository, not from a fork; simulate with `--base REF --head REF`, optionally `--base-repo`/`--head-repo OWNER/NAME`), `check-pins`, `check-sudo`, `check-workflows`, `workflow-scan`, `secret-scan`, `reuse-lint`, `diagrams`, `lint-python`, `format-dotnet`, `build`, `test-unit`, `test-architecture`, `test-gates`. Run the gates you touched before a commit.
- `diagrams` is a local gate (`just diagrams`), not a CI job, and fails until GitHub issue #22 (PR #30) renders `diagrams/uc/*.puml`. After PR #30 is merged, it becomes a CI job and a required check.
- Add Python dev dependencies with `uv add --dev <pkg>`; commit `uv.lock`. Add a NuGet package with a `PackageVersion` in `Directory.Packages.props` and a `PackageReference` without a version in the project; commit the updated `packages.lock.json` files.
- `.venv/` is uv-managed and gitignored; never edit it directly.
- Commit messages follow Conventional Commits 1.0.0: `type(scope)!: subject` with type `feat`, `fix`, `docs`, `chore`, `ci`, `build`, `refactor`, `test`, `perf`, `style` or `revert`. The scope is optional but preferred (e.g. `docs(feat-25): ...`). The commit-msg hook and the `commit-check` gate enforce it.
- REUSE: every new file gets an SPDX header (`SPDX-License-Identifier: AGPL-3.0-only`, `SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch`) or, if it cannot hold a comment, an annotation in `REUSE.toml`. `just reuse-lint` checks it.

## docs/ — specmgr-managed specs (source of truth)

- Files use the specmgr sharded layout `docs/<type>/<language>/<uuid[:2]>/<type>-<uuid>-<slug>.md` for `<type>` in `{prb,gol,dec,req,rsk,uc,vcr,qa,tsk,sop}` (English sources under `en/`, e.g. `docs/req/en/0a/req-0acf8b18-....md`). TSKs have no type prefix: `docs/tsk/en/<uuid[:2]>/<uuid>-<slug>.md`. Check placement with `just validate` (all tracked documents) or, for single files, `uvx --from 'biz-dfch-specmgr[mcp]==<SPECMGR_VERSION from tools/versions.env>' specmgr lint <files...>` (pass files, not a directory). Change them via the specmgr MCP tools (`create_*`, `update`, `edit`, `set_status`, ...), not by hand: ids, frontmatter, and `updated` timestamps are tool-managed.
- `update`/`edit` replace body only (no frontmatter). A document that fails to parse cannot be fixed with the generic `update` tool — use the `repair` skill / doc-repairer agent instead.
- Accepted decisions: `dec-2c4a32c5` (bespoke system, data-driven JSON Schemas) stays valid. `dec-a6235507` (storage layout), `dec-4a3b078a` (derived state) and `dec-3cccd4cb` (change detection) are under revision and will be superseded by `feat-4-spike-cmp`; do not implement storage, change detection or git handling before then.
- `docs/history/` is a verbatim historical record from the old "RelMgr" working name — do not modify it.
- `session-first-conversation-ses_ed8c.md` in the repo root is a local-only raw transcript, excluded by `.gitignore` — never commit it.
- Specs are English only (`en/`); do not create language variants.
- REQ `## Level` holds the ISO/IEC/IEEE 29148 specification kind, not an RFC 2119 word. All GraphMgr requirements use `SRS`; express obligation in the statement wording ("shall").

## diagrams/

- PlantUML sources: `uc/*.puml` (usecase + sequence per UC), `refs/*.puml`, with committed `.svg`/`.png` renders. Keep renders in sync when a `.puml` changes.

## Spike

- The perf spike is complete: the plans in `.specmgr/feat/` (issues #1-#4) evaluated the storage redesign, and `feat-4-spike-cmp` decided it. `spike/` was removed from `dev`; the spike code and the committed results are at the annotated tag `spike-perf-results` (the raw logs outside git are on the orphan branch `archive/spike-perf-raw`). The comparison and the RESULTS reports are TXT documents in `docs/txt/`.
- `spike/perf/README.md` at tag `spike-perf-results` was the binding contract for `feat-1-spike-cs` and `feat-2-spike-py`. The joint run schedule for `feat-1-spike-cs`, `feat-2-spike-py` and `feat-5-spike-dgx2` was TSK `f4c94fce`.

## Planned architecture (parts not under revision)

- One core library is the single write path (ABI); the REST API and MCP server are thin, logic-free wrappers over it.
- The REST and MCP wrapper projects use the namespace and assembly prefixes `Biz.Dfch.GraphMgr.Rest*` and `Biz.Dfch.GraphMgr.Mcp*`: the layer rules of `tests/Biz.Dfch.GraphMgr.Architecture.Tests` match on them (core must not depend on a wrapper; every wrapper type must depend on core). Every new production project must be referenced by the architecture test project, otherwise the rules do not see it.
- Edges are first-class stored entities; referential integrity is enforced at edge write time (a write is rejected if `src`/`dst` does not resolve to an existing node).
