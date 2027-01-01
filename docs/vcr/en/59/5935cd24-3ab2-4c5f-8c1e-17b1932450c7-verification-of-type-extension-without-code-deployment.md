---
classification: null
created: '2026-12-22T19:09:14.278+01:00'
id: 5935cd24-3ab2-4c5f-8c1e-17b1932450c7
status: draft
type: vcr
updated: '2027-01-01T08:54:14.551+01:00'
version: 1.1.0
---

# Verification of Type Extension without Code Deployment

## Verifies

REQ 7875b04d-3141-4c52-a613-78c4dcf952ed: Type Extension without Code Deployment

This record defines how it is verified that a new node type or edge type is enabled by adding a JSON Schema file under the schemas directory, without deploying new code: the installed GraphMgr binaries stay unchanged, and after the file is added the type can be used and its entities are validated against the schema.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): Adding a JSON Schema file enables a new node type

On an installed GraphMgr whose binaries are not changed, adding a JSON Schema file under `schemas/node/` enables that node type: after a restart, nodes of the type can be created, they are validated against the schema, and the type is listed by type discovery.

#### Test Steps

1. Install GraphMgr from its release artifact; record a SHA-256 hash of every installed file.
2. Start GraphMgr; attempt to create a node of type `Machine`; assert that it is rejected as an unknown type. Stop GraphMgr.
3. Add `schemas/node/Machine.json`, whose envelope declares the namespace `Company.Product.Types` and the version `1.0.0`, with one required string attribute `serial`.
4. Start GraphMgr; create a node of type `Machine` with `serial`; assert that it is accepted. Create one without `serial`; assert that it is rejected.
5. Assert that type discovery lists `Machine` with the added schema (REQ cf5e9eaf-f960-46e2-8cb2-525fdb7986d9).
6. Assert that every installed file has the hash of step 1 and that no file was added to the installation directory.

### AC-002 (Test): Adding a JSON Schema file enables a new edge type

The same holds for an edge type added under `schemas/edge/`, including the endpoint constraints of its envelope.

#### Test Steps

1. With the installation of AC-001, stop GraphMgr, add the node type `schemas/node/Service.json` and `schemas/edge/RunsOn.json` with envelopes that declare the namespace `Company.Product.Types` and the major version `1`, the edge type's allowing src type `Company.Product.Types.V1.Service` and dst type `Company.Product.Types.V1.Machine`, and one optional attribute `since`.
2. Restart GraphMgr; create an edge of type `RunsOn` from a `Service` node to a `Machine` node; assert that it is accepted.
3. Attempt an edge of type `RunsOn` from a `Machine` node to a `Service` node; assert that it is rejected (REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816).
4. Assert that every installed file has the hash of step 1 of AC-001.

### AC-003 (Inspection): No code generation step and no generated files

Inspection confirms that enabling a JSON type needs no build, compile or code-generation step outside the running process: the class for the type is generated in memory at start (REQ 236762c5-58b5-4546-ae8c-b35fa6c2918b), and no source or assembly file is written for it anywhere on disk.

## More Information

Deciding DEC: DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d (JSON Schema or C# class per type; JSON types are generated in memory with Reflection.Emit), which refines DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b (data-driven JSON Schemas). Related REQs: REQ 236762c5-58b5-4546-ae8c-b35fa6c2918b (classes from JSON Schema at start; VCR 63283550-ca5c-4953-b894-fe91811f9a60), REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff (C# types are the alternative for types with behaviour and do need code; VCR b50dc3a7-1efc-4c63-982b-041e37b0edb4), REQ cf5e9eaf-f960-46e2-8cb2-525fdb7986d9 (type discovery; VCR a4752a32-c325-4e18-95df-937e8f4936f5), REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816 (endpoint constraints; VCR 5bd9544e-02d2-4f99-a96b-452c584a99c8).

The REQ does not require that a type added while GraphMgr runs is enabled without a restart; classes are generated when GraphMgr starts (REQ 236762c5-58b5-4546-ae8c-b35fa6c2918b), so AC-001 and AC-002 restart GraphMgr. The location of the schemas directory relative to the data directory is not fixed by the REQ; the tests use `schemas/node/` and `schemas/edge/` as named in its Description. The REQ has no performance figure.

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-31 22:04:23.486+01:00 - Major-only version segment (GitHub issue #51)

AC-002: the envelopes declare the major version `1` (was `1.0.0`), and the endpoint types are `Company.Product.Types.V1.Service` and `Company.Product.Types.V1.Machine` (was `...V1_0_0...`), after the owner decision of 2026-12-31 recorded in DEC 3b3bb6f1-a637-4ab6-bc65-17518bc39105, now DEC 5402a723-e5b3-470e-898a-cd19d35ca777: the version segment is the major version only, `V<major>`.

### 2026-12-31 18:27:00.733+01:00 - Namespaces in envelopes (FEAT feat-48-node-edge-spec (Task 150.110))

Final review finding B6: since DEC 3b3bb6f1-a637-4ab6-bc65-17518bc39105 the envelope of a JSON type declares its namespace and version, and type names are full .NET names; the envelopes in the test steps declare `Company.Product.Types` and `1.0.0`, and the allowed endpoint types are full type strings.

### 2026-12-22 19:07:01.834+01:00 - Created

Created for REQ 7875b04d-3141-4c52-a613-78c4dcf952ed by owner decision of 2026-12-22: every non-superseded REQ gets a VCR (FEAT feat-4-spike-cmp, Task 135.120 follow-up).
