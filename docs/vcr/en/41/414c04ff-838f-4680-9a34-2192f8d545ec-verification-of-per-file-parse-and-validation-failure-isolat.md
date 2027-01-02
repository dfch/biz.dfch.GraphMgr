---
classification: null
created: '2026-10-13T04:18:55.982+02:00'
id: 414c04ff-838f-4680-9a34-2192f8d545ec
status: draft
type: vcr
updated: '2027-01-02T09:40:27.575+01:00'
version: 1.1.0
---

# Verification of Per-Line Parse and Validation Failure Isolation

## Verifies

REQ d20e1a61-7dad-4978-812b-53f35287acf4: Per-Line Parse and Validation Failure Isolation

This record defines how per-line failure isolation is verified: a shard line that fails to parse, fails validation, lies in the wrong shard, or duplicates an id is excluded from the in-memory graph and reported, all other lines and shards still load, and the shard is read-only for API writes until a later detected change of the shard leaves it without invalid lines. An edge whose endpoint is missing or not allowed is a dangling edge, not an invalid line; that is verified by VCR 657d0942-365a-4472-bc77-a110b5949ac0. Data that must lie in particular shards is prepared outside the API before start, because ids cannot be chosen through the API (REQ 0bdb2cfa-6c79-41e7-988e-c973a2124cc8).

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): Each kind of invalid line is excluded and reported

For each of the four conditions of the statement, the affected entity is not in the in-memory graph, and GraphMgr reports the line with the shard path, the line number and a reason that names the condition. This holds at start and on the reload of a shard changed outside the API.

#### Test Steps

1. Prepare a data directory with valid entities in several shards and, in shard S, one line of each kind: (a) a line that is not valid JSON; (b) a node line that violates its type's schema; (c) a node line whose id prefix does not match the shard file name; (d) a line whose id is already used by another line.
2. Start GraphMgr and wait for ready.
3. Assert that none of the four entities can be read through the core library, and that the report lists four entries, each with the path of S, the correct line number and a reason that names the condition.
4. Restart with a valid S, then write the same four lines into S outside the API while GraphMgr runs; after detection, repeat the assertions of step 3.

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

Every API write (update, delete, and a cascade delete that touches the shard) that would rewrite a shard with invalid lines is rejected with an error that names the shard; the shard file stays byte-identical. A create never lands in such a shard, because GraphMgr allocates ids outside read-only shards (REQ 0bdb2cfa-6c79-41e7-988e-c973a2124cc8). Writes to other shards succeed.

#### Test Steps

1. With shard S holding an invalid line, record the bytes of S.
2. Through the core library, attempt to update a valid entity in S, to delete a valid entity in S, and to delete a node whose cascade would delete an edge in S.
3. Assert that each attempt is rejected with an error that names S, and that S is byte-identical to step 1.
4. Create 1 000 entities through the core library; assert that all succeed, that none of their ids falls into S, and that S is still byte-identical to step 1.

### AC-005 (Test): The shard becomes writable again only when a detected change of the shard leaves it without invalid lines

A later out-of-band change that still leaves an invalid line keeps the shard read-only; a change that removes or fixes all invalid lines makes the fixed entities available and the shard writable again, without a restart.

#### Test Steps

1. Fix one of two invalid lines in S outside the API; after detection, assert that the fixed entity is available and that an API write to S is still rejected.
2. Fix the remaining invalid line outside the API; after detection, assert that both entities are available and that an API update of an entity in S succeeds.

### AC-006 (Test): Under validation policy P-c an entity that fails background validation is excluded after ready

With validation policy P-c (REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c), a schema-invalid line that is served before the background validation reaches it is excluded and reported when that validation finds it invalid, and its shard becomes read-only.

#### Test Steps

1. Start GraphMgr with P-c on a data directory with one schema-invalid node line.
2. After the background validation reports completion, assert that the node is not in the in-memory graph, that the line is reported, and that its shard is read-only.

### AC-007 (Inspection): Load and reload treat each local line failure as a non-raising per-line condition

Source inspection confirms that the shard loader catches parse, validation, shard and duplicate failures per line, records them as per-line conditions, marks the shard read-only, and continues with the next line and the next shard; endpoint failures of edges are not invalid lines (VCR 657d0942-365a-4472-bc77-a110b5949ac0, AC-009).

### AC-008 (Test): Unknown properties, null values and an empty category are invalid; non-canonical lines are not

#### Test Steps

1. Write by hand into one shard: a node line with a top-level property that its type does not declare; a node line with `"name":null`; a node line with `"category":""`; and a valid node line in non-canonical form (other key order, extra white space, `"labels":[]`).
2. Reload; assert that the first three lines are reported as invalid lines and excluded, that the shard is read-only, and that the fourth line is loaded.
3. Fix the three invalid lines by hand; reload; assert that the shard is writable and that the non-canonical line is still byte-identical.

### AC-009 (Test): A line of a type that does not resolve is invalid only if the built-in type cannot read it

A line whose type does not resolve is not an invalid line while the built-in `Node` or `Edge` can read it: its shard stays writable. A line that the built-in type cannot read is an invalid line and makes its shard read-only (DEC 5402a723-e5b3-470e-898a-cd19d35ca777, REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0).

#### Test Steps

1. Create a node n1 of a custom node type N; stop GraphMgr, remove the definition of N, and start GraphMgr again.
2. Assert that n1 is not reported as an invalid line. Stop GraphMgr, add outside the API a valid line of a built-in node n2 whose id has the same first three characters as the id of n1 to the shard of n1 (lines sorted by id), start GraphMgr, and update n2 through the API; assert that the update succeeds, so the shard is not read-only.
3. Stop GraphMgr, remove the core attribute `name` from the line of n1 outside the API, and start GraphMgr; assert that the line is reported as an invalid line and that the shard of n1 is read-only.

## More Information

Deciding DEC: DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 (failure isolation per line, read-only shard until fixed, S7). Related REQs: REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132 (out-of-band edits), REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c (validation policy), REQ c7f59a15-31f8-4f10-adc4-becd73deb675 and REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816 (edge conditions at write time; out of band they make an edge dangling, REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6), REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53 (shard layout), REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7 (cascade delete on read-only shards). This behaviour is the mitigation for RSK 6342b261-1cd0-4cdb-8ceb-70c284b8e2dd.

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2027-01-02 09:40:20.142+01:00 - AC-009 step 2 (GitHub issue #51)

AC-009 step 2 says how the shard is shown to be writable: a second line is put into it outside the API and updated through the API (narrow review of PR #52).

### 2027-01-02 08:49:40.299+01:00 - Types that do not resolve (GitHub issue #51)

New AC-009: a line whose type does not resolve is invalid only if the built-in type cannot read it (DEC 5402a723-e5b3-470e-898a-cd19d35ca777, REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0).

### 2026-12-31 14:50:51.764+01:00 - Unknown properties, null values, empty category (FEAT feat-48-node-edge-spec, Task 130.140)

Updated for the changed description of REQ d20e1a61-7dad-4978-812b-53f35287acf4 (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 5.0010): new AC-008 tests that an unknown top-level property, a `null` core value and `"category":""` make a line invalid, and that a valid non-canonical line is loaded and kept.

### 2026-12-25 00:28:30.000+01:00 - Prepared data; id REQ (FEAT feat-22-spec-followup, Task 161.150)

Summary states that data in particular shards is prepared outside the API (fourth review I1); AC-004 cites REQ 0bdb2cfa-6c79-41e7-988e-c973a2124cc8 (Id Allocation) instead of REQ 2026f706.

### 2026-12-24 23:51:30.000+01:00 - Local failures only; ids outside read-only shards (FEAT feat-22-spec-followup, Tasks 169.110 and 169.130)

REQ d20e1a61-7dad-4978-812b-53f35287acf4 now covers local failures only (option B, owner decision of 2026-12-24); the edge conditions (e) and (f) of AC-001 moved to VCR 657d0942-365a-4472-bc77-a110b5949ac0 as dangling edges, and AC-001 checks four conditions. AC-004 no longer creates an entity in S, because GraphMgr allocates ids outside read-only shards (REQ 2026f706-e8cd-42c7-be67-db7746c16374); it checks that creates avoid S instead (third review E2). AC-005 no longer mentions the release by re-validation; AC-007 names local failures only. Coverage stays full.

### 2026-12-24 23:28:30.000+01:00 - AC-008 moved to VCR 657d0942 (FEAT feat-22-spec-followup, Task 168.120)

The cross-shard re-validation is now its own REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6, verified by VCR 657d0942-365a-4472-bc77-a110b5949ac0; AC-008 was removed here (its API-create step is dropped, owner decision of 2026-12-24 on review finding E2). AC-005 reworded for the release by re-validation (review finding D1). Coverage stays full.

### 2026-12-24 23:02:21.106+01:00 - Cross-shard re-validation of edges (FEAT feat-22-spec-followup, Task 167.100)

The statement of REQ d20e1a61-7dad-4978-812b-53f35287acf4 was extended by owner decision of 2026-12-24: a node change, through the API or by a shard reload, re-validates the edge lines that reference that node in any shard. AC-008 added for it; the summary above follows. Coverage stays full.

### 2026-12-22 18:45:01.229+01:00 - Updated to the rewritten REQ (FEAT feat-4-spike-cmp, Task 135.120)

Rewritten for the new statement of REQ d20e1a61-7dad-4978-812b-53f35287acf4 (REQ walkthrough of 2026-12-21; title changed from "Per-File ..." to "Per-Line Parse and Validation Failure Isolation"): isolation is per line of a shard file, not per entity file; criteria added for the six invalid-line conditions, merge-conflict markers, the read-only shard and its release, and exclusion after ready under P-c. Coverage changed from partial to full. The file name keeps the old slug because the id is unchanged.

### 2026-10-13 04:15:00.000+02:00 - Created

Verification case drafted from the accepted change-detection decision; coverage is none pending implementation.
