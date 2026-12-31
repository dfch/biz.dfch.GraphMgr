---
classification: null
created: '2026-12-25T00:23:06.964+01:00'
id: 0bdb2cfa-6c79-41e7-988e-c973a2124cc8
status: draft
type: req
updated: '2026-12-31T14:50:54.249+01:00'
version: 1.1.0
---

# Id Allocation

WHEN an entity is created through the API, GraphMgr shall allocate its id itself, ignoring any caller-supplied id, and shall choose an id whose shard is writable after the reload-before-write check of that shard, drawing a new id while the candidate shard is read-only; GraphMgr shall reject the create only if no writable shard of the entity's kind is left.

## Description

The first three characters of the id select the shard file (REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53). A random UUID can fall into a shard that is read-only because it holds invalid lines (REQ d20e1a61-7dad-4978-812b-53f35287acf4); rejecting such a create would make the user fix a shard they did not choose. GraphMgr therefore draws a lowercase canonical random UUID (REQ 2026f706-e8cd-42c7-be67-db7746c16374), checks the candidate shard as for any write, including the reload when the shard changed outside the API (REQ 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a), and draws again while the candidate shard is read-only. At shard width 3 there are 4 096 shards per kind (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856), so a create is rejected only in the extreme case that every shard of that kind is read-only.

Callers cannot choose ids. A caller-supplied id is ignored, as are caller-supplied `created` and `updated` (REQ 2026f706-e8cd-42c7-be67-db7746c16374), so a client can send back an entity it has read. Consequences: a deleted entity cannot be re-created with its old id through the API; an entity deleted outside the API comes back only by restoring its line in the shard file (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6); a type change is a delete plus a create with a new id. The allocation is part of the write and runs under the single write lock (REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2).

## Characteristics

1. Functional Suitability
2. Reliability

## Level

SRS

## Priority

10

## Tags

- data-model
- write-path
- integrity

## Source

Owner decisions of 2026-12-24 (FEAT feat-22-spec-followup: E2 of the second review, G1 and I1 of the third review) and 2026-12-25 (Task 161.100: own REQ, S1 and D2 of the fourth review).

## Related Artifacts

### Requirements

- REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity
- REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53: Sharded JSONL Storage Layout
- REQ d20e1a61-7dad-4978-812b-53f35287acf4: Per-Line Parse and Validation Failure Isolation
- REQ 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a: No Lost Updates on Shard Rewrite
- REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2: Single Writer Lock
- REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6: Dangling Edges

### Decisions

- DEC 0256d6fe-e130-4d77-a48c-2201ef13b856: Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards
- DEC ad34e8d1-ba76-4176-affc-31f843d94961: Write Concurrency: Single Writer

## Notes

- 2026-12-25, owner decision (FEAT feat-22-spec-followup, Task 161.100): created. Reason: the id rule was added to REQ 2026f706 on 2026-12-24 (Tasks 169.120 and 169.130); the fourth review found that statement no longer singular (S1), that the rejection when no shard is left was only in the Description, and that a freshly drawn id could still be rejected by the reload-before-write check (D2). This REQ takes the rule over; REQ 2026f706 keeps the typed entity.
- 2026-12-25 (FEAT feat-22-spec-followup, Task 162.100; fifth review D2): statement limited to creates through the API; entity lines created outside the API carry their own ids and are loaded as written.
- 2026-12-31, FEAT feat-48-node-edge-spec (Task 130.140): Description only: `schema_version` is no longer named among the ignored caller values, because it is no longer a core attribute (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 7.0020; DEC 3b3bb6f1-a637-4ab6-bc65-17518bc39105). The statement is unchanged; VCR 975c2f85-799d-4ddd-bfec-53d2ec2d908d needs no change.
