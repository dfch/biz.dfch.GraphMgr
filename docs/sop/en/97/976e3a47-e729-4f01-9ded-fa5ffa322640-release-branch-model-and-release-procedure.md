---
classification: null
created: '2026-12-24T19:47:53.422+01:00'
id: 976e3a47-e729-4f01-9ded-fa5ffa322640
status: active
type: sop
updated: '2026-12-28T07:56:11.065+01:00'
version: 1.1.0
---

# Release: Branch Model and Release Procedure

## Purpose

This procedure defines how the branches `dev`, `release/x.y`, `main` and the feature branches of GraphMgr are used, and how a release and a hotfix are made. It produces a released state on `main` that is tagged `vX.Y.Z`, has a GitHub release, and is merged back into `dev`, with every change made through a pull request that passed the required checks.

## Scope

This procedure applies to every change of the repository `dfch/biz.dfch.GraphMgr` and to every release, including the first release `release/0.1` and the hotfixes of a released line. It does not cover the publication of packages or artifacts (there is no release or publish workflow yet), and it does not change the GitHub settings: the rulesets and their commands are in `branch-protection.md` of the feature plan `feat-25-ci-foundation`.

## Definitions

- `dev` is the default branch and the integration branch. Feature branches start from it and are merged into it.
- A feature branch is a short-lived branch for one change (for example `feat-25-ci-foundation`). It is created from `dev` and merged into `dev` by a pull request with a merge commit.
- A release branch `release/x.y` is created from `dev` for the release line `x.y`, by the admin only (branch ruleset `release-branches-create`). It takes only stabilization fixes and the version change. It is kept after the release, for the hotfixes of the line. A change reaches it only by a pull request from a short-lived branch that was created from `release/x.y`.
- `main` holds released states only. It receives merges from `release/*` only, and every merge into `main` is tagged.
- A version is a SemVer version `X.Y.Z`; the tag is `vX.Y.Z`. While GraphMgr is before 1.0, the versions are `0.x.z`. `dev` carries the next planned version with the pre-release suffix `dev` (`<VersionPrefix>` and `<VersionSuffix>dev</VersionSuffix>` in `Directory.Build.props`; 0.1.0-dev before the first release). SemVer 2.0.0 (item 11) gives a pre-release version a lower precedence than its normal version, so `x.y.z-dev` sorts before `x.y.z`, and a build of `dev` is never taken for the release. The release branch removes the suffix.
- `CHANGELOG.md` documents the user-facing changes of every release in the Keep a Changelog format; its `[Unreleased]` section at the top is the staging area that accumulates the entries between releases. The contribution rules are in `CONTRIBUTING.md`; step 3 curates the section at release time, in the same commit as the version bump.
- A back-merge brings `release/x.y` into `dev` after a release. It is required, because the release branch carries commits (the stabilization fixes, the version change) that `dev` does not have. It is a pull request into `dev` from a short-lived branch that was created from `dev` and merges `origin/release/x.y` (step 8); it is never the pull request `release/x.y` into `dev`.
- A protected branch is `dev`, `main` or a `release/*` branch. Each has two rulesets. The checks ruleset has no bypass for anybody, the admin included: no direct push, no force push, no deletion, a pull request with the required checks and the CodeQL rule, merge commits only. The review ruleset requires 1 approving review by a code owner; `.github/CODEOWNERS` has the catch-all `* @dfch`, so this applies to every file. Only the admin role can bypass the review ruleset, and only in a pull request.

## Roles and Responsibilities

### Accountable

The repository owner (`dfch`) is accountable for each release and for the decision to make it.

### Responsible

- The release manager (the owner, or an agent that the owner instructs) creates the release branch, opens and merges the pull requests, and opens the back-merge. Only an account with the admin role can create a `release/*` branch (branch ruleset `release-branches-create`) and a release tag (tag ruleset `release-tags-create`), so the admin creates the release branch, the tag and the GitHub release.
- The author of a change opens the pull request of the change into `dev` or, for a stabilization fix or a hotfix, into `release/x.y`. Anybody can open a pull request, also from a fork; every control holds regardless of the author.
- A code owner reviews the pull requests of other contributors: every pull request needs 1 approving review by a code owner, for every file (catch-all `* @dfch`). The admin merges their own pull request without a second person by the bypass of the review ruleset: `gh pr merge <n> --merge --admin`, or the bypass checkbox in the merge box of the web UI; a normal merge is blocked by the review rule. The bypass does not skip the required checks: a red or missing required check blocks the merge also with `--admin` (verified on a probe repository on 2026-12-25).

### Support

- GitHub Actions runs the gates as required checks: `.github/workflows/ci.yml` on every pull request and on every push to `dev`, `main` and `release/**`, and `.github/workflows/branch-flow.yml` (the gate `check-branch-flow`) on every pull request, also when its base branch is changed. `branch-flow.yml` uses the trigger `pull_request_target`: its workflow file and gate come from the default branch, not from the pull request, and the gate reads the current state of the pull request from the REST API.
- For a pull request from a fork, the workflows of `ci.yml` run only after a maintainer approves them (Actions setting "Require approval for all external contributors").

### Consulted

- The owner is consulted before a release on the open items that go into it or stay out of it.

### Informed

- The readers of the repository are informed through the GitHub release and its notes.

## Safety and Precautions

Do not push directly to `dev`, `main` or a `release/*` branch; every change goes through a pull request. Do not squash or rebase; the merge method is a merge commit. Never merge `dev` into `release/x.y`, and never use "Update branch" on a pull request whose head is `release/x.y`: it merges the base into the release branch, which is forbidden and is also rejected, because a push to a release branch needs a pull request. The back-merge into `dev` always comes from a short-lived branch created from `dev` (step 8). Never merge `main` back into `dev`: the merge commit on `main` adds no content that `release/x.y` does not have, and the back-merge comes from `release/x.y`. Never open a pull request into `main` from a branch other than a `release/*` branch of this repository; the required check `check-branch-flow` fails it, also after the base of a pull request is changed to `main`, and also for a fork branch named `release/*`. Never move, re-create or delete a release tag: a `vX.Y.Z` tag is immutable for everybody, the admin included (tag ruleset `release-tags`), and a mistake is fixed by the next patch version. Only the admin creates a release branch (`release-branches-create`) and a release tag (`release-tags-create`). Do not create a tag on a commit other than the merge commit on `main`. Do not let a back-merge change the version of `dev` (step 8).

## Procedure

### Step 1: Check the preconditions

Confirm that the CI of the `dev` tip is green in every required check: all 16 checks of `branch-protection.md`, the 15 jobs of `ci.yml` (with `diagrams`, a CI job again since feature plan `feat-25-ci-foundation`, Task 159.160) and `check-branch-flow`. Review the open pull requests into `dev` and the open issues, and decide with the owner which go into the release and which stay for a later one. Confirm the version `x.y.0`: normally the `VersionPrefix` that `dev` carries (step 11); a new minor version for new functions; while before 1.0, a breaking change also raises only the minor version.

### Step 2: Create the release branch

The admin creates `release/x.y` from the `dev` tip and pushes it: `git fetch origin`, `git switch -c release/x.y origin/dev`, `git push -u origin release/x.y`. Only the admin can create a `release/*` branch (ruleset `release-branches-create`); the creation is not stopped by the pull request rule or the required checks of `release-checks`. Create the branch from the `dev` tip only, with no new commit on it: the push run of `ci.yml` starts on the new branch, and its `commit-check` checks every commit that is on no other protected branch. From now on, `release/x.y` takes only stabilization fixes and the version change; new functions go into `dev` for the next release.

### Step 3: Set the version

On a short-lived branch created from `release/x.y`, remove the line `<VersionSuffix>dev</VersionSuffix>` from `Directory.Build.props` and check that `<VersionPrefix>` is `x.y.0` (set it if not). Curate `CHANGELOG.md` in the same branch: move the content of the `[Unreleased]` section under a new section `## [x.y.0] - <date>`, where `<date>` is the release date in `YYYY-MM-DD`, and leave `[Unreleased]` empty. An empty `[Unreleased]` at release time is almost always a mistake: stop and confirm with the owner before continuing. Commit `Directory.Build.props` and `CHANGELOG.md` together with the message `build(release): set the version to x.y.0`, and merge the branch by a pull request into `release/x.y`. The build of the release branch then has the version `x.y.0` without a suffix. `dev` keeps its version `x.y.0-dev` until step 11.

### Step 4: Stabilize

Fix the problems that the release needs on short-lived branches created from `release/x.y`, each merged by a pull request into `release/x.y` with a merge commit. If such a pull request is out of date with `release/x.y` (`strict` is on for `release/*`), "Update branch" on it is allowed: it merges `release/x.y` into the short-lived branch, not into the release branch. A fix that `dev` also needs reaches `dev` with the back-merge (step 8). A user-facing stabilization fix records its change in the `## [x.y.0]` section of `CHANGELOG.md` (`[Unreleased]` is empty again since step 3; the entry reaches `dev` with the back-merge).

### Step 5: Merge the release into main

Open the pull request `release/x.y` into `main` and merge it with a merge commit once every required check is green and the review is done (1 approving review by a code owner; for the admin's own pull request `gh pr merge <n> --merge --admin`, the bypass of the review ruleset). `check-branch-flow` passes only for a `release/*` head of this repository. `main` does not require the branch to be up to date (`strict` is off on `main`), because the head has passed all checks already; so there is no "Update branch" on this pull request.

### Step 6: Tag the merge commit

The admin creates an annotated tag on the merge commit of step 5 and pushes it (only the admin role can create a `v*` tag): `git fetch origin`, `git tag -a vx.y.0 -m "GraphMgr x.y.0" origin/main` (check first that `origin/main` is the merge commit of the release pull request), then `git push origin vx.y.0`. Do not create the tag on `release/x.y`.

### Step 7: Create the GitHub release

Create the GitHub release from the pushed tag: `gh release create vx.y.0 --generate-notes --verify-tag`. `--verify-tag` stops the command if the tag is not on GitHub, so that `gh` cannot create a new tag on another commit.

### Step 8: Merge the release branch back into dev

Always make the back-merge on a short-lived branch created from `dev`, never as the pull request `release/x.y` into `dev`: `dev` requires the branch to be up to date (`strict`), so a pull request `release/x.y` into `dev` is out of date as soon as `dev` moves on, and its "Update branch" would merge `dev` into `release/x.y`, which is forbidden and is rejected (a push to a release branch needs a pull request).

1. `git fetch origin`, `git switch -c merge-release-x.y origin/dev`, `git merge --no-ff --no-commit origin/release/x.y`.
2. Keep the version of `dev`: the release branch removed `<VersionSuffix>dev</VersionSuffix>` (step 3) or raised the patch version (step 10). Git applies such a change without a conflict when `dev` did not change these lines, so check `Directory.Build.props` after every back-merge: `<VersionPrefix>` and `<VersionSuffix>dev</VersionSuffix>` must be the values of `origin/dev`. Restore them if needed, and resolve a conflict in these lines in favour of `dev`. Resolve other conflicts as usual. A conflict in `CHANGELOG.md` (dev gained `[Unreleased]` entries while the release branch curated its own) is resolved by keeping both: the version section of the release branch and the `[Unreleased]` entries of `dev`, `[Unreleased]` on top.
3. Commit the merge (`git commit`, with the message `Merge release/x.y into dev`), push the branch, and open the pull request `merge-release-x.y` into `dev`; merge it with a merge commit (the admin: `gh pr merge <n> --merge --admin`). If `dev` moves on before the merge, "Update branch" on this pull request is allowed: it merges `dev` into the short-lived branch, not into `release/x.y`.

The back-merge is required: the release branch carries the stabilization fixes and the version change, which `dev` does not have. `release/x.y` takes no commit from `dev`.

### Step 9: Keep the release branch

Keep `release/x.y` after the release; do not delete it. The checks ruleset of `release/*` blocks the deletion, also the automatic deletion of the head branch after the merge of step 5 (the repository deletes the head branches of merged pull requests, so feature branches and the short-lived branch of step 8 go away). It is the base of the hotfixes of the line `x.y`.

### Step 10: Make a hotfix

For a hotfix of the line `x.y` with the last release `vx.y.z`: fix the problem on a short-lived branch created from `release/x.y` and merge it by a pull request into `release/x.y`; raise the patch version on `release/x.y` in the same way (a short-lived branch from `release/x.y`, `<VersionPrefix>x.y.(z+1)</VersionPrefix>` without a suffix, the `[Unreleased]` entries of the hotfix curated under `## [x.y.(z+1)] - <date>` with `[Unreleased]` left empty, both files in the commit `build(release): set the version to x.y.(z+1)`, a pull request into `release/x.y`); then repeat steps 5 to 8 with the version `x.y.(z+1)`: the pull request `release/x.y` into `main`, the tag `vx.y.(z+1)` on its merge commit, the GitHub release, and the back-merge into `dev` from a short-lived branch created from `dev`, which keeps the version of `dev` (step 8). If the defect is also in `dev` in a form the back-merge does not fix, fix it there with a normal pull request. A hotfix does not change the next planned version of `dev`, so step 11 is not needed. The pull requests of the hotfix record their user-facing change in the `[Unreleased]` section of `CHANGELOG.md` on `release/x.y`, as on any other branch (`CONTRIBUTING.md`, section 5).

### Step 11: Set the next version on dev

After the back-merge of a release (step 8), open a pull request on `dev` (a short-lived branch created from `dev`) that raises `<VersionPrefix>` in `Directory.Build.props` to the next planned version, normally the next minor version (`x.(y+1).0`), and keeps `<VersionSuffix>dev</VersionSuffix>`, with the commit `build: set the next version to x.(y+1).0-dev`. From now on the builds of `dev` have the version `x.(y+1).0-dev`, which SemVer sorts after `x.y.0` and before `x.(y+1).0`.

## Related Artifacts

### Decisions

- DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff: Implementation Language: C# / .NET 10 (the version is set in `Directory.Build.props`).

## More Information

The first release is `release/0.1`. `main` is still at "Initial commit" and receives the whole history of `dev` with the release pull request `release/0.1` into `main`. `commit-check` skips the commits that are already on a protected branch (`origin/dev`, `origin/main`, `origin/release/*`) in a pull request, so it does not check again the commits already on `dev`, including the two commits that predate the Conventional Commits rule ("Initial commit", "Import GraphMgr design and specs from RelMgr"). A push run does not trust the pushed branch itself: it skips only the commits on the other protected branches, so a commit that came onto a protected branch without a pull request is still checked. The release needs no bypass of the checks. The `main` rulesets are created after this first release pull request is merged (`branch-protection.md`, "The order").

Limits of the controls (`branch-protection.md`): the gates of `ci.yml` run the code of the pull request, so a pull request can change a gate; for every contributor except the admin, the code owner review covers this. A required check is matched by its name and the GitHub Actions app, so a job with the same name that a pull request adds can satisfy it; the code owner review covers this too. The admin can change a gate in their own pull request and merge it through the review bypass: "nobody can skip the checks" means the checks as the pull request defines them. `check-branch-flow` is not affected: with `pull_request_target` its workflow and gate come from the default branch.

References: the feature plan `feat-25-ci-foundation` (`.specmgr/feat/feat-25-ci-foundation/README.md`, Phases 157 to 159, REQ-014, and the owner decisions of 2026-12-24 and 2026-12-25 in Decisions Made) and `.specmgr/feat/feat-25-ci-foundation/branch-protection.md` (the checks and review rulesets of `dev`, `main` and `release/*`, the ruleset `release-branches-create`, the tag rulesets of the release tags, and the repository settings).

## Updates

### 2026-12-28 07:55:56.157+01:00 - CHANGELOG.md and the changelog curation at release

Adopted the Keep a Changelog mechanism (owner decision of 2026-12-28): `CHANGELOG.md` at the root of the repository documents the user-facing changes; its `[Unreleased]` section is the staging area; the contribution rules are in `CONTRIBUTING.md`. Definitions: an entry for `[Unreleased]`. Step 3: the version-bump commit on `release/x.y` carries `Directory.Build.props` and `CHANGELOG.md` together and curates the `[Unreleased]` content into the section `## [x.y.0] - <date>`; an empty `[Unreleased]` stops and asks the owner. Step 4: a user-facing stabilization fix records its change in the section of the release. Step 8: a `CHANGELOG.md` conflict in the back-merge is resolved by keeping both sides. Step 10: the hotfix version bump curates in the same way, and the hotfix pull requests add their entries to `[Unreleased]` on `release/x.y`.

### 2026-12-25 01:36:43.214+01:00 - `diagrams` is a required check again

Updated for feat-25-ci-foundation, Task 159.160 (owner decision of 2026-12-25, after PR #30 was merged): `diagrams` is a CI job of `ci.yml` again and the 16th required check; step 1 requires all 16 checks to be green.

### 2026-12-25 01:05:14.000+01:00 - Second review follow-up

Updated for feat-25-ci-foundation, Task 159.130, from the owner decisions of 2026-12-25. The back-merge (step 8) is always a pull request from a short-lived branch created from `dev` that merges `release/x.y`, never "Update branch" on a release pull request, and it keeps the version of `dev`. A hotfix reaches `release/x.y` by a pull request from a short-lived branch created from `release/x.y`. `dev` carries the next version with the suffix `-dev` (0.1.0-dev now); the release branch removes the suffix (step 3), a hotfix raises the patch version, and the new step 11 sets the next version on `dev` after the back-merge. Only the admin creates a release branch (ruleset `release-branches-create`). The admin merges their own pull request with `gh pr merge --merge --admin`; the required checks still apply. `diagrams` is not a CI job until PR #30 is merged. The code owner review applies to every file. `branch-flow.yml` uses `pull_request_target`. The limits of the controls are stated in More Information.

### 2026-12-24 21:30:07.949+01:00 - Multi-contributor hardening; status active

Updated for feat-25-ci-foundation, Task 158.120, from the owner decisions of 2026-12-24 for Phase 158: every control holds regardless of who opens a pull request. The gate `check-branch-flow` runs in its own workflow `branch-flow.yml`, also when the base of a pull request changes, and fails a pull request into `main` from a fork. Each protected branch has a checks ruleset without bypass and a review ruleset (1 approving review, code owner review) that only the admin can bypass in a pull request. Only the admin creates a release tag; nobody moves or deletes one. Head branches are deleted after the merge, except `release/*`. The status is set to `active` by owner decision 3 of Phase 158.

### 2026-12-24 19:47:04.386+01:00 - Created

Created for feat-25-ci-foundation, Task 157.130, from the owner decisions of 2026-12-24 on the branch and release model.
