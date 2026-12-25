---
classification: null
created: '2026-12-22T18:49:11.438+01:00'
id: 8d494281-9aaa-40fb-9171-d17b8e85918e
status: draft
type: vcr
updated: '2026-12-23T13:25:18.717+01:00'
version: 1.0.0
---

# Verification of Supported Platforms: Linux

## Verifies

REQ 31526585-df4d-4fd1-b44c-ee0ba972466f: Supported Platforms: Linux

This record defines how it is verified that GraphMgr runs on Linux on x86_64 and on aarch64.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): The automated test suite passes on Linux x86_64 and Linux aarch64

The full automated test suite of GraphMgr, including the change-detection tests with the filesystem watcher, passes on Linux x86_64 and on Linux aarch64, on a local ext4 filesystem.

#### Test Steps

1. Run the test suite on a Linux x86_64 host (for example `nxt`) and on a Linux aarch64 host (for example `dgx2`), each with the data directory on local ext4.
2. Assert that all tests pass on both.

### AC-002 (Demonstration): The published build runs on both architectures

The published GraphMgr build for each architecture starts on the reference data set s1m (synthetic, `spike/perf` at tag `spike-perf-results`), reaches ready, accepts a write, detects an out-of-band change, answers a 2-hop query, and stops cleanly.

#### Test Steps

1. Install the published build for linux-x64 on an x86_64 host and for linux-arm64 on an aarch64 host.
2. On each, start GraphMgr on `s1m-r5-c3`, wait for ready, create a node, change a shard outside the API, run a 2-hop query, and stop GraphMgr.
3. Assert that each step succeeds and that the process exits with code 0.

## More Information

Deciding DEC: DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff (C# / .NET 10). The perf spike measured x86_64 on `nxt`, `nxt-w8`, `jsys0` and `jsys1`, and aarch64 on `dgx2`, all on local ext4 (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 5.5); the performance thresholds are verified in the records of the REQs that have them (REQ 06f32855-c050-4fcd-8538-a3550ccff070, REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c, REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53, REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa). Watcher behaviour: DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5, RSK 861a5931-fe72-4075-b9fd-372910de624e. Windows and macOS: REQ 9e7296c6-675f-4448-8430-00ca4b0a18a6.

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-22 18:46:47.679+01:00 - Created

Created for the new REQ 31526585-df4d-4fd1-b44c-ee0ba972466f from the REQ walkthrough of 2026-12-21 (FEAT feat-4-spike-cmp, Task 135.120).
