---
classification: null
created: '2026-12-22T19:07:16.141+01:00'
id: 1b4d058c-fd99-45cd-9291-86c58c659cb5
status: draft
type: vcr
updated: '2026-12-22T19:07:16.141+01:00'
version: 1.0.0
---

# Verification of REST and MCP as Thin Wrappers

## Verifies

REQ 36c8e9c5-d0dc-4693-a3ec-41edc2811393: REST and MCP as Thin Wrappers

This record defines how it is verified that GraphMgr exposes the functionality of the core library through a REST API and through an MCP server, and that neither of them contains business logic of its own: each REST or MCP operation maps to one call of the core library plus the translation between its transport and that call.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): Every public operation of the core library is reachable through the REST API

For each public operation of the core library's .NET API (create, read, update and delete of nodes and edges, cascade delete and its dry run, multi-hop traversal, SQL query on the optional index, type discovery, readiness), the REST API offers an endpoint, and the endpoint returns the same result as the direct call of the core library.

#### Test Steps

1. List the public operations of the core library from its assembly (reflection over the public API surface).
2. Copy a populated data directory twice; start one GraphMgr instance with the REST API on copy 1 and use the .NET API directly on copy 2, both with fixed ids and a fixed test clock.
3. For each operation, make the same call through the REST endpoint and through the .NET API.
4. Assert that every listed operation has an endpoint, that the results are equal after deserialization, and that both data directories are byte-identical at the end.

### AC-002 (Test): Every public operation of the core library is reachable through the MCP server

The same holds for the MCP server: each public operation of the core library is an MCP tool, and the tool returns the same result as the direct call.

#### Test Steps

1. Repeat AC-001 with the MCP server instead of the REST API, calling the tools through an MCP client.
2. Assert that every listed operation has a tool, that the results are equal, and that both data directories are byte-identical at the end.

### AC-003 (Test): Rejections come from the core library and pass through unchanged

A request that the core library rejects (an entity that violates its type definition, an edge with a missing endpoint, an edge whose endpoint type is not allowed, a SQL statement that would modify data) is rejected through the REST API and through the MCP server with the error code of the core library, and with no change of any shard file.

#### Test Steps

1. Record the bytes of all shard files.
2. Send each of the four requests through the .NET API, the REST API and the MCP server.
3. Assert that all three reject each request with the same core-library error code (mapped to the transport's error form) and that all shard files are byte-identical to step 1.

### AC-004 (Inspection): Each REST endpoint and each MCP tool is one core-library call plus transport translation

Source inspection of the REST API and of the MCP server confirms that every endpoint and every tool consists of parameter binding, exactly one call of a public core-library operation, and the mapping of its result or error to the transport; and that neither contains validation, schema handling, shard-file or other data-directory I/O, change detection, traversal, SQL handling or any other business logic of its own, and that neither references a JSON Schema validator, a filesystem watcher or SQLite.

## More Information

Deciding DECs: DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 (one write path in the core library) and DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff (C# / .NET 10; the core library is a .NET API). Related REQs: REQ 1676df3d-7581-406f-8367-df24cb780bb6 (core library as the single implementation; VCR 39964626-3a33-4cc3-a229-1e6831c71ec7 checks that only the core library writes data files), REQ cf5e9eaf-f960-46e2-8cb2-525fdb7986d9 (type discovery through the wrappers).

The REST API and the MCP server are not built in this repository for now; they may live in another repository (owner note of 2026-12-21). The coverage is full because every clause of the statement has a criterion; the verification is carried out when the wrappers exist, wherever they live. Whether a native C-callable interface is also needed is an open question of the REQ and is not verified here. The REQ has no performance figure; the spike thresholds do not apply (the spike measured the core operations without a transport).

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-22 19:07:01.834+01:00 - Created

Created for REQ 36c8e9c5-d0dc-4693-a3ec-41edc2811393 by owner decision of 2026-12-22: every non-superseded REQ gets a VCR (FEAT feat-4-spike-cmp, Task 135.120 follow-up).
