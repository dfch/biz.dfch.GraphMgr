---
classification: null
created: '2026-10-13T03:49:28.010+02:00'
id: 86b457d9-58b0-4c9c-8c53-cf7849a72e75
status: draft
type: gol
updated: '2026-12-31T16:05:49.567+01:00'
version: 1.1.0
---

# Provide a Generic, Extensible Typed Node/Edge Graph Model

GraphMgr provides a domain-agnostic graph in which nodes and edges carry a fixed core attribute set plus type-specific attributes, and new types can be introduced by adding a JSON Schema file without deploying new code, or, where a type needs behaviour, as a C# class.

## Description

The model must stay generic: it is not tied to one domain (architecture, organization, processes), and it must support UML-like typed connectors that carry their own attributes (label, multiplicity, navigability, weight, ...); edges are directed from source to target unless their type is undirected. Edges are first-class stored entities, not inline references inside nodes (REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56). Each type is defined either by a JSON Schema, which needs no code deployment (REQ 7875b04d-3141-4c52-a613-78c4dcf952ed), or by a C# class, which can add computed attributes, validation rules and hooks but needs an assembly (REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff), never both (DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d).

## Priority

10

## Tags

- data-model
- extensibility

## Source

User statement in session ses_ed8c0da78ffeLB78W5hsXJNOor (2026-10-10); recorded in `docs/history/first-conversation.md` sections 1-2 and 3.1; rewritten on 2026-12-23 (FEAT feat-22-spec-followup).

## Related Artifacts

### Requirements

- REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity
- REQ 7eeb13d8-c1bd-45b8-8b24-bca94c2998f9: Node Entity with Core and Type-Specific Attributes
- REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56: Edge as First-Class Stored Entity
- REQ 7875b04d-3141-4c52-a613-78c4dcf952ed: Type Extension without Code Deployment
- REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff: C# Types
- REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816: Edge Type Endpoint Constraints

### Decisions

- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: Overall Approach: Bespoke System Following the specmgr Pattern
- DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d: Type Definitions: JSON Schema or C# Class per Type, Never Both

## More Information

Raises PRB e1dd6083-cbd6-42da-a285-bf9e80c21d5a: Generic Typed Node/Edge Graph with Plain-Text Storage under Version Control.

## Notes

- 2026-12-23 (FEAT feat-22-spec-followup, TSK 066a53fa-5f53-4b60-9476-a990cf646b0d item G2): rewritten in place; title unchanged. Reason: types are defined by a JSON Schema or by a C# class (DEC 39d5bf8d), and only the JSON Schema route works without code deployment; edges are directed by default, not always (REQ 3d4b0381). Source path `docs/history/` added; Related Artifacts added; PRB link with its current title.
- 2026-12-31, FEAT feat-48-node-edge-spec (Task 140.120), from QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 1.0100: wording: there is no `directed` attribute; an edge is directed unless its type is undirected (REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56).
