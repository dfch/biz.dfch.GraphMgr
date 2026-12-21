---
classification: null
created: '2026-12-21T15:50:21.939+01:00'
id: 31526585-df4d-4fd1-b44c-ee0ba972466f
status: draft
type: req
updated: '2026-12-21T15:51:04.929+01:00'
version: 1.0.0
---

# Supported Platforms: Linux

GraphMgr shall run on Linux on x86_64 and aarch64.

## Description

These are the platforms that the perf spike measured: x86_64 on the host runs `nxt`, `nxt-w8`, `jsys0` and `jsys1`, and aarch64 on `dgx2`, all on local ext4 (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 5.5). The implementation is C# / .NET 10 (DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff). Windows and macOS are a separate, lower-priority requirement (REQ 9e7296c6-675f-4448-8430-00ca4b0a18a6).

## Characteristics

1. Compatibility
2. Flexibility

## Level

SRS

## Priority

10

## Tags

- platform
- linux

## Source

FEAT feat-4-spike-cmp, REQ walkthrough with the owner on 2026-12-21

## Related Artifacts

### Requirements

- REQ 9e7296c6-675f-4448-8430-00ca4b0a18a6: Supported Platforms: Windows and macOS

### Decisions

- DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff: Implementation Language: C# / .NET 10
- DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line

### Risks

- RSK 861a5931-fe72-4075-b9fd-372910de624e: Watch-Descriptor Exhaustion or Missed Events on Linux and Network Filesystems

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): created. Reason: the supported platforms were not stated; owner decision K2: Linux (measured) and Windows and macOS (not measured) are two requirements, both with "shall". Deciding DEC: DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff.
