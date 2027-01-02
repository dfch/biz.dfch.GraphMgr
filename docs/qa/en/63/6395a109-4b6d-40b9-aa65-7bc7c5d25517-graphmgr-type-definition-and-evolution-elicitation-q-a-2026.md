---
classification: null
created: '2026-12-28T06:20:06.537+01:00'
id: 6395a109-4b6d-40b9-aa65-7bc7c5d25517
status: draft
type: qa
updated: '2027-01-02T09:41:34.783+01:00'
version: 2.0.0
---

# GraphMgr Type Definition and Evolution — Elicitation Q&A (2026-12-27/28)

## General

### Introduction

This Q&A record captures the design discussion of 2026-12-27 and 2026-12-28 between the project owner and an AI assistant about the GraphMgr type system: how an entity's type is identified, how type definitions evolve, and what happens to entities whose type no longer resolves. It was conducted in session ses_d4749d234ffe177CZMtaS2BxK1. It follows up QA 797b22c3-dd5d-4a66-ac74-64a1f1ce36ee question 7.0020 (type evolution), tracked as GitHub issue #29, and builds on the accepted DEC 39d5bf8d (Type Definitions: JSON Schema or C# Class per Type, Never Both; the envelope format beyond `allowedSrcTypes`/`allowedDstTypes` and the names of the C# attributes are decided at implementation) and REQ 2026f706 (Typed Entity).

No decision was made in this session: the owner deferred all decisions on 2026-12-28 because the project is still in the design phase. Later, in the session of QA 0f5ed941-4c05-498d-9330-e72c7e2f6194, the owner answered 7.0010, 7.0020 and 7.0030 (2026-12-29 and 2026-12-30), and 7.0040, 7.0060 and 7.0070 to 7.0090 between 2026-12-31 and 2027-01-01 (GitHub issue #51); those answers are recorded under the questions. Only 7.0050 is open. Following the convention of QA 797b22c3, the recommendations below are suggestions to make answering easier, not decisions; recorded owner leanings are leanings, not decisions.

The questions sit under Maintainability: 7.0020, 7.0030, 7.0040 and 7.0070 fall within GitHub issue #29 (type evolution); the others refine the implementation-time decisions deferred by DEC 39d5bf8d. The other categories are intentionally empty: the discussion concerned the type system only. The raw input of the session is under Raw Requirements.

### Raw Requirements

The discussion started from an untracked scratch sketch (`tests/NodeAndEdgeScratch.cs`, removed after this record was written), reproduced here in cleaned-up form; it is illustrative, not normative:

```csharp
// Semver namespace: the version segment is part of the type identity.
namespace Biz.Dfch.GraphMgr.Types.V1_0_0;

// The base classes carry the core attributes of REQ 2026f706 (id, type,
// schema_version, name, description, created, updated); Node adds
// attachments (REQ 7eeb13d8), Edge adds src, dst (immutable) and
// directed (default true) (REQ 3d4b0381).
public class Node { }

public class Edge { }

// Every type derives from the built-in base, so an entity can always be
// rendered as a Node or Edge even when its type no longer resolves
// (question 7.0040).
public class MyNode : Node
{
    public string ExtraProperty { get; set; }
}
```

Key owner statements, verbatim (2026-12-27/28):

- "My idea to define Node and Edge types is that file."
- "For all JSON defined type, we assume a convention based namespace (example: Biz.Dfch.GraphMgr.CustomTypes). Each JSON type has a name (example: MyCustomType). The 'type' then becomes 'Biz.Dfch.GraphMgr.CustomTypes.MyCustomType'. [...] We make every JSON type derive from built-in Node." [Replaced 2026-12-30/31: user types use their own namespace, not `Biz.Dfch.GraphMgr.*`; a JSON type declares its namespace in its envelope (7.0010, 7.0060).]
- "If a user changes its custom type, it is the same, as if a user changed a SQL schema. (a) we can scan the nodes and edges for a missing type. (b) we can always render it as a 'Node' type (and would not show the additional attributes)."
- "We do not want decisions at this time, because we are still in a design phase."
- "Create an interface." (scratch note, written twice above the base classes)
- "On gh dfch or dfensgmbh there is an archived repo "Appclusive". In that repo we use a BaseDto that supports serialisation. Can this mechanism help here?" (scratch note)

## Elicitation Context

## Functional Suitability

## Performance Efficiency

## Compatibility

## Interaction Capability

## Reliability

## Security

## Maintainability

> **7.0010**: How is an entity's type identified — by an explicit stable name, or by a fully qualified name derived from the definition's location?
>
> *Context:* The type string appears in every stored JSONL line, in the `allowedSrcTypes` and `allowedDstTypes` of an edge type (REQ dbf313a2) and in type discovery (REQ cf5e9eaf). DEC 39d5bf8d refuses startup when one type name is defined both ways; that guard only works if type names are comparable across both definition mechanisms. The verification records use simple names (`Machine`, `Service`, `RunsOn` in VCR 5935cd24; `P`, `Q`, `S`, `D` in VCR 5bd9544e).
>
> *Options:* (a) an explicit stable name per definition — an attribute on the C# class, an identity in the schema — decoupled from the class name and the file location; (b) a fully qualified name derived from the definition's location — the class FQN for C# types; for JSON types a convention-based namespace (the owner's first sketch: `Biz.Dfch.GraphMgr.CustomTypes`, later revised to versioned namespaces, 7.0020; replaced 2026-12-31: a JSON type declares its own namespace in its envelope, 7.0060) plus the schema file name; (c) a hybrid: simple names for display and constraints, FQNs internally.
>
> *Recommendation:* open. Recorded consequences of option (b), for the owner's evaluation: type identity becomes tied to the definition's location — renaming a schema file or moving or renaming a class silently changes the `type` of stored entities; the same logical type defined twice under different names (for example a JSON type later provided as a C# class) becomes two distinct types that the DEC 39d5bf8d duplicate check cannot detect; the namespace partition holds only if the duplicate check also rejects a loaded C# assembly that claims the JSON convention's namespace.

Owner leaning (not a decision, 2026-12-27/28): option (b), with versioned namespaces (7.0020), and the duplicate-name check extended to enforce the namespace partition.

Owner answer (2026-12-30, after the review of QA 0f5ed941-4c05-498d-9330-e72c7e2f6194): option (b). The type string is the full .NET name of the type, also for the built-in and the unversioned types: `Biz.Dfch.GraphMgr.Model.Node`, `Biz.Dfch.GraphMgr.Model.Edge`, `Company.Product.Types.V1_0_0.MyNode`. User types use their own namespace, not `Biz.Dfch.GraphMgr.*`. The consequences recorded above for option (b) apply: renaming or moving a class changes the type of its stored entities, so a rename is a new type.

> **7.0020**: How should type evolution work — what happens to existing entities when a type definition changes?
>
> *Context:* Every entity carries a `schema_version` (REQ 2026f706), but no rule gives it a meaning (issue #29, carried from QA 797b22c3 question 7.0020, whose territory this question continues). Adding a required field would invalidate every existing entity of that type; under the validation policy (REQ 2d49ee21) an invalid line is excluded and its shard becomes read-only (REQ d20e1a61). GraphMgr makes no git commits (DEC 9bfe464d), so a migration would rewrite shards and the user commits.
>
> *Options:* (from issue #29) (a) types may only change in compatible ways (new optional fields); a breaking change needs a new type; (b) a breaking change raises the version and comes with a migration that rewrites the affected shards; (c) old versions of a type definition are kept, and each entity is validated against the version it declares. The 2026-12-27/28 discussion gave (c) a concrete shape — a **versioned namespace**: the version is part of the type identity, e.g. `Biz.Dfch.GraphMgr.Types.V1_0_0.MyNode` [example replaced 2026-12-30: user types use their own namespace, e.g. `Company.Product.Types.V1_0_0.MyNode`] (the semver segment uses underscores, so a dot stays the namespace separator). A breaking change ships as a new version segment; a compatible change (a new optional field) stays in the same version. Old entities keep their versioned type string and validate against the old schema while the old version stays loaded; nothing migrates. An entity never upgrades in place — `type` is immutable (REQ 2026f706), so a v2 entity is a delete plus a create. Edge endpoint constraints pin versions explicitly, which also allows constraining to a version.
>
> *Recommendation:* option (c) in the versioned-namespace shape. Open sub-points: the rule for what counts as a breaking change (candidates: removing or narrowing a field, adding a required field, changing endpoint constraints; the rule is not written) [Replaced 2026-12-31: the rule is answered; see the owner answer of 2026-12-31 below]; version cleanup (7.0070).

Owner rationale (not a decision, 2026-12-28): a changed custom type is analogous to a changed SQL schema — existing data stays, and the system reports what no longer resolves.

Owner answer (2026-12-29, in the session of QA 0f5ed941-4c05-498d-9330-e72c7e2f6194): option (c) in the versioned-namespace shape. Every node type and every edge type should use a versioned namespace. The version is `V<major>_<minor>_<patch>` (for example `V1_0_0`) [Replaced 2026-12-31: the version is the major version only, `V<major>`, for example `V1`; see the owner answer below] and is part of the `type` string, for example `Company.Product.Types.V1_0_0.MyNode` (a user type lives in its user's own namespace, not in `Biz.Dfch.GraphMgr.*`; owner answer of 2026-12-30); there is no separate version attribute (`schema_version` is dropped, QA 0f5ed941, question 7.0020). A custom type that does not use a versioned namespace is also accepted; it only makes the type harder to maintain, which is the concern of the user who defined it, not of GraphMgr.

Consequences and recommendations (not decided):

- *Term for a type without a version:* "unversioned type". It says what it is; "legacy" or "classic" suggest that the type is old or deprecated, which it need not be.
- *Where the version segment is [Replaced 2026-12-31: the last segment of the namespace, which for a nested type is not directly before the type name; see the owner answer below]:* the segment directly before the type name, matched by `^V\d+_\d+_\d+$`; any other segment is an ordinary part of the namespace. A type whose segment before the name does not match is unversioned.
- *Built-in types [Replaced 2026-12-31: the built-in types are versioned; see the owner answer below]:* `Node` and `Edge` (`Biz.Dfch.GraphMgr.Model`) are unversioned, because every type derives from them (QA 0f5ed941, question 7.0030).
- *JSON types:* the version comes from the envelope or the path (question 7.0060, answered on 2026-12-31: namespace and version are fields of the envelope) and is assembled into the type string.
- *Two versions of a type* are two types for GraphMgr: an entity keeps the version it was created with (the type is immutable, REQ 2026f706-e8cd-42c7-be67-db7746c16374); a move to a new version is a delete plus a create.

Owner answer (2026-12-31, GitHub issue #51): the version segment is the major version only, `V<major>` (for example `V1`), because the underscores of `V<major>_<minor>_<patch>` violate the .NET naming rule CA1707 and because only a breaking change needs a new type identity; a compatible change stays in the same major version. The rule for what counts as breaking follows semantic versioning: as long as a changed type reads and writes correctly, it keeps the same major version; otherwise the change is breaking and the type gets the next major version, which may stay loaded next to the old one (wording corrected on 2027-01-01 to the owner's own words; an added gloss "every line that was valid before stays valid and keeps its meaning" is removed). The version segment is the last segment of the namespace (`namespace Biz.Dfch.GraphMgr.Model.V1;` gives the type string `Biz.Dfch.GraphMgr.Model.V1.<type name>`). For a nested type it is still the last segment of the namespace, but not the last part before the type's own name: `namespace Some.Namespace.V1;` with the class `Inner` nested in `Outer` gives `Some.Namespace.V1.Outer+Inner`. The built-in types are versioned too: they live in `Biz.Dfch.GraphMgr.Model.V1`, so their type strings are `Biz.Dfch.GraphMgr.Model.V1.Node` and `Biz.Dfch.GraphMgr.Model.V1.Edge`; the helpers `Categories` and `EntityValues` stay in `Biz.Dfch.GraphMgr.Model`. User types should use a versioned namespace; it is not mandatory. Recorded in DEC 3b3bb6f1-a637-4ab6-bc65-17518bc39105, Updates of 2026-12-31, now DEC 5402a723-e5b3-470e-898a-cd19d35ca777.

Owner answer (2027-01-01, review of PR #52): the version segment is `V` followed by the major version, an integer of at least 1 written without leading zeros (`^V[1-9]\d*$`). In a type string, the namespace is the part before the last `.` that precedes the first `+`, or, without a `+`, the part before the last `.`. An entity type must not be generic, neither open nor closed (the full name of a closed generic type contains the assembly versions of its type arguments); its base classes may be generic. The namespace in the envelope of a JSON type must not itself end in a version segment, and the envelope's major version is an integer of at least 1. Recorded in DEC 5402a723-e5b3-470e-898a-cd19d35ca777.

> **7.0030**: What is `schema_version` for once the version lives in the type string?
>
> *Context:* REQ 2026f706 lists `schema_version` as a core attribute set by GraphMgr (caller-supplied values ignored). Under versioned namespaces (7.0020) the version is derivable from the type string.
>
> *Options:* (a) keep the field as a value derived from the type string — the type string is the single source of truth; (b) drop the field and amend REQ 2026f706; (c) keep an independent field (risk: the two sources of truth drift).
>
> *Recommendation:* (a).

Owner leaning (not a decision, 2026-12-28): a versioned namespace carries the version ("I think of a versioned namespace"); the remaining role of the field is not decided.

Owner answer (2026-12-29, QA 0f5ed941-4c05-498d-9330-e72c7e2f6194, question 7.0020): option (b), the field is dropped; the version lives only in the type string (7.0020 above). REQ 2026f706-e8cd-42c7-be67-db7746c16374 needs an amendment.

> **7.0040**: What happens to entities whose type no longer resolves ("missing type")?
>
> *Context:* REQ d20e1a61 excludes a line that violates its type and makes its shard read-only until fixed. Dangling edges (REQ e3883e45) are the existing degraded category: loaded, marked, reported, not followed by traversals, shard stays writable. Shards are keyed by the first three characters of the entity id (REQ c555b7c1), not by type, so one missing type scatters its entities across many shards. Under type evolution (7.0020) a type goes missing when an old version's schema is removed, or a schema is lost or renamed accidentally.
>
> *Options:* (a) missing type counts as a violation: the line is excluded and its shard read-only (the current REQ d20e1a61 treatment). Pros: maximally conservative; no new rule. Cons: a write outage whose bound is disproportionate to the failure — one missing type can make most or all shards read-only; it creates pressure to hand-edit shards, which is where type-specific attributes get lost. (b) render as the base type (Node/Edge), the row read-only, the shard writable, and warn — the dangling-edge pattern applied to missing types. Pros: no service disruption (blast radius is the affected rows); the stored line is never rewritten or dropped, so type-specific attributes stay intact; reversible — re-adding the type under the same name revives the entities, because the stored `type` string is a label. Cons: a new failure class; the spec must distinguish "type does not resolve" from "type resolves but the line violates it" (REQ d20e1a61); a degraded entity can be misread as a plain node unless it is visibly marked.
>
> *Guardrails recorded for option (b), all pending:* rendering shows the raw type string plus a missing marker; the row is read-only (updates rejected); delete is a sub-decision — the leaning is to allow delete (type-independent, unambiguous intent), because forbidding it leaves debris that only manual shard edits can remove; constrained edge writes fail closed (an edge type with `allowedSrcTypes`/`allowedDstTypes` cannot prove compliance against a node whose type does not resolve, so the write is rejected; unconstrained edge types may connect, because integrity is existence-based; existing edges to a missing-type node stay loaded and reported); state is re-evaluated on type restoration (restart or schema reload), mirroring dangling edges (wording: derived states are not called "status", QA 0f5ed941, question 1.0090 (v)); the validate-all-before-ready policy (REQ 2d49ee21) then covers the base contract only. A missing type is always reported under both options — a per-row warning plus a batch scan over nodes and edges.
>
> *Recommendation:* (b), with the guardrails.

Owner leaning (not a decision, 2026-12-28): option (b), to avoid service disruption and data loss when a custom type is accidentally "converted" to a base type; missing-type entities stay read-only and cannot be changed.

Owner answer (2026-12-31, GitHub issue #51): option (b), with these rules.

- *Fallback:* GraphMgr still reads an entity whose type does not resolve, and shows it as the built-in `Node` or `Edge` of its kind (a line in `nodes/` is a node, a line in `edges/` an edge), with their core attributes; its type-specific attributes are not shown. An edge whose type does not resolve is treated as directed. If the built-in type cannot read the line, the line is invalid and REQ d20e1a61-7dad-4978-812b-53f35287acf4 applies; there is no separate start-up rule.
- *Read-only:* GraphMgr can neither change nor delete such an entity. This applies to the entity, not to its shard: the other entities of the shard stay writable, and the line of the entity is written back unchanged.
- *Cascade delete:* deleting a node that has an edge whose type does not resolve is rejected as a whole, as for a read-only shard (REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7).
- *New edges:* an edge can be created to or from a node whose type does not resolve, because creating an edge does not change its endpoint nodes; the endpoint constraints of the new edge's type are checked against the stored type string of the node.
- *Way out:* the user fixes the type set (provides the type again) or the data set (edits or removes the lines).

Owner answer (2027-01-01, review of PR #52), refining the answer above: the entity keeps its stored `type` string, is marked with the derived state `missingType`, and is represented by the current built-in `Node` or `Edge` [Replaced 2027-01-02: "the latest version of the built-in `Node` or `Edge`", one term, DEC 5402a723-e5b3-470e-898a-cd19d35ca777]; it can be deleted neither directly nor through a cascade delete. An edge whose type does not resolve is followed in traversals like any other edge; it can still be dangling, and where a dangling edge could otherwise be deleted, "cannot be deleted" takes precedence. A new edge to or from a node whose type does not resolve is created only if the endpoint constraints of its type can be decided from the stored type string of the node; otherwise the write is rejected (fail closed, as in the guardrail above; see 7.0050). Recorded in DEC 5402a723-e5b3-470e-898a-cd19d35ca777.

> **7.0050**: How are edge endpoint constraints expressed for C# types?
>
> *Context:* DEC 39d5bf8d (accepted): a C# edge type declares its allowed source and target node types with attributes on the class; a JSON edge type declares them in the envelope (`allowedSrcTypes`, `allowedDstTypes`; REQ dbf313a2, VCR 5bd9544e). The 2026-12-27/28 discussion raised two alternatives.
>
> *Options:* (a) attributes — the decided mechanism; (b) a filter expression over node attributes and types — more expressive, but constraint status would then depend on node attributes (re-evaluated on every node-shard reload, REQ e3883e45) and would not be statically checkable when the type loads; (c) typed endpoint properties (e.g. `public Machine RunsOn { get; }`) — compile-time expressiveness for C# types only; JSON types cannot express it, so the two mechanisms diverge, and the runtime check remains type-based.
>
> *Recommendation:* keep (a) for the decided semantics. (b) and (c) extend beyond DEC 39d5bf8d and need a DEC change before implementation; (b) is the interesting candidate, and its hard part is the re-evaluation semantics, not the syntax.

Owner input (not a decision, 2026-12-27): the owner raised (b) and (c) as alternatives to consider.

TODO: answer pending (design phase; the owner deferred decisions on 2026-12-28).

> **7.0060**: How does a JSON type declare its version, and how is the type string assembled?
>
> *Context:* The envelope format is deferred to implementation (DEC 39d5bf8d: "The format of the envelope of a JSON type (beyond allowedSrcTypes and allowedDstTypes) and the names of the C# attributes: decided at implementation"). Under versioned namespaces a JSON type must declare its version so the assembled type string is unambiguous; the schema directory locations (`schemas/node/`, `schemas/edge/` in VCR 5935cd24) predate the versioned scheme.
>
> *Options:* (a) an envelope field, e.g. `version: "1.0.0"`, assembled into the type string with the convention's namespace [the convention namespace is replaced 2026-12-31 by a namespace field in the envelope; see the owner answer below]; (b) a path convention, e.g. `schemas/types/V1_0_0/MyNode.json`; (c) both, with a startup consistency check.
>
> *Recommendation:* open; (a) is the smallest change to the deferred envelope decision.

Owner answer (2026-12-31, after the second review of QA 0f5ed941-4c05-498d-9330-e72c7e2f6194): option (a), extended. The envelope of a JSON type declares a required `namespace` (for example `Company.Product.Types`) and its `version`; GraphMgr assembles the type string from namespace, version segment and type name, for example `Company.Product.Types.V1_0_0.MyNode` [Replaced 2026-12-31: the envelope declares the major version, and the type string is `Company.Product.Types.V1.MyNode`; see the owner answer of 2026-12-31 under 7.0020]. A JSON type without a version is an unversioned type (`Company.Product.Types.MyNode`). The namespace must not start with `Biz.Dfch.GraphMgr`. The exact names of the envelope fields are decided at implementation (DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d). As recorded for 7.0010, renaming or moving a type makes it a new type.

Owner answer (2026-12-31, final review of FEAT feat-48-node-edge-spec), finding B2: the namespace rule holds for every user type, JSON or C#: it must not start with `Biz.Dfch.GraphMgr` (a plain prefix), and a user type whose namespace does is an error that stops start-up, like a type name defined twice (DEC 3b3bb6f1-a637-4ab6-bc65-17518bc39105, Updates of 2026-12-31, now DEC 5402a723-e5b3-470e-898a-cd19d35ca777).

Owner answer (2027-01-01, GitHub issue #51), on the base of a custom type: a C# type always derives from a fixed version of a built-in type, because it is compiled against it; a JSON type chooses in its definition between a fixed version (`V1`, `V2`, ...) and the latest version of the built-in types. The built-in types are therefore a separate assembly: one assembly, `Biz.Dfch.GraphMgr.Model`, for all their versions, separate from the core library. Recorded in DEC 5402a723-e5b3-470e-898a-cd19d35ca777 and DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d.

> **7.0070**: How do old type versions accumulate, and when may one be dropped?
>
> *Context:* Under versioned namespaces every loaded version stays available; storage does not grow (a line keeps its own version), but start-up loads every version and the schema directory accumulates.
>
> *Options:* (a) keep all versions forever; (b) drop a version once no entity references it — the missing-type/reference scan of 7.0040 doubles as the reference counter; (c) manual cleanup guided by the scan report.
>
> *Recommendation:* (b), with (c)'s report.

Owner answer (2026-12-31, GitHub issue #51): GraphMgr sets no rule. When an old version of a type is dropped is the decision of the type's author, by the usual lifecycle and roadmap planning. If a version is dropped while stored entities still use it, those entities are entities whose type does not resolve (7.0040).

> **7.0080**: What is the in-memory contract for typed entities — an interface, an abstract base class, or both?
>
> *Context:* The in-memory graph must hold every entity generically across both definition mechanisms: JSON types become in-memory classes generated with Reflection.Emit at start (DEC 39d5bf8d, REQ 236762c5), and C# types are loaded from a configured directory. The scratch sketch of this session drew the base classes `Node` and `Edge` but noted "Create an interface." twice; the interface question was left open. Rendering an entity as a Node or Edge (7.0040) and generic access to the core attributes (REQ 2026f706) rely on whatever this contract is.
>
> *Options:* (a) a single interface covering the core attributes, implemented by generated and user classes; (b) abstract base classes (`Node`, `Edge` as in the sketch) carrying the core attributes; (c) an interface plus base classes implementing it.
>
> *Recommendation:* open. An interface keeps inheritance freedom for generated and user classes and fits both mechanisms; base classes give ready-made core-attribute implementation; (c) combines both. No owner leaning recorded.

Owner answer (2026-12-31, GitHub issue #51): option (c), both, with separate roles. Since every custom type derives from `Node` or `Edge` (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194, 7.0030), the base classes are the definition contract: type authors derive from them, and they hold the setters and the checks. The interfaces `IEntity`, `INode`, `IEdge` and `IUndirectedEdge` are the read contract: getters only; the core library hands entities to readers through them. Consequence for the implementation: reads do not take the write lock (REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2), so the writer never changes an object that readers can see; it builds a new object and replaces the reference.

Owner answer (2027-01-01, review of PR #52): copy-on-write is decided, with immutable entities: every property of the built-in types has an init accessor, so a published entity cannot be changed (the base classes hold the init accessors and the checks, not setters); an update builds a changed copy; a hook of a C# type returns a changed copy or rejects the write. A read lock was rejected, because reads must not wait for writes. Recorded in DEC ad34e8d1-ba76-4176-affc-31f843d94961.

Owner answer (2027-01-02, second review of PR #52): immutability is enforced also for custom types: a C# entity type with a public property whose setter is not init-only stops start-up, and the classes generated for JSON types are init-only. How a changed copy is built is decided at implementation. A hook copy that changes `id`, `type`, `created`, `src` or `dst` makes the write fail. Recorded in DEC ad34e8d1-ba76-4176-affc-31f843d94961, DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d and REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff.

> **7.0090**: Are type-specific attributes of behaviourful C# types persisted in the stored row, or derived at runtime?
>
> *Context:* DEC 39d5bf8d lets a C# type carry computed attributes; whether a computed value is written into the JSONL row or recomputed when the entity is loaded is not decided. The scratch sketch asked whether the BaseDto serialisation mechanism of an archived repo ("Appclusive", owner: on GitHub under dfch or dfensgmbh; the repo was not located at the time of writing) could serve here.
>
> *Options:* (a) persist computed attributes as ordinary values in the row — write-path hooks keep them current and rows stay self-describing; (b) derive at runtime and never store them — rows stay minimal, readers depend on the type's code; (c) a per-attribute choice declared in the type contract.
>
> *Recommendation:* open; the BaseDto pattern is a candidate mechanism for (a) or (c) if the repo can be located. No owner leaning recorded.

Owner answer (2026-12-31, GitHub issue #51): every public property of a C# type is serialised, computed properties included, unless the type's author marks it as excluded from serialisation (`[JsonIgnore]`, as `Entity.ETag`). A stored computed value is not read back; the type computes it. Consequences: a serialised computed property must depend only on the attributes of the entity, so that the stored line stays deterministic and a write that changes nothing changes neither the line nor the ETag (REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86, DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21); its name must not be a reserved name. JSON types have no code and so no computed attributes.

Owner answer (2027-01-01, review of PR #52): the rules added to the answer above (every public property; a written computed value is not read back; it depends only on the attributes of the entity; JSON types have none) are confirmed. Recorded in DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21.

## Flexibility

## Safety

## More Information

Source: the design discussion of 2026-12-27/28 between the project owner and an AI assistant, session ses_d4749d234ffe177CZMtaS2BxK1; started from the untracked scratch sketch tests/NodeAndEdgeScratch.cs (removed after this record was written). Follow-up of QA 797b22c3-dd5d-4a66-ac74-64a1f1ce36ee question 7.0020 and GitHub issue #29. Decisions: none on 2026-12-28 (owner deferral); 7.0010, 7.0020 and 7.0030 were answered on 2026-12-29 and 2026-12-30 (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194), 7.0040, 7.0060 and 7.0070 to 7.0090 between 2026-12-31 and 2027-01-01 (GitHub issue #51); 7.0050 is open. The outcomes are recorded in DEC 5402a723-e5b3-470e-898a-cd19d35ca777 (type identity, versions, missing types), DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21 (computed attributes) and DEC ad34e8d1-ba76-4176-affc-31f843d94961 (copy-on-write), and in the REQs they amend.

Related artifacts:

- REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity
- REQ 7eeb13d8-c1bd-45b8-8b24-bca94c2998f9: Node Entity with Core and Type-Specific Attributes
- REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56: Edge as First-Class Stored Entity
- REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816: Edge Type Endpoint Constraints
- REQ d20e1a61-7dad-4978-812b-53f35287acf4: Per-Line Parse and Validation Failure Isolation
- REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6: Dangling Edges
- REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c: Validation Policy
- REQ cf5e9eaf-f960-46e2-8cb2-525fdb7986d9: Type Discovery
- REQ 7875b04d-3141-4c52-a613-78c4dcf952ed: Type Extension without Code Deployment
- REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53: Sharded JSONL Storage Layout
- REQ 236762c5-58b5-4546-ae8c-b35fa6c2918b: Classes from JSON Schema
- REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff: C# Types
- REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0: Entities Whose Type Does Not Resolve
- REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7: Cascade Delete
- REQ c7f59a15-31f8-4f10-adc4-becd73deb675: Referential Integrity at Edge Write Time
- DEC 5402a723-e5b3-470e-898a-cd19d35ca777: Type Identity and Versions: Full .NET Name with Major-Version Namespaces
- DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21: Stored Line Format of Nodes and Edges
- DEC ad34e8d1-ba76-4176-affc-31f843d94961: Write Concurrency: Single Writer
- DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d: Type Definitions: JSON Schema or C# Class per Type, Never Both
- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: Overall Approach: Bespoke System Following the specmgr Pattern
- DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f: Git Workflow: Commits at Stable States by the User, Feasible with Limits
- VCR 5935cd24-3ab2-4c5f-8c1e-17b1932450c7: Verification of Type Extension without Code Deployment
- VCR 5bd9544e-02d2-4f99-a96b-452c584a99c8: Verification of Edge Type Endpoint Constraints
- QA 0f5ed941-4c05-498d-9330-e72c7e2f6194: GraphMgr Node and Edge Design — Elicitation Q&A (2026-12-28)
- QA 797b22c3-dd5d-4a66-ac74-64a1f1ce36ee: Node/Link Graph Architecture — Elicitation Q&A (2026-10-10/11)
