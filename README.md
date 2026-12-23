# biz.dfch.GraphMgr

A manager for a generic, typed node/edge graph. The data is stored as plain-text files (sharded JSONL, one line per entity) that work with version control such as git; GraphMgr does not run git itself, and the user commits at stable states. Access goes through one core library (.NET API), the single write path, which holds the graph in memory; a REST API and an MCP server are planned as thin wrappers over it.

Status: the design is decided (see the accepted decisions in `docs/dec/`); the implementation in C# / .NET 10 has not started.

## Repository layout

- `docs/`: specification documents (managed with specmgr): problem, goals, decisions, requirements, risks, use cases, verification, tasks.
- `docs/txt/`: the perf spike reports (comparison and results) behind the decisions.
- `docs/history/`: the original design discussion (2026-10-10/11), held under the earlier working name "RelMgr". It is a historical record and is left unchanged.
- `diagrams/`: PlantUML use-case, sequence and reference diagrams.
- `.specmgr/feat/`: feature plans.
- `src/biz_dfch_graphmgr/`: a Python placeholder from the project start; it is replaced by the .NET implementation.
