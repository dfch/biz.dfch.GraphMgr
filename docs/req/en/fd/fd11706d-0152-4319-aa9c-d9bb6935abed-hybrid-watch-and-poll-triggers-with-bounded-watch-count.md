---
classification: null
created: '2026-10-13T04:13:54.698+02:00'
id: fd11706d-0152-4319-aa9c-d9bb6935abed
status: draft
type: req
updated: '2026-12-23T13:26:35.046+01:00'
version: 1.0.0
---

# Change Detection through Two Directory Watches and a Throttled Sweep

GraphMgr shall detect changes to data files through two non-recursive OS-level watches, one on the node directory and one on the edge directory, together with a stat sweep over all shard files at a configured interval as the authoritative fallback; GraphMgr shall run a full sweep when the watcher reports an overflow or an error, and shall not treat its own writes as external changes.

## Description

This is option B of DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5. With sharded JSONL (REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53) the shard files lie in two flat directories, so two watches are enough, whatever the number of entities. Watch events are debounced by about 100 to 300 ms to absorb editor save-as-rename patterns (carried forward, not measured). For bulk changes, such as a `git pull`, GraphMgr runs one sweep instead of many single reloads. One sweep over the 8 192 shard files costs about 2.5 to 5.9 ms at shard width 3 (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 5.5), which is why it runs at a configured interval and not before every read. Own writes are recognised, for example, by the recorded stat values of the written shard (to be verified at implementation). On network filesystems, where watch events are not reliable, the sweep alone detects changes (not measured).

## Characteristics

1. Performance Efficiency
2. Reliability
3. Compatibility

## Level

SRS

## Priority

20

## Tags

- change-detection
- linux
- scale

## Source

First design discussion 2026-10-10/11 (`docs/history/first-conversation.md` sections 4.3, 5.3, and 5.5); rewritten in the REQ walkthrough with the owner on 2026-12-21 (FEAT feat-4-spike-cmp).

## Related Artifacts

### Requirements

- REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7: Detection of Out-of-Band Changes Including Uncommitted Edits
- REQ 96bbe6fb-e360-4a74-8dc4-2561aa2cd6c5: Git-Independent Change-Detection Basis
- REQ 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a: No Lost Updates on Shard Rewrite
- REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53: Sharded JSONL Storage Layout

### Decisions

- DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line
- DEC 0256d6fe-e130-4d77-a48c-2201ef13b856: Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards

### Risks

- RSK 861a5931-fe72-4075-b9fd-372910de624e: Missed Watch Events on Network Filesystems and Watcher Overflow

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): rewritten; title changed from "Hybrid Watch and Poll Triggers with Bounded Watch Count". Reason: with sharded JSONL two non-recursive watches replace the shard-directory watches, and the throttled stat sweep replaces the periodic full-tree poll (DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5). The links to DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 and DEC 0256d6fe-e130-4d77-a48c-2201ef13b856 replace the links to the superseded DEC 3cccd4cb-f488-4a6f-8005-f38d2b5e92ef and DEC a6235507-22fa-4aed-a45e-d9707c0f13bd. Deciding DEC: DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5.
