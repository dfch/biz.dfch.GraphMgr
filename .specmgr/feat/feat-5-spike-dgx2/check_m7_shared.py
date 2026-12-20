"""Completeness check of the M7 cells of the RM 13 `shared` rows (FEAT feat-5-spike-dgx2, ACC-012, REQ-017).

Read-only. Committed form of the ad-hoc check of Task 185.100 (`/tmp/feat5-m7check/m7_complete.py`); it is not a
shared script of `spike/perf/scripts/` (RM 16) and changes nothing.

A cell is (host run, size, ratio, shard width, metric, changes, run) of the M7 expansion of RM 13: s1m width 2 and 3
and s12m width 3, ratios 3, 5 and 10; per run `status`, `add`, `commit` and `git_bytes_delta` for 1, 100 and 10 000
changes; `init_add`, `init_commit`, `status_clean` and `baseline_bytes` in every s1m run and in run 1 at s12m; `gc` and
`gc_bytes` in every s1m run (three runs at s1m, three at s12m). A cell is complete when an `ok` record of it exists, or
a covering non-ok record (the metric itself or `run`, RM 12.2). Per (size, ratio, width) the newest batch wins (RM
12.1). 148 cells per ratio, 444 per host run.

    python3 .specmgr/feat/feat-5-spike-dgx2/check_m7_shared.py spike/perf/results/shared [HOST_RUN ...]

Without host runs, all host runs of `spike/perf/scripts/common.py` (`HOST_OF_RUN`) are checked. Exit 0 when every
cell is complete, 1 otherwise. Standard library only.
"""

import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "spike" / "perf" / "scripts"))

from common import HOST_OF_RUN

INIT = ["init_add", "init_commit", "status_clean", "baseline_bytes"]
PER = ["status", "add", "commit", "git_bytes_delta"]
CONFIGS = [("s1m", 2), ("s1m", 3), ("s12m", 3)]
RATIOS = [3, 5, 10]
CHANGES = [1, 100, 10000]
RUNS = [1, 2, 3]

Cell = tuple[str, int | None, int]  # metric, changes, run


def expected(size: str) -> list[Cell]:
    """The M7 cells of one (size, ratio, width) configuration."""
    result: list[Cell] = []
    for run in RUNS:
        if size == "s1m" or run == 1:
            result += [(m, None, run) for m in INIT]
        if size == "s1m":
            result += [(m, None, run) for m in ("gc", "gc_bytes")]
        result += [(m, c, run) for c in CHANGES for m in PER]
    return result


def covered(cell: Cell, recs: list[dict[str, Any]]) -> bool:
    """An ok record of the cell, or a covering non-ok record (RM 12.2)."""
    metric, changes, run = cell
    for r in recs:
        if r["run"] != run:
            continue
        if r["status"] == "ok" and r["metric"] == metric and r["params"]["changes"] == changes:
            return True
        if r["status"] != "ok" and (
            r["metric"] == "run" or (r["metric"] == metric and r["params"]["changes"] in (changes, None))
        ):
            return True
    return False


def check(shared: Path, host_run: str) -> tuple[int, int, int, list[tuple[Any, ...]]]:
    """(expected cells, complete cells, non-ok records, missing cells) of one host run."""
    newest: dict[tuple[str, int, int], list[dict[str, Any]]] = {}
    for path in sorted((shared / host_run).glob("*.jsonl")):  # batch names sort by start time
        per: dict[tuple[str, int, int], list[dict[str, Any]]] = defaultdict(list)
        for line in path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r["measurement"] == "M7":
                per[(r["size"], r["ratio"], r["shard_chars"])].append(r)
        newest.update(per)
    cells = complete = 0
    missing: list[tuple[Any, ...]] = []
    for size, chars in CONFIGS:
        for ratio in RATIOS:
            recs = newest.get((size, ratio, chars), [])
            for cell in expected(size):
                cells += 1
                if covered(cell, recs):
                    complete += 1
                else:
                    missing.append((size, ratio, chars, *cell))
    nonok = sum(1 for recs in newest.values() for r in recs if r["status"] != "ok")
    return cells, complete, nonok, missing


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    shared = Path(sys.argv[1])
    host_runs = sys.argv[2:] or list(HOST_OF_RUN)
    result = 0
    total = total_complete = 0
    for hr in host_runs:
        cells, complete, nonok, missing = check(shared, hr)
        total += cells
        total_complete += complete
        state = "" if not missing else f" (INCOMPLETE: {len(missing)} missing)"
        print(f"{hr}: {complete} of {cells} M7 cells complete{state}; non-ok records {nonok}")
        for m in missing[:10]:
            print(f"  missing (size, ratio, width, metric, changes, run): {m}")
        if len(missing) > 10:
            print(f"  ... and {len(missing) - 10} more")
        if missing:
            result = 1
    verdict = "PASS" if result == 0 else "FAIL"
    print(
        f"{verdict}: {total_complete} of {total} M7 cells complete over {len(host_runs)} host runs "
        f"({', '.join(host_runs)}) in {shared}"
    )
    return result


if __name__ == "__main__":
    sys.exit(main())
