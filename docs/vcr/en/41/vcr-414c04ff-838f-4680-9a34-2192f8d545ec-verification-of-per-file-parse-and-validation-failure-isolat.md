---
classification: null
created: '2026-10-13T04:18:55.982+02:00'
id: 414c04ff-838f-4680-9a34-2192f8d545ec
status: draft
type: vcr
updated: '2026-12-24T23:03:22.633+01:00'
version: 1.0.0
---

# Verification of Per-Line Parse and Validation Failure Isolation

## Verifies

REQ d20e1a61-7dad-4978-812b-53f35287acf4: Per-Line Parse and Validation Failure Isolation

This record defines how per-line failure isolation is verified: a shard line that fails to parse, fails validation, lies in the wrong shard, duplicates an id, or (for an edge) references a missing node or violates its endpoint constraints is excluded from the in-memory graph and reported, all other lines and shards still load, and the shard is read-only for API writes until a later detected change, or a re-validation of its edge lines after a node change, leaves it without invalid lines.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): Each kind of invalid line is excluded and reported

For each of the six conditions of the statement, the affected entity is not in the in-memory graph, and GraphMgr reports the line with the shard path, the line number and the reason. This holds at start and on the reload of a shard changed outside the API.

#### Test Steps

1. Prepare a data directory with valid entities in several shards and, in shard S, one line of each kind: (a) a line that is not valid JSON; (b) a node line that violates its type's schema; (c) a node line whose id prefix does not match the shard file name; (d) a line whose id is already used by another line; (e) an edge line whose `dst` names no existing node; (f) an edge line whose `src` node type is not allowed by the edge type's definition (REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816).
2. Start GraphMgr and wait for ready.
3. Assert that none of the six entities can be read through the core library, and that the report lists six entries, each with the path of S, the correct line number and a reason that names the condition.
4. Restart with a valid S, then write the same six lines into S outside the API while GraphMgr runs; after detection, repeat the assertions of step 3.

### AC-002 (Test): All other lines and shards still load, without a process crash

The valid lines of the shard with invalid lines and all other shards are loaded; the process keeps running and serving queries.

#### Test Steps

1. Use the data directory of AC-001 step 1.
2. After ready, assert that the process is running and that the count of entities in the in-memory graph equals the count of valid lines over all shards.
3. Assert that every valid entity of S and of three other shards is returned with correct values.

### AC-003 (Test): Merge-conflict markers are invalid lines

Lines with git merge-conflict markers (`<<<<<<<`, `=======`, `>>>>>>>`) are reported as invalid lines, and the shard becomes read-only.

#### Test Steps

1. Write a shard with a conflict block (marker lines around two versions of one entity line) outside the API.
2. After detection, assert that each marker line is reported as an invalid line and that the shard is read-only (AC-004).

### AC-004 (Test): A shard with invalid lines is read-only for API writes

Every API write (create, update, delete, and a cascade delete that touches the shard) that would rewrite a shard with invalid lines is rejected with an error that names the shard; the shard file stays byte-identical. Writes to other shards succeed.

#### Test Steps

1. With shard S holding an invalid line, record the bytes of S.
2. Through the core library, attempt to create an entity whose id falls into S, to update a valid entity in S, and to delete a valid entity in S.
3. Assert that each attempt is rejected with an error that names S, and that S is byte-identical to step 1.
4. Create an entity in another shard and assert that it succeeds.

### AC-005 (Test): The shard becomes writable again only when a detected change leaves it without invalid lines

A later out-of-band change that still leaves an invalid line keeps the shard read-only; a change that removes or fixes all invalid lines makes the fixed entities available and the shard writable again, without a restart.

#### Test Steps

1. Fix one of two invalid lines in S outside the API; after detection, assert that the fixed entity is available and that an API write to S is still rejected.
2. Fix the remaining invalid line outside the API; after detection, assert that both entities are available and that an API update of an entity in S succeeds.

### AC-006 (Test): Under validation policy P-c an entity that fails background validation is excluded after ready

With validation policy P-c (REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c), a schema-invalid line that is served before the background validation reaches it is excluded and reported when that validation finds it invalid, and its shard becomes read-only.

#### Test Steps

1. Start GraphMgr with P-c on a data directory with one schema-invalid node line.
2. After the background validation reports completion, assert that the node is not in the in-memory graph, that the line is reported, and that its shard is read-only.

### AC-007 (Inspection): Load and reload treat each line failure as a non-raising per-line condition

Source inspection confirms that the shard loader catches parse, validation, shard, duplicate and edge-endpoint failures per line, records them as per-line conditions, marks the shard read-only, and continues with the next line and the next shard.

### AC-008 (Test): A node change re-validates the edges that reference the node, in other shards

When a node is removed by the reload of its shard, every edge line in any shard whose `src` or `dst` is that node becomes invalid and its shard read-only, although the edge shard file did not change. When the node is restored (out of band) or created again (through the API), those edge lines become valid and their shards writable again, without a change of the edge shard files.

#### Test Steps

1. Prepare node N in shard A and edges E1 and E2 that reference N, in shards B and C (both different from A).
2. Remove the line of N from A outside the API; after detection, assert that E1 and E2 are not in the in-memory graph, that both lines are reported with the reason "missing node", and that API writes to B and C are rejected, while B and C are byte-identical to before.
3. Restore the line of N in A outside the API; after detection, assert that N, E1 and E2 are in the in-memory graph and that an API update of an entity in B succeeds.
4. Repeat step 2, then create N with the same id through the core library; assert that E1 and E2 are in the in-memory graph and that B and C are writable.

## More Information

Deciding DEC: DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 (failure isolation per line, read-only shard until fixed, S7). Related REQs: REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132 (out-of-band edits), REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c (validation policy), REQ c7f59a15-31f8-4f10-adc4-becd73deb675 and REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816 (edge conditions), REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53 (shard layout), REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7 (cascade delete on read-only shards). This behaviour is the mitigation for RSK 6342b261-1cd0-4cdb-8ceb-70c284b8e2dd.

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-24 23:02:21.106+01:00 - Cross-shard re-validation of edges (FEAT feat-22-spec-followup, Task 167.100)

The statement of REQ d20e1a61-7dad-4978-812b-53f35287acf4 was extended by owner decision of 2026-12-24: a node change, through the API or by a shard reload, re-validates the edge lines that reference that node in any shard. AC-008 added for it; the summary above follows. Coverage stays full.

### 2026-12-22 18:45:01.229+01:00 - Updated to the rewritten REQ (FEAT feat-4-spike-cmp, Task 135.120)

Rewritten for the new statement of REQ d20e1a61-7dad-4978-812b-53f35287acf4 (REQ walkthrough of 2026-12-21; title changed from "Per-File ..." to "Per-Line Parse and Validation Failure Isolation"): isolation is per line of a shard file, not per entity file; criteria added for the six invalid-line conditions, merge-conflict markers, the read-only shard and its release, and exclusion after ready under P-c. Coverage changed from partial to full. The file name keeps the old slug because the id is unchanged.

### 2026-10-13 04:15:00.000+02:00 - Created

Verification case drafted from the accepted change-detection decision; coverage is none pending implementation.
