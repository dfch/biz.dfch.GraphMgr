---
classification: null
created: '2026-12-21T15:50:44.616+01:00'
id: 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a
status: draft
type: req
updated: '2026-12-21T15:50:44.616+01:00'
version: 1.0.0
---

# No Lost Updates on Shard Rewrite

IF a shard file changed outside the API since GraphMgr last read it, THEN GraphMgr shall reload that shard before applying an API write to it.

## Description

An API write rewrites the whole shard (REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53). If a change made outside the API is not yet detected (the watcher event is still pending or lost; REQ fd11706d-0152-4319-aa9c-d9bb6935abed), a rewrite from the in-memory state would overwrite it. GraphMgr therefore compares the shard's current stat values with the values recorded in the change-detection manifest before each write: one stat per write (DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5). A write that the reload makes invalid (for example, its entity was deleted outside the API, or the shard now contains invalid lines and is read-only; REQ d20e1a61-7dad-4978-812b-53f35287acf4) is rejected. API writes among themselves are serialized by the single write lock (REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2).

## Characteristics

1. Reliability

## Level

SRS

## Priority

10

## Tags

- change-detection
- write-path
- integrity

## Source

FEAT feat-4-spike-cmp, REQ walkthrough with the owner on 2026-12-21

## Related Artifacts

### Requirements

- REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53: Sharded JSONL Storage Layout
- REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7: Detection of Out-of-Band Changes Including Uncommitted Edits
- REQ fd11706d-0152-4319-aa9c-d9bb6935abed: Change Detection through Two Directory Watches and a Throttled Sweep
- REQ d20e1a61-7dad-4978-812b-53f35287acf4: Per-Line Parse and Validation Failure Isolation
- REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2: Single Writer Lock

### Decisions

- DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line
- DEC 0256d6fe-e130-4d77-a48c-2201ef13b856: Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards
- DEC ad34e8d1-ba76-4176-affc-31f843d94961: Write Concurrency: Single Writer

### Goals

- GOL 0503a9d2-0a80-4369-a295-ed978e3e4bef: Detect and Absorb Changes Made Outside the API

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): created. Reason: with one shard per many entities, an API write could overwrite an undetected change made outside the API. Deciding DECs: DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 and DEC 0256d6fe-e130-4d77-a48c-2201ef13b856.
