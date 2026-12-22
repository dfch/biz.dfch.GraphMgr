---
classification: null
created: '2026-12-22T18:50:18.266+01:00'
id: d4639566-8f57-4722-bfbc-7a59d010a9e2
status: draft
type: vcr
updated: '2026-12-22T18:50:18.266+01:00'
version: 1.0.0
---

# Verification of Attachments by URI

## Verifies

REQ 48bb3b36-18a3-44b9-808d-057d9da561e6: Attachments by URI

This record defines how attachments by URI are verified: a node references attachments by absolute URIs in its optional `attachments` core attribute, each URI is resolved by the storage provider registered for its scheme, and attachment content is neither stored in shard files nor parsed into the in-memory graph or the query index.

## Coverage

partial

## Acceptance Criteria

### AC-001 (Test): A node holds a list of absolute URIs in `attachments`

A node can be created and updated with an `attachments` list of absolute URIs, and without the attribute; a relative URI is rejected.

#### Test Steps

1. Create a node without `attachments` and a node with two absolute URIs of different schemes; assert that both are accepted and that the shard line of the second holds exactly the two URIs.
2. Update the second node to a list of one URI; assert that the shard line holds that list.
3. Attempt to create a node with the relative URI `docs/a.pdf`; assert rejection and that no shard file changed.

### AC-002 (Test): A URI is resolved by the storage provider registered for its scheme

When attachment content is requested through the core library, GraphMgr passes the URI to the provider registered for its scheme and returns that provider's result; no other provider is called.

#### Test Steps

1. Register two test providers for the schemes `testa` and `testb` that count their calls and return fixed content.
2. Create a node with one `testa:` URI and one `testb:` URI.
3. Request the content of each attachment; assert that each provider was called once with its own URI and that the returned content equals the provider's.

### AC-003 (Test): Attachment content is not stored in shard files

The shard files hold only the URIs, never attachment content.

#### Test Steps

1. Let the test provider of AC-002 return content that contains a unique marker string.
2. Create nodes with attachments, request their content, update and delete other entities in the same shards.
3. Assert that no file under `nodes/` or `edges/` contains the marker string.

### AC-004 (Test): Attachment content is not parsed into the in-memory graph or the query index

Start-up, writes and reloads do not call any storage provider, and the marker string of AC-003 is not found in any attribute of the in-memory graph or in the SQL query index.

#### Test Steps

1. Enable the SQL query index; start GraphMgr on a data directory with nodes that have attachments; create a node with attachments and change a shard outside the API.
2. Assert that the provider call counters are zero.
3. Search all attributes of the in-memory graph and run `SELECT COUNT(*) FROM nodes WHERE attributes LIKE '%<marker>%'` on the index; assert that both find nothing.

## More Information

Coverage is partial: the statement is covered, but the storage-provider model (registration, provider interface, errors for an unregistered scheme, and what happens to the attachments of a deleted node, REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7) is open for a later DEC; AC-002 uses a test provider and is to be detailed when that DEC is accepted. The perf spike did not measure attachments or storage providers (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 8), so no threshold applies.

Deciding DEC: DEC 0256d6fe-e130-4d77-a48c-2201ef13b856 (attachments are not in shard files). Related REQs: REQ 7eeb13d8-c1bd-45b8-8b24-bca94c2998f9 (attachments are for nodes only), REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53, REQ 74be7451-2b4a-4173-827f-098ccf795fe4. This record replaces the verification scope of the attachment part of the superseded REQ 41498f3b-3061-43d1-b910-44cc5d859409, which had no VCR.

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-22 18:46:47.679+01:00 - Created

Created for the new REQ 48bb3b36-18a3-44b9-808d-057d9da561e6 from the REQ walkthrough of 2026-12-21 (FEAT feat-4-spike-cmp, Task 135.120).
