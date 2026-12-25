---
classification: null
created: '2026-12-22T18:48:29.407+01:00'
id: 609d6537-a534-4258-a10f-da203d1e742b
status: draft
type: vcr
updated: '2026-12-23T13:25:17.917+01:00'
version: 1.0.0
---

# Verification of Validation Policy

## Verifies

REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c: Validation Policy

This record defines how the validation policy setting is verified: it offers two policies, P-a (validate all entities before ready, the default) and P-c (validate written and reloaded entities immediately and all other entities in the background after ready). It also verifies the start-up time with P-a against the spike threshold T1.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): The setting offers exactly two policies, with P-a as the default

Without the setting, GraphMgr uses P-a; the setting accepts P-a and P-c and rejects any other value at start.

#### Test Steps

1. Start GraphMgr without the setting; assert through the diagnostic interface that the policy is P-a.
2. Start with P-a and with P-c; assert that each is in effect.
3. Start with an unknown value; assert that GraphMgr does not reach ready and reports the invalid setting.

### AC-002 (Test): With P-a all entities are validated before ready

With P-a, an entity that fails validation is excluded and reported before ready, so no query after ready returns it.

#### Test Steps

1. Prepare a data directory with one schema-invalid node line.
2. Start GraphMgr with P-a.
3. At the moment of ready, assert that the node is not in the in-memory graph, that the line is reported, and that the validation status of all entities is "validated".

### AC-003 (Test): With P-c written and reloaded entities are validated immediately

With P-c, an API write of an invalid entity is rejected, and an invalid line in a shard that is reloaded after an out-of-band change is excluded on that reload, both without waiting for the background validation.

#### Test Steps

1. Start GraphMgr with P-c on a large data directory (s1m) so that the background validation is still running.
2. Create an invalid entity through the core library; assert rejection.
3. Write an invalid line into a shard outside the API; after detection, assert that the entity is excluded and reported while the background validation is still running.

### AC-004 (Test): With P-c all other entities are validated in the background after ready

With P-c, GraphMgr reports ready before all entities are validated, the background validation then validates every other entity, and an entity that fails it is excluded and its shard becomes read-only (REQ d20e1a61-7dad-4978-812b-53f35287acf4).

#### Test Steps

1. Prepare a data directory with one schema-invalid node line in shard S; start GraphMgr with P-c.
2. Assert that ready is reported before the background validation reports completion.
3. After completion, assert that the node is excluded and reported, that S is read-only, and that the validation status of all other entities is "validated".

### AC-005 (Test): Start-up time with P-a meets T1

With P-a, the time from process start to ready is at most 10 s on the reference data set s1m and at most 60 s on the reference data set s12m (synthetic, `spike/perf` at tag `spike-perf-results`), on each of the five reference host runs (`nxt`, `nxt-w8`, `jsys0`, `jsys1`, `dgx2`), for every ratio at shard width 3, with a warm file cache as in the spike's M1b. Threshold T1 of `spike/perf/README.md` section 14 (reported there for information for M1b; here it is the acceptance limit).

#### Test Steps

1. Load each of the datasets `s1m-r{3,5,10}-c3` and `s12m-r{3,5,10}-c3` with the C# implementation under P-a, after one untimed warm-up load.
2. Measure the time from process start to ready; take the median over the runs of each cell.
3. Assert that each median is at most 10 s (s1m) or 60 s (s12m), and report the margin as limit minus value and as value / limit.

## More Information

Deciding DEC: DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 (policies P-a, the default, and P-c). Related: DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 (read-only shards); REQ 06f32855-c050-4fcd-8538-a3550ccff070 (start-up sequence; T1 without validation is verified there), REQ d20e1a61-7dad-4978-812b-53f35287acf4, REQ 2026f706-e8cd-42c7-be67-db7746c16374.

Reference figures (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 5.5): start-up with P-a (M1b `cs par jsonschema-net`, warm, width 3) took 18.41 to 53.89 s at s12m, a worst value / limit per host run of 0.37 (`nxt`) to 0.90 (`jsys1`), and 2.20 to 4.91 s at s1m (0.22 to 0.49). With a cold file cache the time is longer and was not measured with validation; the margin on `jsys1` at s12m is small.

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-22 18:46:47.679+01:00 - Created

Created for the new REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c from the REQ walkthrough of 2026-12-21 (FEAT feat-4-spike-cmp, Task 135.120).
