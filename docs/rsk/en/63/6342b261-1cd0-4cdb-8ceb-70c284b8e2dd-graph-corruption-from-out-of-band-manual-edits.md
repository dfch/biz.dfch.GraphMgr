---
classification: null
created: '2026-10-13T04:03:49.232+02:00'
id: 6342b261-1cd0-4cdb-8ceb-70c284b8e2dd
status: open
type: rsk
updated: '2026-12-31T16:05:39.038+01:00'
version: 1.1.0
---

# Graph Corruption from Out-of-Band Manual Edits

## Cause

Direct manual editing of the shard files and independent git operations outside the API are supported (REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132). Editors may save a half-written file (save-as-rename produces CREATE + DELETE + MODIFY for one logical save); hand edits may break a line's JSON or violate the type's schema; a git merge may leave merge-conflict markers in a shard; and an out-of-band node deletion, or a hand edit of a node's type, can leave edges whose src or dst no longer resolves or is no longer an allowed endpoint type (write-time referential integrity covers API writes only). Because every shard file holds many entities (REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53), one bad merge or bulk edit can put invalid lines into many shards at once.

## Trigger

A malformed, mid-write, schema-invalid or conflict-marked line lands in a shard file, or a node with inbound or outbound edges is deleted, broken or given another type manually.

## Consequence

Without isolation, a single bad line could block loading of the whole graph, an API rewrite of the shard could silently drop the bad line, or queries could return stale or inconsistent results for entities that did not change. With per-line isolation the damage stays isolated but can be wide: one bad merge can make many shards read-only for API writes at the same time, until the user fixes the lines. An out-of-band deletion, breakage or type change of a node line makes the edges of that node dangling: they are kept and reported, traversals do not follow them, and their shards stay writable.

## Scope

- Change-detection subsystem
- Query layer
- Graph data integrity

## Initial Assessment

### Probability 3

### Impact 3

## Strategy

reduce

## Mitigation

Designed, not yet implemented:

- Per-line isolation (REQ d20e1a61-7dad-4978-812b-53f35287acf4, DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5): a line that fails to parse, fails validation, lies in the wrong shard, or duplicates an id is excluded from the in-memory graph and reported; all other lines and shards load; the shard is read-only for API writes until a later detected change of the shard leaves it without invalid lines, so an API rewrite cannot silently drop the invalid lines. Merge-conflict markers are invalid lines.
- Dangling edges (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6): an otherwise valid edge whose node is missing, invalid or of a type that is not allowed stays loaded with its line kept in its shard, is marked and reported, is not followed by traversals, and does not make its shard read-only; its dangling state is re-evaluated as part of every node-shard reload, and it is active again when the node line is restored or fixed.
- Reloads under the single write lock (REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2): reloads and API writes do not interleave, so neither an API write nor an external change is lost, and the dangling state is never evaluated against a half-changed node set.
- No lost updates (REQ 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a): an API write to a shard that changed outside the API first reloads it, so the out-of-band change is kept.
- Endpoint constraints (REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816): the API rejects an edge whose endpoint types are not allowed; out of band, such an edge is a dangling edge.
- A debounce of 100 to 300 ms on watch events (DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5, REQ fd11706d-0152-4319-aa9c-d9bb6935abed; carried forward, not measured) absorbs mid-save event bursts.

The former open issue, flag versus cascade for edges dangling after an out-of-band node deletion, is resolved: such an edge is a dangling edge; it is kept, marked and reported, its shard stays writable, and it is active again when the node line is restored (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6; owner decision of 2026-12-24, which replaces the decision of 2026-12-22 that made it an invalid line).

## Residual Assessment

### Probability 2

### Impact 2

## Owner

Development lead (to be assigned).

## Tags

- reliability
- data-quality

## Source

First design discussion, 2026-10-10/11 (`docs/history/first-conversation.md` sections 3.1 and 4.3); reassessed in FEAT feat-4-spike-cmp, RSK walkthrough with the owner on 2026-12-22.

## More Information

See DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line, which replaces the superseded DEC 3cccd4cb-f488-4a6f-8005-f38d2b5e92ef as the basis of this risk, and DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: Overall Approach: Bespoke System Following the specmgr Pattern. Related requirements:

- REQ d20e1a61-7dad-4978-812b-53f35287acf4: Per-Line Parse and Validation Failure Isolation
- REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6: Dangling Edges
- REQ 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a: No Lost Updates on Shard Rewrite
- REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816: Edge Type Endpoint Constraints
- REQ fd11706d-0152-4319-aa9c-d9bb6935abed: Change Detection through Two Directory Watches and a Throttled Sweep
- REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132: Tolerance of Out-of-Band Manual Edits and Git Operations
- REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53: Sharded JSONL Storage Layout

Reassessment on 2026-12-22 (FEAT feat-4-spike-cmp, RSK walkthrough with the owner): mitigation rewritten for the accepted design; the dangling-edge issue resolved; the wide-but-isolated aspect of a bad merge added to cause and consequence; initial assessment changed from Probability 2, Impact 3 to Probability 3, Impact 3 (owner decision); strategy reduce and residual Probability 1, Impact 2 unchanged; status stays open because the mitigation is designed, not implemented.

Reason for the raised initial assessment (2026-12-22, FEAT feat-4-spike-cmp, Phase 140; values unchanged, under owner review): with sharded JSONL a shard file holds many entities, about 1 500 at 12 million entities (12 000 000 / 8 192 shard files). Hand edits and git merges therefore touch files that are shared with other entities far more often than with one file per entity, which raises the probability from 2 to 3. One bad merge (for example conflict markers left in the files) can make many shards read-only at once: the failure stays isolated per line and per shard, but it is wide.

Residual assessment corrected on 2026-12-22 (FEAT feat-4-spike-cmp, Phase 140, owner decision): from Probability 1, Impact 2 to Probability 2, Impact 2. The mitigations (per-line isolation, read-only shards, no lost updates, debounce) make the damage smaller and isolated, but they do not make bad merges or faulty hand edits less frequent; only the debounce and the lost-update check remove some causes, so the probability drops from 3 to 2, not to 1.

Update on 2026-12-24 (FEAT feat-22-spec-followup, Task 168.170; owner decision on the cross-shard re-validation, REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6): cause, consequence and mitigation now cover that one out-of-band node deletion or breakage can make the edge shards of that node read-only, in shards nobody touched, and that restoring the node line releases them. Assessment values unchanged (initial Probability 3, Impact 3; residual Probability 2, Impact 2), proposed for owner review: the wider read-only area is a safe failure (no data is lost or silently dropped, reads continue), and the re-validation makes the dangling edges visible at once instead of at the next reload of their shards.

Update on 2026-12-24, later the same day (FEAT feat-22-spec-followup, Task 169.150; owner decision option B): the cross-shard locking described in the update above is replaced by dangling edges (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6): an out-of-band node change no longer makes other shards read-only; only local failures of a line do (REQ d20e1a61-7dad-4978-812b-53f35287acf4). Cause and Trigger now also name a hand edit of a node's type (third review D2). Assessment values unchanged (initial Probability 3, Impact 3; residual Probability 2, Impact 2); the narrower read-only area could justify a lower residual impact, which is left for the owner review. Owner decision of 2026-12-25 (FEAT feat-22-spec-followup): the residual assessment stays at Probability 2, Impact 2.

Wording of 2026-12-31 (FEAT feat-48-node-edge-spec (Task 140.100)): "dangling status" became "dangling state"; derived states are named, never called "status" (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 1.0090 (v)).
