---
classification: null
created: '2026-12-22T18:49:11.554+01:00'
id: eca02b08-efd3-4ebc-9424-e2b2ba25005a
status: draft
type: vcr
updated: '2026-12-22T19:05:53.175+01:00'
version: 1.0.0
---

# Verification of Supported Platforms: Windows and macOS

## Verifies

REQ 9e7296c6-675f-4448-8430-00ca4b0a18a6: Supported Platforms: Windows and macOS

This record defines how it is verified that GraphMgr runs on Windows 11 and Windows Server 2022 or later on x86_64, and on macOS 14 or later on arm64, including on the case-insensitive filesystems that are the default there.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): The automated test suite passes on each named platform

The full automated test suite of GraphMgr passes on Windows 11 (x86_64) and Windows Server 2022 (x86_64) with the data directory on NTFS, and on macOS 14 (arm64) with the data directory on APFS (case-insensitive, the default). These are the oldest named versions; the test is repeated on the newest released version of each platform at the time of the test.

#### Test Steps

1. Run the test suite on Windows 11 x86_64, Windows Server 2022 x86_64 and macOS 14 arm64, and on the newest released Windows client, Windows Server and macOS versions on the same architectures.
2. Assert that all tests pass on each.

### AC-002 (Test): Shard file names and ids are lowercase on a case-insensitive filesystem

On a case-insensitive filesystem, every shard file that GraphMgr creates has a lowercase name, and entities whose ids share a prefix land in the same shard file.

#### Test Steps

1. On each platform of AC-001, create 1 000 nodes and 3 000 edges through the core library.
2. Assert that every file name under `nodes/` and `edges/` is lowercase and that the number of shard files equals the number of distinct id prefixes.

### AC-003 (Test): Out-of-band changes are detected on Windows and on macOS

A change to a shard made outside the API is served at the latest within the configured throttle interval, with the watcher and with the watcher disabled (REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7).

#### Test Steps

1. On each platform of AC-001, run AC-001 and AC-004 of VCR 7f0c025c-4469-4f99-a310-861fd3239789.
2. Assert that both pass.

### AC-004 (Inspection): The release builds target the named architectures

Inspection of the build configuration and of the published artifacts confirms that GraphMgr is built and released for Windows on x86_64 (`win-x64`) and for macOS on arm64 (`osx-arm64`), and that the minimum operating-system versions declared for them are Windows 11 / Windows Server 2022 and macOS 14.

## More Information

Deciding DEC: DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff (C# / .NET 10). The perf spike did not measure Windows or macOS, so no spike threshold is used here; the watcher behaviour on these platforms was not measured (DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5). The REQ names the versions and architectures (owner decision of 2026-12-22): Windows 11 and Windows Server 2022 or later on x86_64, macOS 14 or later on arm64; Windows on arm64 and macOS on x86_64 are not required. "Or later" is verified on the oldest named version and the newest released version at the time of the test (AC-001). Related REQs: REQ 31526585-df4d-4fd1-b44c-ee0ba972466f, REQ 2026f706-e8cd-42c7-be67-db7746c16374 (lowercase ids), REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53 (shard file names).

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-22 19:04:14.992+01:00 - Platforms named (FEAT feat-4-spike-cmp, Task 135.120 follow-up)

Updated for the changed statement of REQ 9e7296c6-675f-4448-8430-00ca4b0a18a6 (owner decision of 2026-12-22): Windows 11 and Windows Server 2022 or later on x86_64, macOS 14 or later on arm64. The assumption of "a current version" is replaced by the named platforms; AC-001 runs on the oldest named and the newest released version of each; AC-002 and AC-003 run on each platform of AC-001; new AC-004 (Inspection) checks the build targets and declared minimum versions.

### 2026-12-22 18:46:47.679+01:00 - Created

Created for the new REQ 9e7296c6-675f-4448-8430-00ca4b0a18a6 from the REQ walkthrough of 2026-12-21 (FEAT feat-4-spike-cmp, Task 135.120).
