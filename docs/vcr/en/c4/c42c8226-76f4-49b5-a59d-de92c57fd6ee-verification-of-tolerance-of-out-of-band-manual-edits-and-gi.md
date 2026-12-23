---
classification: null
created: '2026-12-22T19:09:39.113+01:00'
id: c42c8226-76f4-49b5-a59d-de92c57fd6ee
status: draft
type: vcr
updated: '2026-12-23T13:25:19.613+01:00'
version: 1.0.0
---

# Verification of Tolerance of Out-of-Band Manual Edits and Git Operations

## Verifies

REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132: Tolerance of Out-of-Band Manual Edits and Git Operations

This record defines how it is verified that GraphMgr tolerates direct manual edits and independent git operations (commit, pull, merge, rebase, and checkout) made outside the API on its data directory: GraphMgr keeps running, absorbs the resulting state of the files, isolates invalid lines, loses no change made outside the API by its own later writes, and never runs git itself.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): Manual edits are absorbed

Edits of shard files with a text editor, both written in place and saved through a temporary file and a rename, are absorbed while GraphMgr runs: GraphMgr keeps running and serves the edited state.

#### Test Steps

1. Start GraphMgr with throttle interval T on a populated data directory.
2. Change one line of a shard in place; add a line to a second shard by writing a temporary file and renaming it over the shard (editor save pattern); delete a line in a third shard.
3. After T plus the reload time of the shards (REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7), assert that all three changes are served and that GraphMgr reports no error other than for invalid lines.

### AC-002 (Test): `git commit` and `git checkout` in the data directory are absorbed

Committing in the data directory changes nothing that GraphMgr serves; checking out another branch or commit is absorbed and the served state equals the checked-out files.

#### Test Steps

1. Put the data directory under git, commit, and start GraphMgr.
2. Make 100 writes through the core library; run `git add -A` and `git commit`; assert that the served state is unchanged and GraphMgr keeps running.
3. Create a branch with changes to 50 shards in a second clone, fetch it, and run `git checkout` of that branch in the data directory.
4. After T plus the reload time, assert that the served state equals the files of the branch; check out the first branch again and assert the same.

### AC-003 (Test): `git pull` and `git merge` are absorbed

A fast-forward `git pull` and a non-conflicting `git merge` that add, change and delete entities in many shards are absorbed; the served state equals the files after the operation.

#### Test Steps

1. From a second clone, push a commit that adds 1 000 entities, changes 100 and deletes 100, spread over many shards.
2. Run `git pull` in the data directory while GraphMgr runs; after T plus the reload time, assert that the served state equals the working tree.
3. Make a non-conflicting local commit and a remote commit to other shards; run `git merge` of the remote branch; assert the same.

### AC-004 (Test): `git rebase` is absorbed

A rebase that rewrites the working tree several times in quick succession is absorbed; the served state equals the final working tree.

#### Test Steps

1. Create three local commits on top of an older base and five remote commits that touch other shards.
2. Run `git rebase` onto the remote branch while GraphMgr runs.
3. After T plus the reload time, assert that the served state equals the working tree after the rebase.

### AC-005 (Test): A merge conflict is isolated per line and resolved by the user

A merge that leaves conflict markers in a shard makes those lines invalid and the shard read-only; GraphMgr keeps running and serves every other line; after the user resolves the conflict, the shard is served again and writable.

#### Test Steps

1. Change the same entity locally and remotely and commit both; run `git merge` so that it stops with a conflict in that shard.
2. Assert that the lines with conflict markers and the conflicting versions are reported as invalid lines (REQ d20e1a61-7dad-4978-812b-53f35287acf4), that a write to that shard is rejected, and that all other entities of that shard and of all other shards are served.
3. Resolve the conflict by hand, run `git add` and `git commit`; after T plus the reload time, assert that the resolved entity is served and that a write to that shard is accepted.

### AC-006 (Test): A write after an out-of-band change keeps that change

An API write to a shard that was changed outside the API (by an edit or by a git operation) and not yet reloaded keeps the out-of-band change.

#### Test Steps

1. Start GraphMgr with a long throttle interval (60 s) and the watcher disabled through its test switch.
2. Run `git pull` that changes entity a in shard S, then immediately update entity b of S through the core library.
3. Assert that S holds both the pulled change of a and the update of b (REQ 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a; VCR 3bd30136-6ed6-4fee-b2bf-bc55073ef491).

### AC-007 (Test): GraphMgr runs no git and makes no commits

GraphMgr works without a `git` executable and does not create commits, stage files or change the `.git` directory.

#### Test Steps

1. Put the data directory under git and commit; record `git rev-parse HEAD`, `git status --porcelain` and a hash of the `.git` directory.
2. Start GraphMgr with no `git` executable on its `PATH` and make 100 writes through the core library.
3. Assert that all writes succeed, that `HEAD` is unchanged, that the 100 changes appear as unstaged changes only, and that the `.git` directory is unchanged.

## More Information

Deciding DECs: DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f (the user commits at stable states; GraphMgr runs no git; git is optional) and DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 (filesystem-level change detection with failure isolation per line). Related REQs: REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37 (operation without git; VCR f0ca818c-8881-4636-9e29-53ee746bc75b), REQ 96bbe6fb-e360-4a74-8dc4-2561aa2cd6c5 (git-independent change detection; VCR 60a5c7e2-fda7-420a-a732-3a3ad6037845), REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7 (detection and reload bound; VCR 7f0c025c-4469-4f99-a310-861fd3239789), REQ fd11706d-0152-4319-aa9c-d9bb6935abed (two watches and the throttled sweep; bulk changes such as a `git pull` are absorbed by one sweep; VCR 494aee61-dcb2-4574-adfe-1d1b6cc2210a), REQ d20e1a61-7dad-4978-812b-53f35287acf4 (invalid lines; VCR 414c04ff-838f-4680-9a34-2192f8d545ec), REQ 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a.

The statement names commit, pull, merge, rebase and checkout (checkout added by owner decision of 2026-12-22); AC-002 verifies checkout. Reference figures, information only (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 5.4 and 6.6; `spike/perf/README.md` section 14 at tag `spike-perf-results`): the user's own `git status` and `git add -A` plus `git commit` after 100 changes were judged against T7 in the spike; T7 measures git, not GraphMgr, and is no acceptance limit here.

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-22 20:54:03.814+01:00 - Checkout in the statement (FEAT feat-4-spike-cmp, Task 135.130)

REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132 now names checkout in its statement (owner decision of 2026-12-22), so AC-002 matches the statement. No criterion changed; the note in `## More Information` is updated.

### 2026-12-22 19:07:01.834+01:00 - Created

Created for REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132 by owner decision of 2026-12-22: every non-superseded REQ gets a VCR (FEAT feat-4-spike-cmp, Task 135.120 follow-up).
