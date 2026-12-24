---
classification: null
created: '2026-10-13T03:48:10.551+02:00'
id: e1dd6083-cbd6-42da-a285-bf9e80c21d5a
status: draft
type: prb
updated: '2026-12-24T23:03:53.841+01:00'
version: 1.0.0
---

# Generic Typed Node/Edge Graph with Plain-Text Storage under Version Control

The absence of an off-the-shelf system combining a generic typed node/edge graph with git-native text storage and ABI/REST/MCP access is causing the biz.dfch.GraphMgr project to remain unstarted, for the project owner because no surveyed prior-art candidate (binary database, PKM tool, architecture DSL, text graph format, standards-based graph) satisfies all required capabilities at once.

## Current State

### Summary

The required system does not exist as a single packaged product. A design discussion on 2026-10-10/11 surveyed the closest prior art and found partial matches only:

- PKM tools (Obsidian, Foam, Dendron, Logseq, Quartz): node = file, type = frontmatter field, link = wikilink index. Git-friendly and human-editable, but editor ecosystems without an ABI/REST/MCP-governed write path.
- Architecture-as-code DSLs (Structurizr DSL / C4): typed elements plus typed, directed relationships in pure text in git. Domain-locked to software/system architecture.
- "Git for data" databases (TerminusDB, Dolt): git semantics with a real query engine, but the data is not stored as freely editable text files on disk.
- Text-based graph interchange formats (DOT/Graphviz, GraphML, GEXF): genuinely plain text and diffable, but no typed schema system, no API layer, no concurrency control.
- Standards-based graphs (RDF/Turtle + SPARQL via rdflib/Oxigraph): a real typed graph model, text-serializable, but clean diffs only under disciplined stable serialization and a steeper learning curve.
- In-memory/embeddable graph engines (networkx, Kùzu): useful only as a derived index, not as storage.
- The `specmgr` system in the same environment: a working, domain-specific instance of the desired pattern (one markdown file per entity, YAML frontmatter core attributes, per-type validated body, reference tags resolved into directed links, thin MCP transport, per-domain write locks). Proof of feasibility for one fixed domain, not a general-purpose graph manager.

Binary databases are excluded by the core need: precise, reviewable change tracking of every node and edge through git, which line-based diffs on binary blobs cannot provide.

### What Is the Problem?

There is no single tool that manages a generic, extensible typed node/edge graph stored as plain-text, git-native files, with first-class typed directed edges, enforced referential integrity, multi-hop queries, and ABI/REST/MCP access surfaces.

### Why Is It a Problem?

Without it, graph data either lives in a binary database (no semantic diff, no hand-editability) or in ad-hoc text formats (no schema validation, no concurrency control, no query engine, no governed access).

### Where Is the Problem Observed?

In the `biz.dfch.GraphMgr` project, whose purpose is to provide exactly this system.

### Who Is Impacted?

The project owner and every future consumer of the node/edge graph data.

### When Was the Problem First Observed?

2026-10-10, first design session (session `ses_ed8c0da78ffeLB78W5hsXJNOor`).

### How Is the Problem Observed?

A research pass found that every prior-art candidate misses at least one of the five required capabilities: generic typed model, first-class typed edges, text-native git storage, multi-surface API, multi-hop query.

## Gap

Zero packaged products satisfy all five capabilities simultaneously; the closest working example (specmgr) is domain-locked and uses inline reference tags instead of first-class edge entities, so it cannot enforce referential integrity at edge write time.

## Impact

The project cannot start without a settled architecture. The gap forces either adopting a partial tool (losing git-native text storage or generic typing) or building a bespoke system (higher cost, full control).

## Future State

A bespoke `biz.dfch.GraphMgr` system, implemented in C# / .NET 10 (DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff): a generic, extensible typed node/edge graph whose types are defined by JSON Schema or C# class (DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d); one deterministic line of plain text per entity in sharded JSONL files (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856), which work with version control such as git, while GraphMgr itself runs no git and the user commits at stable states (DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f); all access through one core library (.NET API), the single write path, with REST and MCP as thin wrappers of lower priority (REQ 1676df3d-7581-406f-8367-df24cb780bb6, REQ 36c8e9c5-d0dc-4693-a3ec-41edc2811393); hard referential integrity at edge write time; the graph held in memory and rebuilt on every start, with multi-hop traversal on it and an optional read-only SQL query index for ad-hoc queries (DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9); search over name and description (design open in issue #26); and git-independent filesystem change detection that absorbs direct manual edits (DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5).

## References

- `docs/history/first-conversation.md`: curated record of the 2026-10-10/11 design discussion.
- `session-first-conversation-ses_ed8c.md` (repo root, local only, not committed): raw session transcript.

## More Information

- 2026-12-23 (FEAT feat-22-spec-followup, TSK 066a53fa-5f53-4b60-9476-a990cf646b0d items P1 and P2): Future State aligned with the accepted DECs (sharded JSONL instead of one text file per entity in a git repository; core library instead of ABI; in-memory graph with an optional SQL index instead of a rebuildable SQLite query index; search design open); title changed from "Generic Typed Node/Link Graph with Git-Trackable Text Storage" ("edge" as the single term, owner decision of 2026-12-23; "Version Control" as in GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde); references corrected. The problem statement, current state and gap (prior-art survey of 2026-10) are unchanged and keep the wording of 2026-10: "ABI" there means today's core library (.NET API), and "git-native text storage" means plain-text storage that works with git, which GraphMgr itself does not run (DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f).
