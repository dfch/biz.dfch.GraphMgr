---
classification: null
created: '2026-12-21T15:49:48.125+01:00'
id: 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c
status: draft
type: req
updated: '2026-12-21T15:49:58.301+01:00'
version: 1.0.0
---

# Validation Policy

GraphMgr shall offer a setting with two validation policies: validate all entities before reporting ready (the default), or validate written and reloaded entities immediately and all other entities in the background after ready.

## Description

These are the policies P-a (the default) and P-c of DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9. With P-a, start-up with validation (M1b `cs par jsonschema-net`, warm) at s12m costs a worst value / limit per host run of 0.37 (`nxt`) to 0.90 (`jsys1`) of the T1 limit of 60 s (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 5.5). With P-c GraphMgr reaches ready as fast as without validation and serves entities before they are validated; an entity that fails the background validation is excluded from the in-memory graph after ready and its shard becomes read-only (REQ d20e1a61-7dad-4978-812b-53f35287acf4). The start-up sequence is in REQ 06f32855-c050-4fcd-8538-a3550ccff070.

## Characteristics

1. Reliability
2. Performance Efficiency

## Level

SRS

## Priority

20

## Tags

- validation
- cold-start

## Source

FEAT feat-4-spike-cmp, REQ walkthrough with the owner on 2026-12-21

## Related Artifacts

### Requirements

- REQ 06f32855-c050-4fcd-8538-a3550ccff070: Full Rebuild of Derived State on Process Start
- REQ d20e1a61-7dad-4978-812b-53f35287acf4: Per-Line Parse and Validation Failure Isolation
- REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity

### Decisions

- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start
- DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line

### Risks

- RSK 8401d706-a3dd-4205-9675-f73daec6d144: Cold-Start Degradation from Full Rebuild and Full Re-Embedding

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): created. Reason: the validation policy was part of the start-up requirement; it is a requirement of its own so that REQ 06f32855-c050-4fcd-8538-a3550ccff070 states only the rebuild. Deciding DEC: DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9.
