# Contributing to biz.dfch.GraphMgr

Thank you for your interest in contributing to **biz.dfch.GraphMgr**.
This document describes how to propose changes, report bugs, and submit patches.
Please be respectful and constructive in all interactions.

The project is licensed under the **GNU Affero General Public License v3.0 only (AGPL-3.0-only)**.
By contributing, you agree that your contributions will be licensed under the
same license as the project.

The commands, the conventions and the architecture sketch live in `AGENTS.md`;
the branch model and the release procedure are the SOP
`976e3a47-e729-4f01-9ded-fa5ffa322640` ("Release: Branch Model and Release
Procedure").

---

## 1. How to Ask Questions and Report Bugs

- **Bug reports** and **feature requests**: open an issue in the GitHub issue
  tracker:
  - URL: `https://github.com/dfch/biz.dfch.GraphMgr/issues`
  - Include:
    - Steps to reproduce
    - Expected behavior
    - Actual behavior
    - Environment details (OS, .NET SDK version, Python version)
    - Relevant logs, stack traces, or screenshots where appropriate

- Open design questions are tracked as GitHub issues as well.

Before opening a new issue, please **search existing issues** to avoid duplicates.

---

## 2. Development Setup

The toolchain is the .NET SDK pinned in `global.json`, CPython via uv
(`.python-version`), `just`, and `pre-commit`; the single source of the tool
versions is `tools/versions.env`. `AGENTS.md` documents the one-time
installation (section *Commands*) and the solution shape (section *Conventions*).

---

## 3. Running the Gates

`just --list` is the authoritative recipe list: it prints the description of
every recipe from the `justfile`. `AGENTS.md`, section
*Commands*, holds the one-time tool installation and the prerequisites of the
individual recipes (Docker among them). Run the gates you
touched before opening a pull request: each CI job runs exactly `just <gate>`,
the same command as locally.

---

## 4. Commit Messages and Pull Requests

- Follow [Conventional Commits 1.0.0](https://www.conventionalcommits.org/)
  (`type(scope)!: subject`; the scope is optional but preferred). The
  commit-msg hook and the `commit-check` gate enforce it.
- Keep pull requests focused on a single change; unrelated changes should be
  separate PRs.
- Make sure the gates pass locally (section 3) before opening a pull request.
- Every change reaches `dev` by a pull request with a merge commit; never
  squash or rebase, and never push directly (SOP `976e3a47-e729-4f01-9ded-fa5ffa322640`, "Safety and
  Precautions"). The required checks and the code owner review apply.
- Update `CHANGELOG.md` (`[Unreleased]` section) for any user-facing change
  (section 5).
- `NOTICE.md` attributes the project and its distributed third-party
  dependencies: the pull request that adds a dependency distributed at runtime
  adds its entry there (name, copyright, license as an SPDX expression, URL,
  and the license text).
- Reference the related issue number in the PR description, if one exists.

---

## 5. Changelog

`CHANGELOG.md` at the root of the repository documents the user-facing changes
of every release, in the [Keep a Changelog](https://keepachangelog.com/en/1.0.0/)
format.

- **When**: every user-facing change gets an entry under `## [Unreleased]`,
  grouped under `### Added`, `### Changed`, `### Fixed`, `### Removed`,
  `### Deprecated`, or `### Security`, as the change fits.
- **Style**: a bold lead sentence naming the change, then the details; the
  reference `(feat-NNN-slug, GitHub issue #N)` when a feature plan or an issue
  exists; one entry per change.
- **Discipline**: do not restructure the `[Unreleased]` section, and do not
  edit or delete existing entries — the release flow curates them: step 3 of
  the release SOP moves the `[Unreleased]` content under a new
  `## [x.y.z] - <date>` section in the same commit as the version bump, and
  the back-merge (step 8) keeps both sides when `dev` gained entries in the
  meantime.
- **On `release/x.y`**: user-facing stabilization fixes and hotfixes follow
  the same rules; the version-bump commits of the release and of the hotfix
  carry the curation (SOP `976e3a47-e729-4f01-9ded-fa5ffa322640`, steps 3, 4, and 10). The version file
  is `Directory.Build.props` (`<VersionPrefix>`; on `dev` additionally
  `<VersionSuffix>dev</VersionSuffix>`).
