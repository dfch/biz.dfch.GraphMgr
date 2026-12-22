---
classification: null
created: '2026-12-22T20:53:56.065+01:00'
id: 9702282a-a372-4e75-bf76-cdc774f4604e
status: accepted
type: rsk
updated: '2026-12-22T20:54:02.161+01:00'
version: 1.0.0
---

# Write Latency Tail on Virtualised Hosts

## Cause

The perf spike found an unexplained write p99 tail (unexplained finding U1, TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 6.0). At shard width 3 a single write fails the T3 limit of 50 ms only on the virtual machine `jsys1` at s12m (12 million entities), in 2 of 3 cells, up to 1.26 of the limit (comparison 6.3). The cause is not known; the hypotheses named in the comparison are dirty-page writeback throttling without fsync, GC pauses or allocator and page-fault behaviour while serializing multi-MB shards, and serializer warm-up. VCR 36719e74-8826-423c-9fb8-eb6500ed3188 (AC-005) records this as a known failure.

## Trigger

GraphMgr runs on a virtual machine that shows this behaviour, with a large store (about 12 million entities).

## Consequence

Occasional single writes take around 60 ms at p99 instead of at most 50 ms (T3) at s12m. The typical write is not affected (C# edge write p50 at s12m 0.627 to 1.20 ms, comparison 6.3).

## Scope

- Write path (single write, shard rewrite)
- Deployment environment (virtualised hosts)

## Initial Assessment

### Probability 3

### Impact 2

## Strategy

accept

## Mitigation

None that lowers the probability or the impact today; the owner accepted the risk on 2026-12-22. Possible later work, not committed: the diagnostic follow-up named in the comparison (section 6.0), an M3 rerun with the fsync series first and with dirty-page counters recorded; and monitoring of the write p99 in operation. If a cause is found, the strategy can change to reduce.

## Residual Assessment

### Probability 3

### Impact 2

## Owner

Development lead (to be assigned).

## Tags

- performance
- write-path
- virtualisation
- scale

## Source

FEAT feat-4-spike-cmp, RSK walkthrough with the owner on 2026-12-22

## More Information

Related artifacts:

- REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53: Sharded JSONL Storage Layout
- REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86: Deterministic Plain-Text Storage of All Entities
- DEC 0256d6fe-e130-4d77-a48c-2201ef13b856: Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards
- VCR 36719e74-8826-423c-9fb8-eb6500ed3188: Verification of Sharded JSONL Storage Layout (AC-005, T3; known failure on `jsys1` at s12m)
- TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d: Perf Spike: Comparison (sections 6.0 and 6.3)
