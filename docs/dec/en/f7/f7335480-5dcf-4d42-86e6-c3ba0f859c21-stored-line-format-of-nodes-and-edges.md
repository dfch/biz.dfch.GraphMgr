---
classification: null
created: '2026-12-31T11:03:36.666+01:00'
id: f7335480-5dcf-4d42-86e6-c3ba0f859c21
status: accepted
type: dec
updated: '2027-01-02T09:41:47.406+01:00'
version: 1.1.0
---

# Stored Line Format of Nodes and Edges

## Context and Problem Statement

DEC 0256d6fe-e130-4d77-a48c-2201ef13b856 stores every node and every edge as one line of UTF-8 JSON in a sharded JSONL file, and REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86 requires that the lines are written deterministically. What a line contains and how it is written was not decided: where the type-specific attributes go, how keys are spelled, in which order properties are written, how default and empty values appear, how timestamps are written, whether a line carries a version or a revision, and what happens to lines that were edited by hand. The answers were elicited in QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 (questions 1.0010, 5.0010, 7.0010 and 7.0020, 2026-12-28 to 2026-12-31) and are summarised in its section "Decisions in force".

## Decision Drivers

- Git-trackable data (GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde): a write must change only the lines whose values changed, so that a git diff shows real changes only.
- Deterministic output (REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86): the same entity gives the same bytes, also across .NET versions; the ETag depends on it.
- Size: an average line of the perf spike holds about 344 bytes for a node and 272 bytes for an edge (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d); every key and every empty value is paid for in every line.
- The C# model: custom types derive from `Node` or `Edge` (QA 0f5ed941 7.0030), and `System.Text.Json` writes the properties of a class and its base class side by side.
- Lines edited by hand or by git operations (REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132) must not cause rewrites of unchanged lines.

## Considered Options

Layout: (1) type-specific attributes nested under one key, (2) flat, next to the core attributes. Default values: (3) always written, (4) omitted, (5) written as `null`. Change detection: (6) a stored revision counter, (7) a hash of the stored line that is never stored. Further points decided without alternatives worth recording: key spelling (snake_case or camelCase), property order (a prescribed list, or declaration order with the core attributes pinned), timestamps (whole seconds or milliseconds), and the treatment of hand-edited lines.

## Decision Outcome

The owner decided options 2, 4 and 7 and the following line format for every node and every edge (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194, "Decisions in force" of 2026-12-31).

- Layout: flat. The type-specific attributes are top-level properties of the line, next to the core attributes (QA 0f5ed941 7.0010).
- Keys: camelCase for every key that GraphMgr defines, in the line, in the type envelope, in the configuration and in the API. The names of type-specific attributes are stored as their type declares them (QA 0f5ed941 7.0020).
- Core attributes: `id`, `type`, `name`, `description`, `category`, `status`, `labels`, `created`, `updated`; nodes add `files`; edges add `src` and `dst`. There is no `schema_version` (QA 0f5ed941 7.0020, QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0030), no `directed` (QA 0f5ed941 1.0100) and no `createdBy` or `updatedBy` (QA 0f5ed941 1.0010).
- Order: the core attributes are written in the order `id`, `type`, `name`, `description`, `category`, `status`, `labels`, then `files` (node) or `src`, `dst` (edge), then `created`, `updated`; the order is pinned in the C# model with `[JsonPropertyOrder]`, so that a change of the serialiser cannot reorder lines. The type-specific attributes follow in the order of their declaration (QA 0f5ed941 7.0020).
- Default values: a core attribute that has its default value is not written, and a missing key is read as its default: `description` `""`, `status` `""`, `labels` `[]`, `files` `[]`, `category` `none`. Always written: `id`, `type`, `name`, `created`, `updated`, and for edges `src` and `dst`. `null` is rejected on read and never written (QA 0f5ed941 7.0020).
- Reserved names: a property of a custom type must not have a reserved name; names are compared without regard to case. The list holds the core attributes and names kept for later core attributes (`etag`, `version`, `schemaVersion`, `revision`, `owner`, `createdBy`, `updatedBy`, `deleted`, `links`, `tags`, `directed`); it can be extended until the first release and is frozen then. A type that uses a reserved name stops start-up (QA 0f5ed941 7.0010).
- Computed attributes: every public property of a C# type is written, computed properties included, unless the type's author marks it as excluded from serialisation (`[JsonIgnore]`). A written computed value is not read back. A written computed property must depend only on the attributes of the entity, so that the line stays deterministic and a write that changes nothing changes neither the line nor the ETag. JSON types have no computed attributes (QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0090; owner decision of 2026-12-31).
- Timestamps: `created` and `updated` in UTC, ISO 8601 with three millisecond digits and `Z`, for example `2026-12-28T22:44:01.000Z` (QA 0f5ed941 1.0010).
- ETag: XXH3, 64 bits, written as 16 hexadecimal characters, computed over the UTF-8 bytes of the stored line without its line ending; a CRLF line ending is read as LF. The ETag is computed, never stored in the line (QA 0f5ed941 1.0010).
- Hand-edited lines: a line that is valid but not in canonical form is accepted. An API write stores the written entity in canonical form and writes the content of every other line of the shard back byte for byte; when GraphMgr rewrites a shard, it writes LF line endings and sorts the lines by id in ordinal order, so a shard checked out with CRLF line endings, or with lines out of order, changes only in its line endings and line order (owner decision of 2026-12-31). A write that changes no value of the entity does not rewrite its line, even when the line is not canonical. A top-level property that is neither a core attribute nor declared by the entity's type makes the line an invalid line (REQ d20e1a61-7dad-4978-812b-53f35287acf4); for an entity whose type does not resolve, the properties cannot be checked and the line is kept as it is (QA 0f5ed941 5.0010).

### Consequences

- REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86 changes: its fixed order with `schema_version` and type-specific attributes sorted by name is replaced by this order.
- A core attribute added in a later version needs no rewrite of existing lines, because a missing key means its default; its name must be on the reserved list before the first release.
- Readers outside GraphMgr (`jq`, scripts) must know the defaults of omitted attributes.
- `System.Text.Json` omits only C# default values and writes a `DateTimeOffset` with offset zero as `+00:00`; the core library needs serialiser options for the omitted defaults and for the `Z` form.
- The memory needed to keep the raw lines of unchanged entities, for the byte-for-byte write-back, is part of the open memory budget per entity (QA 0f5ed941 2.0010).

### Confirmation

Owner acceptance of this DEC. At implementation: tests that serialise entities of each kind and compare the bytes with the pinned order and the omitted defaults, and that a write of one entity leaves every other line of its shard unchanged.

## Roles and Responsibilities

### Accountable

The project owner, who answered QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 between 2026-12-28 and 2026-12-31.

### Responsible

- The GraphMgr development team (the core library serialiser).

### Consulted

- Two independent reviews of QA 0f5ed941 (2026-12-30, 2026-12-31).

### Informed

- All future maintainers of the GraphMgr specification documents.

## Tags

- storage
- line-format
- serialisation

## Source

QA 0f5ed941-4c05-498d-9330-e72c7e2f6194, "Decisions in force (as of 2026-12-31)"; FEAT feat-48-node-edge-spec, Task 110.100.

## Related Artifacts

### Requirements

- REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86: Deterministic Plain-Text Storage of All Entities
- REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity
- REQ d20e1a61-7dad-4978-812b-53f35287acf4: Per-Line Parse and Validation Failure Isolation
- REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132: Tolerance of Out-of-Band Manual Edits and Git Operations
- REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53: Sharded JSONL Storage Layout

### Decisions

- DEC 0256d6fe-e130-4d77-a48c-2201ef13b856: Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards

  Refined by this DEC: the content and the form of a line.

- DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d: Type Definitions: JSON Schema or C# Class per Type, Never Both

### Goals

- GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde: Keep Graph Data Precisely Trackable in Version Control

### Other Artifacts

- QA 0f5ed941-4c05-498d-9330-e72c7e2f6194: GraphMgr Node and Edge Design — Elicitation Q&A (2026-12-28)
- FEAT feat-48-node-edge-spec: Node and Edge: Align the Specification with QA 0f5ed941

## Pros and Cons

### Option 1: type-specific attributes nested under one key

Pros: names of core and type-specific attributes cannot collide; the SQL index copies one key into its JSON column. Cons: does not match the C# model without a converter; longer lines; longer query paths.

### Option 2: flat layout (chosen)

Pros: matches the C# model, where a custom type's properties sit next to the inherited core properties; shorter lines; simpler queries (`$.hostname`). Cons: needs the reserved names; a core attribute outside the list, added after the first release, would break types that use its name.

### Option 3: default values always written

Pros: every line has the same keys; outside readers see every attribute. Cons: about 15 % of the line size; a new core attribute must be written into every existing line, so the next write of each shard shows unchanged lines as changed.

### Option 4: default values omitted (chosen)

Pros: short lines; a diff shows real content only; a new core attribute needs no rewrite. Cons: outside readers must know the defaults; a hand-written empty value and an omitted key are two spellings of one value.

### Option 5: default values written as null

Pros: none worth recording. Cons: a third state next to "missing" and "empty"; every reader must handle it.

### Option 6: a stored revision counter

Pros: a simple number. Cons: a field in every line and a change in every diff; it does not change when the line is edited by hand, so a write based on an outdated copy is not detected.

### Option 7: a hash of the stored line, never stored (chosen)

Pros: nothing on disk; it changes with every change of the line, also by hand or by git. Cons: computed on read; the hash depends on the exact bytes, so the line format must be deterministic.

## More Information

The details and the history of each point are in the questions of QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 named above; text there marked "[Replaced ...]" is history.

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2027-01-02 09:41:35.278+01:00 - Log corrected (GitHub issue #51)

The entry dated 2027-01-01 08:54:15.237 below was written on 2027-01-02, with the time of the change it records: that change had first been added, on 2027-01-01, to the entry dated 2027-01-01 08:06:47.189, which is restored to its original text (second review of PR #52). The text above is unchanged.

### 2027-01-01 08:54:15.237+01:00 - Computed attributes confirmed (GitHub issue #51)

Owner decision of 2027-01-01 (review of PR #52): the rules of the bullet "Computed attributes" above that go beyond the owner's answer of 2026-12-31 are confirmed: every public property, a written computed value is not read back, it depends only on the attributes of the entity, and JSON types have no computed attributes.

### 2027-01-01 08:06:47.189+01:00 - Text states the decision in force (GitHub issue #51)

Owner rule of 2026-12-31: an accepted DEC states the decision in force in its own text, and `## Updates` is only the log. The bullet "Hand-edited lines" in Decision Outcome above now includes the rewrite rule of the entry of 2026-12-31, 18:27 (LF line endings, lines sorted by id); the bullet "Computed attributes" holds the decision of the entry of 2026-12-31, 23:07.

### 2026-12-31 23:07:09.074+01:00 - Owner decision: computed attributes (GitHub issue #51)

Owner decision of 2026-12-31 (QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517, 7.0090): computed attributes of C# types are written unless marked with `[JsonIgnore]`. Added to Decision Outcome above as the bullet "Computed attributes".

### 2026-12-31 18:27:00.733+01:00 - Rewrite of a shard with hand-edited lines (FEAT feat-48-node-edge-spec (Task 150.110))

Owner decision of 2026-12-31 (final review finding B5): "written back byte for byte" in Decision Outcome above covers the content of each line that the write does not change. When GraphMgr rewrites a shard, it writes LF line endings and sorts the lines by id in ordinal order, so a shard checked out with CRLF line endings, or with lines out of order, changes only in its line endings and line order. A line ending does not change the ETag (it is read as LF).

### 2026-12-31 11:37:01.213+01:00 - Accepted

Accepted by the owner on 2026-12-31 (FEAT feat-48-node-edge-spec, Task 110.130); status draft -> proposed -> accepted.

### 2026-12-31 11:03:36.666+01:00 - Created

Drafted from QA 0f5ed941 "Decisions in force (as of 2026-12-31)" (FEAT feat-48-node-edge-spec, Task 110.100); refines DEC 0256d6fe-e130-4d77-a48c-2201ef13b856; awaiting owner acceptance.
