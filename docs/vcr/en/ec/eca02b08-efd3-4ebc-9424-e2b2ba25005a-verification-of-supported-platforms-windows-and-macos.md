---
classification: null
created: '2026-12-22T18:49:11.554+01:00'
id: eca02b08-efd3-4ebc-9424-e2b2ba25005a
status: draft
type: vcr
updated: '2026-12-22T18:49:11.554+01:00'
version: 1.0.0
---

# Verification of Supported Platforms: Windows and macOS

## Verifies

REQ 9e7296c6-675f-4448-8430-00ca4b0a18a6: Supported Platforms: Windows and macOS

This record defines how it is verified that GraphMgr runs on Windows and on macOS, including on the case-insensitive filesystems that are the default there.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): The automated test suite passes on Windows and on macOS

The full automated test suite of GraphMgr passes on Windows (NTFS) and on macOS (APFS, case-insensitive, the default).

#### Test Steps

1. Run the test suite on a Windows host with the data directory on NTFS and on a macOS host with the data directory on a case-insensitive APFS volume.
2. Assert that all tests pass on both.

### AC-002 (Test): Shard file names and ids are lowercase on a case-insensitive filesystem

On a case-insensitive filesystem, every shard file that GraphMgr creates has a lowercase name, and entities whose ids share a prefix land in the same shard file.

#### Test Steps

1. On each platform, create 1 000 nodes and 3 000 edges through the core library.
2. Assert that every file name under `nodes/` and `edges/` is lowercase and that the number of shard files equals the number of distinct id prefixes.

### AC-003 (Test): Out-of-band changes are detected on Windows and on macOS

A change to a shard made outside the API is served at the latest within the configured throttle interval, with the watcher and with the watcher disabled (REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7).

#### Test Steps

1. On each platform, run AC-001 and AC-004 of VCR 7f0c025c-4469-4f99-a310-861fd3239789.
2. Assert that both pass.

## More Information

Deciding DEC: DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff (C# / .NET 10). The perf spike did not measure Windows or macOS, so no spike threshold is used here; the watcher behaviour on these platforms was not measured (DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5). The REQ names no versions and no CPU architectures; this record assumes a current Windows version on x86_64 and a current macOS version on arm64 until the owner states otherwise. Related REQs: REQ 31526585-df4d-4fd1-b44c-ee0ba972466f, REQ 2026f706-e8cd-42c7-be67-db7746c16374 (lowercase ids), REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53 (shard file names).

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-22 18:46:47.679+01:00 - Created

Created for the new REQ 9e7296c6-675f-4448-8430-00ca4b0a18a6 from the REQ walkthrough of 2026-12-21 (FEAT feat-4-spike-cmp, Task 135.120).
