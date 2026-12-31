---
classification: null
created: '2026-12-22T19:08:36.488+01:00'
id: 8b527b1a-6819-4074-b766-0facd8421c66
status: draft
type: vcr
updated: '2026-12-31T18:27:25.648+01:00'
version: 1.1.0
---

# Verification of Deterministic Plain-Text Storage of All Entities

## Verifies

REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86: Deterministic Plain-Text Storage of All Entities

This record defines how deterministic plain-text storage is verified: every node and edge is one line of UTF-8 JSON in a plain-text shard file; the line format of DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21 holds (flat, camelCase keys, the core attributes in their pinned order followed by the type-specific attributes in the order of their declaration, default values omitted); lines are sorted by id in ordinal order; line endings are LF with a final newline; rewriting an unchanged shard produces a byte-identical file; and no binary database is required for persistence.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): Each entity is one line of UTF-8 JSON

Every line of every shard file is one complete JSON object that encodes exactly one entity; the file is UTF-8 without a byte order mark; values that contain line breaks or non-ASCII characters do not break the one-line rule.

#### Test Steps

1. Create nodes and edges through the core library whose names and descriptions contain a line feed, a carriage return, a tab, a quote, a backslash, non-ASCII letters (`é`, `ß`) and a character outside the Basic Multilingual Plane.
2. For every shard file, assert that it is valid UTF-8, that it does not start with the bytes `EF BB BF`, that the number of lines equals the number of entities it holds, and that each line parses as one JSON object.
3. Read the entities back; assert that every string value is returned unchanged.

### AC-002 (Test): Attributes are written in a fixed order

On every line, the core attributes that are present come first in the pinned order (`id`, `type`, `name`, `description`, `category`, `status`, `labels`, then `files` for nodes or `src`, `dst` for edges, then `created`, `updated`), then the type-specific attributes in the order of their declaration, whatever order the caller used.

#### Test Steps

1. Create the same node, with a description, a configured category, a status, a label and a file URI (so that no core attribute has its default value), twice in two empty data directories with fixed ids and a fixed test clock, once with the attributes in one order and once in the reverse order, for a JSON type and for a C# type with three type-specific attributes declared in the order `zeta`, `Alpha`, `beta`.
2. Do the same for an edge.
3. Assert that the lines of the two data directories are byte-identical; that every node line starts with the keys `id`, `type`, `name`, `description`, `category`, `status`, `labels`, `files`, `created`, `updated` in this order and every edge line with `id`, `type`, `name`, `description`, `category`, `status`, `labels`, `src`, `dst`, `created`, `updated` in this order; and that the type-specific attributes follow in their declaration order (`zeta`, `Alpha`, `beta`).

### AC-003 (Test): Lines are sorted by id; LF line endings; final newline

After creates and deletes in random order, the lines of every shard are sorted by id in ordinal order, every line ends with LF only, and the file ends with a newline.

#### Test Steps

1. Create 2 000 entities with ids in random order and delete 200 of them.
2. For every shard file, assert that the ids are in ordinal (byte) order, that the file contains no CR byte, and that its last byte is LF.

### AC-004 (Test): Rewriting an unchanged shard is byte-identical

A shard that is loaded and rewritten without a change of content has the same bytes as before; the same set of entities written in different orders and in different sessions gives the same bytes.

#### Test Steps

1. With fixed ids and a fixed test clock, create the same 500 entities in two empty data directories in different orders, the second one across a restart of GraphMgr.
2. Assert that both data directories are byte-identical.
3. In one of them, update an entity and update it back to its earlier values with the test clock restoring `updated`; assert that its shard is byte-identical to before.

### AC-005 (Test): A write changes only the lines of the written entity

An update of one entity changes exactly one line of its shard; a create adds one line; a delete removes one line; all other lines keep their bytes.

#### Test Steps

1. Record the lines of a shard with 50 entities.
2. Update one entity, create one entity in the same shard, and delete another, recording the shard after each step.
3. Assert with a line diff that each step changed, added or removed exactly one line.

### AC-006 (Inspection): No binary database is required for persistence

Inspection of the data directory and of the persistence code confirms that all persisted entity data are the plain-text shard files; that no database file is created or required, with the SQL query index enabled or disabled (the index is an in-memory database, REQ 74be7451-2b4a-4173-827f-098ccf795fe4); and that GraphMgr starts and serves all entities from a data directory that holds only the shard files and the type definitions.

#### Test Steps

1. Run a test workload with the SQL query index enabled and again disabled; list all files in the data directory after each run.
2. Assert that every file is a `.jsonl` shard under `nodes/` or `edges/` or a type definition file, and that no `.gitattributes` file was written by GraphMgr.
3. Copy only these files into a new directory, start GraphMgr on it, and assert that all entities are served.

### AC-007 (Test): Default values are omitted, and non-canonical lines are kept

#### Test Steps

1. Create a node and an edge with only the required attributes; assert that their lines hold no `description`, `category`, `status`, `labels` or `files` key, and no `null` value.
2. Write by hand a valid node line in a non-canonical form (other key order, extra white space, `"labels":[]`) into a shard that also holds other entities; reload.
3. Update another entity of the same shard; assert that the hand-written line is byte-identical to step 2.
4. Change a value of the hand-written node; assert that its line is now in canonical form.

### AC-008 (Test): Timestamps in UTC with three millisecond digits and Z

#### Test Steps

1. With a test clock at a time with zero milliseconds and at one with 7 milliseconds, create two nodes.
2. Assert that their lines hold `created` and `updated` as `YYYY-MM-DDTHH:MM:SS.000Z` and `….007Z`: always three millisecond digits, always `Z`, never `+00:00`.

### AC-009 (Test): A reserved property name stops start-up

#### Test Steps

1. Define a C# node type with a property `Status` and, separately, a JSON node type whose schema declares the property `LABELS`.
2. Start GraphMgr with each; assert that start-up stops with an error that names the type and the reserved name (the comparison ignores case), and that no data file changes.

### AC-010 (Test): A rewrite writes LF line endings and sorts the lines

#### Test Steps

1. Convert a shard to CRLF line endings and swap two of its lines; reload.
2. Update one entity of that shard.
3. Assert that the shard has LF line endings only, its lines are sorted by id, and every line except the updated one has the same content as before.

## More Information

Deciding DEC: DEC 0256d6fe-e130-4d77-a48c-2201ef13b856 (sharded JSONL, one line per entity, deterministic writes). Related: DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b, DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f (the user commits at stable states; GraphMgr runs no git); REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53 (shard layout; VCR 36719e74-8826-423c-9fb8-eb6500ed3188 checks the file-level part of the format as well), REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37 (operation without git; VCR f0ca818c-8881-4636-9e29-53ee746bc75b), REQ 48bb3b36-18a3-44b9-808d-057d9da561e6 (Files by URI, content not in shards; VCR d4639566-8f57-4722-bfbc-7a59d010a9e2).

The line format, including the pinned order of the core attributes, is decided in DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21; AC-002 checks that exact order and that it is independent of the caller; AC-007 checks the omitted default values and the byte-for-byte write-back of non-canonical lines. The `.gitattributes` entry `*.jsonl text eol=lf` is documentation only; GraphMgr does not write it (AC-006). The REQ has no performance figure; single-write times are verified against T3 in VCR 36719e74-8826-423c-9fb8-eb6500ed3188.

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-31 18:27:00.733+01:00 - Timestamps, reserved names, rewrite (FEAT feat-48-node-edge-spec (Task 150.110))

Final review findings B3 and B5: new AC-008 tests the timestamp form, AC-009 that a reserved property name stops start-up (DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21), AC-010 that a rewrite writes LF line endings and sorts the lines while keeping the content of unchanged lines (owner decision of 2026-12-31).

### 2026-12-31 14:49:33.479+01:00 - Line format of DEC f7335480 (FEAT feat-48-node-edge-spec, Task 130.130)

Updated for the changed statement of REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86: AC-002 checks the pinned core order of DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21 (without `schema_version` and `directed`, with `category`, `status`, `labels` and `files`) and the declaration order of the type-specific attributes instead of the ordinal order; new AC-007 checks omitted default values and the byte-for-byte write-back of non-canonical lines.

### 2026-12-22 20:54:03.814+01:00 - Fixed order of core attributes (FEAT feat-4-spike-cmp, Task 135.130)

Updated for the extended statement of REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86 (owner decision of 2026-12-22), which now names the fixed order of the core attributes. AC-002 now checks that exact order for node and edge lines; the note that the REQ does not list the order is replaced.

### 2026-12-22 19:07:01.834+01:00 - Created

Created for REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86 by owner decision of 2026-12-22: every non-superseded REQ gets a VCR (FEAT feat-4-spike-cmp, Task 135.120 follow-up).
