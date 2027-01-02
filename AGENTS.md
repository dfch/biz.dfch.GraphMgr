# AGENTS.md

Quick reference for agents working on **biz.dfch.GraphMgr**: the rules and pointers live here. The current status lives in the feature plans (`.specmgr/feat/`), the GitHub issues and `CHANGELOG.md`; the architecture rationale lives in the DECs (`docs/dec/`).

## What this project is

GraphMgr is a graph manager for specification artifacts (DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b). The repository is design-first: the specmgr-managed specs in `docs/` are the source of truth, the solution scaffold, gates and CI exist (feat-25-ci-foundation), and the core library implementation has not started.

## Commands

- Install the tools once (versions from `tools/versions.env`): the .NET SDK of `global.json`, uv, `uv tool install rust-just==<JUST_VERSION>`, `uv tool install pre-commit==<PRE_COMMIT_VERSION>`, then `pre-commit install` (installs the commit-msg hook). Docker is needed for `check-workflows`, `secret-scan`, `diagrams` and `test-gates`.
- `just --list` is the recipe list: every recipe carries its description there, so it is the authoritative inventory. Run the gates you touched before a commit; each CI job runs exactly `just <gate>`, the same command as locally. `.github/workflows/ci.yml` holds every gate except `check-branch-flow`, which is in `.github/workflows/branch-flow.yml`.
- `tools/versions.env` is the single source of the tool versions (.NET SDK, Python, uv, just, pre-commit, specmgr, reuse, zizmor, container images by digest). `global.json`, `.python-version`, `.pre-commit-config.yaml` and `.github/actions/setup` repeat some of them; change a version in all of them in the same commit (`just check-pins` fails otherwise).
- Add Python dev dependencies with `uv add --dev <pkg>`; commit `uv.lock`. Add a NuGet package with a `PackageVersion` in `Directory.Packages.props` and a `PackageReference` without a version in the project; commit the updated `packages.lock.json` files.
- `.venv/` is uv-managed and gitignored; never edit it directly.

## Conventions

- Solution shape: C# / .NET 10 solution `Biz.Dfch.GraphMgr.slnx` — `src/Biz.Dfch.GraphMgr.Core` (the single write path), `tests/Biz.Dfch.GraphMgr.Core.Tests` (xUnit v3), `tests/Biz.Dfch.GraphMgr.Architecture.Tests` (ArchUnitNET). SDK pinned in `global.json`; central package management (`Directory.Packages.props`); NuGet lock files restored in locked mode; warnings are errors. The test runner is Microsoft.Testing.Platform: `dotnet test --solution <slnx>` or `dotnet test --project <csproj>`.
- Python (CPython via uv, `.python-version`) is only for CI tooling: the gate scripts in `scripts/gates/` and specmgr. `pyproject.toml` is a non-package tools project (`[tool.uv] package = false`, dev group: ruff, pytest, PyYAML); `uv.lock` is committed. There is no Python package.
- Commit messages follow Conventional Commits 1.0.0: `type(scope)!: subject` with type `feat`, `fix`, `docs`, `chore`, `ci`, `build`, `refactor`, `test`, `perf`, `style` or `revert`. The scope is optional but preferred (e.g. `docs(feat-25): ...`). The commit-msg hook and the `commit-check` gate enforce it; the human-facing rules are in `CONTRIBUTING.md`.
- `CHANGELOG.md` records the user-facing changes (Keep a Changelog 1.0.0): every user-facing pull request adds an entry under `[Unreleased]` (rules: `CONTRIBUTING.md`, section 5); never restructure `[Unreleased]` or edit its entries — the release flow curates them (SOP `976e3a47-e729-4f01-9ded-fa5ffa322640`, step 3).
- REUSE: every new file gets an SPDX header (`SPDX-License-Identifier: AGPL-3.0-only`, `SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch`) or, if it cannot hold a comment, an annotation in `REUSE.toml`. `just reuse-lint` checks it.
- Workflows: every `uses:` is pinned to a full commit SHA with a `# <owner>/<name> <tag>` comment; tools the jobs need go into `.github/actions/setup`. `branch-flow.yml` uses `pull_request_target` (also on `edited`, a changed base), so its workflow file and the checkout come from the default branch, never from the pull request: never add a `ref:` that points to the pull request head, keep `persist-credentials: false`, and never put `${{ github.event.* }}` into a `run:` line; `just check-workflows` enforces the checkout rules for every `pull_request_target` workflow.
- `docs/` holds the specmgr-managed specs (source of truth):
  - English sources are under `docs/<type>/en/<uuid[:2]>/`.
  - Slugs are not renamed when a title changes, so a slug can be out of date — the H1 is authoritative. Check placement with `just validate` (all tracked documents) or, for single files, `uvx --from 'biz-dfch-specmgr[mcp]==<SPECMGR_VERSION from tools/versions.env>' specmgr lint <files...>` (pass files, not a directory).
  - Specs are English only (`en/`); do not create language variants.
  - Change documents via the specmgr MCP tools (`create_*`, `update`, `edit`, `set_status`, ...), not by hand: ids, frontmatter and `updated` timestamps are tool-managed. `update`/`edit` replace the body only (no frontmatter). A document that fails to parse cannot be fixed with the generic `update` tool — use the `repair` skill / doc-repairer agent instead.
  - Spec references to `spike/perf/...` resolve only at the annotated tag `spike-perf-results`; `spike/` is not on `dev`.
  - `docs/history/` is a verbatim historical record from the old "RelMgr" working name — do not modify it.
  - `session-first-conversation-ses_ed8c.md` in the repo root is a local-only raw transcript, excluded by `.gitignore` — never commit it.
  - An accepted DEC states the decision in force in its own text; `## Updates` is the dated log of changes, never the place where the decision lives. When a decision changes, rewrite the DEC text properly and log the change in `## Updates`; if the content changes fundamentally, supersede the DEC with a new one (`set_status` `superseded`, cross-references in both, current documents cite the new DEC). Never leave `## Updates` entries that contradict the text. This replaces the feat-48 rule "an accepted DEC changes only through `## Updates`".
  - REQ `## Level` holds the ISO/IEC/IEEE 29148 specification kind, not an RFC 2119 word. All GraphMgr requirements use `SRS`; express obligation in the statement wording ("shall").

## Branch model

- Working branch `dev` (the integration branch); remote `github.com/dfch/biz.dfch.GraphMgr`. The full model — feature branches, `release/x.y`, tags, GitHub releases, back-merges, hotfixes, the rulesets and the limits of the controls — is SOP `976e3a47-e729-4f01-9ded-fa5ffa322640` ("Release: Branch Model and Release Procedure") and `.specmgr/feat/feat-25-ci-foundation/branch-protection.md`.
- The rules agents violate most: never push directly to `dev`, `main` or a `release/*` branch — every change goes through a pull request; every merge is a merge commit, never squash or rebase; never use "Update branch" on a pull request whose head is `release/x.y` (it would merge `dev` into the release branch).

## Chosen architecture (sketch — the full rationale is in the DECs, `docs/dec/`)

- One core library (.NET API) is the single write path; the REST API and the MCP server are thin, logic-free wrappers (DEC `2c4a32c5-c9a7-4ad7-8740-53288b3ff15b`), lower priority and possibly in another repository. The wrapper projects use the prefixes `Biz.Dfch.GraphMgr.Rest*` / `Biz.Dfch.GraphMgr.Mcp*` (the architecture tests match on them); every new production project must be referenced by the architecture test project, otherwise the rules do not see it.
- Storage (DEC `0256d6fe-e130-4d77-a48c-2201ef13b856`): sharded JSONL — one line of UTF-8 JSON per entity in `nodes/<prefix>.jsonl` and `edges/<prefix>.jsonl`, `<prefix>` = the first 3 characters of the entity's own id, lines sorted by id in ordinal order; a write rewrites only the affected shard. Attachments are URIs into separate storage providers.
- In memory (DEC `d44f7a55-6234-47ba-b0b8-a7fcae1b06b9`): the graph is held as objects, rebuilt in parallel from the shards on every start, validated with JsonSchema.Net; an optional read-only SQLite `:memory:` index serves ad-hoc queries.
- One writer (DEC `ad34e8d1-ba76-4176-affc-31f843d94961`): a single write lock serializes all writes and shard reloads; reads do not take it (REQ `6d237d5a-0bab-4bce-b331-51d4a2c008c2`). GraphMgr allocates all ids, ignoring caller-supplied ones (REQ `0bdb2cfa-6c79-41e7-988e-c973a2124cc8`). Only one process writes to a data directory; the prevention mechanism is open.
- Change detection (DEC `1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5`): watchers plus a throttled stat sweep reload only the changed shards; a line with a local failure makes its shard read-only until fixed (REQ `d20e1a61-7dad-4978-812b-53f35287acf4`); a dangling edge stays loaded, marked, and is not followed (REQ `e3883e45-2df2-46c0-8a18-1178f86c3ae6`).
- Types (DEC `39d5bf8d-8be2-4cd9-8f9b-4c463225b28d`): a JSON Schema or a C# class per type, never both — a duplicate type name stops startup. No Native AOT.
- Edges are first-class: referential integrity at write time; deleting a node cascades to its edges (REQ `8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7`); endpoints are constrained by the allowed node types (REQ `dbf313a2-9d40-4d7b-9938-2ebb4b43d816`).
- Git (DEC `9bfe464d-7e78-42f9-8a59-c8467cfcb92f`): GraphMgr runs no git commands; the user commits at stable states.
- CLI and TUI (DEC `ee0d4feb-841a-4169-b144-d181570e8217`): System.CommandLine, Terminal.Gui 2.6, Spectre.Console.
- Search over name and description: no DEC yet (open, issue #26); do not build the options that REQ `64d52fab-3260-4d96-aefe-a2e2aa4ad11f` or DEC `1b5181b9-4156-49a3-9b55-92d25b6348ff` still name (bge-small class, Python sidecar).
- If a document still contradicts an accepted DEC, the DEC wins; report the contradiction.

## diagrams/

- `uc/`: per UC a `<id>.usecase.puml` and a `<id>.sequence.puml`, plus `package.puml` over all UCs, each with committed `.svg` and `.png` renders. When a UC changes, regenerate its diagrams and renders in the same commit.
  - Usecase and package diagrams are deterministic: `uvx --from 'biz-dfch-specmgr[mcp]' specmgr diagram uc all` (run in the repo root; never touches `*.sequence.puml`).
  - Sequence diagrams are agent-owned: start from the specmgr `get_uc_sequence_skeleton` tool and replace every `' UNATTRIBUTED` marker line with a message `<sender> -> <receiver>: <text>`. Add `skinparam maxMessageSize 300` after the `@startuml` line and wrap note lines at about 100 characters, so the diagrams stay about 1 600 to 1 900 px wide.
  - Participant labels come from the UC text up to the first "(": write the Scope as a short name followed by the details in parentheses (for example "GraphMgr change detection (...)"), and actors as `Name (details)`.
- `refs/797b22c3-*`: reference graph of QA `797b22c3-dd5d-4a66-ac74-64a1f1ce36ee` as of 2026-11-22, labelled historical; do not maintain it.
- Render the SVGs with `just render-diagrams` and check them with `just diagrams` (the pinned image of `tools/versions.env`, through stdin/stdout, so each file keeps its own name; PlantUML otherwise names the output after the diagram title, which the usecase and sequence diagrams of a UC share). PNGs are not checked; render them the same way with `-tpng` and `-e PLANTUML_LIMIT_SIZE=16384` (the default limit clips at 4096 px).
