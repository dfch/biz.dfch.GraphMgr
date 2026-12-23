# AGENTS.md

## Project state

- Design decided, not implemented yet: `src/biz_dfch_graphmgr/` is a hello-world placeholder. The perf spike settled the storage redesign (see "Accepted decisions" below). Issue #22 (TSK `066a53fa`, `docs/tsk/en/06/`) tracks bringing the remaining specs (UCs, GOLs, PRB, QA, diagrams, README.md) in line with the accepted DECs; until that is done, an accepted DEC overrides any UC, GOL, PRB, QA or diagram that contradicts it.
- Implementation language is C# / .NET 10 (DEC `1b5181b9`). The current Python/uv scaffold (`pyproject.toml`, `.python-version`, `src/biz_dfch_graphmgr/`) is a leftover placeholder; the implementation feature replaces it with a .NET scaffold. No tests, no lint/format config, no CI yet — do not assume a test runner or formatter exists.
- Working branch is `dev` (`origin/HEAD`); `main` also exists. Changes reach `dev` through PRs from feature branches (`feat-<issue>-<slug>`). Remote: `github.com/dfch/biz.dfch.GraphMgr`.

## Commands

- Placeholder only, until the .NET scaffold lands: `uv run biz-dfch-graphmgr` runs the hello-world entrypoint. Do not add Python dependencies or build features on the Python scaffold.
- specmgr lint: `uvx --from 'biz-dfch-specmgr[mcp]' specmgr lint <files...>` (pass files, not a directory).

## docs/ — specmgr-managed specs (source of truth)

- Types: `{prb,gol,dec,req,rsk,uc,vcr,qa,tsk,txt}`, English sources under `docs/<type>/en/<uuid[:2]>/`. Two file-name forms exist side by side: older files carry a type prefix (`<type>-<uuid>-<slug>.md`, e.g. `docs/rsk/en/63/rsk-6342b261-....md`), newer ones do not (`<uuid>-<slug>.md`; specmgr writes all new documents this way, and all TSKs and TXTs use it). Both are valid; do not rename files just to unify the form. Slugs are not renamed when a title changes, so a slug can be out of date — the H1 is authoritative.
- Change documents via the specmgr MCP tools (`create_*`, `update`, `edit`, `set_status`, ...), not by hand: ids, frontmatter and `updated` timestamps are tool-managed. `update`/`edit` replace the body only (no frontmatter). A document that fails to parse cannot be fixed with the generic `update` tool — use the `repair` skill / doc-repairer agent instead.
- `docs/txt/` holds the perf spike reports: the comparison (TXT `477c41a8`) and the RESULTS reports for C#, Python and the shared base.
- `docs/history/` is a verbatim historical record from the old "RelMgr" working name — do not modify it.
- `session-first-conversation-ses_ed8c.md` in the repo root is a local-only raw transcript, excluded by `.gitignore` — never commit it.
- Specs are English only (`en/`); do not create language variants.
- REQ `## Level` holds the ISO/IEC/IEEE 29148 specification kind, not an RFC 2119 word. All GraphMgr requirements use `SRS`; express obligation in the statement wording ("shall").

## Accepted decisions

- Accepted: `2c4a32c5` (bespoke system, specmgr pattern), `1b5181b9` (C# / .NET 10), `0256d6fe` (storage: sharded JSONL), `d44f7a55` (in-memory model, optional read-only SQLite index, full rebuild on start), `1aa08a7f` (change detection: throttled stat sweep plus watcher, failure isolation per line), `9bfe464d` (git: the user commits at stable states), `39d5bf8d` (type definitions: JSON Schema or C# class per type, never both), `ad34e8d1` (single writer).
- Superseded — do not implement: `a6235507` (one file per entity), `4a3b078a` (SQLite + sqlite-vec as the query layer, one commit per write), `3cccd4cb` (git-independent manifest with recursive watch and poll).
- Embeddings / semantic search: design still open (REQ `64d52fab`); no DEC yet.

## Architecture (decided)

- One core library (.NET API) is the single write path. REST API and MCP server are thin, logic-free wrappers over it; they are lower priority and may live in another repository.
- Storage: one line of UTF-8 JSON per entity in `nodes/<prefix>.jsonl` and `edges/<prefix>.jsonl`, `<prefix>` = first 3 characters of the entity's own id (never sharded by `src`/`dst`), lines sorted by id in ordinal order; a write rewrites only the affected shard. Attachments are URIs into separate storage providers, not files in the data directory.
- In memory: the graph is held as objects, rebuilt in parallel from the shards on every start (no cache), validated with JsonSchema.Net under a configurable policy (default: validate all before ready). An optional, switchable, read-only SQLite `:memory:` index serves ad-hoc queries; the API queries run on the objects. Write order: validate, rewrite the shard, update the objects, update the SQL row.
- Writes are serialized by one in-process write lock (including every step of a cascade delete); reads do not take it.
- Types: each type is defined by a JSON Schema (type file with an envelope; edge types name `allowedSrcTypes`/`allowedDstTypes`) or by a C# class loaded from a configured directory, never both — a duplicate type name stops startup. No Native AOT.
- Change detection for edits outside the API: two non-recursive watchers on `nodes/` and `edges/`, debounce 100–300 ms, throttled stat sweep, full sweep on watcher overflow/error or bulk change; reload only the changed shard; ignore own writes. A shard with invalid lines (including merge-conflict markers) is read-only for the API until fixed.
- Git: GraphMgr runs no git commands and makes no commits; the user commits at stable states.
- Edges are first-class stored entities; referential integrity is enforced at edge write time (a write is rejected if `src`/`dst` does not resolve to an existing node). Deleting a node cascades to its edges (REQ `8e0cf285`); edge endpoints are constrained by the allowed source/target node types (REQ `dbf313a2`).

## diagrams/

- `uc/`: per UC a `<id>.usecase.puml` and a `<id>.sequence.puml`, plus `package.puml` over all UCs, each with committed `.svg` and `.png` renders. When a UC changes, regenerate its diagrams and renders in the same commit.
  - Usecase and package diagrams are deterministic: `uvx --from 'biz-dfch-specmgr[mcp]' specmgr diagram uc all` (run in the repo root; never touches `*.sequence.puml`).
  - Sequence diagrams are agent-owned: start from the specmgr `get_uc_sequence_skeleton` tool and replace every `' UNATTRIBUTED` marker line with a message `<sender> -> <receiver>: <text>`.
- `refs/797b22c3-*`: reference graph of QA 797b22c3 as of 2026-11-22, labelled historical; do not maintain it.
- Render through stdin/stdout, so each file keeps its own name (PlantUML otherwise names the output after the diagram title, and the usecase and sequence diagrams of a UC share it): `docker run --rm -i -e PLANTUML_LIMIT_SIZE=16384 plantuml/plantuml:1.2026.10 -tsvg -pipe < x.puml > x.svg` (same with `-tpng`). The size limit avoids PNGs clipped at 4096 px.

## Spike (finished)

- The perf spike (`.specmgr/feat/feat-1` to `feat-5`, all done) is archived at the annotated tag `spike-perf-results` (raw logs on the orphan branch `archive/spike-perf-raw`); `spike/` is not on `dev`. Spec references to `spike/perf/...` resolve only at that tag.
