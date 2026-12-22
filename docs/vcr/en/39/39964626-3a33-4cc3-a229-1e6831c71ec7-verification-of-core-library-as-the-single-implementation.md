---
classification: null
created: '2026-12-22T18:47:37.349+01:00'
id: 39964626-3a33-4cc3-a229-1e6831c71ec7
status: draft
type: vcr
updated: '2026-12-22T18:47:37.349+01:00'
version: 1.0.0
---

# Verification of Core Library as the Single Implementation

## Verifies

REQ 1676df3d-7581-406f-8367-df24cb780bb6: Core Library as the Single Implementation

This record defines how it is verified that all GraphMgr functionality (validation, writes, change detection, queries) is implemented in one core library with a .NET API, and that this library is the only GraphMgr component that writes data files.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): Every function is available through the .NET API of the core library alone

An automated test suite that references only the core library, without a REST or MCP host, exercises every function: create, update and delete of nodes and edges (including a cascade delete), rejection of an invalid entity, detection of an out-of-band change, a multi-hop traversal, a SQL query on the optional index, and type discovery.

#### Test Steps

1. Build a test project that references the core library assembly only.
2. Run one test per function named above against a temporary data directory.
3. Assert that all tests pass.

### AC-002 (Inspection): The REST and MCP wrappers contain no implementation of these functions

Source and dependency inspection of each GraphMgr wrapper (REST, MCP), wherever it lives, confirms that it calls the core library for validation, writes, change detection and queries, and that it has no JSON Schema validator, no shard-file I/O, no filesystem watcher and no traversal code of its own.

### AC-003 (Inspection): Only the core library opens data files for writing

Inspection of all GraphMgr assemblies other than the core library finds no code that creates, writes, renames or deletes files in the data directory.

#### Test Steps

1. Search the source of every GraphMgr component other than the core library for file-write APIs (`File.Write*`, `FileStream` with write access, `File.Move`, `File.Delete`, `Directory.Delete` and similar).
2. Assert that none of them targets the data directory.

### AC-004 (Test): A write through a wrapper yields the same shard bytes as the same write through the .NET API

For each wrapper that exists, the same sequence of writes made through the wrapper and through the .NET API on two copies of a data directory leaves byte-identical shard files.

#### Test Steps

1. Copy a populated data directory twice.
2. Apply the same sequence of creates, updates and deletes through the wrapper to copy 1 and through the .NET API to copy 2, with fixed ids and a fixed clock.
3. Assert that both data directories are byte-identical.

## More Information

Deciding DECs: DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 (single write path: validate, rewrite the shard, update the objects, update the SQL row) and DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff (C# / .NET 10; "ABI" is replaced by "core library (.NET API)"). Related REQs: REQ 36c8e9c5-d0dc-4693-a3ec-41edc2811393 (REST and MCP as thin wrappers), REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132 (users and their tools still edit data files outside GraphMgr; this record covers GraphMgr components only).

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-22 18:46:47.679+01:00 - Created

Created for the new REQ 1676df3d-7581-406f-8367-df24cb780bb6 from the REQ walkthrough of 2026-12-21 (FEAT feat-4-spike-cmp, Task 135.120).
