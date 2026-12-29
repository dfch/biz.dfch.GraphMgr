# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- **The CI foundation and the branch model** (feat-25-ci-foundation, GitHub issue #25). The .NET 10 solution builds, tests and lints under the 16 required checks; the target rulesets of `.specmgr/feat/feat-25-ci-foundation/branch-protection.md` protect `dev`, `main` and `release/*`; the release SOP `976e3a47-e729-4f01-9ded-fa5ffa322640` defines the branch model, the first release `release/0.1` and the hotfixes.
- **The specification set and the accepted design decisions** (`docs/`). Requirements, use cases, problem statements, goals, risks, decisions and quality assurance of the bespoke graph manager, aligned with the accepted DECs; the perf-spike results are archived at the tag `spike-perf-results`.
- **A draft of the built-in Node and Edge types** (`src/Biz.Dfch.GraphMgr.Model`, QA `0f5ed941-4c05-498d-9330-e72c7e2f6194`). Every custom type derives from `Node` or `Edge`, which carry the core attributes plus a category (a string; only built-in or configured categories can be assigned, `none` by default), a status (free text unless the type declares its statuses, empty by default) and labels (free text, lowercase). The assembly depends on the .NET base class library only, and an architecture rule enforces this. Several details are provisional until the open questions of the QA are answered.
