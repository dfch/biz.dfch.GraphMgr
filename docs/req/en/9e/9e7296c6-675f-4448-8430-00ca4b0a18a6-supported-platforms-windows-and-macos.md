---
classification: null
created: '2026-12-21T15:50:44.394+01:00'
id: 9e7296c6-675f-4448-8430-00ca4b0a18a6
status: draft
type: req
updated: '2026-12-21T15:50:44.394+01:00'
version: 1.0.0
---

# Supported Platforms: Windows and macOS

GraphMgr shall run on Windows and macOS.

## Description

The perf spike did not measure Windows or macOS; the figures of the spike hold for Linux only (REQ 31526585-df4d-4fd1-b44c-ee0ba972466f). The filesystems of Windows and macOS can be case-insensitive; this is why entity ids are lowercase (REQ 2026f706-e8cd-42c7-be67-db7746c16374), so that the shard file names (REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53) do not depend on the case of the id. The behaviour of the filesystem watcher on these platforms was not measured (DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5).

## Characteristics

1. Compatibility
2. Flexibility

## Level

SRS

## Priority

30

## Tags

- platform
- windows
- macos

## Source

FEAT feat-4-spike-cmp, REQ walkthrough with the owner on 2026-12-21

## Related Artifacts

### Requirements

- REQ 31526585-df4d-4fd1-b44c-ee0ba972466f: Supported Platforms: Linux
- REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity
- REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53: Sharded JSONL Storage Layout

### Decisions

- DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff: Implementation Language: C# / .NET 10
- DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): created. Reason: owner decision K2: the platforms are split into Linux (measured) and Windows and macOS (not measured, lower priority), both with "shall". Deciding DEC: DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff.
