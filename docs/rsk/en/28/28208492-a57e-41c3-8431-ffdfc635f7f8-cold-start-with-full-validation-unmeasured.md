---
classification: null
created: '2026-12-22T20:53:56.214+01:00'
id: 28208492-a57e-41c3-8431-ffdfc635f7f8
status: open
type: rsk
updated: '2026-12-22T20:53:56.214+01:00'
version: 1.0.0
---

# Cold Start with Full Validation Unmeasured

## Cause

Under the default validation policy P-a (REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c) all entities are validated before GraphMgr is ready. The perf spike measured P-a only with a warm page cache (M1b `cs par jsonschema-net`, warm): at s12m (12 million entities) the start took 18.41 to 53.89 s, already 0.90 of the T1 limit of 60 s on `jsys1` (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 5.5). A cold page cache adds the read time of the shard files, so a cold start with P-a could exceed T1.

## Trigger

A cold start (for example after a host reboot) with validation policy P-a, a large store and a slow host such as `jsys1`.

## Consequence

GraphMgr is not ready within 60 s (T1) and does not serve queries until the validation is complete.

## Scope

- Start-up (validation before ready)
- Operations (restarts, deploys, uptime)

## Initial Assessment

### Probability 3

### Impact 2

## Strategy

reduce

## Mitigation

Measure a cold start with P-a at the start of the implementation. On slow hosts switch to the validation policy P-c, which reaches ready as without validation and validates in the background; the setting exists (REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c). Without validation the cold start at s12m with the parallel loader `cs par` takes about 8 to 25 s, 0.13 to 0.41 of T1 (DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9, comparison 5.5).

## Residual Assessment

### Probability 1

### Impact 2

## Owner

Development lead (to be assigned).

## Tags

- performance
- cold-start
- validation
- scale

## Source

FEAT feat-4-spike-cmp, RSK walkthrough with the owner on 2026-12-22

## More Information

Related artifacts:

- REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c: Validation Policy
- REQ 06f32855-c050-4fcd-8538-a3550ccff070: Full Rebuild of Derived State on Process Start
- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start
- VCR 609d6537-a534-4258-a10f-da203d1e742b: Verification of Validation Policy
- TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d: Perf Spike: Comparison (section 5.5)
