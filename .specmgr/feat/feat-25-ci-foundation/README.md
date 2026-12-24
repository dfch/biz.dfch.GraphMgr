---
classification: null
created: '2026-12-23T12:34:50.789+01:00'
id: feat-25-ci-foundation
status: review
type: feat
updated: '2026-12-24T23:56:12.672+01:00'
version: 1.0.0
---

# Feature: CI Foundation: .NET 10 Scaffold, Gates, Python 3.14 Tooling and Branch Protection

## Plan

### Overview

DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff (implementation language C# / .NET 10) left an open question: "Second toolchain: the .NET SDK next to uv; the repository scaffold (Python, uv) is replaced in the follow-up feature". This feature answers it. It builds the CI foundation of GraphMgr before any product code (GitHub issue #25):

- **.NET:** a .NET 10 solution scaffold (SDK pinned by `global.json`, central package management, NuGet lock files, analyzers, warnings as errors, a test project, an architecture test project).
- **Python:** only CI tooling and specmgr remain in Python. The hello-world package `biz_dfch_graphmgr` is removed and Python is pinned to 3.14.
- **Gates:** each gate is one `just` recipe that runs the same locally and in CI. The design is taken from the sibling repositories (Design Notes, "Reuse").
- **GitHub:** rulesets for `dev`, `main` and `release/*` with the gates as required checks, rulesets that make the release tags `v*` immutable and let only the admin create them, plus the security settings of the repository.
- **Branch and release model (Phase 157):** feature branches into `dev`, `release/x.y` from `dev` into `main` and back into `dev`, the gate `check-branch-flow`, and the release SOP 976e3a47-e729-4f01-9ded-fa5ffa322640.
- **Multi-contributor hardening (Phase 158):** every control holds regardless of who opens a pull request: a checks ruleset without bypass and a review ruleset (1 approval, code owner review) that only the admin can bypass per protected branch; `check-branch-flow` in its own workflow `branch-flow.yml`, also on a changed base, and closed to forks; approval of fork workflows; Dependabot security updates.

The GitHub state on 2026-12-23 (read with `gh api`, GET only): `dev` and `main` have no rulesets and no classic branch protection. All three merge methods are allowed, and pull requests have been merged with merge commits so far. Actions allows all actions and does not require SHA pinning. The CodeQL default setup is `not-configured`, the Dependabot alerts are off, and `dfch` is the only collaborator (admin).

### Requirements

- REQ-001: The repository shall contain a .NET 10 solution: `global.json` (SDK version of the 10.0.1xx feature band from `tools/versions.env`, `rollForward` `latestPatch`; Q4), `Directory.Build.props` (nullable enabled, `TreatWarningsAsErrors`, .NET analyzers enabled with `AnalysisLevel` `latest-recommended`, deterministic and CI builds), `Directory.Packages.props` (central package management), and NuGet lock files restored in locked mode in CI.
- REQ-002: The solution (`.slnx`) shall contain an empty core library project `src/Biz.Dfch.GraphMgr.Core` (the future single write path), one unit test project `tests/Biz.Dfch.GraphMgr.Core.Tests` (xUnit v3), and one architecture test project `tests/Biz.Dfch.GraphMgr.Architecture.Tests` (ArchUnitNET; Q8). The root namespaces follow the project names (`Biz.Dfch.GraphMgr.*`). The architecture test project shall contain at least one rule that the REST and MCP wrappers must depend on the core library and not the other way round (AGENTS.md, "Planned architecture"). Until those projects exist, the rule shall be written so that it applies to them once they are added.
- REQ-003: Python shall be used only for CI tooling and specmgr. `.python-version` and `requires-python` shall be 3.14, the `biz_dfch_graphmgr` package and its console script shall be removed, `pyproject.toml` shall describe a non-package tools project (`[tool.uv] package = false`) with ruff configured, and `uv.lock` shall be committed.
- REQ-004: `tools/versions.env` shall be the single source of truth for the tool versions: .NET SDK, uv, Python, just, pre-commit, specmgr, actionlint, zizmor, gitleaks, reuse, and the container images by digest. `just check-pins` shall fail when a workflow input, `global.json`, `.python-version` or a pinned script differs from it.
- REQ-005: Each gate shall be one recipe of the `justfile`, implemented by a script in `scripts/gates/`. Each CI job shall run exactly one `just <recipe>`, and the job name shall be the gate name.
- REQ-006: The gates shall be at least:
  - `validate`: specmgr lint of the tracked specmgr documents, without `docs/history/`.
  - `commit-check`: every commit subject follows Conventional Commits 1.0.0: `type(scope)!: subject` or `type!: subject`, with the type one of `feat`, `fix`, `docs`, `chore`, `ci`, `build`, `refactor`, `test`, `perf`, `style`, `revert`, an optional free-form scope, and an optional `!`. A subject without a scope is permitted, but a scope is preferred (Q2). The gate does not fail on a missing scope; `AGENTS.md` states the preference. Commits already on a protected branch are not checked again (REQ-014).
  - `check-branch-flow`: a pull request into `main` comes from a `release/*` branch of this repository (REQ-014).
  - `check-pins`: every action pinned to a full SHA with a version comment, and the versions equal to `tools/versions.env`.
  - `check-sudo`.
  - `check-workflows`: actionlint with shellcheck.
  - `workflow-scan`: zizmor.
  - `secret-scan`: gitleaks over the full history.
  - `lint-python`: ruff check and format.
  - `format-dotnet`: `dotnet format --verify-no-changes`.
  - `build`: restore in locked mode, then build with warnings as errors.
  - `test-unit`.
  - `test-architecture`.
  - `test-gates`: every own gate passes on good examples and fails on bad ones.
  - `reuse-lint`: the repository complies with the REUSE Specification 3.3, with every file licensed `AGPL-3.0-only` (Q3).
  - `diagrams`: the committed PlantUML renders are complete and up to date. It is a gate recipe (`just diagrams`, run locally), but not a CI job and not a required check until the follow-up after PR #30 (GitHub issue #22) renders `diagrams/uc/*.puml`, adds the job to `ci.yml` again and makes it the 16th required check (owner decision of 2026-12-24, Option A, Task 158.150).
- REQ-007: Every `uses:` in `.github/` shall be pinned to a full commit SHA with the action name and release tag in a comment. Workflows shall set `permissions: contents: read` at the top level, and checkout shall use `persist-credentials: false` where no push is needed.
- REQ-008: `.github/CODEOWNERS` shall have the catch-all `* @dfch` as its first rule, so that every path has a code owner (owner decision of 2026-12-24, Task 158.140), and shall keep `.github/`, the `justfile`, `scripts/`, `tools/`, `.pre-commit-config.yaml`, `global.json`, the `Directory.*.props` files, `docs/dec/` and `AGENTS.md` as explicit entries after it, which mark the gate-defining paths.
- REQ-009: The commit-msg hooks in `.pre-commit-config.yaml` shall enforce the same rules as the `commit-check` gate.
- REQ-010: `dev`, `main` and `release/*` shall each be protected by two rulesets (owner decision 4 of Phase 158, which supersedes Q5). The checks ruleset `<name>-checks` shall have no bypass actors: pull request required with 0 approvals, the blocking gates as required status checks with `strict` on (off on `main`; owner decision 2 of 2026-12-24; `do_not_enforce_on_create` on `release/*` only), deletion and non-fast-forward blocked, the `code_scanning` rule, and merge commit as the only allowed merge method (no squash, no rebase; Q1). The review ruleset `<name>-review` shall require a pull request with 1 approving review and code owner review (stale reviews dismissed on push, merge commit only), with the admin role as the only bypass actor, in mode `pull_request`; so nobody, the admin included, can skip the checks, and the admin alone can merge without a second person. A tag ruleset `release-tags` without bypass actors shall block the deletion, update and non-fast-forward of the `v*` tags, and a tag ruleset `release-tags-create` shall allow only the admin role (bypass mode `always`) to create them. A required check shall be added to a ruleset only after the workflow job exists on the branch the ruleset protects.
- REQ-011: The repository settings shall be (Q6; owner decisions 6 to 10 of Phase 158): allowed actions "selected" (GitHub-owned actions plus `astral-sh/setup-uv@*`, `verified_allowed` false; confirmed by the owner) with SHA pinning required; approval required for the fork pull request workflows of all external contributors (`approval_policy` `all_external_contributors`); CodeQL default setup for C#, actions and Python, with a `code_scanning` rule in the three checks rulesets (`security_alerts_threshold` `high_or_higher`, `alerts_threshold` `none`); Dependabot alerts and Dependabot security updates on; and `.github/dependabot.yml` for `github-actions`, `nuget` and `uv`. The repository merge settings shall allow merge commits only, with `allow_update_branch` true and `delete_branch_on_merge` true (`release/*` is kept by the `deletion` rule of its checks ruleset).
- REQ-012: Every change to a GitHub setting shall be made only after the owner approves it. The command and the state before and after (read with `gh api` GET) shall be recorded in Updates. `branch-protection.md` in this feature folder shall hold the procedure and the target state.
- REQ-013: `AGENTS.md` and `README.md` shall describe the new toolchain: the .NET SDK, uv, just and pre-commit, the gate recipes, and that Python is used only for CI tooling. The bullet in `AGENTS.md` "Project state" that says there are no tests, no lint and no CI shall be replaced.
- REQ-014: The repository shall follow the branch and release model of the owner decisions of 2026-12-24: feature branches are created from `dev` and merged into `dev`; a release branch `release/x.y` is created from `dev`, takes only stabilization fixes and the version bump, is merged into `main` (tag `vX.Y.Z` on the merge commit) and back into `dev`; a hotfix is made on the existing `release/x.y`; `main` only receives merges from `release/*`; every merge is a merge commit by pull request. The gate `check-branch-flow` shall fail a pull request into `main` whose head is not a `release/*` branch or whose head repository (`pull_request.head.repo.full_name`) is not the base repository (a fork, or a deleted fork), and pass every other pull request and every other event. It shall run in its own workflow `.github/workflows/branch-flow.yml` on the `pull_request` activity types `opened`, `reopened`, `synchronize` and `edited`, so that a pull request whose base is changed later is checked against its current base; its check name stays `check-branch-flow` (Phase 158). `commit-check` shall check only the commits that are not on a protected branch (`origin/dev`, `origin/main`, `origin/release/*`), for pull request, push and explicit ranges, and shall handle missing protected refs. The SOP 976e3a47-e729-4f01-9ded-fa5ffa322640 ("Release: Branch Model and Release Procedure") shall describe the model and the release and hotfix procedure. `branch-protection.md` shall hold the `release/*` rulesets and the tag rulesets that make the `v*` tags immutable and let only the admin create them (REQ-010).

### Acceptance Criteria

- [x] ACC-001: On a clean clone with the pinned tools installed, `just build`, `just test-unit`, `just test-architecture`, `just format-dotnet`, `just lint-python` and `just validate` pass. `dotnet restore --locked-mode` succeeds. Met: CI run 51426550108 on PR #32 (a fresh checkout of `fdb51cda` with the tools of `.github/actions/setup`) passes the jobs `build` (with `dotnet restore --locked-mode`), `test-unit`, `test-architecture`, `format-dotnet`, `lint-python` and `validate`; the same recipes pass locally after Phase 155.
- [x] ACC-002: `uv run` uses CPython 3.14.x, `src/biz_dfch_graphmgr/` and the console script `biz-dfch-graphmgr` no longer exist, and `uv lock --check` passes. Met: `uv run --frozen python --version` gives `Python 3.14.11`; `src/` holds only `Biz.Dfch.GraphMgr.Core`, and `pyproject.toml` has no `[project.scripts]`; `uv lock --check` passes (also after `requires-python = ">=3.14,<3.15"` in Phase 155).
- [x] ACC-003: `just test-gates` shows that `check-pins`, `check-sudo` and `commit-check` pass on their good fixtures and fail on their bad fixtures, and that the architecture rule of REQ-002 fails on a bad fixture. Met: `just test-gates` passes 131 tests (`test_check_pins.py`, `test_check_sudo.py`, `test_commit_check.py`, and `test_architecture_fixture.py`, where both layer rules of REQ-002 throw `FailedArchRuleException` on the bad fixture); job `test-gates` of CI run 51426550108 is green.
- [x] ACC-004: A change of one version in `tools/versions.env` alone (without the matching change in the workflow, `global.json` or `.python-version`) makes `just check-pins` fail (REQ-004). Met: `test_lone_version_change_fails_on_repository` and the fixture tests of `test_check_pins.py` (part of `just test-gates`) bump each repeated key alone and assert that `check-pins` fails and names each file that repeats it.
- [x] ACC-005: The pull request of this feature runs every gate of REQ-006 as its own CI job, with the job name equal to the gate name, except `diagrams`, which is not a CI job until the follow-up after PR #30 (owner decision of 2026-12-24, Option A, Task 158.150); every CI job is green. Met before Task 158.150: CI run 51426550108 on PR #32 (head `fdb51cda`) had 15 jobs named as the gates; 14 were `success`, and `diagrams` was `failure` (issue #22). Since Task 158.150 `ci.yml` has 14 jobs and `branch-flow.yml` 1 job, all without `diagrams`. Confirmed on 2026-12-24: on PR #32 head `11d5078b4`, CI run 51675360008 and Branch flow run 51675360012 were green, all 15 checks; the push run on `dev` after the merge (`58f01dc53`) was green with 14 jobs, and so was its re-run 51675797746 after step 2b of Task 160.110.
- [ ] ACC-006: After the merge into `dev` and the owner's approval, the rulesets `dev-checks`, `dev-review`, `release-checks`, `release-review`, `release-tags` and `release-tags-create` are `active` with the agreed settings (REQ-010). `gh api repos/dfch/biz.dfch.GraphMgr/rulesets/<id>` of each shows the same `target`, conditions, `bypass_actors` (none on `*-checks` and `release-tags`; `RepositoryRole` 5 in mode `pull_request` on `*-review`, in mode `always` on `release-tags-create`) and rules as the target state in `branch-protection.md`; `rules/branches/dev` lists the rules of both `dev` rulesets; and a throwaway pull request of the admin with a failing gate cannot be merged, also not with `gh pr merge --admin`.
- [ ] ACC-007: The rulesets `main-checks` and `main-review` are applied after the first merge of both workflows (`ci.yml`, `branch-flow.yml`) into `main`, checked with the same GET calls (REQ-010).
- [ ] ACC-008: The repository settings of REQ-011 match the owner decisions and are recorded in Updates as before/after GET output: the merge settings with `allow_update_branch` and `delete_branch_on_merge` true, the Actions permissions and selected actions, `fork-pr-contributor-approval` `all_external_contributors`, the CodeQL default setup, `vulnerability-alerts` 204 and `automated-security-fixes` `enabled` true. Progress: 2a, 2b, 2d, 2e met on 2026-12-24; 2c (the CodeQL default setup) pending (Updates, 2026-12-24 23:55).
- [x] ACC-009: `AGENTS.md` and `README.md` describe the toolchain and the gates (REQ-013), and specmgr lint passes on every changed specmgr document. Met: `AGENTS.md` ("Project state", "Commands", and since Phase 155 the specmgr lint command and the wrapper prefixes) and `README.md` ("Development") describe the toolchain and the gates; `just validate` (linted=110, failed=0) and job `validate` of CI run 51426550108 pass, and specmgr 0.40.0 lint of this README passes.
- [x] ACC-010: The branch and release model of REQ-014 is in place: `just test-gates` shows that `check-branch-flow` passes `release/0.1` -> `main`, `feat-x` -> `dev`, `hotfix-x` -> `release/0.1` and a push event, and fails `feat-x` -> `main` and `dev` -> `main`; that `commit-check` skips a bad commit already on `origin/dev`, fails a bad new commit of a pull request branch, passes the first release pull request `release/0.1` -> `main` and a push range already on `origin/dev`; a workflow has the job `check-branch-flow` (since Phase 158 `branch-flow.yml`, also on `edited`) and `check-workflows` passes; the SOP passes specmgr lint; `branch-protection.md` has the `release/*` and the tag ruleset targets, with every body valid for `jq empty`. Since Phase 158 the gate also fails a pull request into `main` from a fork and checks the current base of an `edited` event (re-verified in Phase 158: `just test-gates` with the payload fixtures of `scripts/gates/fixtures/branch-flow/`, `just check-workflows` with 2 workflows, `jq empty` on the eight ruleset bodies). Met in Phase 157: `just test-gates` 156 passed (`test_check_branch_flow.py`, the protected-ref tests of `test_commit_check.py`); `just check-workflows`: 16 jobs, 0 problems, actionlint exit 0; specmgr 0.40.0 lint of the SOP: linted=1 failed=0; `jq empty` passes on the bodies of `dev`, `main`, `release` and `release-tags`; `commit_check.py origin/main..origin/dev`: checked 0, failed 0 (before Phase 157: checked 92, failed 1).

### Scope

#### Included

- The .NET 10 solution scaffold: an empty core library, a unit test project and an architecture test project, with no product logic.
- Conversion of the Python scaffold into a CI-tools project, pinned to Python 3.14.
- `tools/versions.env`, the `justfile`, `scripts/gates/` with fixtures, `.github/actions/setup`, `.github/workflows/ci.yml`, `.github/zizmor.yml`, CODEOWNERS, `.gitattributes`, `.editorconfig`, the commit-msg hooks in `.pre-commit-config.yaml`, and `.github/dependabot.yml`.
- `REUSE.toml`, `LICENSES/AGPL-3.0-only.txt` and SPDX headers (`AGPL-3.0-only`; Q3).
- Branch protection rulesets for `dev`, `main` and `release/*` (a checks and a review ruleset each), two tag rulesets for the release tags `v*`, and the security settings of the repository (owner-applied or owner-approved).
- The multi-contributor hardening (Phase 158): the workflow `branch-flow.yml`, the fork check of `check-branch-flow`, the split rulesets, and the settings for fork workflows, Dependabot security updates, update branch and automatic branch deletion.
- The branch and release model (Phase 157, REQ-014): the gate `check-branch-flow`, the exclusion of protected commits in `commit-check`, `VersionPrefix` in `Directory.Build.props`, and the release SOP 976e3a47-e729-4f01-9ded-fa5ffa322640.
- Updates to `AGENTS.md` and `README.md` for the toolchain.

#### Explicitly Out Of Scope

- Product code: storage, change detection, git handling, REST, MCP, embeddings. These wait for the implementation features (AGENTS.md).
- The specification follow-up of GitHub issue #22 (TSK 066a53fa-5f53-4b60-9476-a990cf646b0d). This includes the missing renders of `diagrams/uc/*.puml` (PR #30). This feature does not touch `diagrams/`; the `diagrams` gate stays a local recipe, not a CI job, until the follow-up after PR #30 (Task 158.150).
- SBOM, license, vulnerability and mutation gates (SpecMgrDemo feat-8 style). They are a follow-up once there are dependencies to scan.
- Coverage and mutation thresholds. With no product code there is no baseline.
- Release and publish workflows. A release is made by hand, as the release SOP describes.

### Dependencies

#### Depends On

- DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff (accepted): C# / .NET 10.
- The owner decisions Q1 to Q8 (answered on 2026-12-23; Decisions Made).
- Admin rights on `dfch/biz.dfch.GraphMgr` for Phase 160 (owner).

#### Blocks

- Every implementation feature of the core library, REST API and MCP server. They need the scaffold and the gates.

### Design Notes

#### Reuse

| Source | Status | What this feature takes |
|---|---|---|
| dfensgmbh/biz.dfch.SpecVwr | Base template; small, current, 11 gates | `justfile` + `scripts/gates/*.sh` (validate, check-commit-messages, check-pins, check-sudo, check-workflows, workflow-scan, secret-scan, reuse-lint, test-gates with `fixtures/`), `.github/actions/setup` (uv, just and pre-commit, pinned), the `ci.yml` job shape (`persist-credentials: false`, one recipe per job), `zizmor.yml`, CODEOWNERS, `.gitattributes` (LF), the commit-msg hooks, `REUSE.toml` |
| dfch/biz.dfch.SpecMgrDemo | Large (21 jobs, Java + Node), mature rulesets | `tools/versions.env` with `check-pins` comparing it with the workflows and pinned files; the procedure and ruleset shape in `.specmgr/feat/feat-5-foundation-monorepo-ci/branch-protection.md` (PUT replaces the whole ruleset; a check can be required only after it ran once; `strict` differs between `dev` and `main` there); CodeQL `code_scanning` rule (`high_or_higher`); later the SBOM/license/vuln gates |
| dfch/biz.dfch.SpecMgr | Older style (inline steps, Python matrix 3.11–3.13, checkout v5) | Only the `[tool.ruff]` and `[tool.pytest]` settings; its ruleset requires one check only, with bypass `always` for admins |
| dfch/biz.dfch.LlmOps | No CI | Nothing |

The new .NET gates have no template in the sibling repositories:

- `format-dotnet`: `dotnet format --verify-no-changes`.
- `build`: `dotnet restore --locked-mode`, then `dotnet build -warnaserror`.
- `test-unit` and `test-architecture`: `dotnet test` with the test framework and architecture library the owner chooses (Q8).

`check-pins` is extended for `global.json`, the `actions/setup-dotnet` input (`global-json-file`) and `.python-version`.

#### Python version

From devguide.python.org/versions, read on 2026-12-23:

- **3.13:** security fixes only since 2026-10; EOL 2029-10.
- **3.14:** bug fixes until about 2027-10; EOL 2030-10.
- **3.15:** released 2026-10-09; EOL 2031-10.

The recommendation is 3.14. A new project should not start on a version that receives only security fixes. 3.14 is the system Python of the workstation (3.14.4), and the spike already pinned CPython 3.14.11 with uv 0.13.15. specmgr's own CI tests only 3.11 to 3.13, so 3.15 is a risk until specmgr covers it, and the local uv 0.12.1 knows only `3.15.0b4`. Python here runs only CI scripts, so a later move to 3.15 means changing `tools/versions.env`, `.python-version` and the `requires-python` specifier of `pyproject.toml` (`>=3.14,<3.15` since Phase 155), then `uv lock`. An optional, non-required `lint-python` job on 3.15 can show early when that move is safe (it needs the specifier widened first).

#### Branch protection target (owner decisions Q1 and Q6 of 2026-12-23, decisions 2 and 3 of 2026-12-24, decisions 4 to 10 of Phase 158; `branch-protection.md` holds the commands)

Each protected branch has two rulesets: `<name>-checks` (no bypass actors) and `<name>-review` (bypass: the admin role, mode `pull_request`). Rulesets that target the same branch are aggregated, and the most restrictive version of a rule applies; a bypass skips only the rules of its own ruleset (`branch-protection.md` cites the GitHub docs).

| Setting | `dev` (default branch) | `main` | `release/*` (`refs/heads/release/**`) |
|---|---|---|---|
| Pull request required | yes (both rulesets) | yes | yes |
| Required approvals / code owner review | 1 / on, in `<name>-review` (decision 4 of Phase 158; supersedes Q5); `<name>-checks` has 0 / off | same | same |
| Required status checks | the 15 blocking gates of REQ-006 in `<name>-checks`: all 14 jobs of `ci.yml` (which has no `diagrams` job until the follow-up after PR #30, Task 158.150), plus `check-branch-flow` of `branch-flow.yml` (integration id 15368, GitHub Actions) | same | same |
| Require branch up to date (`strict`) | yes | **no** (decision 2 of 2026-12-24: a release head has passed all checks already; `strict` would force a pointless merge of `main` into the release branch after each release) | yes |
| `do_not_enforce_on_create` | no | no | yes (a release branch is created by a push of the `dev` tip) |
| Allowed merge methods | merge (Q1), in both rulesets | merge | merge |
| Deletion, non-fast-forward | blocked, in `<name>-checks` | blocked | blocked (a release line is kept for its hotfixes, also with `delete_branch_on_merge`) |
| Bypass | `<name>-checks`: none; `<name>-review`: admin role in mode `pull_request` | same | same |
| `code_scanning` (CodeQL) | `high_or_higher` / `none` (Q6), in `<name>-checks` | same | same |

Tag rulesets (`target` `tag`, `refs/tags/v*`): `release-tags` with `deletion`, `update` (`update_allows_fetch_and_merge` false) and `non_fast_forward` and no bypass actors, so the release tags are immutable for everybody; `release-tags-create` with `creation` and the admin role as bypass actor in mode `always` (`pull_request` applies only to branch rulesets), so only the admin creates release tags (decision 5 of Phase 158).

Order:

1. Merge the PR of this feature into `dev`. Its runs create the check names.
2. Change the repository settings first: merge methods with `allow_update_branch` and `delete_branch_on_merge`, Actions, CodeQL, Dependabot alerts and security updates, and the fork pull request approval. Wait until the first CodeQL analysis of `dev` is finished before the `code_scanning` rule exists.
3. Create the rulesets `dev-checks` and `dev-review`, and together with them `release-checks`, `release-review`, `release-tags` and `release-tags-create`.
4. Open a throwaway PR to verify ACC-006.
5. At the first release (`release/0.1` into `main`, SOP), create `main-checks` and `main-review`. Since Phase 157 the first release needs no bypass and leaves no red `commit-check` run: `commit-check` skips the commits already on a protected branch (decision 3 of 2026-12-24).

Adding a required check before its job exists on the branch blocks every pull request.

#### Questions for the owner (answered on 2026-12-23; the answers are in Decisions Made; the answer to Q5 is superseded by decision 4 of Phase 158)

| Q | Question | Options | Recommendation |
|---|---|---|---|
| Q1 | Merge method into `dev` | (a) merge commit only (current practice; keeps task-level commits); (b) squash only (SpecMgrDemo); (c) both | (a): feature branches here carry task-numbered commits that the plans cite |
| Q2 | Commit-message rule | (a) SpecVwr: `type(feat-N): subject` or no scope; (b) Conventional Commits type with any scope, e.g. the current `docs(feat): … (feat-4-spike-cmp, Task …)`; (c) (b) plus a required feature reference in the subject | (b): it matches the current history; (a) would reject most past messages |
| Q3 | REUSE / SPDX headers (AGPL-3.0-only) | yes now / later / never | yes now: cheapest while the repository is small |
| Q4 | .NET SDK band in `global.json` | (a) 10.0.1xx (workstation has Ubuntu's 10.0.116); (b) 10.0.4xx (the spike pinned 10.0.405 in `~/.dotnet`) | (a) unless a 4xx-only feature is needed; one SDK on the workstation |
| Q5 | Reviews | (a) PR + checks, 0 approvals (a sole maintainer cannot approve their own PR); (b) 1 approval + code owner review, admin bypass in mode `pull_request` (SpecMgrDemo) | (a) now; (b) when a second maintainer joins |
| Q6 | Security settings | CodeQL default setup (C#, actions, Python) + `code_scanning` rule; Dependabot alerts; `dependabot.yml`; allowed actions "selected" + SHA pinning required | all on |
| Q7 | Python version | 3.14 / 3.15 | 3.14 (see "Python version") |
| Q8 | Test stack | xUnit v3 / NUnit / MSTest; architecture: NetArchTest / ArchUnitNET | xUnit v3 + ArchUnitNET |

### Related Decisions

- DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff: Implementation Language: C# / .NET 10 (the open question "second toolchain" is answered here).
- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: bespoke system following the specmgr pattern.
- DEC ad34e8d1-ba76-4176-affc-31f843d94961: write concurrency (single writer); the architecture test seam of REQ-002 protects the single write path.
- SOP 976e3a47-e729-4f01-9ded-fa5ffa322640: Release: Branch Model and Release Procedure (Phase 157, REQ-014; `docs/sop/en/97/976e3a47-e729-4f01-9ded-fa5ffa322640-release-branch-model-and-release-procedure.md`).

### Task List

#### Phase 100: Preparation

- [x] Task 100.100: Owner answers Q1 to Q8; record them in Decisions Made and update the REQs, ACCs and the branch protection target.
- [x] Task 100.110: Fill `tools/versions.env` with the chosen versions (SDK band, uv 0.13.x, Python 3.14.x, just, pre-commit, specmgr 0.40.0, actionlint, zizmor, gitleaks, reuse, container digests) and update the local uv.

#### Phase 110: Repository Basics

- [x] Task 110.100: Add `.gitattributes` (LF), `.editorconfig` (C# and Python rules), `.github/CODEOWNERS` (REQ-008).
- [x] Task 110.110: Add `.pre-commit-config.yaml` with the commit-msg hooks of Q2 (REQ-009).
- [x] Task 110.120: Add `REUSE.toml`, `LICENSES/AGPL-3.0-only.txt`, and SPDX headers to the files that can hold one.

#### Phase 120: Python Tooling

- [x] Task 120.100: Remove `src/biz_dfch_graphmgr/` and the console script, convert `pyproject.toml` to a non-package tools project with ruff (and pytest if gate scripts get tests), set `.python-version` to 3.14, and commit `uv.lock` (REQ-003).

#### Phase 130: .NET Scaffold

- [x] Task 130.100: Add `global.json`, `Directory.Build.props`, `Directory.Packages.props`, and the solution file (REQ-001).
- [x] Task 130.110: Add the empty core library, the unit test project and the architecture test project with the rule of REQ-002, and enable NuGet lock files.

#### Phase 140: Gates

- [x] Task 140.100: Port the SpecVwr gate scripts and the `justfile` (validate without `docs/history/`, commit-check, check-pins, check-sudo, check-workflows, workflow-scan, secret-scan, reuse-lint, diagrams per scope) and their fixtures.
- [x] Task 140.110: Extend `check-pins` for `tools/versions.env`, `global.json`, `.python-version` and the setup action inputs (REQ-004, ACC-004).
- [x] Task 140.120: Add the gates lint-python, format-dotnet, build, test-unit and test-architecture, plus their bad fixtures in test-gates (ACC-003).

#### Phase 150: CI Workflow

- [x] Task 150.100: Add `.github/actions/setup` (uv, just, pre-commit, .NET SDK from `global.json`), `.github/workflows/ci.yml` (one job per gate, `permissions: contents: read`, concurrency group), `.github/zizmor.yml` and `.github/dependabot.yml` (REQ-005, REQ-007).
- [x] Task 150.110: Update `AGENTS.md` and `README.md` (REQ-013); run all gates locally; open the pull request and get every job green except `diagrams`, a report until issue #22 (ACC-001, ACC-002, ACC-005, ACC-009). The `diagrams` job was removed from `ci.yml` later (Task 158.150).

#### Phase 155: Review Follow-Up

- [x] Task 155.100: Fix the review findings E1 and D1–D7 (documentation and plan).
- [x] Task 155.110: Fix the review findings S1–S5 (code smells).
- [x] Task 155.120: Implement the review findings G1 and I1–I4.

#### Phase 157: Branch and Release Model

- [x] Task 157.100: `commit-check` excludes the commits already on a protected branch (`git rev-list --no-merges <range> --not <existing refs of origin/dev, origin/main, origin/release/*>`) for pull request, push and explicit ranges; missing refs and refs without their commit are left out, the refs used are printed, and a range with 0 commits passes; tests with fake `origin/...` refs (decision 3 of 2026-12-24).
- [x] Task 157.110: New gate `check-branch-flow` (`scripts/gates/check_branch_flow.py`, `justfile` recipe, CI job): a pull request into `main` must come from `release/*`; other pull requests, other events and a local run without an event pass; `release/**` in the `push` trigger of `ci.yml`; tests.
- [x] Task 157.120: `branch-protection.md`: `main` with `strict` false (decision 2), 15 required checks with `check-branch-flow`, the `release/*` ruleset and the tag ruleset `release-tags`, E1 resolved by decision 3, the new order; the JSON bodies pass `jq empty`.
- [x] Task 157.130: The release SOP 976e3a47-e729-4f01-9ded-fa5ffa322640 (`mcp__specmgr__create_sop`), and `<VersionPrefix>0.1.0</VersionPrefix>` in `Directory.Build.props`.
- [x] Task 157.140: Documentation: `AGENTS.md` (branch model, `sop` in the type list, `check-branch-flow`), `README.md` (the gate and the branch model with a link to the SOP), and this plan (REQ-014, ACC-010, scope, decisions, Updates).

#### Phase 158: Multi-Contributor Hardening

- [x] Task 158.100: Owner decisions 1 and 2 of Phase 158: new workflow `.github/workflows/branch-flow.yml` (`pull_request` with `opened`, `reopened`, `synchronize`, `edited`) with the job `check-branch-flow`, removed from `ci.yml`; `check-branch-flow` also requires that the head repository is the base repository when the base is `main`; tests with `edited` payloads (`changes.base.ref.from`) and fork payloads, and the local simulation with `--base-repo`/`--head-repo`.
- [x] Task 158.110: Owner decisions 4 to 10 of Phase 158 in `branch-protection.md`: the split rulesets `<name>-checks` and `<name>-review`, the tag ruleset `release-tags-create`, the fork pull request approval, Dependabot security updates, `allow_update_branch`, `delete_branch_on_merge`, the allowed actions as confirmed; the target-state table, the commands, the checks and the order; the 15 required checks with their source; the open owner points on a retargeted pull request and on forks resolved.
- [x] Task 158.120: Owner decision 3 of Phase 158: the SOP 976e3a47-e729-4f01-9ded-fa5ffa322640 set to `active` (draft -> approved -> active), and its text updated for `branch-flow.yml`, the fork check, the review, and who creates tags and merges.
- [x] Task 158.130: This plan (REQ-006, REQ-010, REQ-011, REQ-014, ACC-006 to ACC-008, ACC-010, Scope, Design Notes, Tasks, Decisions Made, Updates, Current Status), `AGENTS.md`, `README.md`, and the comment of `.github/CODEOWNERS`.
- [x] Task 158.140: Add a catch-all `* @dfch` to `.github/CODEOWNERS` (owner decision of 2026-12-24).
- [x] Task 158.150: Remove the `diagrams` job from `ci.yml` until PR #30 is merged (owner decision of 2026-12-24, Option A).

#### Phase 160: GitHub Settings

- [x] Task 160.100: Write `branch-protection.md` in this feature folder: the target state, the `gh api` commands (POST for a new ruleset, PUT replaces a whole ruleset), and the before state.
- [ ] Task 160.110: After the merge into `dev` and with owner approval, in this order (`branch-protection.md`, "The order"): apply the repository settings first (Q6 and decisions 6 to 10 of Phase 158); turn on the CodeQL default setup and wait until its first analysis is finished, before the `code_scanning` rule exists; then create the rulesets `dev-checks` and `dev-review`, together with `release-checks`, `release-review`, `release-tags` and `release-tags-create` (Phases 157 and 158). Record the before/after GET output (REQ-010 to REQ-012, ACC-006, ACC-008). Progress (2026-12-24): the repository settings 2a, 2b, 2d and 2e are done; 2c (CodeQL default setup) is pending until GitHub detects C# after the next merge into `dev`; step 3 (the rulesets) follows after the first CodeQL analysis.
- [ ] Task 160.120: Throwaway pull request of the admin with a failing gate; confirm that it is blocked, also for `gh pr merge --admin`; close it.
- [ ] Task 160.130: At the first release (`release/0.1` into `main`, SOP 976e3a47-e729-4f01-9ded-fa5ffa322640): create the rulesets `main-checks` (with `strict` false) and `main-review` (ACC-007). The red `commit-check` run of the first release is resolved by owner decision 3 of 2026-12-24 (Task 157.100); no bypass is needed.

#### Phase 170: Close-Out

- [ ] Task 170.100: Set the status, link the PRs, and close issue #25 after the merge.

## Progress

### Current Status

**As of 2026-12-24 23:55**: PR #32 is merged into `dev` (merge commit `58f01dc53`); ACC-005 is confirmed (CI run 51675360008 and Branch flow run 51675360012 on head `11d5078b4`, all 15 checks green; the push run on `dev` green with 14 jobs, also its re-run 51675797746). Task 160.110, step 2 (repository settings, owner-approved, applied by the orchestrator at 23:16 to 23:18): 2a (merge settings), 2b (Actions permissions, selected actions, SHA pinning), 2d (Dependabot alerts and security updates) and 2e (fork pull request approval `all_external_contributors`) are done. 2c (CodeQL default setup for `actions`, `csharp`, `python`) is pending: GitHub returned HTTP 422 because its language statistics still show only Python (not recalculated since the merge). By the owner's decision of 2026-12-24, the merge of the pull request that carries this record (a push to `dev`) is to trigger the recalculation, and 2c is then repeated unchanged. Step 3 (the six rulesets) follows after the first CodeQL analysis. `.github/dependabot.yml` now sets a Conventional Commits `commit-message` prefix (`ci` for `github-actions`, `build` for `nuget` and `uv`, with `include: scope`). Not yet committed or pushed. Task 160.110 and ACC-008 stay open.

**As of 2026-12-24 22:58**: Task 158.150 is done (not yet committed or pushed): the `diagrams` job is removed from `ci.yml` until PR #30 (GitHub issue #22) is merged (owner decision of 2026-12-24, Option A). `ci.yml` has 14 jobs, the 14 required checks from it; with `check-branch-flow` of `branch-flow.yml` there are 15 required checks. The `diagrams` recipe, `render-diagrams`, `scripts/gates/diagrams.py` and its tests stay; `just diagrams` still fails locally with the same 7 findings. ACC-005 by its new wording (every CI job green) is to be confirmed on the next CI run on PR #32. **Open follow-up (after the merge of PR #30; GitHub issue #33):** run `just render-diagrams` with the pinned PLANTUML_IMAGE, commit the renders, add the `diagrams` job to `ci.yml` again, and make `diagrams` the 16th required check in `dev-checks`, `main-checks` and `release-checks` (`branch-protection.md`, "A later change: read, modify, PUT").

**As of 2026-12-24 22:21**: Phases 100 to 158 (with Task 158.140: the catch-all `* @dfch` in `.github/CODEOWNERS`, owner decision of 2026-12-24) and Task 160.100 are done. Phase 158 (not yet committed or pushed; the orchestrator commits and pushes) hardened the controls for more than one contributor: `check-branch-flow` runs in its own workflow `branch-flow.yml`, also when the base of a pull request changes, and fails a pull request into `main` from a fork; `branch-protection.md` has eight rulesets (a checks ruleset without bypass and a review ruleset with 1 approval, code owner review and the admin bypass per protected branch; `release-tags` and `release-tags-create`) and the settings for fork workflows, Dependabot security updates, `allow_update_branch` and `delete_branch_on_merge`; the SOP is `active`; `just test-gates` passes 176 tests; every gate passes locally except `diagrams` (unchanged 7 findings). Open for the owner (`branch-protection.md`, "Points for the owner"): whether the push that creates `release/x.y` passes the `pull_request` rule of `release-checks` (to verify at the first release); the point on code owner coverage is resolved by the catch-all of Task 158.140. The state before Phase 158: PR #32 (`feat-25-ci-foundation` into `dev`) is open. CI run 51426550108 on PR #32 (head `fdb51cda`) is green in every job except `diagrams`, which was red until issue #22 (ACC-005; the job is removed by Task 158.150). Phase 157 added the branch and release model of the owner decisions of 2026-12-24 (not yet pushed; the orchestrator commits and pushes Phases 155 and 157): the gate `check-branch-flow` (16 CI jobs, 15 required checks), the exclusion of protected commits in `commit-check`, the `release/*` and tag rulesets in `branch-protection.md`, `VersionPrefix` 0.1.0, and the release SOP 976e3a47-e729-4f01-9ded-fa5ffa322640. Every gate passes locally except `diagrams` (unchanged 7 findings), and `just test-gates` passes 156 tests. ACC-001 to ACC-005, ACC-009 and ACC-010 are met. Waiting for the merge of PR #32. Open: Tasks 160.110 to 160.130 (owner-approved, after the merge into `dev`: the settings and the six `dev`, `release/*` and tag rulesets; the two `main` rulesets at the first release `release/0.1`, which needs no bypass) and Task 170.100 (close-out after the merge); ACC-006 to ACC-008 depend on them.

### Blockers

- None.

### Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

#### 2026-12-24 23:55:08.783+01:00 - Repository settings applied, 2c pending (Task 160.110, step 2); Dependabot commit prefix

The owner approved step 2 of `branch-protection.md`, "The order"; the orchestrator applied it on 2026-12-24 between 23:16 and 23:18 +01:00 (REQ-011, REQ-012). The log, with before and after values read with `gh api` GET:

```
== before 2026-12-24 23:16:01+01:00
repo:                     {"allow_merge_commit":true,"allow_rebase_merge":true,"allow_squash_merge":true,"allow_update_branch":false,"delete_branch_on_merge":false}
actions/permissions:      {"enabled":true,"allowed_actions":"all","sha_pinning_required":false}
code-scanning/default-setup: {"languages":["actions","python"],"query_suite":"default","state":"not-configured"}
vulnerability-alerts:     HTTP/2.0 404 Not Found
automated-security-fixes: {"enabled":false,"paused":false}
fork-pr-contributor-approval: {"approval_policy":"first_time_contributors"}
== 2a 23:16:12  PATCH repo -> {"allow_merge_commit":true,"allow_rebase_merge":false,"allow_squash_merge":false,"allow_update_branch":true,"delete_branch_on_merge":true}
== 2b 23:16:13  PUT actions/permissions + selected-actions; check:
actions/permissions:      {"enabled":true,"allowed_actions":"selected",...,"sha_pinning_required":true}
selected-actions:         {"github_owned_allowed":true,"patterns_allowed":["astral-sh/setup-uv@*"],"verified_allowed":false}
== 2b check: dev CI re-run 51675797746 completed 2026-12-24T22:18:10Z success, all jobs success (actions allowed under the new policy)
== 2c 23:18:29  PATCH code-scanning/default-setup {"state":"configured","languages":["actions","csharp","python"],"query_suite":"default"}
-> HTTP 422 "One or more languages you selected are not present in the repository."
== 2d 23:18:29  PUT vulnerability-alerts -> 204; PUT automated-security-fixes -> 204
== 2e 23:18:30  PUT actions/permissions/fork-pr-contributor-approval approval_policy=all_external_contributors -> 204
== checks 23:18:31
code-scanning/default-setup: {"languages":["actions","python"],"query_suite":"default","state":"not-configured"}
vulnerability-alerts:     HTTP/2.0 204 No Content
automated-security-fixes: {"enabled":true,"paused":false}
fork-pr-contributor-approval: {"approval_policy":"all_external_contributors"}
```

- 2a, 2b, 2d and 2e are done and match REQ-011. 2b check: the re-run 51675797746 of the CI push run on `dev` was green in every job under the new Actions policy.
- 2c failed with HTTP 422. GitHub's `/languages` reports `{"Python":133569}`, exactly the Python byte total of the `dev` before the merge (`a6d1d73b0`); today's `dev` has 240,760 bytes of Python and about 12.5 KB of C#. GitHub has not recalculated the language statistics since the merge of PR #32, so CodeQL does not offer `csharp` yet. A wait of 30 minutes did not change this. Next: by the owner's decision of 2026-12-24 (Decisions Made), the merge of the pull request that carries this record triggers the recalculation; then 2c is repeated unchanged. Step 3 (the rulesets) follows after the first CodeQL analysis.
- ACC-005 confirmed: CI run 51675360008 and Branch flow run 51675360012 on PR #32 head `11d5078b4` were green, all 15 checks; the push run on `dev` after the merge (`58f01dc53`) was green with 14 jobs, and so was its re-run 51675797746. ACC-008: progress note added (2a, 2b, 2d, 2e met; 2c pending), not ticked. Task 160.110: progress note, not ticked.
- `.github/dependabot.yml`: each update entry has `commit-message` with `include: "scope"`; prefix `ci` for `github-actions`, `build` for `nuget` and `uv`. Dependabot's default subject "Bump x from a to b" fails `commit-check`. The subjects are now for example `ci(deps): bump ...`, `build(deps): bump ...`, or `build(deps-dev): bump ...` when only development dependencies change (the uv dev group). The three subjects match the regex of the `conventional-commit` hook; "Bump ruff from ..." does not. The fixture `scripts/gates/fixtures/dependabot/good/dependabot.yml` is unchanged: it is a minimal example for the cooldown audit and does not mirror the real file.

#### 2026-12-24 22:58:17.764+01:00 - `diagrams` job removed from CI until PR #30 (Task 158.150 done)

- `.github/workflows/ci.yml`: the job `diagrams` is removed (14 jobs now); the header says that `diagrams` is deliberately not a job until PR #30 / issue #22, and that the follow-up adds it again. The `justfile`, `scripts/gates/diagrams.py` and `scripts/gates/tests/test_diagrams.py` are unchanged; `diagrams/` is not touched.
- This plan: REQ-006, ACC-005 (new wording; evidence to be confirmed on the next CI run on PR #32), Scope, Design Notes (required checks), Task 150.110 (note), Task 158.150, Decisions Made (the new entry; the Phase 150 `diagrams` decision marked as superseded), Current Status with the open follow-up, Related PRs, More Information. `branch-protection.md`: the 15 required checks are all 14 jobs of `ci.yml` plus `check-branch-flow`; "The order", step 1, without the `diagrams` exception; the read-modify-PUT example refers to the follow-up after PR #30. `AGENTS.md` and `README.md`: `diagrams` is a local gate that becomes a CI job and a required check after PR #30 / issue #22.
- Gate evidence (local): `just check-workflows`: 2 workflows, 15 jobs, 0 problems, actionlint exit 0; `just check-pins`: 3 workflow/action files, 32 `uses:`, failed 0; `just workflow-scan`: no findings (15 suppressed); `just validate`: linted=111 failed=0 skipped=4; `just reuse-lint`: 537 / 537, compliant; `just test-gates`: 176 passed; `just diagrams`: exit 1, 7 findings (unchanged, expected).

#### 2026-12-24 22:21:00.631+01:00 - Catch-all code owner (Task 158.140 done)

- `.github/CODEOWNERS`: new first rule `* @dfch`; the header comment explains the catch-all and why it must stay first (the last matching pattern wins); the specific entries are unchanged and mark the gate-defining paths.
- This plan: REQ-008, Task 158.140, Decisions Made, Current Status. `branch-protection.md`: the owner point "Code owner coverage" is resolved, and the statements that the code owner review covers only the listed paths are adjusted. `AGENTS.md` and `README.md`: "a code owner's for the paths in `.github/CODEOWNERS`" changed to say that the code owner (catch-all) reviews every path.
- No GitHub setting was changed.

#### 2026-12-24 21:34:44.572+01:00 - Multi-contributor hardening (Phase 158 done)

- Task 158.100: new `.github/workflows/branch-flow.yml` ("Branch flow"): SPDX and comment header, `on: pull_request` with `types: [opened, reopened, synchronize, edited]` and no push trigger (the gate passes every other event), `permissions: contents: read`, concurrency group `${{ github.workflow }}-${{ github.event.pull_request.number }}` with `cancel-in-progress: true`, one job `check-branch-flow` (checkout with `persist-credentials: false`, the setup action, `timeout-minutes: 15`, `run: just check-branch-flow`). The job is removed from `ci.yml` (15 jobs now), whose header says where the gate is. `check-workflows`, `workflow-scan` and `check-pins` accept the new workflow without a gate change (2 workflows, 16 jobs; 16 suppressed `self-repository`; 3 workflow/action files, 34 `uses:`). `scripts/gates/check_branch_flow.py`: a `PullRequest` record with base, head, base and head repository and the old base of an `edited` event; for base `main` the head must be `release/<name>` and `pull_request.head.repo.full_name` must equal `pull_request.base.repo.full_name` (a missing head repository, as for a deleted fork, fails); the old base `changes.base.ref.from` is printed, and the gate checks the current `pull_request.base.ref`. Local simulation: `--base REF --head REF` alone assumes the head in the base repository (as before); `--base-repo OWNER/NAME --head-repo OWNER/NAME` (both or none, only with `--base`/`--head`) compares the repositories as for an event. The `justfile` comment of the recipe says so. New fixtures `scripts/gates/fixtures/branch-flow/*.json` (8 full payloads; the prefix `pass-`/`fail-` is the expected result): an `edited` event with the base changed `dev` -> `main` (fails for `feat-x`, passes for `release/0.1`), changed `main` -> `dev` (passes), a fork `release/x` into `main` (fails, also as an `edited` event), a deleted fork (`head.repo` null) into `main` (fails), a fork into `dev` (passes), and `release/0.1` into `main` (passes). `test_check_branch_flow.py`: 39 tests (19 before), with the fixture payloads, the current-base test, fork tests through the payload and through the simulation, and the new wrong-argument cases.
- Task 158.110: `branch-protection.md` rewritten for decisions 4 to 10: eight rulesets (`dev-checks`, `dev-review`, `main-checks`, `main-review`, `release-checks`, `release-review`, `release-tags`, `release-tags-create`) in one table; the rules of the checks and review rulesets; how they work together, with the GitHub docs cited (see Decisions Made); the 15 required checks with their source (the 14 jobs of `ci.yml` without `diagrams`, plus `check-branch-flow` of `branch-flow.yml`; a required check is matched by name and `integration_id`, not by workflow); the repository settings with `allow_update_branch`, `delete_branch_on_merge`, `approval_policy` `all_external_contributors` and Dependabot security updates; the commands (step 2a with the two new repository fields, step 2d with `automated-security-fixes`, new step 2e for `fork-pr-contributor-approval`, steps 3, 3b, 3c and 5 with the split bodies, a new "All bodies at a glance" listing); the checks (8 rulesets, the bypass per ruleset, the throwaway pull request rejected also with `gh pr merge --admin`); the open owner points on a retargeted pull request, forks, `allow_update_branch` and `delete_branch_on_merge` marked as resolved; two new points for the owner: whether the `pull_request` rule of `release-checks` (no bypass) rejects the push that creates `release/x.y` (SOP step 2; to verify at the first release), and that the code owner review applies only to the paths of `.github/CODEOWNERS`. Before state: a GET on 2026-12-24 21:27 +01:00 added `fork-pr-contributor-approval` `first_time_contributors` and confirmed the other values (rulesets `[]`, `allow_update_branch` false, `delete_branch_on_merge` false, `automated-security-fixes` `enabled` false, `vulnerability-alerts` 404, CodeQL `not-configured`, `dfch` the only collaborator). `jq empty` passes on all eight bodies (the `release-*` and `main-*` bodies built from the `dev` bodies with the documented `jq` commands); the 15 contexts equal the job ids of both workflows without `diagrams`. No GitHub setting was changed.
- Task 158.120: SOP 976e3a47-e729-4f01-9ded-fa5ffa322640: the definition of a protected branch (the two rulesets), the roles (only the admin creates a release tag; anybody may open a pull request; the review of other contributors; the admin merges their own pull request by the review bypass, never without the checks), Support (`branch-flow.yml`, the approval of fork workflows), Safety (no pull request into `main` from a fork or after a base change; only the admin creates tags; nobody moves or deletes one), steps 5, 6 and 9 (the review; the admin creates the tag; `release/x.y` survives the automatic deletion), More Information, and an Updates entry. The status went `draft` -> `approved` -> `active`: the state machine of the SOP domain allows only `approved` or `review` from `draft`, and `active` from `approved`.
- Task 158.130: this plan (Overview, REQ-006, REQ-010, REQ-011, REQ-014, ACC-006 to ACC-008, ACC-010, Scope, Design Notes, the Q table heading, Phase 158, Tasks 160.110 to 160.130, Decisions Made, Current Status), `AGENTS.md` ("Project state": the two workflows and the target review rule; "Commands": the fork check and the simulation options of `check-branch-flow`), `README.md` ("Development": the two workflows, the review in the target rulesets, the gate table) and the comment of `.github/CODEOWNERS` (the code owner review is now required by the review rulesets, not "not yet").
- Gate evidence (local): `just validate`: linted=111 failed=0 skipped=4; `just commit-check origin/dev..HEAD`: checked 12, failed 0; `just check-branch-flow`: no GitHub Actions event, passes; `just check-branch-flow --base main --head feat-x`: exit 1 (expected); `just check-pins`: 3 workflow/action files, 34 `uses:`, failed 0; `just check-sudo`: 33 files, failed 0; `just check-workflows`: 2 workflows, 16 jobs, 0 problems, actionlint exit 0; `just workflow-scan`: no findings (16 suppressed); `just secret-scan`: 127 commits, no leaks; `just reuse-lint`: 537 / 537, compliant; `just diagrams`: exit 1, 7 findings (unchanged); `just lint-python`, `just format-dotnet` pass; `just build`: 0 warnings, 0 errors; `just test-unit`: 2/2; `just test-architecture`: 3/3; `just test-gates`: 176 passed; `uv lock --check` passes.

#### 2026-12-24 19:52:15.357+01:00 - Branch and release model (Phase 157 done)

- Task 157.100: `scripts/gates/commit_check.py` lists the protected refs with `git for-each-ref refs/remotes/origin/dev refs/remotes/origin/main refs/remotes/origin/release/`, keeps a ref only if `git rev-parse --verify --quiet <ref>^{commit}` succeeds (a ref whose commit is not in the clone is printed as "left out"), and checks `git rev-list --reverse --no-merges <range> --not <refs>` for every kind of range (argument, pull request, push, new branch). It prints the refs it used ("none found" without any), and a range with no commit left passes with "nothing to check" and "checked: 0, failed: 0". Six new tests in `test_commit_check.py` with fake `refs/remotes/origin/...` refs in a temporary repository: a bad commit already on `origin/dev` is skipped; a bad new commit of a pull request branch fails; the first release pull request `release/0.1` -> `main` (a pull_request event, `main` far behind, the old bad commit on `origin/dev`) passes with 0 commits; a push range that is all on `origin/dev` passes; without protected refs every commit is checked; a ref without its commit is left out. The hook-equivalence test `test_rule_equals_the_hook` is unchanged and passes. The CI assumption is checked: the actions/checkout README of v7.0.1 says "Set `fetch-depth: 0` to fetch all history for all branches and tags" (input doc: "0 indicates all history for all branches and tags"); the `commit-check` job has `fetch-depth: 0`.
- First-release demonstration: `commit_check.py origin/main..origin/dev` gave "checked: 92, failed: 1" before the change (`Import GraphMgr design and specs from RelMgr`) and gives "protected refs: origin/dev, origin/main", "checked: 0, failed: 0" after it.
- Task 157.110: new `scripts/gates/check_branch_flow.py` and recipe `check-branch-flow *args` (positional arguments, as `commit-check`). For a `pull_request` event it reads `pull_request.base.ref` and `head.ref` from `GITHUB_EVENT_PATH`; base `main` requires a head `release/<name>`; other bases are not restricted; another event or no event passes with a message; `--base REF --head REF` simulates a pull request. New `scripts/gates/tests/test_check_branch_flow.py` (19 tests): the six cases of the task (and `release/` without a name -> `main` fails) through an event payload and through the arguments, a push event, a local run, wrong arguments (exit 2), an event without refs. `ci.yml`: new job `check-branch-flow` (checkout with `persist-credentials: false`, the setup action, `run: just check-branch-flow`, 15 minutes), and `push` `branches: [dev, main, "release/**"]`; the concurrency expression is unchanged, so push runs on `release/**` get their SHA group and are never cancelled (the comment says so). No test compares the gates with the CI jobs; `check-workflows` (each job runs `just <job id>`, an existing recipe) covers the new job.
- Task 157.120: `branch-protection.md`: four rulesets (`dev`, `main`, `release`, `release-tags`); `main` with `strict_required_status_checks_policy` false, made from the `dev` body with `jq`; `release` from the `dev` body with `refs/heads/release/**` and `do_not_enforce_on_create` true; the tag ruleset `release-tags` (`target` `tag`, `refs/tags/v*`, rules `deletion`, `update` with `update_allows_fetch_and_merge` false, `non_fast_forward`, no bypass, no `creation` rule; rule types from the REST reference "Create a repository ruleset" and "Available rules for rulesets", read on 2026-12-24); 15 required checks with `check-branch-flow`; the order (the `release` and tag rulesets with `dev`, `main` at the first release); E1 rewritten as resolved by decision 3; a new owner point on a pull request whose base is changed to `main` afterwards. `jq empty` passes on all four bodies (the `main` and `release` bodies built with the documented `jq` commands); the 15 contexts equal the job ids of `ci.yml` without `diagrams`.
- Task 157.130: SOP 976e3a47-e729-4f01-9ded-fa5ffa322640 "Release: Branch Model and Release Procedure" (status draft) at `docs/sop/en/97/976e3a47-e729-4f01-9ded-fa5ffa322640-release-branch-model-and-release-procedure.md`, created with `create_sop` after `get_sop_template` and `get_sop_example`; specmgr 0.40.0 lint: linted=1 failed=0; `reuse spdx` shows `AGPL-3.0-only` from the `docs/**` annotation. `Directory.Build.props` has `<VersionPrefix>0.1.0</VersionPrefix>` with a comment that it is set on the release branch per the SOP; `just build` 0 warnings, and the core assembly has FileVersion 0.1.0.0.
- Task 157.140: `AGENTS.md` ("Project state": the branch model with the SOP id; "docs/": `sop` added to the type list, nothing else; "Commands": `check-branch-flow` and the `commit-check` exclusion), `README.md` ("Development": the branch model with a link to the SOP, `check-branch-flow` in the gate table), and this plan (Overview, REQ-006, REQ-010, REQ-014, ACC-010, Scope, Design Notes, Related Decisions, Tasks 157.100 to 157.140, 160.110, 160.130, Decisions Made).
- Gate evidence (local): `just validate`: linted=111 failed=0 skipped=4 (110 plus the SOP); `just commit-check origin/dev..HEAD`: protected refs origin/dev, origin/main; checked 11, failed 0; `just check-branch-flow`: no GitHub Actions event, passes; `just check-pins`: 2 files, 34 `uses:`, failed 0; `just check-sudo`: 32 files, failed 0; `just check-workflows`: 1 workflow, 16 jobs, 0 problems, actionlint exit 0; `just workflow-scan`: no findings (16 suppressed); `just secret-scan`: 126 commits, no leaks; `just reuse-lint`: 528 / 528, compliant; `just diagrams`: exit 1, 7 findings (unchanged); `just lint-python`, `just format-dotnet` pass; `just build`: 0 warnings, 0 errors; `just test-unit`: 2/2; `just test-architecture`: 3/3; `just test-gates`: 156 passed; `uv lock --check` passes.

#### 2026-12-23 21:29:36.914+01:00 - Review follow-up (Phase 155 done; Task 150.110 done)

Documentation and plan (Task 155.100):

- E1: `branch-protection.md`, "Points for the owner": the first release to `main` is rewritten. Both options, (a) the fast-forward and (b) a release pull request merged with the bypass, leave one red `commit-check` push run on `main`: the push range `2e39694..<dev tip>` holds 92 non-merge commits with `e7c7d12` "Import GraphMgr design and specs from RelMgr" (checked locally: `just commit-check` on `origin/main..origin/dev`: checked 92, failed 1), and `--no-merges` still lists it in (b). The three mitigation options are listed; the choice is an open owner decision for Task 160.130. `commit_check.py` is unchanged (Decisions Made).
- D1: Current Status rewritten; PR #32 added to Related PRs / Commits.
- D2: Task 150.110 says "every job green except `diagrams`", as ACC-005 does, and is ticked: CI run 51426550108 on PR #32 (head `fdb51cda`) has 14 jobs `success` and `diagrams` `failure`.
- D3: Task 160.110 and the order list of the Design Notes now have the order of `branch-protection.md`: repository settings first, the CodeQL default setup with its first analysis finished before the `code_scanning` rule, then the `dev` ruleset.
- D4: ACC-001 to ACC-005 and ACC-009 ticked, each with its evidence; ACC-006 to ACC-008 stay open.
- D5: `AGENTS.md` (section "docs/", first bullet): the lint command is now `just validate` for the full check, or `uvx --from 'biz-dfch-specmgr[mcp]==<SPECMGR_VERSION from tools/versions.env>' specmgr lint <files...>` for single files. The rest of the section is unchanged (issue #22).
- D6: the docstrings of `check_workflows.py`, `workflow_scan.py` and `check_pins.py` say that the "no workflows" pass is for the fixture tests and for a repository without workflows, not "Phase 150 adds them".
- D7: `pyproject.toml` `requires-python = ">=3.14,<3.15"`; `uv lock` rewrote `uv.lock` (`requires-python = "==3.14.*"`, the cp315 wheels of PyYAML dropped; no package version changed); `uv lock --check` passes. REQ-003 is unchanged.

Code smells (Task 155.110):

- S1: `[tool.ruff.lint.per-file-ignores] "tests/**/*.py" = ["E501"]` removed from `pyproject.toml`; `scripts/gates/tests` needs no E501 ignore (`ruff check` passes).
- S2: `_lib.py` has `UTF8_ENV = {"PYTHONUTF8": "1"}` with the one comment; `validate.py`, `workflow_scan.py` and `reuse_lint.py` pass `env=UTF8_ENV` to `run()`, which merges it with `os.environ`, and no longer set the global `os.environ`.
- S3: `secret_scan.py` returns `EXIT_ERROR` for a usage error.
- S4: `commit_check.py` `message_of` turns `CalledProcessError` into `GateError` (exit 2); new test `test_message_of_an_unknown_commit_is_an_error`.
- S5: `.editorconfig`: the sections `[*.{cs,py,sh}]` and `[justfile]` with only `indent_size = 4` are removed; `[*]` sets the same value, so the effective settings are unchanged.

Gaps and improvements (Task 155.120):

- G1: new rule `LayerRules.WrappersMustDependOnCore(Assembly coreAssembly)`: every type in the wrapper namespaces (`WrapperNamespacePattern`) must depend on a type of the core assembly. It calls `WithoutRequiringPositiveResults`, so it passes vacuously while no wrapper type exists (without it, ArchUnitNET fails the rule today: "The rule requires positive evaluation", checked); the comment explains why. `CoreMustNotDependOnWrappers` is unchanged. New test `LayerTests.RestAndMcpWrappersDependOnCore`. Bad fixture: `Biz.Dfch.GraphMgr.Mcp.Fixture.McpToolWithoutCore` in `Biz.Dfch.GraphMgr.Architecture.BadFixture`; `LayerRuleFixtureTests` has `WrappersMustDependOnCoreFailsOnBadFixture` and `WrappersMustDependOnCorePassesWithoutWrappers`; `test_architecture_fixture.py` expects 4 succeeded tests.
- I1: `scripts/gates/test-unit.sh` runs every `tests/*.Tests/*.csproj` except `Biz.Dfch.GraphMgr.Architecture.Tests`, one `dotnet test --project` per project (a loop; `--solution` would also run the architecture tests and need a filter); with `--list` it and `test-architecture.sh` print their projects. New `scripts/gates/tests/test_test_projects.py` (4 tests): every test project of `Biz.Dfch.GraphMgr.slnx` runs in `test-unit` or `test-architecture`, none in both, and none outside the solution. Checked negatively: a project added to the `.slnx` that no gate runs, and a test project outside the `.slnx`, each fail a test.
- I2: `AGENTS.md`, "Planned architecture": a bullet on the prefixes `Biz.Dfch.GraphMgr.Rest*` / `Biz.Dfch.GraphMgr.Mcp*` and that every new production project must be referenced by the architecture test project.
- I3: `ci.yml` `concurrency`: `cancel-in-progress: ${{ github.event_name == 'pull_request' }}`, and the group of a push run is the commit SHA (`${{ github.workflow }}-${{ github.event_name == 'pull_request' && github.ref || github.sha }}`), because GitHub also cancels a pending run of the same group when a newer one queues.
- I4: every job has `timeout-minutes`: 15, `secret-scan` 20, `test-gates` 30. `check-workflows` (shape rules check only steps and `name:`) and zizmor accept I3 and I4, so no gate was changed.

Gate evidence (local, after the changes): `just validate`: linted=110 failed=0 skipped=4 (the fourth is `branch-protection.md`, not a specmgr document); `just commit-check origin/dev..HEAD`: checked 10, failed 0; `just check-pins`: 2 files, 32 `uses:`, failed 0; `just check-sudo`: 30 files, failed 0; `just check-workflows`: 1 workflow, 15 jobs, 0 problems, actionlint exit 0; `just workflow-scan`: no findings (15 suppressed); `just secret-scan`: 125 commits, no leaks; `just reuse-lint`: 525 / 525, compliant; `just diagrams`: exit 1, 7 findings (unchanged: six missing `diagrams/uc/*.svg`, the out-of-date `refs` SVG); `just lint-python`, `just format-dotnet` pass; `just build`: 0 warnings, 0 errors; `just test-unit`: 1 project (`Biz.Dfch.GraphMgr.Core.Tests`), 2/2; `just test-architecture`: 3/3 (with `RestAndMcpWrappersDependOnCore`); `just test-gates`: 131 passed; `uv lock --check` passes.

#### 2026-12-23 21:02:43.501+01:00 - `branch-protection.md` written (Task 160.100 done)

- `.specmgr/feat/feat-25-ci-foundation/branch-protection.md` (plain Markdown, covered by the `.specmgr/**` annotation of `REUSE.toml`; `reuse spdx` shows `AGPL-3.0-only`): who does what, the before state, the target state of both rulesets and of the repository settings (Q1, Q5, Q6), the order, the commands (POST bodies as heredoc files; read-modify-PUT with `jq` for a later change), the checks after each step, and points for the owner. No GitHub setting was changed; only GET calls were run.
- Before state (GET, 2026-12-23 21:00 +01:00): no rulesets (`[]`), `rules/branches/dev` `[]`, no classic protection on `dev` or `main` (404); merge commit, squash and rebase all allowed, `delete_branch_on_merge` false, `allow_update_branch` false; Actions `allowed_actions` `all`, `sha_pinning_required` false, `selected-actions` 409; workflow token `read`; CodeQL default setup `not-configured` (detected languages `["python"]`, `query_suite` `default`), no analyses (404); Dependabot alerts off (404), automated security fixes off; secret scanning and push protection on; `dfch` the only collaborator (admin); no workflow run yet (`total_count` 0); `main` is "Initial commit", an ancestor of `dev`.
- Target: rulesets `dev` (`~DEFAULT_BRANCH`) and `main` (`refs/heads/main`) with equal rules: `deletion`, `non_fast_forward`, `pull_request` (0 approvals, no code owner review, stale reviews dismissed, `allowed_merge_methods` `["merge"]`), `required_status_checks` (strict, the 14 jobs of `ci.yml` except `diagrams`, `integration_id` 15368; the list was compared with the job ids of `ci.yml`), `code_scanning` (CodeQL, `high_or_higher` / `none`); bypass `RepositoryRole` `actor_id` 5 (admin; confirmed by GET on `dfch/biz.dfch.SpecMgr` ruleset 30049580 and the Terraform GitHub provider docs) in mode `pull_request`. Settings: merge commits only; Actions `selected` with `sha_pinning_required` true, `github_owned_allowed` true, `verified_allowed` false, `patterns_allowed` `["astral-sh/setup-uv@*"]` (the only non-GitHub action in `.github/`); CodeQL default setup `configured` with `actions`, `csharp`, `python` and `query_suite` `default` (identifiers from the REST docs); Dependabot alerts on, security updates an owner option.
- `jq empty` passes on both ruleset bodies (`main` is derived from the `dev` body with `jq`, so the rules are equal) and on the three inline bodies.

#### 2026-12-23 20:52:13.947+01:00 - CI workflow (Task 150.100 done; Task 150.110 done except the pull request)

- Action pins, each the latest stable release on 2026-12-23 (`gh api repos/<repo>/releases/latest`), the SHA read with `gh api repos/<repo>/git/ref/tags/<tag>` and checked with `gh api repos/<repo>/commits/<tag>`. All three tags are lightweight tags (object type `commit`), so no dereference was needed:
  - `actions/checkout` v7.0.1: `3d3c42e5aac5ba805825da76410c181273ba90b1` (the same as SpecVwr).
  - `astral-sh/setup-uv` v10.4.2: `36300bab3f61b84e19f32b6bd26b7897f3c7e951` (the same as SpecVwr).
  - `actions/setup-dotnet` v6.1.0 (released 2026-11-03): `0f4a354dd5547a28c70b7853dbd95d5b67886e73`. Its `global-json-file` input exists in v6.1.0.
- `.github/actions/setup/action.yml` (composite): setup-uv with `version: "0.13.17"` (UV_VERSION), `uv tool install rust-just==1.60.0` (JUST_VERSION), with input `pre-commit: "true"` `uv tool install pre-commit==4.7.0` (PRE_COMMIT_VERSION), and with input `dotnet: "true"` `actions/setup-dotnet` with `global-json-file: global.json`. Python comes from uv and `.python-version`.
- `.github/workflows/ci.yml`: `on: pull_request` and `push` to `dev` and `main`, `permissions: contents: read`, concurrency group `${{ github.workflow }}-${{ github.ref }}` with `cancel-in-progress`. 15 jobs on `ubuntu-latest`, the job id equal to the gate name and no `name:`: checkout with `persist-credentials: false` (`fetch-depth: 0` for `commit-check` and `secret-scan`), the setup action (`dotnet` for `format-dotnet`, `build`, `test-unit`, `test-architecture` and `test-gates`; `pre-commit` for `test-gates`), and `run: just <gate>`. `commit-check` is plain `just commit-check` (range from `GITHUB_EVENT_PATH`).
- `.github/dependabot.yml`: weekly, one group per ecosystem, `cooldown` `default-days: 7`: `github-actions` (`directories` `/` and `/.github/actions/*`), `nuget` at `/` with `exclude-paths: ["scripts/gates/fixtures/**"]` (documented in the Dependabot options reference: glob patterns relative to `directory`), and `uv` at `/`.
- `.github/zizmor.yml` is unchanged; its rationale still holds: without it, zizmor 1.33.1 reports 15 `self-repository` findings (one per `uses: ./.github/actions/setup`), and with `uses: $/.github/actions/setup` actionlint 1.7.12 fails ("specifying action \"$/.github/actions/setup\" in invalid format because ref is missing").
- Gate changes: `workflow_scan.py` also scans `.github/dependabot.y(a)ml` (zizmor knows the file by its name; it reported `dependabot-cooldown` at medium before the cooldown was set), with fixtures `scripts/gates/fixtures/dependabot/good/` and `bad-cooldown/` and three tests. `test_lone_version_change_fails_on_repository` now covers every key that the repository repeats (DOTNET_SDK_VERSION, PYTHON_VERSION, UV_VERSION, JUST_VERSION, PRE_COMMIT_VERSION) and asserts that each file that repeats the key reports it (for example UV_VERSION in `.github/actions/setup/action.yml`). `check_pins.py` and `check_workflows.py` needed no change.
- Negative checks: an unknown input `dotnett` of the setup action makes actionlint (`just check-workflows`) fail.
- Fixture lock files removed (Decisions Made): new `scripts/gates/fixtures/Directory.Build.props` (imports the root props, `RestorePackagesWithLockFile` false); the four `packages.lock.json` files under `scripts/gates/fixtures/` are deleted; `test_architecture_fixture.py` and `test_code_gates.py` restore without `--locked-mode`; `.gitignore` ignores `/scripts/gates/fixtures/**/packages.lock.json` as a safety net; the comment of the `nuget` entry in `dependabot.yml` is updated. After the gate tests ran, no `packages.lock.json` exists under `scripts/gates/fixtures/`, and the build and format fixtures still fail as before (CS0219, WHITESPACE), so the root settings still apply. Re-run: `just test-gates` 126 passed; `just build` 0 warnings; `just reuse-lint` 522 / 522 compliant; `just check-pins` failed 0; `just lint-python` passes.
- `AGENTS.md` ("Project state" and "Commands" rewritten: .NET solution and test runner, Python only for CI tooling, `tools/versions.env`, the gates, tool installation, Conventional Commits, REUSE, merge commits) and `README.md` (repository layout, a "Development" section with the prerequisites and the gates) describe the toolchain (REQ-013). The other sections of `AGENTS.md` are unchanged (GitHub issue #22).
- Gate evidence (local): `just validate`: linted=110 failed=0 skipped=3; `just commit-check origin/dev..HEAD`: checked 7, failed 0; `just check-pins`: 2 workflow/action files, 32 `uses:`, failed 0; `just check-sudo`: 29 files, failed 0; `just check-workflows`: 1 workflow, 15 jobs, 0 problems, actionlint exit 0; `just workflow-scan`: no findings (15 suppressed: `self-repository`); `just secret-scan`: 121 commits, no leaks; `just reuse-lint`: 525 / 525, compliant; `just lint-python`, `format-dotnet`, `build` (0 warnings), `test-unit` (2/2), `test-architecture` (2/2) pass; `just test-gates`: 126 passed; `uv lock --check` passes. `just diagrams` fails as expected with 7 findings (six missing `diagrams/uc/*.svg`, the out-of-date `refs` SVG; issue #22).
- Open in Task 150.110: the push, the pull request and the first CI run (ACC-005). By the owner's run instruction nothing is pushed during the phases; the orchestrator pushes the branch and opens the pull request after Task 160.100, at the end of the run.

#### 2026-12-23 20:39:39.452+01:00 - Gates (Tasks 140.100 to 140.120; Phase 140 done)

- `justfile` (just 1.60.0, installed locally with `uv tool install rust-just==1.60.0`): one recipe per gate, exporting `DOTNET_CLI_TELEMETRY_OPTOUT`, `TESTINGPLATFORM_TELEMETRY_OPTOUT`, `DOTNET_NOLOGO` and `PYTHONDONTWRITEBYTECODE`. Gates: `validate`, `commit-check [range]`, `check-pins`, `check-sudo`, `check-workflows`, `workflow-scan`, `secret-scan`, `reuse-lint`, `diagrams` (plus `render-diagrams`, not a gate), `lint-python`, `format-dotnet`, `build`, `test-unit`, `test-architecture`, `test-gates`.
- `scripts/gates/`: Python gate scripts (`_lib.py`, `validate.py`, `commit_check.py`, `check_pins.py`, `check_sudo.py`, `check_workflows.py`, `workflow_scan.py`, `secret_scan.py`, `reuse_lint.py`, `diagrams.py`), run with `uv run --frozen python`; thin shell wrappers for single tools (`lint-python.sh`, `format-dotnet.sh`, `build.sh`, `test-unit.sh`, `test-architecture.sh`). Every version and image comes from `tools/versions.env`.
- `check-pins` compares `global.json`, `.python-version`, `minimum_pre_commit_version`, the inputs of the setup actions (`astral-sh/setup-uv`, `actions/setup-dotnet`, `actions/setup-python`, `extractions/setup-just`) and of the local actions (`inputs.*.default`), `<tool>==<version>` text pins (rust-just, pre-commit, biz-dfch-specmgr, reuse, zizmor) in `.github/`, `scripts/`, the `justfile` and `.pre-commit-config.yaml`; it requires 40-hex SHAs with `# <owner>/<name> <tag>`, `docker://` by digest, `*_IMAGE` by digest, and images in `scripts/` by digest. Without `.github/` workflows or actions it says "nothing to compare" and passes.
- `pyproject.toml`: dev group adds `pytest>=9.2.0,<10` and `pyyaml>=6.0.5,<7` (locked: pytest 9.2.0, PyYAML 6.0.5); `[tool.pytest.ini_options]` with `testpaths = ["scripts/gates/tests"]`; ruff excludes `scripts/gates/fixtures`. `.editorconfig`: `dotnet_diagnostic.IDE1006.severity = warning`; a throwaway field `s_bad` now fails `dotnet build` with IDE1006, and the solution still builds with 0 warnings. `.github/zizmor.yml` ported from SpecVwr (the `self-repository` rule stays disabled for actionlint 1.7.12). `REUSE.toml` annotates `scripts/gates/fixtures/**`.
- Fixtures (`scripts/gates/fixtures/`): a self-consistent check-pins tree `pins/good/` and 26 bad overlays `pins/bad/<case>/` with `expect.txt`; sudo examples; `commit-messages.txt` (14 pass, 12 fail); workflow examples (good, 13 bad for check-workflows including actionlint and shellcheck findings, 1 bad for zizmor); Python lint/format examples; .NET projects outside the `.slnx`: the architecture bad fixture and its tests, a build-warning fixture and a format fixture, each with a locked `packages.lock.json`.
- Gate evidence: `just validate`: linted=110 failed=0 skipped=3 (the baseline 109 plus this plan); `just commit-check origin/dev..HEAD`: 6 checked, 0 failed (the full history `HEAD`: 99 checked, 2 failed, the first two commits); `just check-pins`, `check-sudo` (26 files), `check-workflows` and `workflow-scan` ("no workflows") pass; `just secret-scan`: 120 commits, no leaks; `just reuse-lint`: compliant; `just lint-python`, `format-dotnet`, `build` (0 warnings), `test-unit` (2/2), `test-architecture` (2/2) pass; `just test-gates`: 122 passed (ACC-003, ACC-004: a lone bump of each version key fails check-pins, on the fixture tree and on a copy of this repository); `uv lock --check` passes.
- `just diagrams` fails as expected: the six `diagrams/uc/*.svg` renders are missing, and `diagrams/refs/797b22c3-....svg` is out of date. The committed SVG was rendered with PlantUML 1.2026.6; PLANTUML_IMAGE is 1.2026.10. Renders in the pinned image are byte-identical across runs (checked twice for the `refs` and a `uc` source), so the byte comparison is deterministic. No render was written or committed.

#### 2026-12-23 20:14:16.334+01:00 - .NET scaffold (Tasks 130.100 and 130.110; Phase 130 done)

- `global.json`: SDK `10.0.116`, `rollForward` `latestPatch`, `allowPrerelease` false, and `test.runner` `Microsoft.Testing.Platform` (Decisions Made). `nuget.config`: `<clear/>`, nuget.org only, package source mapping `*` to nuget.org.
- `Directory.Build.props`: `net10.0`, `Nullable`, `ImplicitUsings`, `LangVersion` latest, `TreatWarningsAsErrors`, `EnableNETAnalyzers`, `AnalysisLevel` `latest-recommended`, `EnforceCodeStyleInBuild`, `Deterministic`, `ContinuousIntegrationBuild` when `$(CI)` or `$(GITHUB_ACTIONS)` is `true`, and `RestorePackagesWithLockFile`.
- `Directory.Packages.props` (central package management), versions read on nuget.org on 2026-12-23, each the latest stable release: `xunit.v3` 4.0.4 (it pulls `xunit.v3.mtp-v2` 4.0.4 and Microsoft.Testing.Platform 2.5.3; no `Microsoft.NET.Test.Sdk` and no `xunit.runner.visualstudio` are needed) and `TngTech.ArchUnitNET.xUnitV3` 0.13.5 (with `TngTech.ArchUnitNET` 0.13.5).
- `Biz.Dfch.GraphMgr.slnx` with `src/Biz.Dfch.GraphMgr.Core` (only the marker type `CoreAssembly`), `tests/Biz.Dfch.GraphMgr.Core.Tests` (2 tests) and `tests/Biz.Dfch.GraphMgr.Architecture.Tests` (`LayerRules.CoreMustNotDependOnWrappers(Assembly)`, `SolutionArchitecture`, 2 tests). Each project has a committed `packages.lock.json`. `.gitignore` now ignores `bin/`, `obj/`, `TestResults/` and `*.user`. Every new file has an SPDX header, except the JSON files, which the `**/*.json` annotation of `REUSE.toml` covers.
- Gate evidence: `dotnet --version` gives 10.0.116; `dotnet restore --locked-mode Biz.Dfch.GraphMgr.slnx` succeeds; `dotnet build Biz.Dfch.GraphMgr.slnx -c Release --no-restore`: 0 warnings, 0 errors; `dotnet test --solution Biz.Dfch.GraphMgr.slnx -c Release --no-build`: 4 of 4 passed (in Microsoft.Testing.Platform mode `dotnet test` takes the solution with `--solution`); `dotnet format Biz.Dfch.GraphMgr.slnx --verify-no-changes`: exit 0; `uvx reuse==6.3.0 lint`: 382 / 382 files, compliant; `uv run --frozen ruff check`: all checks passed; specmgr lint of this README: 0 failed.
- The layer rule bites: a throwaway type `Biz.Dfch.GraphMgr.Rest.ThrowawayController` in the core assembly, used by a type in `Biz.Dfch.GraphMgr.Core`, made `CoreDoesNotDependOnRestOrMcpWrappers` fail with `FailedArchRuleException` ("Biz.Dfch.GraphMgr.Core.ThrowawayCoreUser does depend on Biz.Dfch.GraphMgr.Rest.ThrowawayController"); the same happened with `Biz.Dfch.GraphMgr.RestApi.Controllers`. After the throwaway file was removed, the tests passed again.
- `reuse lint` reports the `bin/` and `obj/` files of the new, still untracked project folders as unlicensed: `git ls-files --ignored --directory` does not list ignored folders inside an untracked folder. With the files tracked (`git add -N`, reverted after the check) or without build output, the result is compliant. This goes away with the commit.
- `dotnet build` does not report the naming rule IDE1006 of `.editorconfig` (a field `s_solution` built without a warning); `dotnet format --verify-no-changes` reports it. The `format-dotnet` gate (Phase 140) therefore covers the naming rules.

#### 2026-12-23 20:07:41.668+01:00 - Python tooling (Task 120.100; Phase 120 done)

- `src/biz_dfch_graphmgr/` and the console script `biz-dfch-graphmgr` are removed; `src/` no longer exists. `REUSE.toml` had no entry for it.
- `pyproject.toml` describes the non-package tools project `biz-dfch-graphmgr-tools`: `requires-python = ">=3.14"`, `[tool.uv] package = false`, no `[build-system]`, no `[project.scripts]`, no runtime dependencies, and `[dependency-groups] dev = ["ruff>=0.17.8,<0.18"]` (the upper bound keeps the formatter style of one ruff minor release). pytest is not added: there are no gate scripts yet (Phase 140).
- `[tool.ruff]` follows dfch/biz.dfch.SpecMgr (`line-length = 120`, `select = ["E", "F", "W"]`, `E501` ignored in `tests/**/*.py`), with `target-version = "py314"`, `include = ["*.py", "*.pyi", "pyproject.toml"]`, `extend-exclude = ["docs", ".specmgr", "diagrams", "*.md"]` and `force-exclude = true`. ruff 0.17 includes Markdown in its default file set (it formats the Python code blocks); the `include` and the `*.md` exclusion keep every Markdown file out, also when a path is given on the command line. The frozen spike scripts in `.specmgr/feat/` are not checked.
- `.python-version` is `3.14.11`, equal to `PYTHON_VERSION` in `tools/versions.env`. `uv lock` (uv 0.13.17) wrote `uv.lock` with ruff 0.17.8 (released 2026-12-17, the latest release on 2026-12-23); `REUSE.toml` covers `uv.lock` with an annotation because uv rewrites the file.
- Gate evidence: `uv lock --check` passes; `uv sync --frozen` and `uv run --frozen python --version` give `Python 3.14.11` (uv downloaded CPython 3.14.11); `uv run --frozen ruff check` reports "All checks passed!" and `ruff format --check` passes; `ruff check --show-files` lists only `pyproject.toml`; `ruff format --check` with explicit paths to `README.md`, `AGENTS.md`, `docs`, `diagrams` and a spike script finds no Python files; `uvx reuse==6.3.0 lint`: 366 / 366 files, compliant with REUSE 3.3.

#### 2026-12-23 20:05:09.187+01:00 - Repository basics (Tasks 110.100 to 110.120; Phase 110 done)

- `.gitattributes` (`* text=auto eol=lf`, binary types), `.editorconfig` (UTF-8, LF, 4 spaces for C#, Python and shell, 2 spaces for JSON, YAML and MSBuild/XML files, moderate C# style and naming rules for `dotnet format`), and `.github/CODEOWNERS` with the paths of REQ-008, all owned by `@dfch`. Some paths do not exist yet. Every tracked file is already stored with LF, so `.gitattributes` changes no file.
- `.pre-commit-config.yaml`: one local pygrep commit-msg hook `conventional-commit` (Q2), `minimum_pre_commit_version` 4.7.0, `default_install_hook_types: [commit-msg]`, no other hooks. `pre-commit install` was not run. The hook passes `docs: x`, `docs(req,vcr): x`, `feat(feat-25)!: x` and `chore: add tools/versions.env; record ...`, and fails `Update readme`, `docs:x`, `wip(foo): x` and `docs(): x`. Of the 96 non-merge commits on this branch, only the two first commits (`Initial commit`, `Import GraphMgr design and specs from RelMgr`) do not match; the `commit-check` gate (Phase 140) must check only the commits of the pull request.
- REUSE: `REUSE.toml`, `LICENSES/AGPL-3.0-only.txt` (from `reuse download`; the root `LICENSE` stays), and SPDX headers in `.gitignore`, `.gitattributes`, `.editorconfig`, `.pre-commit-config.yaml`, `REUSE.toml`, CODEOWNERS, `pyproject.toml` and `src/biz_dfch_graphmgr/__init__.py`. Annotations cover `docs/**` (including `docs/history/`, unchanged), `.specmgr/**` (including the spike scripts and logs), `diagrams/**` (sources and renders unchanged), `README.md`, `AGENTS.md`, `.python-version` and `**/*.json`. reuse ignores `LICENSE` by itself. `uvx reuse==6.3.0 lint`: 366 / 366 files with copyright and license information, compliant with REUSE 3.3.
- `.python-version` is annotated and has no header: uv 0.13.17 ignores comment lines there, but the setup actions and `check-pins` should read the version only.

#### 2026-12-23 13:18:37.293+01:00 - `tools/versions.env` written (Task 100.110; Phase 100 done)

Versions read on 2026-12-23:

- .NET SDK 10.0.116: the latest release of the 1xx band, from the 10.0 release metadata of 2026-12-08. The workstation has the same SDK.
- Python 3.14.11, uv 0.13.17, just 1.60.0, pre-commit 4.7.0, specmgr 0.40.0, reuse 6.3.0, zizmor 1.33.1.
- Containers: actionlint 1.7.12, gitleaks 8.30.1 and PlantUML 1.2026.10, each with the same digest as dfensgmbh/biz.dfch.SpecVwr. `docker manifest inspect` resolves all three digests.

The local uv was upgraded from 0.12.1 to 0.13.17 with `uv self update 0.13.17`.

uv 0.14.0 (released 2026-12-17) was not taken: it is a new minor release, six days old. 0.13.17 is the last release of the 0.13 line, the line that SpecMgrDemo pins.

#### 2026-12-23 12:39:47.927+01:00 - Owner decisions Q1 to Q8 recorded (Task 100.100)

The answers to Q1 to Q8 are recorded in Decisions Made. REQ-001, REQ-002, REQ-006, REQ-010, REQ-011, the scope, the branch protection target and Tasks 100.100 and 110.120 are updated to match. The `diagrams` gate is part of REQ-006 as a report (not a required check) until GitHub issue #22 is merged.

#### 2026-12-23 12:32:29.606+01:00 - Created

Plan created from the analysis of the CI tooling of SpecMgr, SpecMgrDemo, LlmOps and SpecVwr and of the GitHub state of this repository (Overview, Design Notes).

Baseline: specmgr 0.40.0 lints the 109 tracked specmgr documents of `dev`, excluding `docs/history/` and skipping 3 non-spec Markdown files of `.specmgr/feat/feat-4-spike-cmp/`, with 0 failures. So the `validate` gate starts green; its script needs `--skip-unrecognized` or an explicit file list.

### Decisions Made

<!-- Newest entry first -- prepend new entries directly below this comment. -->

#### 2026-12-24 23:55:08.783+01:00 - CodeQL default setup after the language recalculation; Dependabot commit prefix (owner decision of 2026-12-24; Task 160.110)

- Decision (2c): the CodeQL default setup stays as REQ-011 says, for `actions`, `csharp` and `python`. GitHub rejected it with HTTP 422 because its language statistics are from before the merge of PR #32 and show no C#. The merge of the pull request that carries this record, a push to `dev`, is to trigger the recalculation; then 2c is repeated unchanged. Step 3 (the rulesets with the `code_scanning` rule) follows after the first CodeQL analysis.
- Fallback, not approved by the owner yet: turn on `actions` and `python` first and add `csharp` later.
- Rejected: a direct push to `dev` to trigger the recalculation. The owner's process requires a pull request for every change to `dev`.
- Decision (Dependabot): `.github/dependabot.yml` sets `commit-message` with `include: "scope"` and the prefix `ci` for `github-actions` and `build` for `nuget` and `uv`. Reason: the default subject "Bump x from a to b" fails `commit-check` (Conventional Commits, Q2), so every Dependabot pull request would be red. Dependabot adds the colon after the prefix and sets the scope to `deps` or `deps-dev` (GitHub Docs, "Dependabot options reference", `commit-message`; dependabot-core `pr_name_prefixer.rb`).

#### 2026-12-24 22:58:17.764+01:00 - `diagrams` is not a CI job until PR #30 is merged (owner decision of 2026-12-24, Option A; Task 158.150)

- Decision: remove the `diagrams` job from `.github/workflows/ci.yml` until PR #30 (branch `feat-22-spec-followup`, GitHub issue #22) is merged. The recipes `just diagrams` and `just render-diagrams`, `scripts/gates/diagrams.py` and its tests stay, so the gate still runs locally and its tests run in `test-gates`. This supersedes the `diagrams` job of the Phase 150 decision "CI workflow choices".
- Reason: the red `diagrams` job (7 findings: the 6 missing `diagrams/uc/*.svg` renders, and the `refs` SVG rendered with PlantUML 1.2026.6 while 1.2026.10 is pinned) marks the whole CI run of PR #32 as failed, although every other job is green. PR #30 changes 38 files under `diagrams/`; PR #32 must not touch `diagrams/`, so a render here would collide with PR #30.
- Rejected: B, merge PR #30 first and render here (couples this pull request to the other one and delays it); C, `continue-on-error` on the job (shows a failing gate as green and hides the failure); D, leave the job red (every run of PR #32 stays marked as failed).
- Follow-up after the merge of PR #30 (GitHub issue #33): run `just render-diagrams` with the pinned image, commit the renders, add the `diagrams` job to `ci.yml` again, and make `diagrams` the 16th required check in the three checks rulesets.
- `check-workflows` checks only that each job runs one existing recipe, not that each recipe has a job, so no exception in the gate or its tests is needed.

#### 2026-12-24 22:21:00.631+01:00 - Code owner coverage: catch-all in CODEOWNERS (owner decision of 2026-12-24; Task 158.140)

- Decision: `.github/CODEOWNERS` gets the catch-all `* @dfch` as its first rule. The specific entries of REQ-008 stay after it; they also name `@dfch` and mark the gate-defining paths. In CODEOWNERS the last matching pattern wins, so the catch-all must be first, or it would override the specific entries.
- Reason: the owner's principle of Phase 158, "do not assume that only `dfch` opens pull requests". `require_code_owner_review` of the `<name>-review` rulesets applies only to the paths that CODEOWNERS covers; without the catch-all a pull request that changes only other files (for example `src/`) would need 1 approval by anybody with write access, not by a code owner. With the catch-all, every pull request of a contributor other than the admin needs the code owner's review for every path.
- This resolves the open owner point "Code owner coverage" of `branch-protection.md`.

#### 2026-12-24 21:34:44.572+01:00 - Multi-contributor hardening (owner decisions of 2026-12-24; Phase 158)

The principle of the owner: do not assume that only `dfch` opens pull requests; every control must hold regardless of who opens one.

1. A pull request whose base is changed to `main`: `check-branch-flow` moves from `ci.yml` into its own workflow `.github/workflows/branch-flow.yml`, triggered by `pull_request` with `types: [opened, reopened, synchronize, edited]`. A base change sends `edited`, so only this cheap job runs again on an edit, and the check name stays `check-branch-flow`. The workflow follows the conventions of `ci.yml`. This resolves the open owner point of Phase 157.
2. Fork pull requests into `main`: `check-branch-flow` also requires `pull_request.head.repo.full_name` == `pull_request.base.repo.full_name` when the base is `main`; a fork branch named `release/x` fails. This replaces the Phase 157 choice "it does not check that the head repository is the base repository".
3. The SOP 976e3a47-e729-4f01-9ded-fa5ffa322640 is `active` (through `approved`, which the state machine requires).
4. Reviews with split rulesets: per protected branch target a `<name>-checks` ruleset without bypass actors (`deletion`, `non_fast_forward`, `pull_request` with 0 approvals and merge only, `required_status_checks` with the 15 checks and `strict` true / false / true for `dev` / `main` / `release/*`, `do_not_enforce_on_create` true on `release/*` only, `code_scanning`), and a `<name>-review` ruleset with the admin role (`RepositoryRole` 5) as bypass in mode `pull_request` and one `pull_request` rule (1 approval, code owner review, stale reviews dismissed, no last-push approval, no thread resolution, merge only). **This supersedes Q5** ("0 approvals, no code owner review; the admin can bypass only in mode `pull_request`") of 2026-12-23.
5. Tag creation: `release-tags` stays (deletion, update, non-fast-forward on `refs/tags/v*`, no bypass); new `release-tags-create` (`creation` on `refs/tags/v*`, bypass the admin role in mode `always`). Only the admin creates release tags, and nobody moves or deletes them. This replaces the Phase 157 choice "no `creation` rule".
6. Fork pull request workflows: the Actions setting "Require approval for all external contributors" (`PUT .../actions/permissions/fork-pr-contributor-approval`, `approval_policy` `all_external_contributors`).
7. Dependabot security updates on (`PUT .../automated-security-fixes`); no longer an option.
8. Allowed actions as documented (`github_owned_allowed` true, `verified_allowed` false, `patterns_allowed` `["astral-sh/setup-uv@*"]`): confirmed by the owner.
9. `allow_update_branch` true.
10. `delete_branch_on_merge` true: feature branches are deleted after the merge; `release/*` stays, because the `deletion` rule of its checks ruleset blocks the deletion.

Verified in the GitHub docs (read on 2026-12-24) and recorded in `branch-protection.md`:

- Layering: "About rulesets", section "About rule layering": the rules of all rulesets that target a branch or tag are aggregated, and "the most restrictive version of the rule applies".
- Bypass: a ruleset's bypass list allows actors "to bypass the rules in the ruleset" ("About rulesets"); the GitHub announcement of 2023-07-24 ("GitHub Repository Rules are now generally available") describes the layering of a ruleset with a narrow bypass list and a ruleset with an empty bypass list, so that "administrators can bypass pull requests while still requiring the important CodeQL checks to run". The current docs do not say in one sentence that a bypass covers only its own ruleset; it follows from the aggregation.
- Bypass mode for tags: REST "Create a repository ruleset": "`pull_request` is only applicable to branch rulesets", so `release-tags-create` uses `always`; `exempt` is not used, so that each tag creation leaves a bypass audit entry.
- Fork approval: REST "GitHub Actions permissions": `GET`/`PUT /repos/{owner}/{repo}/actions/permissions/fork-pr-contributor-approval`, `approval_policy` one of `first_time_contributors_new_to_github`, `first_time_contributors`, `all_external_contributors`, PUT answers 204.
- Automatic deletion: "Managing the automatic deletion of branches": "Branch protection rules and repository rules can also prevent branches being automatically deleted."
- `edited`: the webhook reference of `pull_request`: "The title or body of a pull request was edited, or the base branch of a pull request was changed."

Implementation choices (phase implementer, within these decisions):

- The local simulation of `check-branch-flow` takes optional `--base-repo OWNER/NAME --head-repo OWNER/NAME` (both or none, only with `--base`/`--head`); without them the head is assumed in the base repository, which matches a local branch. A pull request event without a head repository (a deleted fork) fails for base `main`, because the gate cannot confirm the repository.
- `branch-flow.yml` has no push trigger (the gate passes every non-pull-request event) and uses the concurrency group of the pull request number with `cancel-in-progress: true`, because it runs only for pull requests.
- The `pull_request` rule of the checks rulesets keeps the other parameters of the Phase 157 body (`dismiss_stale_reviews_on_push` true, the rest false); with 0 approvals they have no effect, and the review rulesets set the review.
- The comment of `.github/CODEOWNERS` is updated (the code owner review is required by the review rulesets); the paths are unchanged.

#### 2026-12-24 19:52:15.357+01:00 - Branch and release model (owner decisions of 2026-12-24; Phase 157)

1. Branch model: feature branches are created from `dev` and merged into `dev` by pull request with a merge commit. For a release, `release/x.y` is created from `dev`; it takes only stabilization fixes and the version bump, is merged by pull request into `main` (merge commit; tag `vX.Y.Z` on that merge commit), then merged back by pull request into `dev`. A hotfix is made on the existing `release/x.y`, then goes to `main` (tag `vX.Y.Z+1`) and back to `dev`. `main` only ever receives merges from `release/*`. The prefix is `release/`. The back-merge is required, because the release branch carries commits that `dev` does not have; `main` is never merged into `dev`, because its merge commit adds no content that `release/x.y` does not have.
2. `main` ruleset: `strict_required_status_checks_policy` false; `dev` (and `release/*`) stay true. A release pull request's head has passed all checks already, and `strict` on `main` would force a pointless back-merge after each release.
3. E1 (commit-check): `commit-check` checks only the commits that are not yet on a protected branch (`origin/dev`, `origin/main`, `origin/release/*`); everything on those branches was checked when its pull request was merged. So the first release pull request `release/0.1` -> `main` does not check again the two pre-rule commits (`Initial commit`, `Import GraphMgr design and specs from RelMgr`), push runs have nothing new to check, and no admin bypass is needed. This replaces the E1 decision of 2026-12-23 ("`commit_check.py` is not changed"; the three mitigation options).
4. No history rewrite: the two pre-rule commits stay. A rewrite would change all 109 SHAs on `dev`, while the plans and TXTs cite 114 commit SHAs, including the spike `bench_commit`s that feat-5 REQ-020 requires to stay reachable, plus tags and open branches. The first two commits predate the rule.
5. One SOP for a release, which also describes how `main`, `dev` and `release/*` are used: SOP 976e3a47-e729-4f01-9ded-fa5ffa322640.

Implementation choices (phase implementer, within these decisions):

- The tag ruleset `release-tags` has `deletion`, `update` and `non_fast_forward`, no bypass actors and no `creation` rule. A bypass actor bypasses every rule of a ruleset, so a `creation` rule with an admin bypass would also let the admin move or delete a tag. Creation stays open to everyone with write access, which is only the admin; a second ruleset with only `creation` and the admin bypass can restrict it later without weakening the immutability.
- The `release/*` ruleset has `do_not_enforce_on_create` true: a release branch is created by pushing the `dev` tip (SOP step 2), whose checks ran on `dev`; later changes come through pull requests with all checks.
- `check-branch-flow` accepts `release/<name>` with any non-empty name (also with further slashes, as the ruleset pattern `release/**`); it does not check that the head repository is the base repository (a fork). See the open owner point in `branch-protection.md` on a base that is changed to `main` after the pull request was opened.

#### 2026-12-23 21:29:36.914+01:00 - Review follow-up (orchestrator decisions; Phase 155)

- E1: only the documentation is corrected; `commit_check.py` is not changed. `branch-protection.md` states that both ways of the first release to `main` leave one red `commit-check` push run on `main`, and lists the mitigations for the owner: (1) accept and document the one red run; (2) a gate change that skips push ranges starting at a commit outside the protected history; (3) `commit-check` checks only pull request ranges for pushes to `main`. The choice is an open owner decision for Task 160.130.
- D7: `requires-python` is `>=3.14,<3.15`, so the specifier matches REQ-003 ("3.14"); REQ-003 is unchanged. A later move to 3.15 now also changes this specifier and `uv.lock`, besides `tools/versions.env` and `.python-version`.
- I3: push runs on `dev` and `main` get their own concurrency group (the commit SHA) besides `cancel-in-progress` only for pull requests, so that no push run is cancelled, also not a pending one.
- Deferred: the review findings G2, G3 and I5 to I7 go to a follow-up GitHub issue, which the orchestrator creates.

#### 2026-12-23 20:52:13.947+01:00 - CI workflow choices (Phase 150)

- `diagrams` job: a normal CI job without `continue-on-error`. It shows red on the pull request until GitHub issue #22 renders `diagrams/uc/*.puml` (and the `refs` SVG again with PLANTUML_IMAGE), and it is not a required check. ACC-005 is amended: every gate of REQ-006 is its own CI job, and every job except `diagrams` is green. `continue-on-error` would show a failing report as green. (Superseded on 2026-12-24 by Option A, Task 158.150: the `diagrams` job is removed until PR #30 is merged.)
- Push and pull request deferred (owner's run instruction: no push during the phases): Task 150.110 stays open for the pull request and the first CI run; the orchestrator pushes and opens the pull request after Task 160.100. This replaces the timing "pushed when the CI workflow exists (Phase 150)" of the decision of 2026-12-23 13:18.
- Dependabot `nuget` excludes `scripts/gates/fixtures/**` (`exclude-paths`), and the .NET fixture projects have no NuGet lock file (orchestrator decision). `scripts/gates/fixtures/Directory.Build.props` imports the root `Directory.Build.props` and sets `RestorePackagesWithLockFile` to false; the four fixture `packages.lock.json` files are removed, and the gate tests restore the fixtures without `--locked-mode`. The fixtures still take their versions from the root `Directory.Packages.props` (`Biz.Dfch.GraphMgr.Architecture.FixtureTests`: `xunit.v3`, `TngTech.ArchUnitNET.xUnitV3`), so a Dependabot update of the real projects applies to the fixtures too, and no fixture lock file can go stale. The projects of `Biz.Dfch.GraphMgr.slnx` keep their lock files and the locked-mode restore. This replaces the "locked `packages.lock.json`" of the fixtures in the Phase 140 decisions.
- Dependabot `cooldown` `default-days: 7` for every ecosystem: the zizmor audit `dependabot-cooldown` (medium) requires it, and `workflow-scan` now scans `.github/dependabot.yml`.
- Jobs have no `name:` (the job id is the gate name and the check name); `check-workflows` would accept a `name:` equal to the id.

#### 2026-12-23 20:39:39.452+01:00 - Gate implementation choices (Phase 140)

- Python vs shell: gates with logic are Python scripts (stdlib plus PyYAML from the locked dev group); gates that run one tool (`lint-python`, `format-dotnet`, `build`, `test-unit`, `test-architecture`) are thin bash wrappers. Docker is used directly (`docker`); the `wsl.exe -- docker` fallback of SpecVwr is not ported.
- PyYAML: added to the dev group (not stdlib) so that `check-pins`, `check-workflows` and `commit-check` read the YAML instead of matching text; a loader rejects duplicate keys.
- `commit-check`: reads the regex and args of the hook `conventional-commit` from `.pre-commit-config.yaml` and applies them as pygrep does (`--multiline` = MULTILINE|DOTALL, `--negate`); unknown args stop the gate. A test compares the gate with the real hook for every example. Without a range argument in GitHub Actions the range comes from the event payload (`GITHUB_EVENT_PATH`: pull request base..head; push before..after, or `after^!` for a new branch), otherwise `origin/dev..HEAD`. So the Phase 150 job is `run: just commit-check` with no `env:` and no shell, unlike SpecVwr.
- `check-workflows`: every job has exactly one `run:` step, exactly `just <job id>` for an existing recipe; a job `name:`, if any, equals the id; `run:` steps may have only `name`, `run`, `env`; no `shell:`; top-level `permissions: contents: read`. Then actionlint (with shellcheck) from ACTIONLINT_IMAGE with `--network none`.
- `check-sudo` and `reuse-lint` also see untracked files that are not ignored, so a local run checks new files before the commit; `validate` lints only tracked files, as specified.
- Architecture bad fixture (ACC-003): two projects outside `Biz.Dfch.GraphMgr.slnx` in `scripts/gates/fixtures/architecture/`. `...BadFixture` has a `Biz.Dfch.GraphMgr.Core.Fixture` type calling a `Biz.Dfch.GraphMgr.Rest.Fixture` type. `...FixtureTests` compiles `LayerRules.cs` and `SolutionArchitecture.cs` from source (Compile Link), so it tests the same rule code; it does not reference the architecture test project, so the fixture never reaches that output folder or `SolutionArchitecture`. Each test builds an architecture from one assembly: the rule throws `FailedArchRuleException` on the fixture and passes on the core library. test-gates runs it with `dotnet restore --locked-mode` and `dotnet test --project`.
- Diagrams: the render of `diagrams/<dir>/<name>.puml` is `<name>.svg` next to it; for specmgr reference diagrams (`<uuid>.refs.puml`) the `.refs` part is dropped (`<uuid>.svg`, the existing name). The gate renders with `-tsvg -pipe` in PLANTUML_IMAGE (`--network none`, security profile SANDBOX), compares bytes after CRLF to LF, and reports SVGs without a source. PNG renders are not checked. `render-diagrams` writes the SVGs and removes orphaned SVGs, as in SpecVwr.
- Extra bad fixtures for Task 140.120: a build-warning project (CS0219 becomes an error), a format project that builds but fails `dotnet format --verify-no-changes`, and Python examples for ruff check and format. No bad fixture for `test-unit`, because it would only test xUnit.

#### 2026-12-23 20:14:16.334+01:00 - Test runner, wrapper namespaces, marker type and ArchUnitNET package (Phase 130)

- Test runner: Microsoft.Testing.Platform, selected for `dotnet test` with `"test": { "runner": "Microsoft.Testing.Platform" }` in `global.json`. `xunit.v3` 4.x is built on Microsoft.Testing.Platform v2 and needs no VSTest adapter (`Microsoft.NET.Test.Sdk`, `xunit.runner.visualstudio`), so there are fewer packages to pin. The command is `dotnet test --solution Biz.Dfch.GraphMgr.slnx` (or `--project <csproj>`); the test projects are executables (`OutputType` `Exe`).
- Wrapper namespace convention: the REST API types reside in namespaces that start with `Biz.Dfch.GraphMgr.Rest` and the MCP server types in namespaces that start with `Biz.Dfch.GraphMgr.Mcp` (pattern `^Biz\.Dfch\.GraphMgr\.(Rest|Mcp)[^.]*(\..+)?$`, a prefix match, so `Biz.Dfch.GraphMgr.RestApi.Controllers` matches too). The projects use the same names, and the architecture test project references every production project, so that `SolutionArchitecture` (all `Biz.Dfch.GraphMgr.*.dll` in its output folder) loads them.
- The rule of REQ-002 is `LayerRules.CoreMustNotDependOnWrappers(Assembly coreAssembly)`: no type of the given core assembly may depend on a type in the wrapper namespaces. It takes the assembly as a parameter, so that the bad fixture of Phase 140 can apply it to a fixture assembly (built with `SolutionArchitecture.Load(...)`). While the wrappers do not exist, the set of forbidden types is empty and the rule passes. `WithoutRequiringPositiveResults` is not used: if the architecture does not contain the core assembly, ArchUnitNET throws and the rule fails instead of passing vacuously.
- Marker type: `Biz.Dfch.GraphMgr.Core.CoreAssembly`, an empty `public static class` with a doc comment; the tests load the core assembly through it. It holds no product logic.
- ArchUnitNET package: `TngTech.ArchUnitNET.xUnitV3` (it exists on nuget.org; 0.13.5) for `Check(architecture)` with xUnit v3.

#### 2026-12-23 20:05:09.187+01:00 - .NET project naming, solution format and analysis level (owner decisions for Phase 130)

- Projects and root namespaces are named `Biz.Dfch.GraphMgr.*`: `src/Biz.Dfch.GraphMgr.Core`, `tests/Biz.Dfch.GraphMgr.Core.Tests` and `tests/Biz.Dfch.GraphMgr.Architecture.Tests`.
- The solution file uses the `.slnx` format.
- `AnalysisLevel` is `latest-recommended`, with `TreatWarningsAsErrors`.
- REQ-001 and REQ-002 are updated to match.

#### 2026-12-23 13:18:37.293+01:00 - Copyright holder and push timing (owner decisions)

- The copyright line of the SPDX headers and of `REUSE.toml` is `2026 Ronald Rink, d-fens GmbH, https://d-fens.ch`.
- The branch `feat-25-ci-foundation` is pushed only when the CI workflow exists (Phase 150), so that its first push runs the gates.

#### 2026-12-23 12:39:47.927+01:00 - Q1 to Q8 answered (owner decisions; Task 100.100)

- Q1: merge commits into `dev`, not squash. The rulesets allow only `merge` on `dev` and `main`, and the repository merge settings allow merge commits only.
- Q2: Conventional Commits. A subject without a scope is permitted; a subject with a scope is preferred. `commit-check` and the commit-msg hook accept both, and `AGENTS.md` states the preference.
- Q3: REUSE (Specification 3.3) with every file licensed `AGPL-3.0-only`.
- Q4: .NET SDK 10.0.1xx feature band (the workstation SDK is 10.0.116; the exact patch level goes in `tools/versions.env`).
- Q5: pull request plus required checks, 0 approvals, no code owner review; the admin can bypass only in mode `pull_request`. Revisit when a second maintainer joins.
- Q6: CodeQL default setup (C#, actions, Python) with the `code_scanning` rule (`high_or_higher` / `none`), Dependabot alerts on, `dependabot.yml` for `github-actions`, `nuget` and `uv`, allowed actions "selected", SHA pinning required.
- Q7: Python 3.14.
- Q8: xUnit v3 for unit tests, ArchUnitNET for architecture tests.

#### 2026-12-23 12:32:29.606+01:00 - Python only for CI tooling

The owner decided on 2026-12-23 that the repository contains a C# application and that CI tooling continues to use Python.

### Related PRs / Commits

- GitHub issue #25.
- PR #32: `feat-25-ci-foundation` into `dev`, merged as `58f01dc53` (CI run 51426550108 green except `diagrams`; the `diagrams` job is removed by Task 158.150; on head `11d5078b4` CI run 51675360008 and Branch flow run 51675360012 green).
- PR #30: `feat-22-spec-followup` (GitHub issue #22; changes `diagrams/`). The `diagrams` CI job returns after its merge.

### More Information

The sibling repositories that were read (branch `dev`, 2026-12-23): dfch/biz.dfch.SpecMgr, dfch/biz.dfch.SpecMgrDemo, dfch/biz.dfch.LlmOps, dfensgmbh/biz.dfch.SpecVwr.

Open follow-up (Task 158.150, GitHub issue #33): after PR #30 is merged, run `just render-diagrams` with the pinned PLANTUML_IMAGE, commit the renders, add the `diagrams` job to `ci.yml` again, and make `diagrams` the 16th required check in `dev-checks`, `main-checks` and `release-checks`.
