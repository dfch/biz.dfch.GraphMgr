---
classification: null
created: '2026-10-13T04:03:33.268+02:00'
id: 861a5931-fe72-4075-b9fd-372910de624e
status: open
type: rsk
updated: '2026-12-25T00:29:04.676+01:00'
version: 1.0.0
---

# Missed Watch Events on Network Filesystems and Watcher Overflow

## Cause

Change detection uses two non-recursive OS-level watches, one on the node directory and one on the edge directory, plus a throttled stat sweep (REQ fd11706d-0152-4319-aa9c-d9bb6935abed, DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5). The former cause, inotify watch-descriptor exhaustion from one watch per subdirectory, no longer applies: two watches are enough whatever the number of entities. Two causes remain: on network filesystems (NFS, some SMB) native watch events are not delivered or not delivered reliably; and under bulk changes the watcher can overflow (the .NET FileSystemWatcher internal buffer, the inotify event queue) and drop events.

## Trigger

Deployment on a network filesystem where watch events are dropped or never fire, or a bulk change outside the API (for example a `git pull`, merge or checkout that touches many shards) that overflows the watcher.

## Consequence

Real-time detection degrades: changes outside the API reach the in-memory graph only with the next sweep, so reads can be stale for up to the throttle interval plus the time the reload waits for the single write lock plus the reload time.

## Scope

- Change-detection subsystem (watcher and sweep components)

## Initial Assessment

### Probability 2

### Impact 3

## Strategy

reduce

## Mitigation

The throttled stat sweep over all shard files is the authoritative fallback by design; a watcher overflow or error triggers a full sweep (REQ fd11706d-0152-4319-aa9c-d9bb6935abed, DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5). Missed events therefore self-heal within one throttle interval: staleness is bounded by the throttle interval plus the wait for the single write lock plus the reload time (REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7, REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2). One sweep over the 8 192 shard files costs about 2.5 to 5.9 ms at shard width 3 (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 5.5). Network-filesystem behaviour and bulk changes were not measured in the spike (local ext4 only) and are to be confirmed at implementation; document the network-filesystem behaviour in the deployment guide.

## Residual Assessment

### Probability 1

### Impact 2

## Owner

Development lead (to be assigned).

## Tags

- change-detection
- linux
- deployment

## Source

First design discussion, 2026-10-10/11 (`docs/history/first-conversation.md` sections 5.3 and 5.5); reassessed in FEAT feat-4-spike-cmp, RSK walkthrough with the owner on 2026-12-22.

## More Information

See DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line, which replaces the superseded DEC 3cccd4cb-f488-4a6f-8005-f38d2b5e92ef as the basis of this risk. Related requirements:

- REQ fd11706d-0152-4319-aa9c-d9bb6935abed: Change Detection through Two Directory Watches and a Throttled Sweep
- REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7: Detection of Out-of-Band Changes Including Uncommitted Edits

Reassessment on 2026-12-22 (FEAT feat-4-spike-cmp, RSK walkthrough with the owner): retitled from "Watch-Descriptor Exhaustion or Missed Events on Linux and Network Filesystems", because watch exhaustion no longer applies with two non-recursive watches; watcher overflow under bulk changes added; mitigation rewritten for the accepted design. Initial Probability 2, Impact 3, strategy reduce and residual Probability 1, Impact 2 unchanged; status stays open.

Update on 2026-12-25 (FEAT feat-22-spec-followup, Task 161.130): the staleness bound in Consequence and Mitigation now includes the time a reload waits for the single write lock, as in the extended statement of REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7 (reloads are serialized with API writes, REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2). Assessment values unchanged.
