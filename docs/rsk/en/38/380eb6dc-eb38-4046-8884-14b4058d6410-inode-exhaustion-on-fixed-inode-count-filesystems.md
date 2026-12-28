---
classification: null
created: '2026-10-13T04:03:01.303+02:00'
id: 380eb6dc-eb38-4046-8884-14b4058d6410
status: closed
type: rsk
updated: '2026-12-23T13:26:35.919+01:00'
version: 1.0.0
---

# Inode Exhaustion on Fixed-Inode-Count Filesystems

## Cause

The former storage model, one file per entity plus a folder per node (DEC a6235507-22fa-4aed-a45e-d9707c0f13bd, superseded), produced very large file and directory counts (100k nodes + 1M edges is roughly 1.1 million files plus one directory inode per node). Some filesystems, for example ext4 formatted with a conservative inode ratio, have a fixed total inode count set at format time. That one-file-per-entity layout was the cause of this risk; it is replaced by the sharded JSONL layout (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856, REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53).

## Trigger

With the former layout: the working tree grows until the filesystem's inode table is exhausted while free blocks remain (disk usage shows free space, inode usage is 100%). With the sharded JSONL layout the inode count no longer grows with the store size.

## Consequence

New entities cannot be created. API writes and manual file creation fail until the filesystem is re-provisioned or the data is migrated to another filesystem.

## Scope

- Storage layer
- Deployment environment (filesystem choice and provisioning)

## Initial Assessment

### Probability 3

### Impact 3

## Strategy

avoid

## Mitigation

The cause is removed by the sharded JSONL layout (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856, REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53): each entity is one line in a shard file `nodes/<prefix>.jsonl` or `edges/<prefix>.jsonl`, where `<prefix>` is the first 3 characters of the id. The data directory holds at most 8 192 shard files (4 096 per kind) plus the 2 directories `nodes/` and `edges/`, regardless of the store size; a shard rewrite adds one temporary file for a short time. This inode count is negligible on every filesystem, so the risk is avoided and closed.

## Residual Assessment

### Probability 1

### Impact 1

## Owner

Deployment/operations lead (to be assigned).

## Tags

- storage
- deployment
- scale

## Source

First design discussion, 2026-10-10/11 (`docs/history/first-conversation.md` section 5.6); reassessed and closed in FEAT feat-4-spike-cmp, RSK walkthrough with the owner on 2026-12-22.

## More Information

See DEC 0256d6fe-e130-4d77-a48c-2201ef13b856: Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards, which replaces the superseded DEC a6235507-22fa-4aed-a45e-d9707c0f13bd (Storage Layout: One File per Entity, 256 Id-Prefix Shards) as the basis of this risk, and REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53: Sharded JSONL Storage Layout. Inode counts were not measured in the perf spike (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856); they follow from the layout.

Loose objects in `.git` from frequent user commits without `git gc` can also consume many inodes. That is the user's git repository, outside GraphMgr: GraphMgr runs no git (DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f), so it is not part of this risk.

Raw disk-space inflation from block-size rounding under the former layout (roughly 4.3 GB allocated for 100k nodes + 1M edges at 4 KB blocks) was assessed as a non-issue.

Status history: open until 2026-12-22; on 2026-12-22 (FEAT feat-4-spike-cmp, RSK walkthrough with the owner) set to mitigating and then to closed along the status state machine (open, mitigating, closed), because the accepted layout removes the cause; strategy changed from reduce to avoid, residual assessment from Probability 2, Impact 2 to Probability 1, Impact 1.
