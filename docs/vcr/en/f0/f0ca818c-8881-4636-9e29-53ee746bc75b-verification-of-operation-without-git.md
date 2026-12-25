---
classification: null
created: '2026-12-22T18:49:11.279+01:00'
id: f0ca818c-8881-4636-9e29-53ee746bc75b
status: draft
type: vcr
updated: '2026-12-23T13:25:19.810+01:00'
version: 1.0.0
---

# Verification of Operation Without Git

## Verifies

REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37: Operation Without Git

This record defines how it is verified that GraphMgr operates on a data directory that is not a git working tree, runs no git command, and leaves version control of the data directory to the user.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): GraphMgr operates fully on a data directory that is not a git working tree

On a data directory with no `.git` in it or in any parent directory, start, writes, cascade delete, change detection and queries work, and GraphMgr creates no `.git`.

#### Test Steps

1. Create a data directory under a temporary path that is not inside any git working tree; unset `GIT_DIR` and `GIT_WORK_TREE`.
2. Start GraphMgr; create, update and delete nodes and edges; change a shard outside the API; run a traversal.
3. Assert that every step succeeds and that no `.git` exists in the data directory or its parents afterwards.

### AC-002 (Test): GraphMgr runs no git command

During a full run of the automated test suite, no `git` process is started by GraphMgr; with `git` absent from `PATH`, all functions still work.

#### Test Steps

1. Put a `git` wrapper first in `PATH` that logs every call and exits with an error; run the test suite, including AC-001.
2. Assert that the log is empty.
3. Remove `git` from `PATH` and repeat AC-001; assert that it passes.

### AC-003 (Test): GraphMgr does not change the git state of a data directory under git

When the data directory is a git working tree, GraphMgr's writes change only shard files; HEAD, the index, the refs and the rest of `.git` stay unchanged, and no commit is created.

#### Test Steps

1. Put the data directory under git and commit; record a checksum of every file under `.git` and the output of `git rev-parse HEAD`.
2. Start GraphMgr and make 100 API writes; stop GraphMgr.
3. Assert that every file under `.git` and HEAD are unchanged, and that `git status --porcelain` lists only shard files.

### AC-004 (Inspection): The code has no git dependency and writes no git files

Inspection confirms that no GraphMgr component references a git library (for example LibGit2Sharp), starts a `git` process, reads `.git` content, or writes `.gitattributes` or `.gitignore`.

## More Information

Deciding DEC: DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f (the user commits at stable states; GraphMgr does not commit). Related: DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 (change detection without git state); REQ 96bbe6fb-e360-4a74-8dc4-2561aa2cd6c5, REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132, REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86 (deterministic shard files; the `.gitattributes` entry is documented only). This record replaces the verification scope of the superseded REQ d851888c-2f99-4f84-b0b9-f9de01b55c9b, which had no VCR.

Information for users of git, not an acceptance criterion (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 5.4, inferred): at s12m a stable state of about 5 300 to 20 600 changes reaches a T7 time (`spike/perf/README.md` section 14 at tag `spike-perf-results`: `git status` 5 s, `git add -A` plus `git commit` 30 s).

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-22 18:46:47.679+01:00 - Created

Created for the new REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37 from the REQ walkthrough of 2026-12-21 (FEAT feat-4-spike-cmp, Task 135.120).
