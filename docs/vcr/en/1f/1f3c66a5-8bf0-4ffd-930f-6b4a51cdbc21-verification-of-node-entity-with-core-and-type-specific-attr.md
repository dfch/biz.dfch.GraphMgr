---
classification: null
created: '2026-12-22T19:07:32.594+01:00'
id: 1f3c66a5-8bf0-4ffd-930f-6b4a51cdbc21
status: draft
type: vcr
updated: '2026-12-22T19:07:37.993+01:00'
version: 1.0.0
---

# Verification of Node Entity with Core and Type-Specific Attributes

## Verifies

REQ 7eeb13d8-c1bd-45b8-8b24-bca94c2998f9: Node Entity with Core and Type-Specific Attributes

This record defines how it is verified that GraphMgr stores each node as a typed entity with the optional additional core attribute `attachments`, a list of absolute URIs: a node without attachments is valid, a node with a list of absolute URIs keeps that list, and a value that is not a list of absolute URIs is rejected.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): A node is stored as a typed entity in a node shard

A node created through the core library is stored as one line of a node shard file that holds the common core attributes, its type-specific attributes and, if given, `attachments`, and it is returned with all of them.

#### Test Steps

1. Define a JSON node type P with one required type-specific attribute; start GraphMgr.
2. Create a node of type P with a value for that attribute.
3. Assert that exactly one line of `nodes/<id[0:3]>.jsonl` holds the node, with the common core attributes (REQ 2026f706-e8cd-42c7-be67-db7746c16374; verified in VCR ff131e0d-d6de-4e8b-92a4-9e8a11a30279) and the type-specific attribute, and that a read through the core library returns the same values.

### AC-002 (Test): `attachments` is optional

A node without `attachments` is accepted and is returned without attachments; a node with an empty list is accepted.

#### Test Steps

1. Create a node of type P without `attachments` and one with `attachments: []`.
2. Assert that both are accepted and that a read returns no attachments for the first and an empty list for the second.

### AC-003 (Test): `attachments` keeps a list of absolute URIs in its order

A node with `attachments` set to a list of absolute URIs (for example `https://example.org/a.pdf`, `file:///srv/att/b.png`, `s3://bucket/c.txt`) is accepted; the list is stored and returned with the same URIs in the same order; an update replaces the list.

#### Test Steps

1. Register a storage provider (a test stub is enough) for each of the schemes `https`, `file` and `s3`; create a node with the three URIs above.
2. Assert that the read returns the three URIs in the same order and that the shard line holds them as strings.
3. Update the node with a list of one other absolute URI; assert that the read returns only that URI.

### AC-004 (Test): A value that is not a list of absolute URIs is rejected

A create or update whose `attachments` is not a list, or holds an entry that is not an absolute URI, is rejected and nothing is written.

#### Test Steps

1. Record the bytes of all shard files.
2. Create nodes with `attachments` set to: a single string instead of a list; a list with a relative reference (`docs/a.pdf`, `../b.png`); a list with a scheme-relative reference (`//host/c.txt`); a list with a number; a list with a string that is not a URI (`not a uri`).
3. Update an existing node with each of these values.
4. Assert that every create and update is rejected and that all shard files are byte-identical to step 1.

### AC-005 (Test): `attachments` is a core attribute of every node type

`attachments` is accepted on nodes of every type, including a JSON type whose schema does not declare it and a C# type whose class does not declare it.

#### Test Steps

1. Define a JSON node type and a C# node type, neither of which declares `attachments`.
2. Create a node of each with one absolute URI in `attachments`.
3. Assert that both are accepted and return the URI.

## More Information

Deciding DECs: DEC 0256d6fe-e130-4d77-a48c-2201ef13b856 (one node is one line of a node shard; attachments are URIs, not files next to the node), DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d (JSON or C# type definitions), DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b (typed nodes). Related REQs: REQ 2026f706-e8cd-42c7-be67-db7746c16374 (common core; VCR ff131e0d-d6de-4e8b-92a4-9e8a11a30279), REQ 48bb3b36-18a3-44b9-808d-057d9da561e6 (attachments resolved by storage providers, content not in shards; VCR d4639566-8f57-4722-bfbc-7a59d010a9e2), REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53 (shard layout; VCR 36719e74-8826-423c-9fb8-eb6500ed3188).

Whether an absolute URI with a scheme for which no storage provider is registered is accepted is open for the storage-provider DEC (REQ 48bb3b36-18a3-44b9-808d-057d9da561e6, owner decision of 2026-12-22); AC-003 and AC-005 therefore use only schemes for which a provider is registered in the test configuration, and this record does not test an unregistered scheme. The REQ has no performance figure; the spike did not measure attachments (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 8).

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-22 19:07:01.834+01:00 - Created

Created for REQ 7eeb13d8-c1bd-45b8-8b24-bca94c2998f9 by owner decision of 2026-12-22: every non-superseded REQ gets a VCR (FEAT feat-4-spike-cmp, Task 135.120 follow-up).
