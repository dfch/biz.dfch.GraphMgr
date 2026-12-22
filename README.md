# GraphMgr perf spike: raw run data (archive)

This orphan branch holds the raw run data of the GraphMgr performance spike that is not in the
main history of the repository. It has no history in common with `dev` and is never merged.

- Measured results (JSONL records), the RESULTS.md reports and the comparison are on `dev`,
  tagged `spike-perf-results` (FEAT feat-4-spike-cmp, REQ-008).
- This branch was created by FEAT feat-4-spike-cmp, Task 120.135 (REQ-006, owner decision of
  2026-12-20), so that the data moves with any git mirror.
- Nothing here is needed to read the reports. These are the only per-job launcher logs, driver
  outputs, smoke and probe results, and gate runs, plus the C# `FileSystemWatcher` event counts
  (in the C# job logs).

## Contents

| Folder | Source | Content | Files |
|---|---|---|---|
| `nxt/feat1-gate-120` … `feat1-gate-145` | FEAT feat-1-spike-cs, phase gates | gate runs, smoke and negative tests, quick results | 1 947 |
| `nxt/feat1-p150` | FEAT feat-1-spike-cs, Phase 150 | C# full-run driver output, probe and smoke runs, launcher logs (`full/`), smoke and probe results removed from the repository | 9 003 |
| `nxt/feat1-p150-nxt-logs` | FEAT feat-1-spike-cs, Phase 150 | C# job logs of the `nxt` runs | 65 |
| `nxt/feat1-worktree-logs` | FEAT feat-1-spike-cs, feat-2-spike-py, feat-5-spike-dgx2 | per-job logs (`<language>/<host>/logs/<batch>/<job_id>.log`) of the C# runs on `nxt`, `nxt-w8`, `jsys0`, `jsys1` and `dgx2`, and of the Python and shared runs on `dgx2`; ignored by git in `spike/perf/results/` of the `feat-1-spike-cs` worktree, added 2026-12-22 | 29 427 |
| `nxt/feat2-p150` | FEAT feat-2-spike-py, Phase 150 | Python full-run logs (`full-run-logs/`, `full-*`), chain scripts, probe runs; `smoke-probe-results-unpacked/` is the former `smoke-probe-results.tgz` (TSK f4c94fce R4), unpacked | 40 174 |
| `nxt/feat5-170` | FEAT feat-5-spike-dgx2, Phase 170 | C# runs on `dgx2`, smoke and probe results removed from the repository | 2 956 |
| `nxt/feat5-180` | FEAT feat-5-spike-dgx2, Phase 180 | Python runs on `dgx2`, smoke and probe results removed from the repository | 4 194 |
| `remote/dgx2/gen-dgx2` | FEAT feat-5-spike-dgx2, Phase 150 | dataset generation timing files and host values on `dgx2` (the values are in `results/shared/datasets.json`) | 51 |
| `remote/jsys0/remote-run-20261214T063324Z-jsys0-py-probe-write` | FEAT feat-2-spike-py | a probe run left on `jsys0` | 4 |

The `nxt/` folders are copies of `~/graphmgr-spike-data/tmp/<folder>` on `nxt`; the `remote/`
folders come from `~/graphmgr-spike-data/tmp/` on the named host (read-only inventory of `jsys0`,
`jsys1` and `dgx2` on 2026-12-20; nothing else of archive value was found there).
`nxt/feat1-worktree-logs` is the exception: it is a copy of the `logs/` folders in
`spike/perf/results/` of the local `feat-1-spike-cs` worktree on `nxt`, which were found
before that worktree was removed.

## Exclusions and changes

- Left out: `feat1-gate-145/data/sqlite-cache/` (29 MB of SQLite caches, reproducible from the
  datasets) and a `.ruff_cache/` directory.
- Not archived: the datasets and prepared caches on the hosts (reproducible from the fixed seed
  20261213; hashes in `results/shared/hashes/` on `dev`).
- Redacted: a public IP address of an ssh target in three Python job logs
  (`nxt/feat2-p150/full-jsys0/py-write.out`, `full-jsys1/py-m1b-cpython-ft-tp-jsonschema.out`,
  `full-jsys1/py-sqlite-r5.out`), replaced by `<redacted-host>`.
- Before publishing, the data was scanned for tokens, keys, passwords, e-mail addresses, private
  IP addresses and internal host names; nothing else was found.
- `nxt/feat1-worktree-logs` was scanned in the same way on 2026-12-22 before it was added; it
  contains only the short host names and `/home/user/...` and `/work/...` paths, so nothing was
  redacted.
