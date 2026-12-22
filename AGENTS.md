# AGENTS.md

## Project state

- Early stage: `src/biz_dfch_graphmgr/` is a hello-world placeholder; the system is **not implemented yet**. The design is specified in `docs/`, but the storage design is under revision (see Spike below).
- Python >=3.13 (`.python-version`), uv toolchain (`uv_build` backend). No dependencies, no `uv.lock`, no tests, no lint/typecheck config, no CI. Do not assume a test runner or formatter exists.
- Working branch is `dev` (`origin/HEAD`); `main` also exists. Remote: `github.com/dfch/biz.dfch.GraphMgr`.

## Commands

- Run the entrypoint: `uv run biz-dfch-graphmgr` (console script → `biz_dfch_graphmgr:main`).
- Add dependencies with `uv add <pkg>`; commit the resulting `uv.lock` (it is not gitignored).
- `.venv/` is uv-managed (CPython 3.13) and gitignored — never edit it directly.

## docs/ — specmgr-managed specs (source of truth)

- Files use the specmgr sharded layout `docs/<type>/<language>/<uuid[:2]>/<type>-<uuid>-<slug>.md` for `<type>` in `{prb,gol,dec,req,rsk,uc,vcr,qa,tsk}` (English sources under `en/`, e.g. `docs/req/en/0a/req-0acf8b18-....md`). TSKs have no type prefix: `docs/tsk/en/<uuid[:2]>/<uuid>-<slug>.md`. Check placement with `uvx --from 'biz-dfch-specmgr[mcp]' specmgr lint <files...>` (pass files, not a directory). Change them via the specmgr MCP tools (`create_*`, `update`, `edit`, `set_status`, ...), not by hand: ids, frontmatter, and `updated` timestamps are tool-managed.
- `update`/`edit` replace body only (no frontmatter). A document that fails to parse cannot be fixed with the generic `update` tool — use the `repair` skill / doc-repairer agent instead.
- Accepted decisions: `dec-2c4a32c5` (bespoke system, data-driven JSON Schemas) stays valid. `dec-a6235507` (storage layout), `dec-4a3b078a` (derived state) and `dec-3cccd4cb` (change detection) are under revision and will be superseded by `feat-4-spike-cmp`; do not implement storage, change detection or git handling before then.
- `docs/history/` is a verbatim historical record from the old "RelMgr" working name — do not modify it.
- `session-first-conversation-ses_ed8c.md` in the repo root is a local-only raw transcript, excluded by `.gitignore` — never commit it.
- Specs are English only (`en/`); do not create language variants.
- REQ `## Level` holds the ISO/IEC/IEEE 29148 specification kind, not an RFC 2119 word. All GraphMgr requirements use `SRS`; express obligation in the statement wording ("shall").

## diagrams/

- PlantUML sources: `uc/*.puml` (usecase + sequence per UC), `refs/*.puml`, with committed `.svg`/`.png` renders. Keep renders in sync when a `.puml` changes.

## Spike

- The perf spike is complete: the plans in `.specmgr/feat/` (issues #1-#4) evaluated the storage redesign, and `feat-4-spike-cmp` decided it. `spike/` was removed from `dev`; the spike code and the committed results are at the annotated tag `spike-perf-results` (the raw logs outside git are on the orphan branch `archive/spike-perf-raw`). The comparison and the RESULTS reports are TXT documents in `docs/txt/`.
- `spike/perf/README.md` at tag `spike-perf-results` was the binding contract for `feat-1-spike-cs` and `feat-2-spike-py`. The joint run schedule for `feat-1-spike-cs`, `feat-2-spike-py` and `feat-5-spike-dgx2` was TSK `f4c94fce`.

## Planned architecture (parts not under revision)

- One core library is the single write path (ABI); the REST API and MCP server are thin, logic-free wrappers over it.
- Edges are first-class stored entities; referential integrity is enforced at edge write time (a write is rejected if `src`/`dst` does not resolve to an existing node).
