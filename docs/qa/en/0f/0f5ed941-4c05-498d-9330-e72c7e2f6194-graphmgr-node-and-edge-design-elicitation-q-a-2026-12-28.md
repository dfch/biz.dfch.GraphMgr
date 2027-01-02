---
classification: null
created: '2026-12-28T19:05:25.084+01:00'
id: 0f5ed941-4c05-498d-9330-e72c7e2f6194
status: done
type: qa
updated: '2027-01-02T08:54:46.675+01:00'
version: 2.0.0
---

# GraphMgr Node and Edge Design — Elicitation Q&A (2026-12-28)

## General

### Introduction

This Q&A record collects the open points needed to finalise the design of the two built-in entity kinds of GraphMgr, Node and Edge. It was started on 2026-12-28 by the project owner with an AI assistant. It re-uses what the specification already settles: the core attributes of REQ 2026f706-e8cd-42c7-be67-db7746c16374 (Typed Entity), REQ 7eeb13d8-c1bd-45b8-8b24-bca94c2998f9 (Node) and REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56 (Edge), the id rule of REQ 0bdb2cfa-6c79-41e7-988e-c973a2124cc8, the integrity rules for edges, and the line format of the perf spike. It adds the owner's new requirement for categories and tags (or labels) on nodes and edges.

The type system — type identity, versioned namespaces, the meaning of `schema_version`, missing types, and the in-memory contract (an interface, base classes, or both) — is the subject of QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 (GitHub issue #29). This record refers to those questions and does not repeat them. Query operations (issue #27), search (issue #26) and concurrency semantics (issue #35) are touched only where categories and tags affect them.

Following the convention of QA 797b22c3-dd5d-4a66-ac74-64a1f1ce36ee and QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517, the recommendations are suggestions to make answering easier, not decisions. Owner answers follow the questions; later answers often replace earlier answers or recommendations, and the replaced text is kept as history and marked "[Replaced ...]". The decisions in force are summarised under More Information. The categories Compatibility, Security, Flexibility and Safety are intentionally empty: no question of this record falls into them.

### Raw Requirements

Owner statement, verbatim (2026-12-28):

- "We have to finalise the design for Node and Edge. Let's start a QA for this. Create the QA and re-use the information that we already have. I also want "categories" and "tags" or "labels" as a property list on Node and Edge."

The current contract, as specified (the REQs are authoritative; this table only summarises them):

| Attribute | Node | Edge | Rules | Source |
|---|---|---|---|---|
| `id` | yes | yes | lowercase canonical random UUID, allocated by GraphMgr, caller value ignored, immutable; its first 3 characters select the shard | REQ 2026f706, REQ 0bdb2cfa, REQ c555b7c1 |
| `type` | yes | yes | immutable; a type change is a delete plus a create | REQ 2026f706 |
| `schema_version` | yes | yes | set by GraphMgr, caller value ignored; meaning open | REQ 2026f706, QA 6395a109 7.0030 |
| `name` | required | required | updatable in place | REQ 2026f706 (owner decision K1) |
| `description` | optional | optional | updatable in place | REQ 2026f706 (owner decision K1) |
| `created` | yes | yes | set by GraphMgr, immutable | REQ 2026f706 |
| `updated` | yes | yes | set by GraphMgr | REQ 2026f706 |
| `attachments` | optional | — | list of absolute URIs, resolved by storage providers | REQ 7eeb13d8, REQ 48bb3b36 |
| `src`, `dst` | — | yes | immutable; must resolve to existing nodes of allowed types at write time | REQ 3d4b0381, REQ c7f59a15, REQ dbf313a2 |
| `directed` | — | yes | default true | REQ 3d4b0381 |
| type-specific | yes | yes | validated against the type definition | REQ 2026f706, DEC 39d5bf8d |

The perf spike line format (`spike/perf/README.md` section 4 at the tag `spike-perf-results`; illustrative, not normative):

```json
{"id":"0a3f4c2e-9b1d-4e7a-8c55-1f2e3d4c5b6a","type":"tag","schema_version":1,"created":"2019-03-07T10:15:42.381Z","updated":"2019-03-21T08:02:11.004Z","name":"urgent","attrs":{"color":"#c0392b","system":false}}
{"id":"0a3f9e11-2c4b-4d6f-9a10-7b8c9d0e1f20","type":"tagged","src":"5e6f...","dst":"0a3f4c2e-...","directed":true,"schema_version":1,"created":"2021-11-02T17:44:09.120Z","updated":"2021-11-02T17:44:09.120Z","attrs":{"by":"rule"}}
```

Two facts of the spike format are not in any REQ: type-specific attributes are nested under `attrs`, and the timestamps are UTC with millisecond precision and a `Z` suffix. The spike also modelled tags as graph entities (a node type `tag` and an edge type `tagged`), not as an attribute.

## Elicitation Context

> **0.0010**: What does "finalise the design for Node and Edge" cover, and what is its output?
>
> *Context:* The design has three layers: the stored line (the JSONL contract, REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53, REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86), the semantics of the core attributes (REQ 2026f706-e8cd-42c7-be67-db7746c16374 and its siblings), and the in-memory contract (QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517, question 7.0080). The core library implementation has not started; the first core feature depends on the stored line.
>
> *Options:* (a) the stored line and the attribute semantics only, with the in-memory contract left to QA 6395a109; (b) all three layers in one round; (c) (a) now, and the in-memory contract decided in the first core FEAT.
>
> *Recommendation:* (a). The outcome is REQ amendments (REQ 2026f706, REQ 7eeb13d8, REQ 3d4b0381), one new REQ for categories and tags, and a DEC for the line format (7.0010, 7.0020).

Owner remark (2026-12-29): after all other questions are answered, this question needs no explicit answer. Closed with the outcome of the record instead:

- *Scope as answered:* the stored line and the meaning of the core attributes, with a C# draft of the built-in types in `src/Biz.Dfch.GraphMgr.Model` (interface plus base classes, which also drafts QA 6395a109 question 7.0080), and the filters that categories, labels, status and edges need (4.0010).
- *Output to write next:*
  - Amend REQ 2026f706-e8cd-42c7-be67-db7746c16374 (Typed Entity): core set without `schema_version`; `description` required with the default `""`; `category`, `status`, `labels`; the ETag; timestamps in UTC with milliseconds and `Z`; the rules of `name`; the length limit of 4 096 code points.
  - Amend REQ 7eeb13d8-c1bd-45b8-8b24-bca94c2998f9 (Node) and REQ 48bb3b36-18a3-44b9-808d-057d9da561e6 (Attachments by URI): `files` instead of `attachments`.
  - Amend REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56 (Edge): self-loops, parallel edges, undirected edges (1.0070).
  - Reword REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6, REQ 74be7451-2b4a-4173-827f-098ccf795fe4 and REQ d20e1a61-7dad-4978-812b-53f35287acf4 so that derived states are not called "status" (1.0090 (v)), and REQ d20e1a61 for the treatment of non-canonical lines and unknown properties (5.0010).
  - New REQ for category, status and labels (1.0020, 1.0030, 1.0040, 1.0050, 1.0090), and new REQ for list changes and conditional writes (1.0060, 1.0010 ETag).
  - New DEC for the line format: flat, camelCase, defaults omitted, core order pinned, reserved names, timestamps, no `schema_version`, ETag not stored (7.0010, 7.0020).
  - New DEC for type identity and versions (QA 6395a109, questions 7.0020 and 7.0030), tracked by GitHub issue #29.
  - The filters of 4.0010 as input to GitHub issue #27 (query operations).
- *Added after the review of 2026-12-30:*
  - Amend REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86 (Deterministic Plain-Text Storage of All Entities): its fixed order (with `schema_version`, type-specific attributes sorted by name) is replaced by the pinned core order and the declaration order (7.0020); align VCR 8b527b1a-6819-4074-b766-0facd8421c66.
  - Amend REQ 0bdb2cfa-6c79-41e7-988e-c973a2124cc8 (Id Allocation): it names `schema_version` among the caller values that are ignored.
  - Reword "dangling status" and "read-only status" (1.0090 (v)) also in REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2, REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7, QA 6395a109 question 7.0040, and in DEC ad34e8d1-ba76-4176-affc-31f843d94961 through an Updates entry (the DEC is accepted).
  - Amend REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff (C# Types): the allow-list names `Biz.Dfch.GraphMgr.Model` as the type API.
  - Amend REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa (traversal filters beyond type) and REQ 74be7451-2b4a-4173-827f-098ccf795fe4 (labels table) for 4.0010, in addition to the input to issue #27.
  - Align the UCs and VCRs that still use `schema_version` or `attachments`: UC 0b1ae5ce-bc8e-4e11-beb8-3b75455dfec8, UC 247fe425-e8d7-4eea-b8aa-1740da4ed943, UC 98135519-b97e-4df0-8386-45ee5a2fb66d, VCR ff131e0d-d6de-4e8b-92a4-9e8a11a30279, VCR 1f3c66a5-8bf0-4ffd-930f-6b4a51cdbc21, VCR d4639566-8f57-4722-bfbc-7a59d010a9e2, VCR 36719e74-8826-423c-9fb8-eb6500ed3188.
  - Record the answer to QA 6395a109 question 7.0010 (type string, 7.0030 above) in the DEC on type identity and versions.
- *Added after the second review of 2026-12-31:*
  - Reword "dangling status" (1.0090 (v)) also in UC 7f0637c2-9989-4d06-b1de-7c8a402aa17b and UC 0b1ae5ce-bc8e-4e11-beb8-3b75455dfec8, and "derived status" in REQ 74be7451-2b4a-4173-827f-098ccf795fe4.
  - Align VCR 076c5618-38d7-47b4-a2e5-5c419f6479ec, which still speaks of the attachments of a deleted node (`files`).
  - DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b (accepted) lists `schema_version` in the core set; add an Updates entry.
  - Record the namespace of JSON types (QA 6395a109 question 7.0060, answered 2026-12-31) in the DEC on type identity and versions.
- *Added for 1.0100 (2026-12-31):* amend REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56 (Edge): the core attribute `directed` (added by the owner decision of 2026-12-22) is removed; undirectedness is a property of the edge type; align VCR 05aaee87-40b0-4d7e-b572-67337dbd2aaf, which verifies the default of `directed`.

## Functional Suitability

> **1.0010**: Is the set of core attributes complete once categories and tags are added?
>
> *Context:* See the contract table under Raw Requirements. The owner asked for categories and tags (or labels) on nodes and edges (1.0020 to 1.0060). Other candidates that are common in comparable systems: the acting principal (`created_by`, `updated_by`); a revision counter or ETag for optimistic concurrency, which a client's read-modify-write cycle needs to detect a lost update (the single write lock of REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2 serialises writes but does not detect that a client wrote back stale data; issue #35); a lifecycle status (for example active or deprecated).
>
> *Options:* (a) add only categories and tags; (b) also add the acting principal; (c) also add a revision counter; (d) also add a lifecycle status.
>
> *Recommendation:* (a) now. The acting principal needs the authentication design (issue #28) first. A revision counter interacts with edits outside the API (REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132: a hand edit does not increase it) and belongs to issue #35. A lifecycle status can be a category or a type-specific attribute.

- add an ETag
- add created, updated ISO8601 timestamps in "Z" with precision up to seconds
- created_by, updated_by: there is no user data base, the git commit shows who created or changed

Notes on the owner's answer (2026-12-28; consequences and recommendations, not decisions):

- *ETag, what it is:* either (a) a revision counter stored in the line and increased on every API write, or (b) a hash of the stored line, computed when the line is loaded or written and never stored. (a) costs a field in every line and a change in every git diff, and does not change when the line is edited outside the API (REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132), so a write based on a copy read before such an edit is not detected. (b) costs nothing on disk, and changes with every change of the line, including edits outside the API and git operations. Recommendation: (b), for example a 64-bit hash of the UTF-8 bytes of the line, shown as hex; computed lazily on the first read if the start-up time needs it (RSK 28208492-a57e-41c3-8431-ffdfc635f7f8).
- *ETag, how it is used:* a write that carries an ETag is rejected if the stored entity has a different ETag (as HTTP `If-Match` with `412 Precondition Failed`); a write without an ETag behaves as today (the last write wins). Add and remove of labels (1.0060) need no ETag. This answers the lost-update part of issue #35 for all attributes.
- *Timestamps in whole seconds:* `created` and `updated` are written as `2026-12-28T22:44:01Z`; this replaces the milliseconds of the perf spike lines and of the recommendation 7.0020 (iii). Two writes within the same second leave `updated` unchanged, so `updated` cannot tell whether an entity changed; the ETag can. GraphMgr cuts the time to whole seconds and converts it to UTC when it sets the value.
- *No `created_by` and `updated_by`:* GraphMgr runs no git commands, and the user commits at stable states (DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f). A commit therefore shows who committed, not who made each change through the API: the changes of an AI agent or of another person appear under the name of the person who commits, and several changes are combined into one commit. If this is accepted, nothing else is needed.

Owner answers (2026-12-28), on the notes:

- *ETag:* a hash of the stored line, computed and never stored, as recommended. Recommendation for the algorithm (not decided): a fast 64-bit non-cryptographic hash such as XXH3 (`System.IO.Hashing`, a Microsoft package, in the core library; the model assembly keeps no package dependency), shown as 16 hexadecimal characters; a cryptographic hash is not needed, because the ETag detects changes and does not protect against attacks. Owner answer (2026-12-28): XXH3, as recommended.
- *Timestamps:* the decision is changed: `created` and `updated` keep milliseconds, for example `2026-12-28T22:44:01.123Z` (UTC, `Z`), as in the perf spike lines. Two writes within the same millisecond leave `updated` unchanged; the ETag tells them apart.
- *No `created_by` and `updated_by`:* accepted, with the limits of the note above.

Owner answers (2026-12-30, after the independent review), ETag and timestamps:

- A write without an ETag is allowed; the last write wins, as before.
- An update, an add or remove on a list (1.0060) and a delete may carry an ETag; if it does not match the ETag of the stored entity, the write is rejected and nothing changes.
- A write that changes nothing (for example adding a label that is already present) does not rewrite the line; `updated` and the ETag stay the same.
- The hash is computed over the UTF-8 bytes of the stored line without its line ending. A line with a CRLF line ending (for example after a git checkout with `core.autocrlf`) is read as if it ended with LF, so the ETag does not depend on the line ending.
- Timestamps always have three millisecond digits, also when they are zero (`2026-12-28T22:44:01.000Z`).

> **1.0020**: What is a category, and how is the set of categories defined?
>
> *Context:* The owner asked for "categories" and "tags" as separate lists, so the two need a distinct meaning. A common distinction: a category classifies an entity within a governed scheme (few values, defined in advance, possibly hierarchical); a tag is a free, ad-hoc keyword. The perf spike modelled tags as nodes plus edges, which already works with ordinary types.
>
> *Options:* (a) free strings, like tags; (b) a controlled vocabulary: the categories are declared in configuration next to the types, and a write with an unknown category is rejected; (c) hierarchical path values (for example `infrastructure/compute`), so that a filter on `infrastructure` also finds its children; (d) categories as nodes of a category type linked by edges, with no core attribute.
>
> *Recommendation:* (b), with (c)'s path form allowed. Without governance, categories and tags would be the same thing. (d) stays available to users as ordinary types; it costs one edge per assignment and moves classification into traversals. Open sub-point for (b): what happens to stored entities when a category is removed from the vocabulary — the same question as a missing type (QA 6395a109, question 7.0040). The recommendation there (keep the entity, mark it, report it) would apply.

Owner answer (2026-12-28), partial: option (b). Categories work like Atlassian Jira categories: a fixed list of strings, loaded from configuration (for example a JSON file) and emitted into C# code. Labels are the free counterpart (1.0030). Still open: how many categories an entity has; the owner asked for a discussion:

- *Reference point:* in Jira, a category is a project category, and a project has none or one. Jira issues have no categories at all; their multi-valued, governed field is "components".
- *At most one category (0..1):* the categories partition the graph. Counts per category add up to the total, grouping in a UI or a report is unambiguous, and a filter on one category is the whole answer. The cost: an entity that spans two concerns must pick one. Labels or the path form of (c) (one category at a deeper level) carry the rest.
- *Several categories (0..n):* flexible, but the counts overlap. The line between governed categories and labels then rests on the fixed list alone.
- *Exactly one, required:* needs a default category (for example `uncategorised`) for entities created without one, and for lines written outside the API.
- *Stored form:* a list (`categories`) keeps 0..1 and 0..n open, because "at most one" is then a validation rule. A single value (`category`) is simpler, but changing to 0..n later changes the stored format.
- *"Emitted into C# code":* runtime emission (Reflection.Emit at start, like JSON types, REQ 236762c5-58b5-4546-ae8c-b35fa6c2918b) keeps the list editable without a build (REQ 7875b04d-3141-4c52-a613-78c4dcf952ed), but gives user C# code no compile-time symbols. A build-time source generator gives such symbols, but a changed list then needs a new build. The built-in types assembly (7.0030) cannot contain the list, because the list is configuration; it holds the categories as strings, and the core library checks them against the loaded list.

Recommendation for the open point: at most one category, held as a list with a maximum of 1 in the configuration, so that 0..n stays possible without a format change; runtime emission. The C# draft (7.0030) uses a list.

Owner answer (2026-12-28), second part:

- *C# shape (answered) [Replaced 2026-12-29: a category is a plain string, there is no `ICategory` and no `Category` class; see the final shape below]:* the categories loaded from JSON derive from an interface, so they have names at compile time (the interface and the base class) and at run time (the emitted classes). `ICategory` has the single property `Value`. `Category` is the class that wraps the value, implements `ICategory`, and converts implicitly to `string`. C# allows no user-defined conversion on an interface, so `Node` and `Edge` expose the property as `Category`, and the emitted categories derive from `Category`. `Category.Uncategorised` is built in.
- *Cardinality (narrowed, still open):* either a list, built and implemented as a list from the start, or exactly one required category with `Uncategorised` as the default. A list that is limited to one by configuration is rejected as a half measure.
- *Stored size (side note):* the categories could be modelled as string enums to save space in the shard lines.

Analysis of the two remaining options:

- *(A) Exactly one, required, default `Uncategorised`.* Pros: the categories split the graph, so counts per category add up to the total, grouping and navigation are unambiguous, and a filter is a plain equality or an "in" test. The stored form is one value (`"category":"x"`). The SQL index needs one indexable column, not a join table. In memory, every entity holds one reference to a shared instance, instead of an array per entity (about 24 bytes or more per entity, so a few hundred MiB at s12m). There is no empty-versus-absent question. The difference to labels is clear: governed and exclusive, versus free and multiple. This is the Jira model. Cons: an entity that spans two areas must pick one. `Uncategorised` is a value that every configuration must contain and cannot remove. The default can hide missing classification, because "not classified yet" and "classified as uncategorised" look the same. Changing to a list later changes the stored format of every line; GraphMgr runs no migrations, so that would be a rewrite of every shard and one large git diff.
- *(B) A list (0..n), implemented as a list from the start.* Pros: faceted classification (an entity in both `security` and `networking`). The empty list replaces the default value, so no sentinel is needed. The stored format never needs to change. Cons: counts overlap, and grouping puts one entity into several groups. Filters need any, all and none. The SQL index needs a join table. Each entity carries an array. Categories become labels from a fixed list: the governance is the only difference left.
- *Alternatives:* (C) one category that is a path (`infrastructure/compute`): exclusive, but with levels, which covers most "needs two categories" cases that are really a parent and a child; this needs `/` reserved in the value rules now (1.0040), and fits (A) without a format change. (D) a default category per type: the type definition names the category that a new entity of that type gets, instead of `Uncategorised`; this fits (A) and reduces the "hidden default" problem. (E) several exclusive dimensions (facets), each with its own fixed list and exactly one value (for example a domain and a lifecycle): this is how cross-cutting classification usually stays countable; each new dimension is a new attribute, so (A) does not block it. (F) categories as nodes plus edges (option (d) above): available to users with ordinary types.
- *Stored size:* write the value of the configured category, not a number. Numeric codes are unreadable in git diffs and break when the list is reordered. JSON Schema validates string values with `enum`, which is what "string enums" amounts to on disk. Space is saved in two other ways: the configuration chooses short values, and the default `Uncategorised` is omitted from the line (7.0020 (v)), so unclassified entities cost nothing.

Recommendation: (A), exactly one required category with the default `Uncategorised`, combined with (C), the path form reserved in the value rules, and (D), a default category per type, possibly later. Reason: the owner's model is Jira, where the category is governed and exclusive, and labels already give free multiple classification. A second multi-valued list would duplicate labels and lose what makes categories useful: counts that add up, and unambiguous grouping. The format risk of (A) is limited, because the usual need behind "several categories" is a hierarchy (C) or a second dimension (E), and both fit (A) without changing the stored format. The C# draft implements (A) and is marked provisional.

Owner answer (2026-12-28), cardinality: (A), exactly one required category with the default `Uncategorised`. The owner objected to two points of the analysis:

- *Hierarchical paths (C) do not save space:* a path value such as `infrastructure/compute` grows with every level, which defeats the space saving. Consequence: if a hierarchy is wanted, it belongs in the configuration (each category names its parent), and the stored value stays one short key. This gives the hierarchy without longer lines; a filter on a parent expands to its children when the configuration is loaded. (C) in the path form is withdrawn. [Replaced 2026-12-30: there is no hierarchy, also not in the configuration; see the answers of 2026-12-30 below.]
- *Numbers and reordering:* the configuration can be a map from a stored value to a name, so each category has an explicit, stable key; a duplicate key is detected when the configuration is loaded. This removes the reordering argument against numbers.

Remaining comparison of the stored key, number versus short string, with the same configuration map and the same stability rules:

- *Size:* `"category":17,` is 14 bytes; `"category":"infra",` is 19 bytes; `"category":"infrastructure",` is 28 bytes. The mean line of the spike is about 344 bytes for nodes and 272 bytes for edges (`spike/perf/README.md` section 4 at the tag `spike-perf-results`). A number saves 5 bytes per line against a short string key (about 2 %, 60 MB at 12 million lines), or 14 bytes against a long name (about 4 to 5 %, 168 MB). The default `Uncategorised` costs nothing if it is omitted (7.0020 (v)). In memory both are the same: one reference to a shared `Category` instance.
- *Readability:* a number says nothing in a git diff, in a code review or in a hand edit of a shard (REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132; GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde); a reader needs the configuration to know what `17` means. A short string key such as `infra` is readable without it.
- *Stability, for both:* a key must never be reused or reassigned. Otherwise the stored lines that still carry an old key silently change their category. A removed category must therefore stay in the configuration as retired (it cannot be assigned, but it still resolves), or its key must be blocked from reuse. An entity whose key does not resolve is handled like a missing type (QA 6395a109, question 7.0040).
- *C# shape:* with a number, `Value` is an integer and the implicit conversion to `string` gives the number, not the name. The name would need a second property, which changes the "only one property `Value`" shape of `Category`. With a short string key, `Value` stays a string and the shape is unchanged.

Recommendation: a configuration map with explicit, stable short string keys (for example `infra` mapped to the name "Infrastructure"), keys never reused, removed categories kept as retired, a hierarchy (if wanted) as a parent reference in the configuration, and the default omitted from the line. A short string key costs about 2 % of line size against a number and keeps the lines readable.

Owner answer (2026-12-28), stored key: a string. GraphMgr does not limit the length of a category key; the owner accepts the risk of longer lines, so that hierarchical names (for example `infrastructure/compute`) stay possible as keys. The other rules of the recommendation stand as recommendations: an explicit configuration map from key to name, keys never reused, removed categories kept as retired, and the default omitted from the line. [Replaced 2026-12-29 and 2026-12-30: there is no map and there are no retired categories; an unknown category is displayed as it is; see below.]

Owner answer (2026-12-28), emission: at runtime, from the JSON configuration, as plain `Category` objects; no class is emitted per category. Emitting classes would allow a category hierarchy built with inheritance, but there is no requirement for it. GraphMgr also defines a number of built-in categories in code, built with the rest of the program, so that code that uses them is checked at compile time. Every category is in effect a string: two category objects are the same category if their values are equal, whether their classes are the same or not.

Recommendations that follow from this answer (not decided): a key that is defined both as a built-in category and in the configuration stops start-up, like a type name defined twice (DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d); the list of built-in categories beyond `Uncategorised` is still to be defined.

Owner answers (2026-12-28), final shape of categories:

- *Duplicate key:* a category key that is defined twice (twice in the configuration, or both built in and in the configuration) stops start-up.
- *Plain string, no class:* without emission, a category needs no class: it is a string. This replaces the `ICategory` and `Category` shape answered above. The built-in categories are string constants in code (`Categories` in `Biz.Dfch.GraphMgr.Model`), so code that uses them is still checked at compile time.
- *No key-to-name map:* the stored value is the category itself, so the graph can be read without the configuration. The configuration is the list of categories that can be assigned, not a dictionary needed to understand the lines. This withdraws the map of the earlier recommendation.
- *Unknown categories:* a category read from a shard line that is neither built in nor in the configuration is loaded and displayed as it is. The entity stays writable, and its category can be changed. Only a built-in or configured category can be assigned.

Consequences and recommendations (not decided): an API write that leaves an unknown category unchanged is accepted, so other attributes of the entity can still be updated; GraphMgr reports the unknown categories in use, as it reports dangling edges, but does not make anything read-only. Unlike a missing type (QA 6395a109, question 7.0040), an unknown category does not affect the validation of the attributes, so the entity needs no protection. Reusing a removed category is harmless: the value is the category, so a line keeps its meaning.

The name of the default category is still open. Because the default is omitted from the line (7.0020 (v)), its length costs nothing on disk; the name only matters where people and tools read it. Options: `none`, `default`, `uncategorised`, `0`, the empty string. Analysis: `uncategorised` has a British and an American spelling (`uncategorized`), so one of them will be mistyped; `default` reads as "the usual category", not as "no category"; `0` looks like a number and means nothing in a diff; the empty string is indistinguishable from a missing value and fails the "not blank" rule of every other string attribute. Recommendation: `none` — short, one spelling, and it says what it means. The C# draft uses `Categories.None` with the value `none`, marked provisional.

Owner answer (2026-12-28): the default category is `none` (`Categories.None` in the C# draft).

Owner answer (2026-12-28): the built-in categories are `none` (the default) and `system` (`Categories.System` in the C# draft).

Owner answers (2026-12-30, after the independent review), category configuration:

- One list of categories for nodes and edges.
- No restriction of categories per type for now (1.0050 (a)).
- `system` is assignable like any other category and has no special meaning.
- A `/` in a category is an ordinary character: there is no hierarchy, no parent in the configuration and no prefix filter. The parent idea and the retired categories of the earlier recommendations are withdrawn: an unknown category is simply displayed (see the final shape above).
- A hand-written `"category":""` makes the line an invalid line (REQ d20e1a61-7dad-4978-812b-53f35287acf4); a missing key means `none` (7.0020).

> **1.0030**: Is the free-keyword list called "tags" or "labels", and is it a list of strings or a key/value map?
>
> *Context:* "label" already has two meanings close to this design. In this specification it is an example of a type-specific edge attribute, the UML connector label (REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56; QA 797b22c3 question 1.0030). In property-graph databases (for example Neo4j) a label classifies a node much like `type` does. A third meaning: in Kubernetes, labels are a key/value map used in selectors. "Tags" is mostly used for a flat list of keywords.
>
> *Options:* (a) `tags`, a list of strings; (b) `labels`, a list of strings; (c) `labels`, a map of key to value; (d) both: `tags` as a list and `labels` as a map.
>
> *Recommendation:* (a). It avoids the clash with the edge label and with `type`. Structured key/value data is what type-specific attributes are for. If a generic key/value map is needed later, it can be added under its own name without changing `tags`.

Owner answer (2026-12-28): option (b), `labels`, as in Atlassian Jira: free text; a user defines labels freely and assigns zero or more labels to a node or an edge. Consequence: a type-specific edge attribute for the UML connector label (REQ 3d4b0381) must not be named `labels`; with the type-specific attributes nested (7.0010) the names cannot collide. [Replaced 2026-12-29: the layout is flat (7.0010 (b)); the reserved names prevent the collision, and `labels` is one of them.] The value rules (1.0040) still apply to labels.

> **1.0040**: Which values are valid in categories and tags, and how are they normalised?
>
> *Context:* The values become part of every stored line, of the git history (GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde) and of filters. If `Urgent`, `urgent` and ` urgent` are distinct, filters miss matches. The order of the list carries no meaning, but a stored order that changes on every write makes git diffs noisy.
>
> *Points to decide:* character set (for example `[a-z0-9][a-z0-9._-]*`, plus `/` as the separator for category paths, 1.0020); case (lowercase on write, or case kept but compared without case); Unicode normalisation (NFC) and trimming; maximum length per value; maximum count per entity; duplicates; stored order.
>
> *Options:* (a) strict: GraphMgr rejects any value outside the rules; (b) normalising: GraphMgr trims, lowercases and NFC-normalises, then removes duplicates and sorts in ordinal order, and rejects only what normalisation cannot fix; (c) no rules: values are stored as given.
>
> *Recommendation:* (b): lowercase, a restricted character set, at most 64 characters per value, duplicates removed, stored in ordinal order (the same order rule as the lines in a shard, REQ c555b7c1). The limit on the count per entity is open; 32 is a starting point. [Owner answers (2026-12-31, after the second review): no limit on the number of labels per entity; the size of the line bounds it. A limit is added only if the memory measurement needs one.]

Owner input (2026-12-28): category keys are strings without a length limit (1.0020). The owner asked whether categories and labels should be case-sensitive or case-insensitive. Analysis:

- *Case-sensitive (ordinal):* simple and exact; it matches JSON, the `enum` of JSON Schema and git, which are all case-sensitive. Risks: `Infra` and `infra` are two different values; for categories a wrong case is rejected (the list is fixed), which is safe but unfriendly for people and AI agents; for labels both spellings are accepted, and the graph splits into variants that filters do not find together (a known nuisance of Jira labels).
- *Case-insensitive compare, stored as given:* friendly, but the same value appears in several spellings in the shard lines (noise in git diffs), every comparison, hash and index must use the same rule, and the stored spelling of a label depends on who wrote it first.
- *Case-insensitive input, one canonical spelling stored:* the input is matched without regard to case (`StringComparison.OrdinalIgnoreCase`, which avoids culture-specific rules such as the Turkish i), and only the canonical spelling is stored; inside GraphMgr comparisons stay ordinal, because every stored value is already canonical.

Recommendation:

- *Categories:* case-insensitive input, canonical storage. The canonical spelling is the key as configured (or as built in). Loading the configuration rejects two keys that differ only in case, and a key that differs from a built-in key only in case. An API write with `INFRA` stores `infra`. A shard line written outside the API with a wrong case resolves to the category, and the canonical spelling is written the next time that entity is written (5.0010 (b)).
- *Labels:* lowercase on write (`ToLowerInvariant`), then remove duplicates and sort in ordinal order. There is no list that defines a canonical spelling, so lowercase is the only rule that keeps one spelling across the graph. The cost: the display case is lost (`iOS` becomes `ios`).

Owner answer (2026-12-28): labels are lowercase, as recommended; the C# draft implements it. For categories, the owner objected that canonical storage makes the graph understandable only together with the configuration. With the final shape of 1.0020 that no longer holds: the stored value is the category itself, not a key into a map, so every line can be read without the configuration. Canonicalisation then affects only writes: an input that matches a configured or built-in category without regard to case is stored in that category's spelling. Lines that are read are never changed. A line written outside the API with a different case does not match exactly; it is displayed as an unknown category (1.0020) until the entity's category is changed.

Owner answer (2026-12-28): categories are case-insensitive, as recommended. An input that matches a configured or built-in category without regard to case (`StringComparison.OrdinalIgnoreCase`) is stored in that category's spelling. Stored lines are read as they are and never rewritten because of their case. Loading the configuration rejects two keys that differ only in case, and a key that differs from a built-in key only in case.

Owner answer (2026-12-28), character set and length: a label may contain any character that a JSON string in a JSONL line can hold, encoded as UTF-8; there is no practical maximum length. Labels stay lowercase.

Consequences (recorded with the answer; the last two are recommendations, not decisions):

- *SQLite:* the optional SQL index (REQ 74be7451-2b4a-4173-827f-098ccf795fe4) sets no 4 096-character limit. SQLite does not enforce a declared length such as `VARCHAR(n)`, and its maximum string or BLOB length (`SQLITE_MAX_LENGTH`) defaults to 1 000 000 000 bytes; it can be raised at compile time to at most 2 147 483 647 bytes, and lowered at run time (`sqlite3_limit`, `SQLITE_LIMIT_LENGTH`). A .NET string holds about 1 billion characters at most. In practice a label is bounded by the size of its line and by memory, not by SQLite.
- *JSON:* control characters, quotes and backslashes are stored as JSON escapes, so every character can be written. A lone UTF-16 surrogate cannot be encoded as UTF-8; such a value is rejected. The C# draft checks this for labels and for the category.
- *Blank and padded values:* an empty or white-space-only label carries no meaning; the draft rejects it, as recommended. Without trimming, ` urgent` and `urgent` are two labels; the owner's "any character" accepts this.
- *Unicode normalisation:* without NFC, an `é` composed of one code point and one composed of two are different labels that look the same. Recommendation: normalise labels to NFC on write, like the lowercasing; it changes no visible character. Owner answer (2026-12-28): accepted. Labels are normalised to NFC on write; the order is trim, NFC, lowercase, then the checks.

UPDATE: We trim all category and label names from whitespace.

Owner answer (2026-12-28), length: a category and a label have at most 4 096 characters. This replaces "no length limit" for categories (1.0020) and "no practical maximum length" for labels (above). With the trimming of the update above, ` urgent` and `urgent` are the same label; a value that is empty after trimming is rejected.

Owner answer (2026-12-28), counting, as recommended: count Unicode code points, as the `maxLength` keyword of JSON Schema does, so that the C# check and a JSON Schema validation agree; an emoji then counts as one character, not as two UTF-16 code units. The order on write is: trim, lowercase (labels only), reject an empty value, check the length, remove duplicates, sort. [Replaced 2026-12-29 by the NFC answer above: trim, NFC (labels only), lowercase (labels only), reject an empty value, check the length, remove duplicates, sort.] The C# draft implements this.

> **1.0050**: Are categories and tags core attributes of every entity, and can a type constrain them?
>
> *Context:* Core attributes are available to every type, are validated by GraphMgr and can be queried the same way for all types (REQ 2026f706-e8cd-42c7-be67-db7746c16374). Type-specific attributes depend on each type definition (DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d).
>
> *Options:* (a) optional core attributes of every node and edge that no type can constrain; (b) core attributes, and a type may constrain them (for example allowed categories, or at least one category), declared in the JSON envelope or with C# attributes, like the endpoint constraints of REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816; (c) not core: a type opts in.
>
> *Recommendation:* (a) for the first release, with (b) possible later without a format change. (c) loses the generic filter across types, which is the main use of tags.

Every node and edge has `string Category` and `string[] Labels` (REQ 2026f706).

> **1.0060**: How are categories and tags changed through the API: by replacing the whole list, or by adding and removing single values?
>
> *Context:* All attributes except id, type and created are updated in place (REQ 2026f706). With replace-only, two clients that each read an entity and add a different tag lose one of the tags, because there is no revision check (1.0010, issue #35). [Since 2026-12-30 the ETag (1.0010) gives a revision check for every write; add and remove still avoid the race without it.] An add or remove operation runs in the core library under the single write lock (REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2) and cannot lose a concurrent change.
>
> *Options:* (a) replace only, as part of the entity update; (b) replace, plus add and remove operations; (c) (b), plus bulk operations over many entities (for example "tag every node of a filter").
>
> *Recommendation:* (b). Bulk operations (c) write many shards; their atomicity is the same question as a batch write (QA 797b22c3, question 1.0110) and can come later.

Owner remark (2026-12-28): the options and explanations are not understandable.

Explanation, in plain terms (2026-12-28). The question is how a client changes the labels of an entity, and what happens when two clients do it at the same time. Example: a node has the labels `[a]`.

1. Client X reads the node, sees `[a]`, and wants to add `b`.
2. Client Y reads the same node at the same time, also sees `[a]`, and wants to add `c`.

- *(a) Replace only:* a client can only send the complete new list. X sends `[a, b]`, Y sends `[a, c]`. GraphMgr writes one after the other; the second write wins, so the node ends with `[a, c]` and the `b` of X is lost without any error. GraphMgr cannot detect this, because there is no revision number (1.0010). [Since 2026-12-30 a write that carries an ETag detects this and is rejected (1.0010).]
- *(b) Replace, plus add and remove:* in addition to (a), the API offers "add label `b`" and "remove label `a`". GraphMgr applies such an operation to the list as it is stored at that moment, under the write lock. X sends "add `b`", Y sends "add `c`", and the node ends with `[a, b, c]`; nothing is lost.
- *(c) (b), plus bulk:* in addition, one call changes many entities, for example "add the label `urgent` to every node of type `Machine`". It touches many shards, and what happens when it fails half-way is the same open question as a batch write (QA 797b22c3, question 1.0110).

The category has only one value, so for it only "set" exists; the question concerns labels.

Recommendation: (b). (c) can come later.

Owner remark (2026-12-28): every change writes the complete JSONL shard file to disk, so it is always last-wins; what is missing?

Answer: the shard file is written correctly in every case. Writes are serialised by the single write lock, and each one writes a complete, consistent file; "last wins" holds for the file. The loss happens earlier, in what the client sends. With replace-only, the client computes the new list on its side from the copy it read, and sends the result. GraphMgr cannot tell that this result is based on an outdated copy. In the example, Y's `[a, c]` was computed before X's `b` existed, so writing it correctly removes `b`. With "add `c`", the client sends the change instead of the result, and GraphMgr computes the new list itself, under the lock, from the list as stored at that moment, which already contains `b`. The file is still rewritten completely and the last write still wins, but the last write then already contains both changes.

| Step | Replace only | Add/remove |
|---|---|---|
| X and Y read the node | both see `[a]` | both see `[a]` |
| X writes | sends `[a, b]`; stored `[a, b]` | sends "add `b`"; stored `[a, b]` |
| Y writes | sends `[a, c]`; stored `[a, c]`, so `b` is lost | sends "add `c`"; GraphMgr reads `[a, b]` and stores `[a, b, c]` |

The SQL analogy: `UPDATE ... SET counter = 5` (the client computed 5 from an old read) versus `UPDATE ... SET counter = counter + 1` (the database computes it). The same race exists for every other attribute, for example two clients that both edit the description; there the general remedy is a revision number that makes a write based on an outdated copy fail (1.0010, issue #35). For a list, add and remove avoid the race without a revision number.

Owner answer (2026-12-28): option (b), as recommended. The API replaces the whole list of labels, and also adds and removes single labels; the core library applies an add or a remove to the list as stored, under the write lock. Bulk operations (c) can come later.

Owner answer (2026-12-28), scope: the same mechanism applies to `files` and to every list attribute of an entity, built-in or type-specific. Consequences (recommendations, not decided): an add or a remove on a list keeps the rules of that list — labels are canonicalised and sorted; `files` keeps its order, an added URI goes to the end, and an added URI that is already in the list (ordinal comparison) changes nothing; a remove of a value that is not in the list changes nothing and is not an error. Owner answers (2026-12-30, after the independent review): `files` holds no duplicates (ordinal comparison), also after a replace of the whole list; the first occurrence keeps its place. Owner answers (2026-12-31, after the second review), `files`: an add appends the URI at the end; adding a URI that is already in the list changes nothing; removing a URI that is not in the list changes nothing and is not an error. For a type-specific list of objects, a remove compares the JSON values; the core library recognises list attributes from the JSON Schema (`type: array`) or from the C# property type.

> **1.0070**: Which edge shapes are allowed: self-loops, parallel edges, and undirected edges?
>
> *Context:* REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56 has `directed` with a default of true, but no REQ states what an undirected edge means. REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa follows edges "by type and direction". REQ dbf313a2 checks `allowedSrcTypes` against `src` and `allowedDstTypes` against `dst`. Nothing states whether `src` can equal `dst`, or whether two edges of the same type can connect the same pair of nodes.
>
> *Points to decide:* (i) self-loops (`src` = `dst`); (ii) parallel edges of the same type between the same nodes (a multigraph); (iii) for an undirected edge: whether a traversal with a direction filter follows it from both ends; whether the endpoint constraints are checked only as stored or in either orientation; and whether an undirected edge A–B and one B–A count as parallel.
>
> *Recommendation:* (i) allowed; (ii) allowed (UML connectors can repeat), with uniqueness per type as a possible later type constraint; (iii) an undirected edge is followed from both ends whatever the direction filter, the constraints are checked as stored, and A–B and B–A are parallel edges. Open.

OK: (i) (ii) (iii)

Note (2026-12-31): the rules of (iii) now apply per edge type: an edge is undirected when its type is undirected (1.0100), not through a `directed` attribute.

> **1.0080**: Do the rules for `name`, `description` and `attachments` need to be sharpened?
>
> *Context:* `name` is required and `description` is optional (owner decision K1, REQ 2026f706). Both are the input of search (REQ 64d52fab-3260-4d96-aefe-a2e2aa4ad11f, issue #26). `attachments` is a list of absolute URIs on nodes only (REQ 48bb3b36-18a3-44b9-808d-057d9da561e6); the storage-provider model is open for a later DEC. Categories and tags are planned for both nodes and edges, so attachments become the only node-only list.
>
> *Points to decide:* is `name` unique (not at all, per type, or globally); maximum lengths; is `name` a single line; is `description` plain text or Markdown; do edges get `attachments` too; does an attachment stay a bare URI or become an object (for example URI, display name and media type).
>
> *Recommendation:* `name` not unique (the id identifies the entity), a single line of at most 256 characters; `description` multi-line Markdown with a length limit (open); `attachments` unchanged — bare URIs on nodes only — until the storage-provider DEC.

Owner answer (2026-12-28), partial: `name` and `description` have at most 4 096 characters each (counted as in 1.0040). This replaces the 256 characters of the recommendation for `name`.

Owner answer (2026-12-28), rest:

- *`name`:* not unique; required; not blank; no line breaks.
- *`description`:* required, with the empty string `""` as the default; line breaks are allowed.
- *`attachments`:* optional; a list of URIs, not of objects.

Consequences (not decided): "no line breaks" in the draft rejects CR, LF and the other Unicode line separators (U+0085, U+2028, U+2029), so that a name is one line in every viewer. A required `description` with the default `""` changes owner decision K1 of REQ 2026f706-e8cd-42c7-be67-db7746c16374, which calls the description optional; the REQ needs an amendment. Whether `""` is written to the line or omitted as a default is part of 7.0020 (v); omitting it saves space and reads back as `""`.

Owner answers (2026-12-28), follow-up:

- *Owner decision K1:* the change is a technical detail, not a change of intent. Before, `description` was optional; now it is required, but `""` is both its default and a permitted value, so a caller still does not have to provide one. The wording of REQ 2026f706 is aligned when the REQ amendments of this record are made.
- *`attachments` renamed to `files`:* the node attribute is `files`, a list of zero or more URIs (absolute, as before; not objects). REQ 7eeb13d8-c1bd-45b8-8b24-bca94c2998f9 and REQ 48bb3b36-18a3-44b9-808d-057d9da561e6 still use `attachments`; their wording is aligned with the REQ amendments. The C# draft uses `INode.Files` and `Node.Files`.
- *Owner answers (2026-12-30, after the independent review):* `description` is plain text; clients may render it as Markdown, GraphMgr does not interpret it.

Owner notes of 2026-12-28, kept verbatim; they are the input of the answers of this question, and the request to discuss "one or a list" is answered by the answer on `files` (a list):

-- name is not unique. mandatory, cannot be empty or whitespace. Cannot contain CRLF 
-- description is mandatory, but can be empty string or whitespace. Can contain CRLF.
-- attachments: rename to `files`. Only URI, never an object. Optional. Only one or a list? Discuss! Pros, cons, Consequences, Alternatives, your recommendations and why.

> **1.0090**: What is the `status` core attribute of nodes and edges: which values, which default, which rules for a change, and does it change what GraphMgr does?
>
> *Context:* Owner requirement of 2026-12-29: a `status` attribute in the core set of nodes and edges. 1.0010 had listed a lifecycle status as a candidate (option (d)). The category (1.0020) already shows the pattern of a governed string: built-in values, further values from a JSON configuration, case-insensitive input, unknown values displayed as they are. The word "status" is also used for derived, never stored states: the dangling state of an edge (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6, "That second part is a status, not an exclusion"), the read-only state of a shard (REQ d20e1a61-7dad-4978-812b-53f35287acf4) and the missing-type state (QA 6395a109, question 7.0040).
>
> *Points to decide:* (i) the value set; (ii) the default; (iii) rules for a change of status (a workflow); (iv) whether a status changes the behaviour of GraphMgr; (v) the name of the derived states.
>
> *Options for (i):* (a) free text, like labels; (b) one list for all types: built-in values plus values from the JSON configuration, exactly like the category; (c) a list per type, declared in the type definition (as in Atlassian Jira, where statuses belong to the workflow of an issue type); (d) a fixed built-in list only (for example `active`, `deprecated`, `archived`).
>
> *Options for (iii):* (a) any status can follow any status; (b) allowed transitions per type, declared in the type definition (a workflow); the core library rejects a change that is not allowed.
>
> *Options for (iv):* (a) none: the status is data, used only in filters (4.0010); (b) behaviour for built-in values, for example an `archived` entity is read-only or not followed by traversals.
>
> *Recommendation:* (i) (b), the same rules as the category: one string, exactly one per entity, required; built-in values in code, further values from the JSON configuration; a key defined twice stops start-up; input matched without regard to case and stored in the configured spelling; trimmed; at most 4 096 characters; an unknown value read from a line is displayed as it is, and the entity stays writable. A list per type (c) can be added later as a restriction, as 1.0050 (b) does for categories. (ii) the built-in default `active`, omitted from the line like the default category (7.0020 (v)); the built-in values `active` and `archived`. (iii) (a) for the first release; a workflow per type (b) can come later with the type definitions. (iv) (a): GraphMgr attaches no behaviour to any status value, so that a status never makes an entity disappear without the caller asking; "hide archived entities" is a filter (`status` none of `archived`). (v) the derived states are not called `status` in the API, the SQL index or the documents; they are named by what they are (`dangling`, `read_only`, `missing_type`), so that `status` always means the stored attribute.

Owner requirement (2026-12-29): a `status` attribute in the core set of nodes and edges. The C# draft implements the recommendation (`string Status`, default `Statuses.Active`, built-in `Statuses.Archived`), marked provisional. [Replaced 2026-12-29 by the owner answers below: default `""`, no built-in values; the draft has no `Statuses` class.]

Owner answers (2026-12-29):

- *(i) Value set:* one common set of status values over all node and edge types is very unlikely; either each type enforces its own statuses, or the status is free text. The owner leans towards (c), a list per type, and asked for the assistant's assessment (below).
- *(ii) Default:* the empty string `""`. There are no built-in status values.
- *(iii) Transitions:* (a), any status can follow any status.
- *(iv) Behaviour:* (a), none; the status is data for filters.
- *(v) Naming:* accepted; the derived states are named `dangling`, `read_only` and `missing_type`, never `status`. [Spelling replaced 2026-12-30: `dangling`, `readOnly`, `missingType`, see below.]

Assessment of (i) (recommendation, not decided): (c) fits, and it absorbs the free-text alternative. A type declares its statuses in its definition (an envelope field such as `statuses` for a JSON type, an attribute on the class for a C# type; the names are decided at implementation, DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d). A type that declares no statuses accepts any text, which is the rule REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816 already applies to endpoint constraints (no declaration, no restriction). The built-in `Node` and `Edge` declare none, so their status is free text. Further rules:

- `""` is always allowed and means "no status", whatever the type declares; it is omitted from the line (7.0020 (v)).
- For a type with a declared list, the input is matched against the list without regard to case and stored in the declared spelling, as for categories (1.0040); a value outside the list is rejected.
- A value read from a line that is not in the current list of its type (the list was changed, or the line was edited by hand) is displayed as it is, and the entity stays writable; an update that leaves it unchanged is accepted, as for unknown categories (1.0020). When the type no longer resolves (missing type), its list is unknown, so the status is shown as stored.
- A C# type inherits the declared statuses of its base type unless it declares its own; a JSON type derives from `Node` or `Edge` and declares its own or none.
- Changing the declared list is a change of the type definition, so it follows the type evolution rules of QA 6395a109 (questions 7.0020 and 7.0070).
- A status filter (4.0010) compares strings across types; the same value can mean different things in different types, so a filter on status is most useful together with a type filter.

The C# draft follows this: `string Status`, default `""`, trimmed, at most 4 096 characters, no built-in values; the check against the declared list of a type is the job of the core library.

Owner answers (2026-12-30, after the independent review):

- *(i) Value set:* (c), as assessed above: a type may declare its statuses; GraphMgr then accepts only those and `""`, matched without regard to case and stored in the declared spelling; a type that declares none accepts any text, as the built-in `Node` and `Edge`. The names of the envelope field and of the C# attribute are decided at implementation (DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d).
- *(v) Spelling of the derived states:* camelCase like every key GraphMgr defines (7.0020): `dangling`, `readOnly`, `missingType`.
- *Status filters:* the same operators as the category (4.0010): "is" and "one of".

Owner answers (2026-12-31, after the second review), status details (confirming the assessment above):

- The status is trimmed and has at most 4 096 code points, like the category.
- For a type that declares statuses: `""` is always allowed; a value outside the declared list is rejected; the input is matched without regard to case and stored in the declared spelling; a stored value that is not (or no longer) declared is displayed as it is, and the entity stays writable (an update that keeps it is accepted); a C# type inherits the declared statuses of its base type unless it declares its own; a change of the declared list is a change of the type definition and follows the type evolution rules (QA 6395a109).
- Status filters match without regard to case, like category filters (4.0010).

> **1.0100**: Is `directed` an attribute of every edge, or a property of the edge type?
>
> *Context:* REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56 gives every edge the core attribute `directed` with the default `true` (owner decision of 2026-12-22); 1.0070 decided what an undirected edge means. Owner remark of 2026-12-31: with `src` and `dst` every edge has a direction, so `directed = false` is an exception, and an attribute for an exception is not wanted; an application knows from the edge type that an edge is not directed (for example a UML connector); an interface derived from `IEdge` could mark undirected edge types.
>
> *Options:* (a) keep the attribute per edge; (b) a property of the edge type: a marker interface for C# types and a flag in the envelope for JSON types.
>
> *Recommendation:* (b). Directedness belongs to the kind of relation, not to the single edge; (a) allows edges of one type to differ, which has no meaning. Name the interface `IUndirectedEdge` ("undirected" is the term of graph theory). The rules of 1.0070 apply per type.

Owner answers (2026-12-31): (b), with the recommended details:

- There is no `directed` attribute. Every edge is directed from `src` to `dst`, unless its type is undirected.
- A C# edge type is undirected by implementing the marker interface `IUndirectedEdge : IEdge` (no members); subtypes inherit it. A JSON edge type is undirected by a flag in its envelope (for example `"undirected": true`; the name is decided at implementation, DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d); the class generated for it implements `IUndirectedEdge`.
- An edge whose type does not resolve (missing type) is treated as directed, as stored.
- The rules of 1.0070 (iii) apply to the edges of an undirected type: `src` and `dst` are stored, their order has no meaning; the edge is followed from both ends and counted as incoming and outgoing (4.0010); its endpoint constraints are checked as stored; A–B and B–A are parallel edges.
- `directed` stays a reserved name (7.0010).

## Performance Efficiency

> **2.0010**: What do categories and tags cost in memory and at start, and how are they held?
>
> *Context:* The spike objects used 340 to 470 bytes per entity (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 5.5 and 7.4); REQ 236762c5-58b5-4546-ae8c-b35fa6c2918b checks the generated classes against that figure. At s12m, a list of strings on every entity is 12 million lists. The set of distinct values is expected to be small compared with the number of entities.
>
> *Options:* (a) a plain list of strings per entity; (b) interned strings and an immutable sorted array per entity, with a shared empty array for entities without values; (c) (b), plus an inverted index from value to entities, kept up to date on every write and reload.
>
> *Recommendation:* (b), measured at implementation against the spike figures. (c) depends on the query operations (4.0010, issue #27).

(b) as recommended

Note (2026-12-29): 4.0010 part 4 adds the inverted index of option (c) for labels and categories; 2.0010 (b) holds for the values themselves.

## Compatibility

## Interaction Capability

> **4.0010**: How are categories and tags used in reads and queries?
>
> *Context:* Query operations are open (issue #27, QA 797b22c3 question 4.0040). Traversals filter by node and edge type (REQ 82eed120). The optional SQL index has core columns plus a JSON column for type-specific attributes (REQ 74be7451-2b4a-4173-827f-098ccf795fe4). The search design is open (issue #26).
>
> *Points to decide:* filters on list and get operations (any of, all of, none of; prefix match for category paths); category and tag filters in traversals; how the SQL index holds them (a JSON array column, or separate tables such as `entity_tags(entity_id, kind, value)` that SQL can index and join); whether lexical search includes them; an operation that lists the values in use with their counts.
>
> *Recommendation:* any-of and all-of filters on list operations and in traversals; separate tables in the SQL index; a values-in-use listing. Feed this question into issue #27 and the search question into issue #26.

Owner remark (2026-12-28): the question is not clear; a walk-through with pros, cons, consequences, alternatives and a recommendation was requested.

Walk-through (2026-12-28). Categories and labels are only useful if a reader can ask for them: "all nodes with the label `urgent`", "all edges of the category `infra`". The question is which such questions GraphMgr answers, and how. It has five parts.

*Part 1 — filters in list operations.* A list operation returns the entities that match a filter (today: by type). The filter can also name a category or labels.

- Category (one value per entity): "category is `x`" and "category is one of `x`, `y`". Matching follows the input rule of 1.0040 (case-insensitive), so `INFRA` finds `infra`.
- Labels (zero or more per entity): (a) *any of* `[a, b]`, the entity has `a` or `b`; (b) *all of* `[a, b]`, it has both; (c) *none of* `[a, b]`, it has neither. The filter input is canonicalised like stored labels (trim, NFC, lowercase), so the comparison is exact.
- Pros: the main use of labels; easy to explain. Cons: every combination is API surface that the REST API, the MCP server and the CLI must expose. Alternative: only "any of", and everything else in SQL (part 3). Recommendation: any of and all of for labels, equality and "one of" for the category, combined with the type filter by AND; "none of" later.

*Part 2 — the same filters in traversals.* A traversal walks from a start node along edges (REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa) and today filters only by type. With the filters of part 1, a traversal can, for example, follow only edges of the category `infra`, or return only nodes with the label `prod`.

- Pros: one filter model for lists and traversals, no second syntax. Cons: a filter on a traversal changes which part of the graph is reached; the documentation must say whether a node that fails the filter is only hidden from the result or also not walked through. Recommendation: the same filter object as in part 1; a node or edge that fails the filter is not walked through (the simpler and cheaper rule).

*Part 3 — the optional SQL index.* REQ 74be7451-2b4a-4173-827f-098ccf795fe4 offers read-only SQL over `nodes` and `edges` tables.

- Category: one column `category` with an SQL index. No alternative is needed.
- Labels: (a) a JSON array column; a query uses `json_each`, which SQLite cannot index, so every query scans all rows; (b) a separate table `entity_labels(entity_id, kind, label)` with an SQL index on `label`; a query is a join, and SQLite finds the rows through the index.
- Recommendation: (b). Consequence: the index has one more table to keep in step on every write and reload; its size grows with the number of label assignments.

*Part 4 — in-memory index for labels and categories.* The API queries run on the in-memory objects, not on SQL (DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9), and the SQL index can be switched off. Without help, "all nodes with the label `urgent`" checks every one of up to 12 million entities.

- (a) Scan: no extra memory and no extra code; every filter query reads all entities of the kind, which is too slow for an interactive tool at s12m (estimate, not measured: tens to hundreds of milliseconds per query). (b) Inverted index: a map from each label and each category to the entities that carry it, kept in step on every write and reload and rebuilt at start like the rest of the derived state (REQ 06f32855-c050-4fcd-8538-a3550ccff070); a query reads only the matching entities. Cost (estimate): one entry per label assignment and one per entity for the category, a few hundred MiB at s12m with two labels per entity.
- Recommendation: (b), with its memory measured at implementation against a memory budget per entity, which is still open (the perf spike objects used 340 to 470 bytes per entity, 2.0010; REQ 236762c5-58b5-4546-ae8c-b35fa6c2918b). Filtering by labels and categories is their main use, and a scan of every entity per query is the wrong default for an interactive tool.

*Part 5 — the values in use.* Labels are free text, so near-duplicates appear (`prod`, `production`). An operation that lists every label in use with the number of entities that carry it lets people and AI agents reuse an existing label instead of inventing a new one; for categories it lists the configured ones with their counts, plus the unknown categories found in the lines (1.0020).

- Pros: cheap with the inverted index of part 4 (its keys and their counts); directly useful for autocomplete in the CLI and the TUI and for agents. Cons: one more operation. Recommendation: yes.

*Search (issue #26):* whether a lexical search over name and description also matches labels and categories belongs to the search design; recommendation: labels and the category as exact terms, so a search for `urgent` also finds entities labelled `urgent`.

Overall recommendation: parts 1 to 5 as recommended above. They feed the query operations of issue #27; this record answers only what categories and labels need.

Owner answers (2026-12-28): parts 1 to 5 as recommended: (1) filters on list operations; (2) the same filter object in traversals, and an entity that fails the filter is not walked through; (3) labels in a separate table of the SQL index; (4) an in-memory inverted index for labels and categories; (5) an operation that lists the values in use with their counts. The owner asked why "none of" comes later, and added two kinds of filters: filters based on edges (has, any of, has incoming, has outgoing) and filters for durations.

- *"None of" (answer):* there was no strong reason; "later" only kept the first API small. With the inverted index of part 4, "none of" is a set difference and costs no more than "any of". Recommendation, changed: "none of" in the first set of filters, for labels and for the category ("is not", "is none of").
- *Edge-based filters on nodes (recommendation, not decided):* a node filter can require that the node has an edge, optionally of a type or of one of several types (any of), and in a direction: any, incoming (the node is `dst`) or outgoing (the node is `src`). The edge part reuses the filter object, so it can also name the edge's category and labels, for example "has an outgoing edge of type `RunsOn` with the label `prod`". Negation comes from "none of": "has no outgoing edge of type `RunsOn`", or "has no edge at all" for unconnected nodes. Rules: an undirected edge counts as both incoming and outgoing (as in traversals, 1.0070); a dangling edge does not count, because traversals do not follow it (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6). Cost: the in-memory adjacency lists that traversals need already answer "has an edge" per node, so no further index is needed. Limit: the filter looks at the node's own edges only (one hop); a condition on the node at the other end, or further away, is a traversal (part 2), not a filter.
- *Duration filters (recommendation, not decided; the owner's meaning is assumed and is to be confirmed):* filters on `created` and `updated` (1.0010): before, after and between absolute times (RFC 3339 / ISO 8601, UTC), and relative to the time of the query with an ISO 8601 duration, for example "updated within `P7D`" (the last seven days) or "created more than `PT1H`" ago. The time of the query is taken once per query, so every entity of the result is compared with the same "now". Cost: a scan of the timestamps of the candidates; combined with other filters it reads few entities, alone it reads all of them; an index sorted by `updated` is added only if measurement needs it. Filters on type-specific date or duration attributes are not part of this: they need knowledge of the type and belong to the SQL index or to a later question.

Owner question (2026-12-29): what is "none of" meant to be?

Explanation: "none of" is the exclusion filter, the counterpart of "any of". "Any of `[a, b]`" keeps the entities that have at least one of the values; "none of `[a, b]`" keeps the entities that have none of them, and drops every entity that has at least one.

- Labels: "labels none of `[draft, deprecated]`" returns every entity that carries neither label; an entity without any label also matches. Combined with "any of": "labels any of `[prod]` and none of `[deprecated]`" returns the production entities that are not deprecated.
- Category and status (one value per entity): "category none of `[x, y]`" means the category is neither `x` nor `y`; with one value it is "is not `x`". Example: "status none of `[closed]`" hides closed entities without listing every other status.
- Edges (the edge-based node filters above): "has none of the edge types `[RunsOn]`, outgoing" returns the nodes without an outgoing `RunsOn` edge; "has no edge" returns the unconnected nodes.
- Edge cases: "none of `[]`" (an empty list) excludes nothing; it matches every entity.

Without "none of", a caller who wants to exclude something must list every value it wants to keep, which is impossible for free-text labels and for statuses that differ per type.

Owner answer (2026-12-29): "none of" comes later, not in the first set of filters.

Owner answers (2026-12-29):

- *Edge-based node filters:* confirmed in general. In addition, finding a node that has no edge at all is required ("should"); the owner asked whether the proposal covers it, or whether it needs "none of".
- *Owner answer (2026-12-31, final review of FEAT feat-48-node-edge-spec), finding B9:* the labels table of part 3 is decided; its name (`entity_labels` in the walk-through) and its columns are an example, decided at implementation.
- *Duration filters:* confirmed as described: absolute and relative (ISO 8601 duration) filters on `created` and `updated`. Date or duration attributes of custom types are not filters of the core library; they are queried through the SQL index (REQ 74be7451-2b4a-4173-827f-098ccf795fe4).

Answer on nodes without edges: the proposal as written does not cover it, because "has an edge" can only require an edge, and its negation was to come from "none of". It does not need the general "none of" over values, though. Recommendation (not decided): an edge count instead of a yes/no test. The edge part of a node filter compares the number of the node's edges with a number, with the same optional type, direction and edge filter as before:

- `edges = 0`: the node has no edge at all;
- `edges(incoming) = 0`: no incoming edge, for example the roots of a hierarchy;
- `edges(outgoing, type RunsOn) = 0`: no outgoing `RunsOn` edge;
- `edges >= 1`: the node has an edge, the former "has";
- `edges > 100`: nodes with many edges.

It costs nothing extra: the in-memory adjacency lists that traversals need already hold each node's edges, so the count is the length of a list, or a count over that list when a type or an edge filter applies. Dangling edges are not counted, as for traversals (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6); a node whose only edges are dangling therefore counts as having no edge, and the dangling-edge report (REQ e3883e45) lists those edges. "None of" over labels, category and status stays deferred.

Term: "dangling" is taken (a dangling edge, REQ e3883e45; the derived state `dangling`, 1.0090 (v)). Recommendation: "isolated node", the graph-theory term for a node without edges.

Owner answer (2026-12-29): the edge count instead of a yes/no test, as recommended. For the term, the owner suggested "island node".

Note on the term (not decided): in graph usage an "island" usually means a group of nodes that are connected among themselves but not to the rest of the graph (a separate connected component), which can hold many nodes; "isolated node" (degree 0) means exactly one node without edges. If GraphMgr later offers a query for such groups, "island" would be the natural name for it. Recommendation: "isolated node" for `edges = 0`, and "island" kept for a possible component query.

Owner answer (2026-12-29): "isolated node" for a node without edges (`edges = 0`); "island" stays free for a possible later query of separate connected components.

Owner answers (2026-12-30, after the independent review): status filters use the same operators as the category, "is" and "one of" (1.0090).

## Reliability

> **5.0010**: How does GraphMgr treat a line written outside the API that is valid but not in canonical form, or that has unknown properties?
>
> *Context:* Hand edits and git operations change lines outside the API (REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132). Examples: tags not sorted or not lowercase (1.0040), a timestamp with an offset instead of `Z` (7.0020), properties in a different order, a top-level property that no rule knows. An invalid line makes its shard read-only (REQ d20e1a61-7dad-4978-812b-53f35287acf4). An API write rewrites the whole shard (REQ c555b7c1); a dangling edge line is written back unchanged (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6). If the rewrite brought every line of the shard into canonical form, one API write would show changes to lines it did not touch in the git diff.
>
> *Options:* (a) strict: a non-canonical line is an invalid line; (b) lenient on read and canonical on write: the written entity is stored in canonical form, and every other line of the shard is written back byte for byte; (c) lenient on read, and every line of a rewritten shard is stored in canonical form. Unknown top-level properties, separately: (x) an invalid line; (y) kept and written back.
>
> *Recommendation:* (b) and (x). (b) keeps the git diff to the entity that was written. It requires that GraphMgr keeps the raw line of every entity not written, or that serialisation reproduces the stored line exactly; this has a memory cost (2.0010) to check at implementation. (x) stops a misspelt core attribute from being stored without any warning.

Owner answer (2026-12-29): (b) and (x), as recommended. A line written outside the API that is valid but not in canonical form is accepted; an API write stores the written entity in canonical form and writes every other line of the shard back byte for byte. A top-level property that is neither a core attribute nor declared by the entity's type makes the line an invalid line (REQ d20e1a61-7dad-4978-812b-53f35287acf4). Consequence with the flat layout of 7.0010 (decided 2026-12-29): the check needs the type definition; for an entity whose type does not resolve (missing type, QA 6395a109, question 7.0040), the properties cannot be checked, so the line is kept as it is.

Owner answer (2026-12-31, final review of FEAT feat-48-node-edge-spec), finding B5: "written back byte for byte" covers the content of each line that a write does not change; when GraphMgr rewrites a shard, it writes LF line endings and sorts the lines by id, so a shard with CRLF line endings or lines out of order changes only in its line endings and line order.

Owner answers (2026-12-31, after the second review), a write that changes nothing: GraphMgr first checks the ETag, if the write carries one (a mismatch rejects the write). Then, if the values of the entity do not change, the line is not rewritten, even if its stored form is not canonical; `updated` and the ETag stay the same. A hand-edited, non-canonical line is therefore brought into canonical form only by a write that changes a value.

## Security

## Maintainability

> **7.0010**: Are the type-specific attributes nested under one key in the stored line, or are they top-level properties next to the core attributes?
>
> *Context:* The spike nested them under `attrs` (see Raw Requirements); no REQ fixes this. The SQL index already separates core columns from one JSON column for the type-specific attributes (REQ 74be7451). Adding `categories` and `tags` as core attributes shows the risk of the flat layout: any existing type with a property of the same name collides with the new core attribute.
>
> *Options:* (a) nested under one key — the name is to be chosen: `attrs` as in the spike, `attributes` or `properties`; (b) flat, with a list of reserved names that GraphMgr checks when it loads the types, and that grows with every new core attribute.
>
> *Recommendation:* (a). New core attributes can then be added without breaking any type. The name is open; `attributes` reads best and matches the wording of the REQs. For C# types, the class can still expose the attributes as ordinary properties; the mapping to the nested key is a serialisation matter (QA 6395a109, questions 7.0080 and 7.0090).

Owner input (2026-12-29): the owner leans towards (b), flat, and asked why the attributes should go under a sub-key.

Comparison:

- *Why a sub-key (a):* (1) the names cannot collide: when GraphMgr adds a core attribute in a later version (as `category`, `labels`, `status` and `files` were added in this record), a type that already has a property of that name keeps working; with (b) such an upgrade refuses to start until the type's property is renamed and its lines are rewritten; (2) the SQL index (REQ 74be7451-2b4a-4173-827f-098ccf795fe4) already has core columns plus one JSON column for the type-specific attributes, which is a 1:1 copy of the sub-key; (3) the check of 5.0010 (x) can tell a misspelt core attribute from a type-specific one without the type definition.
- *Why flat (b):* (1) it matches the C# model: a custom type derives from `Node` or `Edge`, its properties sit next to the inherited core properties, and `System.Text.Json` writes them flat without a custom converter; (2) the JSON Schema of a type describes the whole line directly; (3) a line is shorter (about 15 characters less per line, `"attributes":{}`), and easier to read and to edit by hand; (4) a query reads `$.hostname` instead of `$.attributes.hostname`.
- *What (b) needs:* a list of reserved names, checked when a type is loaded (a type property with a reserved name stops start-up, like a duplicate type name, DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d). The list should be generous now, so that later core attributes come from it: the current core attributes (`id`, `type`, `name`, `description`, `category`, `status`, `labels`, `files`, `src`, `dst`, `directed`, `created`, `updated`) plus names that are likely later (`etag`, `version`, `schemaVersion`, `revision`, `owner`, `createdBy`, `updatedBy`, `deleted`, `links`, `tags`). The residual risk: a core attribute outside the list, added later, breaks the types that use its name.

Recommendation, changed: (b), flat, with the reserved-name list and the start-up check. The core set is now largely settled, which makes collisions less likely, and (b) is the natural shape of the C# model of the draft (`Biz.Dfch.GraphMgr.Model`). The SQL index copies the non-core properties into its JSON column when it loads a line.

Owner answer (2026-12-29): (b), flat. The type-specific attributes are top-level properties of the line, next to the core attributes. Consequence: GraphMgr checks, when it loads a type, that no property of the type has a reserved name, and refuses to start otherwise. The list above is the recommended content of the reserved names; the C# draft holds it as `EntityValues.ReservedNames`.

Owner answer (2026-12-29), reserved names: the list is confirmed; it is of low importance for now and can be extended before the first release. Owner answers (2026-12-30, after the independent review): the list is frozen at the first release, because a name added later would break every type, also every version of a versioned type, that uses it; names are compared without regard to case.

> **7.0020**: What is the canonical serialisation of a line: property names, property order, timestamps, `schema_version`, and empty values?
>
> *Context:* Property names use two styles today: `schema_version` in REQ 2026f706 is snake_case; `allowedSrcTypes` and `allowedDstTypes` in the type envelope (REQ dbf313a2) are camelCase. The envelope is a different file from the shard lines, but users see both. The spike used UTC timestamps with millisecond precision and `Z`, and an integer `schema_version` (1); QA 6395a109 discusses a semver version in the type string (questions 7.0020, 7.0030, 7.0060). A fixed property order and omitted empty values keep lines short and git diffs stable (REQ cbad3818).
>
> *Points to decide:* (i) one naming style for stored lines and envelopes; (ii) the property order [replaced 2026-12-29: see the owner answers below; the list that follows predates them], for example `id`, `type`, `schema_version`, `name`, `description`, `categories`, `tags`, then `src`, `dst`, `directed` (edge) or `attachments` (node), then `created`, `updated`, and the type-specific attributes last (7.0010); (iii) timestamps in RFC 3339 UTC with millisecond precision and `Z`; (iv) the JSON type of `schema_version`, which follows the answer to QA 6395a109 question 7.0030; (v) absent and empty optional values (omitted, `[]`, or `null`), and whether `"directed": true` is written or left out as the default.
>
> *Recommendation:* (i) snake_case everywhere, which means renaming the envelope keys to `allowed_src_types` and `allowed_dst_types` (the envelope format is still open under DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d); (ii) as listed; (iii) as listed; (iv) open; (v) empty and absent optional values omitted, `null` rejected, `directed` always written. Record the result in a DEC for the line format.

Owner questions (2026-12-29): is `schema_version` needed at all, given a versioned C# namespace? And why snake_case and not camelCase, when `_` costs additional characters?

Answers:

- *`schema_version`:* not needed in the line if the versioned namespace is adopted (QA 6395a109, questions 7.0020 and 7.0030, owner leaning): the version is then part of the `type` string, so a second field only repeats it and can drift from it. Recommendation: drop `schema_version` from the stored line and from the core set (an amendment of REQ 2026f706-e8cd-42c7-be67-db7746c16374); if a caller needs the version, the API derives it from the type string. If the versioned namespace is not adopted, the field is needed, because nothing else in the line says which version of the type definition the line was written for. The two decisions are therefore made together.
- *snake_case or camelCase:* the earlier recommendation followed the existing spelling `schema_version` (REQ 2026f706 and the perf spike lines) and the usual spelling of SQL columns. The owner's objection holds, and the recommendation is changed to camelCase:
  - Without `schema_version`, every core attribute of the line is one word (`id`, `type`, `name`, `description`, `category`, `status`, `labels`, `files`, `src`, `dst`, `directed` [`directed` replaced 2026-12-31: no such attribute, 1.0100], `created`, `updated`, and, before 7.0010 was decided flat, the key of the nested type-specific attributes), so the core line costs no extra character in either style.
  - The style matters for the multi-word keys of the type envelope and of the configuration. The envelope already uses camelCase (`allowedSrcTypes`, `allowedDstTypes`, owner decision K4, REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816), and it sits next to the JSON Schema keywords, which are camelCase (`additionalProperties`, `maxLength`). camelCase is also the default of `System.Text.Json` for web APIs (`JsonSerializerDefaults.Web`), which maps the C# PascalCase properties without attributes, and the common style of REST and JavaScript clients.
  - The SQL index can keep its own column names; it is derived state and maps the keys once.
  - The names of type-specific attributes are chosen by the author of a type and are stored as declared; GraphMgr does not convert them.

  Recommendation, changed: camelCase for every key that GraphMgr defines (line, envelope, configuration, API).

Owner answer (2026-12-29), naming style: camelCase, for every key that GraphMgr defines (line, envelope, configuration, API).

Owner question (2026-12-29): is the property order important, and why not leave it to the JSON serialiser? Answer: a reader does not care, because JSON objects are unordered. The writer must be deterministic: the same entity must give the same bytes, because the ETag is a hash of the line (1.0010) — a different order for the same content changes the ETag and makes a client's conditional write fail without cause — and because a rewrite must not show unchanged lines as changed in git. No particular order is needed. Recommendation: leave the order to the serialiser (`System.Text.Json` writes the C# declaration order), and pin the order of the core attributes with `[JsonPropertyOrder]`, so that a .NET upgrade or a refactoring cannot reorder every line; type-specific attributes keep the order of their definition.

Owner answers (2026-12-29):

- *`schema_version`:* dropped, decided. It is no longer a core attribute and is not written to the line. Consequences: REQ 2026f706-e8cd-42c7-be67-db7746c16374 needs an amendment; QA 6395a109 question 7.0030 is answered by this decision (option (b), drop the field); and, because no field in the line says which version of a type definition the line was written for, a version of a type can only be told apart by its type string, which is the versioned namespace of QA 6395a109 question 7.0020 — that question should be decided accordingly.
- *Property order:* left to the serialiser, with the order of the core attributes pinned by `[JsonPropertyOrder]`, as recommended. The C# draft pins it: `id`, `type`, `name`, `description`, `category`, `status`, `labels`, then `files` (node) or `src`, `dst`, `directed` (edge), then `created`, `updated`; the type-specific attributes follow in the order of their declaration. [Replaced 2026-12-31: there is no `directed` attribute; an edge type is undirected by implementing `IUndirectedEdge`, 1.0100.] `etag` is not written (1.0010).

Still to settle with the serialiser at implementation (not a design question): `System.Text.Json` writes a `DateTimeOffset` with offset zero as `+00:00`; the decided `Z` form (1.0010) needs a converter in the core library. Empty optional values: an empty `description`, `status`, `labels` or `files` is omitted from the line and read back as empty (recommendation (v); `""` is the default of `description` and `status`, 1.0080 and 1.0090).

Owner question (2026-12-29): does "omit empty values" mean `null` instead of `""` and `[]`? Why?

Answer: no, not `null`. "Omit" means that the key is not in the line at all. There are three ways to write an attribute that has its default value (`description` and `status` `""`, `labels` and `files` `[]`, `category` `none`, `directed` `true` [`directed` replaced 2026-12-31: no such attribute, 1.0100]):

- *(a) Always write it:* `"description":"","status":"","labels":[],"files":[]`. Pros: every line has the same keys; a reader without knowledge of the defaults (`jq`, a script, a person) sees every attribute; a JSON Schema can mark every core attribute as required. Cons: the empty values alone cost about 52 bytes per node line (four keys) and 41 bytes per edge line (three keys), about 15 % of a mean line of the perf spike (344 bytes for nodes, 272 for edges), about 0.5 GB at 12 million lines, also in memory while lines are kept raw (5.0010) and in every read; and a core attribute added in a later version must be written into every existing line, so that the next write of each shard shows changes in lines that did not change.
- *(b) Omit it:* the key is left out when the value equals the default, and a missing key is read as the default. Pros: short lines; a line shows only what is set, so a diff shows only real content; a core attribute added later needs no rewrite of existing lines, because a missing key already means its default. Cons: a reader outside GraphMgr must know the defaults; a JSON Schema must not mark these attributes as required; a hand-written `"labels":[]` and an omitted `labels` mean the same, so there are two spellings of one value (accepted on read, 5.0010 (b); GraphMgr writes the omitted form).
- *(c) Write `null`:* rejected. It adds a third state next to "missing" and "empty", every reader must handle it, and the C# properties would become nullable without a meaning for `null`.

Recommendation: (b). Omit every core attribute that has its default value: `description` `""`, `status` `""`, `labels` `[]`, `files` `[]`, `category` `none`, `directed` `true` (this changes the earlier "always write `directed`"). [Replaced 2026-12-31: there is no `directed` attribute; an edge type is undirected by implementing `IUndirectedEdge`, 1.0100.] Always written: `id`, `type`, `name`, `created`, `updated`, and for edges `src` and `dst`. `null` is rejected on read and never written. Type-specific attributes follow their type definition. Implementation note: `System.Text.Json` omits only C# default values (`JsonIgnoreCondition.WhenWritingDefault`), not `""`, an empty array or `none`; the core library needs a small rule in its serialiser options for these attributes.

Owner answer (2026-12-29): (b), omit. A core attribute that has its default value is not written to the line, and a missing key is read as the default; `null` is rejected on read and never written.

> **7.0030**: In which project and namespace do the built-in Node and Edge live?
>
> *Context:* User C# types derive from the built-in Node and Edge (QA 6395a109, question 7.0040), and REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff checks every user type assembly against an allow-list that names "the GraphMgr type API". Only the root namespaces were fixed until now (`Biz.Dfch.GraphMgr.Core`, feat-25-ci-foundation REQ-002; the wrapper prefixes `Rest`, `Mcp`, `Cli`, `Tui`). If type identity is the fully qualified class name (QA 6395a109, question 7.0010, owner leaning (b)), the namespace of a type becomes part of the stored data.
>
> *Options:* (a) in the core library, for example `Biz.Dfch.GraphMgr.Core.Model`; (b) in a separate project with minimal dependencies, which user type assemblies reference instead of the core library.
>
> *Recommendation:* (b). The allow-list rule for user assemblies becomes "may reference `Biz.Dfch.GraphMgr.Types`", and the core library stays out of user code. The built-in types are not put in a versioned namespace, because every type derives from them.

Owner answer (2026-12-28): option (b). The project is `src/Biz.Dfch.GraphMgr.Types` with the namespace `Biz.Dfch.GraphMgr.Types`. It holds the built-in types, and every custom type derives from them. It has its own test project, and its dependencies must be minimal. The draft contains `IEntity`, `INode`, `IEdge`, the base class `Entity` and the classes `Node` and `Edge`, which are not abstract, so that an entity can always be rendered as a Node or an Edge. It depends on the .NET base class library only, and an architecture rule forbids any dependency on another GraphMgr assembly. The open answers of this record are drafted as recommended and marked as provisional in the code.

Owner answer (2026-12-28), rename: the project and the namespace are renamed to `src/Biz.Dfch.GraphMgr.Model` and `Biz.Dfch.GraphMgr.Model`, with the test project `tests/Biz.Dfch.GraphMgr.Model.Tests`. Reason: the namespace `Biz.Dfch.GraphMgr.Types` hid every identifier named `Types` inside the `Biz.Dfch.GraphMgr.*` namespaces, among them `ArchRuleDefinition.Types()` of ArchUnitNET in the architecture tests. "Model" matches GOL 86b457d9-58b0-4c9c-8c53-cf7849a72e75 (a typed node/edge graph model) and is not confused with the DTO `Models` folders of the future REST and MCP wrappers. The architecture rule is `ModelMustNotDependOnOtherGraphMgrAssemblies`.

Owner answers (2026-12-30, after the independent review), type string: the type string of every type is its full .NET name, also for the built-in and the unversioned types: `Biz.Dfch.GraphMgr.Model.Node`, `Biz.Dfch.GraphMgr.Model.Edge`, `Company.Product.Types.V1_0_0.MyNode`. User types use their own namespace, not `Biz.Dfch.GraphMgr.*`. This answers QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 question 7.0010 with option (b).

## Flexibility

## Safety

## More Information

Source: the owner's request of 2026-12-28 to finalise the design of Node and Edge, and the existing specification. The owner answered every question between 2026-12-28 and 2026-12-30; an independent review on 2026-12-30 led to the follow-up answers of that day. The outcomes are listed in question 0.0010.

Decisions in force (as of 2027-01-02; one line per decision, the questions hold the details and the history; "open" marks what is not decided):

- Core attributes of every entity: `id`, `type`, `name`, `description`, `category`, `status`, `labels`, `created`, `updated`; nodes add `files`; edges add `src`, `dst`. No `schema_version`, no `created_by`/`updated_by`, no `directed` (1.0010, 7.0020, 1.0100).
- `type`: the full .NET name of the type, also for the built-in and the unversioned types (`Biz.Dfch.GraphMgr.Model.V1.Node`, `Company.Product.Types.V1.MyNode`); user types use their own namespace, which must not start with `Biz.Dfch.GraphMgr` (plain prefix; a violation stops start-up); renaming or moving a type makes it a new type; versioned types carry their major version `V<major>` (an integer of at least 1 without leading zeros, `^V[1-9]\d*$`; no minor or patch part) as the last segment of their namespace, also for a nested type (`Some.Namespace.V1.Outer+Inner`); no generic entity types; as long as a changed type reads and writes correctly, it can keep the same major version, otherwise the change is breaking and the type gets the next major version; a C# type derives from a fixed version of a built-in type, a JSON type from a fixed version or the latest version, as its envelope declares (owner decisions of 2026-12-31, DEC 5402a723-e5b3-470e-898a-cd19d35ca777, which supersedes DEC 3b3bb6f1-a637-4ab6-bc65-17518bc39105; QA 6395a109 7.0020); user types should be versioned, unversioned types are allowed; a JSON type declares its namespace (not ending in a version segment) and its major version in its envelope, and GraphMgr assembles the type string from them (7.0030; QA 6395a109, 7.0010, 7.0020, 7.0060).
- `name`: required, not blank, one line (no CR, LF, U+0085, U+2028, U+2029), not unique, at most 4 096 code points (1.0080).
- `description`: required, default `""`, plain text (clients may render Markdown), line breaks allowed, at most 4 096 code points (1.0080).
- `category`: exactly one, string, default `none`; built-in `none` and `system`, `system` without special meaning; further values from one JSON configuration for nodes and edges, no restriction per type; only a built-in or configured category can be assigned; duplicate keys (also by case) stop start-up; input matched case-insensitively and stored in the configured spelling; trimmed; at most 4 096 code points; a stored unknown value is displayed as it is, the entity stays writable; `""` makes the line invalid; `/` is an ordinary character, there is no hierarchy (1.0020, 1.0040, 1.0050).
- `status`: exactly one, string, default `""`; trimmed; at most 4 096 code points; a type may declare its statuses, then only those and `""` are accepted, matched case-insensitively and stored in the declared spelling; a type without a declaration accepts any text (the built-in `Node` and `Edge`); a stored undeclared value is displayed, the entity stays writable; C# types inherit declared statuses; a change of the list follows type evolution; any transition; no behaviour (1.0090).
- `labels`: zero or more, no limit on their number; each trimmed, NFC, lowercase (invariant culture), not empty, at most 4 096 code points, no lone surrogates; no duplicates; ordinal order (1.0030, 1.0040).
- Text in general: any character that UTF-8 can encode (a lone surrogate is rejected); lengths counted in Unicode code points (1.0040).
- `files` (nodes): zero or more absolute URIs, no duplicates (ordinal), order kept; an add appends, adding a present URI and removing a missing one change nothing (1.0060, 1.0080).
- `created`, `updated`: UTC, ISO 8601 with three millisecond digits and `Z`; set by GraphMgr (1.0010).
- ETag: XXH3, 64 bits, 16 hex characters, over the UTF-8 bytes of the stored line without its line ending (CRLF read as LF); never stored; optional on every write (update, list add or remove, delete), a mismatch rejects the write; a write that changes no value does not rewrite the line, even a non-canonical one, and changes neither `updated` nor the ETag (1.0010, 5.0010).
- Lists: replace the whole list, or add and remove single values under the write lock, for every list attribute; a remove on a type-specific list of objects compares JSON values; list attributes are recognised from `type: array` or the C# property type; bulk operations later (1.0060).
- Edges: every edge is directed from `src` to `dst` unless its type is undirected; a C# edge type is undirected by implementing the marker interface `IUndirectedEdge` (inherited by subtypes), a JSON edge type by a flag in its envelope (name decided at implementation); an edge whose type does not resolve is treated as directed; self-loops and parallel edges allowed; an undirected edge is followed from both ends and counted as incoming and outgoing, its constraints are checked as stored, undirected A–B and B–A are parallel edges (1.0070, 1.0100).
- Line format: flat; camelCase keys; core order pinned (`id`, `type`, `name`, `description`, `category`, `status`, `labels`, `files` or `src`/`dst`, `created`, `updated`), type-specific attributes after them in declaration order; default values omitted (`description`, `status` `""`, `labels`, `files` `[]`, `category` `none`), `null` rejected; reserved names, compared without case, frozen at the first release (7.0010, 7.0020).
- Hand-edited lines: valid but non-canonical lines accepted; an unknown top-level property makes the line invalid (not checkable for a missing type, then the line is kept); the content of the other lines of a rewritten shard is written back byte for byte, and a rewrite writes LF line endings and sorts the lines by id (5.0010).
- Filters: labels any-of and all-of (input canonicalised like stored labels); category and status "is" and "one of", case-insensitive; edge count by type, direction and edge filter, dangling edges not counted (`edges = 0` finds an isolated node; "island" kept for a later component query); `created`/`updated` absolute and relative (ISO 8601 durations); AND-combined; the same filter in traversals, an entity that fails it is not walked through; "none of" later; date attributes of custom types only through the SQL index (4.0010).
- Indexes and memory: interned strings and immutable sorted arrays with a shared empty array; an in-memory inverted index for labels and categories; a labels table in the SQL index (its name and columns decided at implementation); a values-in-use operation with counts; open: the memory budget per entity (2.0010, 4.0010).
- Derived states, never stored and never called "status": `dangling`, `readOnly`, `missingType` (1.0090).
- Built-in types in the assembly `Biz.Dfch.GraphMgr.Model`, namespace `Biz.Dfch.GraphMgr.Model.V1` (versioned, owner decision of 2026-12-31, DEC 5402a723-e5b3-470e-898a-cd19d35ca777; the helpers `Categories` and `EntityValues` stay in `Biz.Dfch.GraphMgr.Model`), BCL only, enforced by the architecture rule `ModelMustNotDependOnOtherGraphMgrAssemblies`; `Node` and `Edge` are not abstract; custom types derive from `Node` or `Edge` (7.0030); entities are immutable after construction (init accessors, enforced also for custom types), and the writer uses copy-on-write (owner decisions of 2027-01-01 and 2027-01-02, DEC ad34e8d1-ba76-4176-affc-31f843d94961); all versions of the built-in types are in the one assembly `Biz.Dfch.GraphMgr.Model`; an entity whose type does not resolve keeps its type string, is marked `missingType`, and can be neither changed nor deleted, also not through a cascade delete (REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0, QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0040, DEC 5402a723-e5b3-470e-898a-cd19d35ca777).

Related artifacts:

- REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity
- REQ 7eeb13d8-c1bd-45b8-8b24-bca94c2998f9: Node Entity with Core and Type-Specific Attributes
- REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56: Edge as First-Class Stored Entity
- REQ 0bdb2cfa-6c79-41e7-988e-c973a2124cc8: Id Allocation
- REQ 48bb3b36-18a3-44b9-808d-057d9da561e6: Files by URI
- REQ c7f59a15-31f8-4f10-adc4-becd73deb675: Referential Integrity at Edge Write Time
- REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816: Edge Type Endpoint Constraints
- REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6: Dangling Edges
- REQ d20e1a61-7dad-4978-812b-53f35287acf4: Per-Line Parse and Validation Failure Isolation
- REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53: Sharded JSONL Storage Layout
- REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86: Deterministic Plain-Text Storage of All Entities
- REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132: Tolerance of Out-of-Band Manual Edits and Git Operations
- REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2: Single Writer Lock
- REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa: Multi-Hop Traversal on the In-Memory Graph
- REQ 74be7451-2b4a-4173-827f-098ccf795fe4: Optional Read-Only SQL Query Index
- REQ 64d52fab-3260-4d96-aefe-a2e2aa4ad11f: Similarity Search over Name and Description
- REQ 236762c5-58b5-4546-ae8c-b35fa6c2918b: Classes from JSON Schema
- DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d: Type Definitions: JSON Schema or C# Class per Type, Never Both
- DEC 0256d6fe-e130-4d77-a48c-2201ef13b856: Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards
- GOL 86b457d9-58b0-4c9c-8c53-cf7849a72e75: Provide a Generic, Extensible Typed Node/Edge Graph Model
- GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde: Keep Graph Data Precisely Trackable in Version Control
- QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517: GraphMgr Type Definition and Evolution — Elicitation Q&A (2026-12-27/28)
- QA 797b22c3-dd5d-4a66-ac74-64a1f1ce36ee: Node/Link Graph Architecture — Elicitation Q&A (2026-10-10/11)
- TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d: Perf Spike: Comparison
- GitHub issues #26 (search), #27 (query operations), #29 (type evolution), #35 (concurrency semantics)
