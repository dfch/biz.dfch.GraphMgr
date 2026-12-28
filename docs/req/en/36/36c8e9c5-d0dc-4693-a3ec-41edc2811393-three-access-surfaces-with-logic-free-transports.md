---
classification: null
created: '2026-10-13T04:11:43.043+02:00'
id: 36c8e9c5-d0dc-4693-a3ec-41edc2811393
status: draft
type: req
updated: '2026-12-23T13:26:34.859+01:00'
version: 1.0.0
---

# REST and MCP as Thin Wrappers

GraphMgr shall expose the functionality of the core library through a REST API and an MCP server that contain no business logic of their own.

## Description

All behaviour lives in the core library (.NET API; REQ 1676df3d-7581-406f-8367-df24cb780bb6); the REST API and the MCP server only translate between their transport and that library, following the same discipline as the specmgr system. The term "ABI" of the earlier version of this requirement is replaced by "core library (.NET API)". The REST API and the MCP server may live in another repository; for now only the core library is built in this repository (owner note of 2026-12-21). Whether a native C-callable interface is also needed is an open question.

## Characteristics

1. Functional Suitability
2. Maintainability

## Level

SRS

## Priority

30

## Tags

- api
- mcp
- architecture

## Source

First design discussion 2026-10-10/11 (`docs/history/first-conversation.md` sections 1, 3.4, and 6); rewritten in the REQ walkthrough with the owner on 2026-12-21 (FEAT feat-4-spike-cmp).

## Related Artifacts

### Requirements

- REQ 1676df3d-7581-406f-8367-df24cb780bb6: Core Library as the Single Implementation
- REQ cf5e9eaf-f960-46e2-8cb2-525fdb7986d9: Type Discovery

### Decisions

- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start
- DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff: Implementation Language: C# / .NET 10

### Goals

- GOL 86b457d9-58b0-4c9c-8c53-cf7849a72e75: Provide a Generic, Extensible Typed Node/Edge Graph Model

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): rewritten; title changed from "Three Access Surfaces with Logic-Free Transports"; priority lowered from 10 to 30. Reason: the single core library is now its own requirement (REQ 1676df3d-7581-406f-8367-df24cb780bb6); this requirement covers the REST API and the MCP server only, which may live in another repository; "ABI" is replaced by "core library (.NET API)"; the old description named git commits in the core library, which DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f removes. Previous basis: DEC 4a3b078a-852c-4a4e-87b5-816e17dd0a44 (superseded); its "one shared core library with thin REST and MCP layers" is carried forward by DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9. Deciding DECs: DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 and DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff.
