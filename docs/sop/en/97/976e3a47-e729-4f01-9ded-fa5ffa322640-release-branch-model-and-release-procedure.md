---
classification: null
created: '2026-12-24T19:47:53.422+01:00'
id: 976e3a47-e729-4f01-9ded-fa5ffa322640
status: active
type: sop
updated: '2026-12-24T21:30:17.299+01:00'
version: 1.0.0
---

# Release: Branch Model and Release Procedure

## Purpose

This procedure defines how the branches `dev`, `release/x.y`, `main` and the feature branches of GraphMgr are used, and how a release and a hotfix are made. It produces a released state on `main` that is tagged `vX.Y.Z`, has a GitHub release, and is merged back into `dev`, with every change made through a pull request that passed the required checks.

## Scope

This procedure applies to every change of the repository `dfch/biz.dfch.GraphMgr` and to every release, including the first release `release/0.1` and the hotfixes of a released line. It does not cover the publication of packages or artifacts (there is no release or publish workflow yet), and it does not change the GitHub settings: the rulesets and their commands are in `branch-protection.md` of the feature plan `feat-25-ci-foundation`.

## Definitions

- `dev` is the default branch and the integration branch. Feature branches start from it and are merged into it.
- A feature branch is a short-lived branch for one change (for example `feat-25-ci-foundation`). It is created from `dev` and merged into `dev` by a pull request with a merge commit.
- A release branch `release/x.y` is created from `dev` for the release line `x.y`. It takes only stabilization fixes and the version bump. It is kept after the release, for the hotfixes of the line.
- `main` holds released states only. It receives merges from `release/*` only, and every merge into `main` is tagged.
- A version is a SemVer version `X.Y.Z`; the tag is `vX.Y.Z`. While GraphMgr is before 1.0, the versions are `0.x.z`.
- A back-merge is the pull request `release/x.y` into `dev` after a release. It is required, because the release branch carries commits (the version bump, the stabilization fixes) that `dev` does not have.
- A protected branch is `dev`, `main` or a `release/*` branch. Each has two rulesets. The checks ruleset has no bypass for anybody, the admin included: no direct push, no force push, no deletion, a pull request with the required checks and the CodeQL rule, merge commits only. The review ruleset requires 1 approving review, by a code owner for the files that `.github/CODEOWNERS` lists; only the admin role can bypass it, and only in a pull request.

## Roles and Responsibilities

### Accountable

The repository owner (`dfch`) is accountable for each release and for the decision to make it.

### Responsible

- The release manager (the owner, or an agent that the owner instructs) creates the release branch, opens and merges the pull requests, and opens the back-merge. Only an account with the admin role can create a release tag (tag ruleset `release-tags-create`), so the admin creates the tag and the GitHub release.
- The author of a change opens the pull request of the change into `dev` or, for a stabilization fix or a hotfix, into `release/x.y`. Anybody can open a pull request, also from a fork; every control holds regardless of the author.
- A code owner reviews the pull requests of other contributors: every pull request needs 1 approving review, by a code owner for the files that `.github/CODEOWNERS` lists. The admin can merge their own pull request without a second person, by the bypass of the review ruleset; the required checks apply to the admin too.

### Support

- GitHub Actions runs the gates as required checks: `.github/workflows/ci.yml` on every pull request and on every push to `dev`, `main` and `release/**`, and `.github/workflows/branch-flow.yml` (the gate `check-branch-flow`) on every pull request, also when its base branch is changed.
- For a pull request from a fork, the workflows run only after a maintainer approves them (Actions setting "Require approval for all external contributors").

### Consulted

- The owner is consulted before a release on the open items that go into it or stay out of it.

### Informed

- The readers of the repository are informed through the GitHub release and its notes.

## Safety and Precautions

Do not push directly to `dev`, `main` or a `release/*` branch; every change goes through a pull request. Do not squash or rebase; the merge method is a merge commit. Never merge `main` back into `dev`: the merge commit on `main` adds no content that `release/x.y` does not have, and the back-merge comes from `release/x.y`. Never open a pull request into `main` from a branch other than a `release/*` branch of this repository; the required check `check-branch-flow` fails it, also after the base of a pull request is changed to `main`, and also for a fork branch named `release/*`. Never move, re-create or delete a release tag: a `vX.Y.Z` tag is immutable for everybody, the admin included (tag ruleset `release-tags`), and a mistake is fixed by the next patch version. Only the admin creates a release tag (tag ruleset `release-tags-create`). Do not create a tag on a commit other than the merge commit on `main`.

## Procedure

### Step 1: Check the preconditions

Confirm that the CI of the `dev` tip is green in every required check (the 15 checks of `branch-protection.md`; `diagrams` is a report until GitHub issue #22). Review the open pull requests into `dev` and the open issues, and decide with the owner which go into the release and which stay for a later one. Choose the version `x.y.0`: a new minor version for new functions; while before 1.0, a breaking change also raises only the minor version.

### Step 2: Create the release branch

Create `release/x.y` from the `dev` tip and push it: `git fetch origin`, `git switch -c release/x.y origin/dev`, `git push -u origin release/x.y`. The push run of `ci.yml` starts on the new branch. From now on, `release/x.y` takes only stabilization fixes and the version bump; new functions go into `dev` for the next release.

### Step 3: Set the version

On a branch from `release/x.y`, set `<VersionPrefix>x.y.0</VersionPrefix>` in `Directory.Build.props`, with the commit `build(release): set the version to x.y.0`, and merge it by a pull request into `release/x.y`. `dev` keeps the value of the last release branch until the back-merge.

### Step 4: Stabilize

Fix the problems that the release needs on short-lived branches from `release/x.y`, each merged by a pull request into `release/x.y` with a merge commit. A fix that `dev` also needs reaches `dev` with the back-merge (step 8).

### Step 5: Merge the release into main

Open the pull request `release/x.y` into `main` and merge it with a merge commit once every required check is green and the review is done (1 approving review by a code owner, or the admin's bypass of the review ruleset for the admin's own pull request). `check-branch-flow` passes only for a `release/*` head of this repository. `main` does not require the branch to be up to date (`strict` is off on `main`), because the head has passed all checks already.

### Step 6: Tag the merge commit

The admin creates an annotated tag on the merge commit of step 5 and pushes it (only the admin role can create a `v*` tag): `git fetch origin`, `git tag -a vx.y.0 -m "GraphMgr x.y.0" origin/main` (check first that `origin/main` is the merge commit of the release pull request), then `git push origin vx.y.0`. Do not create the tag on `release/x.y`.

### Step 7: Create the GitHub release

Create the GitHub release from the pushed tag: `gh release create vx.y.0 --generate-notes --verify-tag`. `--verify-tag` stops the command if the tag is not on GitHub, so that `gh` cannot create a new tag on another commit.

### Step 8: Merge the release branch back into dev

Open the pull request `release/x.y` into `dev` and merge it with a merge commit. The back-merge is required: the release branch carries the version bump and the stabilization fixes, which `dev` does not have. If the pull request has conflicts, resolve them on a short-lived branch from `dev` that merges `release/x.y`, and open that branch as the pull request into `dev`, so that `release/x.y` takes no commit from `dev`.

### Step 9: Keep the release branch

Keep `release/x.y` after the release; do not delete it. The checks ruleset of `release/*` blocks the deletion, also the automatic deletion of the head branch after the merge of step 5 or step 8 (the repository deletes the head branches of merged pull requests, so feature branches go away). It is the base of the hotfixes of the line `x.y`.

### Step 10: Make a hotfix

For a hotfix of the line `x.y` with the last release `vx.y.z`: fix the problem on a short-lived branch from `release/x.y` and merge it by a pull request into `release/x.y`; set `<VersionPrefix>x.y.(z+1)</VersionPrefix>` in the same way (step 3); then repeat steps 5 to 8 with the version `x.y.(z+1)`: the pull request `release/x.y` into `main`, the tag `vx.y.(z+1)` on its merge commit, the GitHub release, and the back-merge into `dev`. If the defect is also in `dev` in a form the back-merge does not fix, fix it there with a normal pull request.

## Related Artifacts

### Decisions

- DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff: Implementation Language: C# / .NET 10 (the version is set in `Directory.Build.props`).

## More Information

The first release is `release/0.1`. `main` is still at "Initial commit" and receives the whole history of `dev` with the release pull request `release/0.1` into `main`. `commit-check` checks only the commits that are not yet on a protected branch (`origin/dev`, `origin/main`, `origin/release/*`), so it does not check again the commits already on `dev`, including the two commits that predate the Conventional Commits rule ("Initial commit", "Import GraphMgr design and specs from RelMgr"). The release needs no bypass. The `main` rulesets are created after this first release pull request is merged (`branch-protection.md`, "The order").

References: the feature plan `feat-25-ci-foundation` (`.specmgr/feat/feat-25-ci-foundation/README.md`, Phase 157, REQ-014, and the owner decisions of 2026-12-24 in Decisions Made) and `.specmgr/feat/feat-25-ci-foundation/branch-protection.md` (the checks and review rulesets of `dev`, `main` and `release/*`, the tag rulesets of the release tags, and the repository settings).

## Updates

### 2026-12-24 21:30:07.949+01:00 - Multi-contributor hardening; status active

Updated for feat-25-ci-foundation, Task 158.120, from the owner decisions of 2026-12-24 for Phase 158: every control holds regardless of who opens a pull request. The gate `check-branch-flow` runs in its own workflow `branch-flow.yml`, also when the base of a pull request changes, and fails a pull request into `main` from a fork. Each protected branch has a checks ruleset without bypass and a review ruleset (1 approving review, code owner review) that only the admin can bypass in a pull request. Only the admin creates a release tag; nobody moves or deletes one. Head branches are deleted after the merge, except `release/*`. The status is set to `active` by owner decision 3 of Phase 158.

### 2026-12-24 19:47:04.386+01:00 - Created

Created for feat-25-ci-foundation, Task 157.130, from the owner decisions of 2026-12-24 on the branch and release model.
