---
classification: null
created: '2026-12-21T15:48:44.379+01:00'
id: 1676df3d-7581-406f-8367-df24cb780bb6
status: draft
type: req
updated: '2026-12-21T15:48:44.379+01:00'
version: 1.0.0
---

# Core Library as the Single Implementation

GraphMgr shall implement all functionality, including validation, writes, change detection and queries, in one core library with a .NET API, and that library shall be the only component that writes data files.

## Description

The core library is the single write path of GraphMgr (DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: validate, rewrite the shard, update the objects, update the SQL row; SQL is never a write path). Its API is a .NET API (DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff: C# / .NET 10); the term "ABI" of the earlier documents is replaced by "core library (.NET API)". The REST API and the MCP server are thin wrappers over this library (REQ 36c8e9c5-d0dc-4693-a3ec-41edc2811393). The statement concerns the components of GraphMgr: users and their tools can still edit data files and run git outside GraphMgr (REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132), and GraphMgr detects these changes (REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7).

## Characteristics

1. Maintainability
2. Functional Suitability

## Level

SRS

## Priority

10

## Tags

- architecture
- core-library

## Source

FEAT feat-4-spike-cmp, REQ walkthrough with the owner on 2026-12-21

## Related Artifacts

### Requirements

- REQ 36c8e9c5-d0dc-4693-a3ec-41edc2811393: REST and MCP as Thin Wrappers
- REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132: Tolerance of Out-of-Band Manual Edits and Git Operations

### Decisions

- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start
- DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff: Implementation Language: C# / .NET 10
- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: Overall Approach: Bespoke System Following the specmgr Pattern

### Goals

- GOL 86b457d9-58b0-4c9c-8c53-cf7849a72e75: Provide a Generic, Extensible Typed Node/Edge Graph Model

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): created. Reason: the single core library was stated only as part of REQ 36c8e9c5-d0dc-4693-a3ec-41edc2811393, which is rewritten to cover REST and MCP only; the owner noted that only the core library is built in this repository for now. Deciding DECs: DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 (single write path) and DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff (.NET).
