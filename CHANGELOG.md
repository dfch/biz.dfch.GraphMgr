# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- **The CI foundation and the branch model** (feat-25-ci-foundation, GitHub issue #25). The .NET 10 solution builds, tests and lints under the 16 required checks; the target rulesets of `.specmgr/feat/feat-25-ci-foundation/branch-protection.md` protect `dev`, `main` and `release/*`; the release SOP `976e3a47-e729-4f01-9ded-fa5ffa322640` defines the branch model, the first release `release/0.1` and the hotfixes.
- **The specification set and the accepted design decisions** (`docs/`). Requirements, use cases, problem statements, goals, risks, decisions and quality assurance of the bespoke graph manager, aligned with the accepted DECs; the perf-spike results are archived at the tag `spike-perf-results`.
- **A draft of the built-in Node and Edge types** (`src/Biz.Dfch.GraphMgr.Model`, QA `0f5ed941-4c05-498d-9330-e72c7e2f6194`). Every custom type derives from `Node` or `Edge`, which carry the core attributes plus a category (a string; only built-in or configured categories can be assigned, `none` by default), a status (free text unless the type declares its statuses, empty by default) and labels (free text, lowercase). The assembly depends on the .NET base class library only, and an architecture rule enforces this. Several details are provisional until the open questions of the QA are answered.

### Changed

- **The built-in types are versioned, with the major version as the last namespace segment** (DEC `5402a723-e5b3-470e-898a-cd19d35ca777`, which supersedes DEC `3b3bb6f1-a637-4ab6-bc65-17518bc39105`; GitHub issue #51). `Node`, `Edge`, their base class `Entity` and the interfaces `IEntity`, `INode`, `IEdge` and `IUndirectedEdge` move to the namespace `Biz.Dfch.GraphMgr.Model.V1`, so the type strings of the built-in types are `Biz.Dfch.GraphMgr.Model.V1.Node` and `Biz.Dfch.GraphMgr.Model.V1.Edge`; `Categories` and `EntityValues` stay in `Biz.Dfch.GraphMgr.Model`. The version segment of a type is now the major version only, `V<major>` (was `V<major>_<minor>_<patch>`, whose underscores break the .NET naming rule CA1707), and it is the last segment of the namespace, also for a nested type (`Some.Namespace.V1.Outer+Inner`); as long as a changed type reads and writes correctly, it can keep the same major version; otherwise it gets the next major version. User types should be versioned, but need not be. The major version is an integer of at least 1 without leading zeros, and entity types must not be generic.
- **Entities are immutable, and the rules for types that do not resolve and for computed attributes are decided** (DEC `ad34e8d1-ba76-4176-affc-31f843d94961`, DEC `5402a723-e5b3-470e-898a-cd19d35ca777`, DEC `f7335480-5dcf-4d42-86e6-c3ba0f859c21`; GitHub issue #51). Every property of `Node` and `Edge` has an `init` accessor instead of a setter, because the writer uses copy-on-write; an update builds a changed copy. A C# entity type with a setter that is not init-only stops start-up, and a hook whose copy changes `id`, `type`, `created`, `src` or `dst` makes the write fail. An entity whose type does not resolve is still read, keeps its type string, is marked `missingType`, and can be neither changed nor deleted, also not through a cascade delete (REQ `d7f2038c-4126-43b6-94d8-5873fb4f1ce0`). A JSON type derives from a fixed or the latest version of the built-in types, as its envelope declares; a C# type from a fixed version. Every public property of a C# type is written to the line unless it is marked with `[JsonIgnore]`.
