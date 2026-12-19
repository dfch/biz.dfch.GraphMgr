"""Runtime projection of the Python batches from the smoke and probe runs (FEAT feat-2-spike-py Tasks 150.112,
150.115; quick summary (a) of spike/perf/README.md, "RM", section 15; TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0 R3).

Reads the job logs the launcher keeps per batch (``results/python/<host-run>/logs/<batch>/<job_id>.log``: the cell,
the configuration and the start time of every job, warm-ups included). The time of a job is the time from its start
to the start of the next job of the batch (so preparation, eviction or pre-read, a ``prep-cache`` job and the launcher
overhead are included); the last job of a batch counts its own wall time plus the median gap of the batch.

Measured: the wall time per batch and per measurement group (``m1``, ``m1b``, ``write``, ``query``, ``sqlite``).

Projected, per host run and matrix batch (``make_batches.py`` with the same ``--split`` options): for every
configuration, size and process-level series, ``1 + runs`` jobs (RM 9.1) of the estimated job time:

- measured mean job time where the cell was measured (s10k smoke, s100k and s1m-r5-c3 probes), newest batch first;
- s1m of another dataset: the s1m-r5-c3 time of the same measurement, variant, lib and series, scaled by the ratio of
  the s100k times of the two datasets (without an s1m-r5-c3 time: ``t(s10k) + 10 x (t(s100k) - t(s10k))``);
- s12m: ``t(s10k) + 12 x (t(s1m) - t(s10k))`` (linear in entities above the fixed per-process cost);
- the 30-minute cap (RM 9.7): a job projected above 1 800 s counts 1 800 s for the warm-up and run 1, and the rest of
  the configuration at that size is skipped (stop policy), as in the worst case of RM 15;
- a host run without own measurements of a cell uses ``--like HOST_RUN=OTHER`` (for example ``nxt-w8=nxt``).

Host runs are projected only where job logs exist (own or through ``--like``), so the default ``--host-runs`` list
skips a host run without logs.

    "$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/python/batches/project_runtime.py [--results DIR]
        [--host-runs nxt nxt-w8 jsys0 jsys1 dgx2] [--like nxt-w8=nxt] [--split LABEL=KEYS ...] [--json OUT]

Standard library only. Exit code 0.
"""

import argparse
import datetime
import itertools
import json
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
PERF = HERE.parent.parent
sys.path.insert(0, str(HERE))

import make_batches

CAP_S = 1800.0
STARTED = re.compile(r"started: (\S+)")
WALL = re.compile(r"wall ms \(t0 to exit seen\): ([0-9.]+)")
HOST_RUNS = ("nxt", "nxt-w8", "jsys0", "jsys1", "dgx2")  # README 2; dgx2: FEAT feat-5-spike-dgx2


def group_of(meas: str) -> str:
    """Measurement group of RM 15 / TSK R3 (M1b apart)."""
    if meas in ("M1", "M2"):
        return "m1"
    if meas == "M1b":
        return "m1b"
    if meas in ("M3", "M4", "M4b", "M4c"):
        return "write"
    if meas in ("M5", "M6"):
        return "query"
    return "sqlite"


def parse_time(text: str) -> float:
    return datetime.datetime.strptime(text, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=datetime.UTC).timestamp()


def read_batch(log_dir: Path) -> list[dict[str, Any]]:
    """Jobs of one batch in start order: cell, configuration, start time, duration (s)."""
    jobs = []
    for path in log_dir.glob("*.log"):
        if path.name == "remote_run.log":
            continue
        text = path.read_text(errors="replace")
        first = text.split("\n", 1)[0]
        if not first.startswith("cell: "):
            continue
        cell_text, _, cfg_text = first[len("cell: ") :].partition(" config: ")
        m = STARTED.search(text)
        if not m:
            continue
        wall = WALL.search(text)
        jobs.append(
            {
                "cell": json.loads(cell_text),
                "cfg": json.loads(cfg_text),
                "start": parse_time(m.group(1)),
                "wall": float(wall.group(1)) / 1000 if wall else None,
            }
        )
    jobs.sort(key=lambda j: j["start"])
    gaps = [b["start"] - a["start"] for a, b in itertools.pairwise(jobs)]
    tail = statistics.median(gaps) if gaps else 0.0
    for a, b in itertools.pairwise(jobs):
        a["dur"] = b["start"] - a["start"]
    if jobs:
        last = jobs[-1]
        last["dur"] = (last["wall"] or 0.0) + min(tail, 5.0)
    return jobs


def cell_key(cfg: dict[str, Any], size: str, series: dict[str, Any]) -> tuple[Any, ...]:
    return (cfg["measurement"], cfg["variant"], cfg.get("lib", "none"), cfg["ratio"], cfg["shard_chars"], size,
            series.get("cache"), series.get("changes"))  # fmt: skip


def measured(results: Path) -> tuple[dict[str, dict[tuple[Any, ...], float]], dict[str, dict[str, Any]]]:
    """host run -> cell key -> mean job time (s), newest batch first; and per host run the batch wall times."""
    times: dict[str, dict[tuple[Any, ...], float]] = defaultdict(dict)
    walls: dict[str, dict[str, Any]] = defaultdict(dict)
    for hr_dir in sorted(p for p in results.iterdir() if p.is_dir() and p.name in HOST_RUNS):
        batch_dirs = sorted((hr_dir / "logs").glob("*"), reverse=True) if (hr_dir / "logs").is_dir() else []
        for log_dir in batch_dirs:
            jobs = read_batch(log_dir)
            if not jobs:
                continue
            per_cell: dict[tuple[Any, ...], list[float]] = defaultdict(list)
            per_group: dict[str, float] = defaultdict(float)
            for j in jobs:
                per_cell[cell_key(j["cfg"], j["cell"]["size"], j["cell"]["series"])].append(j["dur"])
                per_group[group_of(j["cfg"]["measurement"])] += j["dur"]
            for k, v in per_cell.items():
                times[hr_dir.name].setdefault(k, statistics.fmean(v))
            walls[hr_dir.name][log_dir.name] = {
                "jobs": len(jobs),
                "hours": sum(j["dur"] for j in jobs) / 3600,
                "groups": {g: h / 3600 for g, h in sorted(per_group.items())},
            }
    return times, walls


class Estimator:
    """Job time estimates of one host run."""

    def __init__(self, own: dict[tuple[Any, ...], float], like: dict[tuple[Any, ...], float] | None) -> None:
        self.own = own
        self.like = like or {}
        self.sources: dict[str, int] = defaultdict(int)

    def get(self, key: tuple[Any, ...]) -> float | None:
        if key in self.own:
            return self.own[key]
        return self.like.get(key)

    def job(self, cfg: dict[str, Any], size: str, series: dict[str, Any]) -> float:
        """Estimated time (s) of one job of a cell, before the cap."""
        key = cell_key(cfg, size, series)
        t = self.get(key)
        if t is not None:
            self.sources["measured"] += 1
            return t
        if size == "s12m":
            t10k = self.job(cfg, "s10k", series)
            t1m = self.job(cfg, "s1m", series)
            self.sources["s12m from s1m"] += 1
            return t10k + 12 * max(0.0, t1m - t10k)
        ref = {**cfg, "ratio": make_batches.PROBE_S1M[0], "shard_chars": make_batches.PROBE_S1M[1]}
        if size == "s1m":
            t_ref = self.get(cell_key(ref, "s1m", series))
            a, b = self.get(cell_key(cfg, "s100k", series)), self.get(cell_key(ref, "s100k", series))
            if t_ref is not None and a is not None and b:
                self.sources["s1m scaled from s1m-r5-c3"] += 1
                return t_ref * a / b
            if t_ref is not None:
                self.sources["s1m from s1m-r5-c3"] += 1
                return t_ref
            a100 = self.get(cell_key(cfg, "s100k", series))
            a10 = self.get(cell_key(cfg, "s10k", series)) or 0.0
            if a100 is not None:
                self.sources["s1m from s100k x10"] += 1
                return a10 + 10 * max(0.0, a100 - a10)
        self.sources[f"missing {size}"] += 1
        return 0.0


def project_config(est: Estimator, cfg: dict[str, Any]) -> float:
    """Projected seconds of one configuration with the cap and stop policy (RM 9.1, 9.7)."""
    total = 0.0
    stopped = False
    for size in cfg["sizes"]:
        runs = 3 if size == "s12m" else 5
        for series in cfg["series"]:
            if stopped:
                break
            t = est.job(cfg, size, series)
            if t > CAP_S:
                total += 2 * CAP_S  # warm-up and run 1 at the cap; the rest is skipped
                stopped = True
            else:
                total += (1 + runs) * t
    return total


def main() -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--results", type=Path, default=PERF / "results" / "python")
    parser.add_argument("--host-runs", nargs="+", default=list(HOST_RUNS), choices=HOST_RUNS)
    parser.add_argument("--like", action="append", default=[], help="HOST_RUN=OTHER: fallback measurements")
    parser.add_argument("--split", action="append", default=[], help="as make_batches.py")
    parser.add_argument("--json", type=Path, help="write the projection as JSON")
    args = parser.parse_args()
    times, walls = measured(args.results)
    like = dict(v.split("=", 1) for v in args.like)
    planned = make_batches.batches(make_batches.parse_splits(args.split))
    matrix = {k: v for k, v in planned.items() if not k.startswith((make_batches.SMOKE, make_batches.PROBE))}
    out: dict[str, Any] = {"measured": walls, "projected": {}}
    print("measured wall time per batch (h):")
    for hr in sorted(walls):
        for name, w in sorted(walls[hr].items()):
            groups = ", ".join(f"{g} {h:.2f}" for g, h in w["groups"].items())
            print(f"  {hr:7} {name:44} {w['jobs']:5} jobs {w['hours']:6.2f} h  ({groups})")
    for hr in args.host_runs:
        if hr not in times and hr not in like:
            continue
        est = Estimator(times.get(hr, {}), times.get(like.get(hr, ""), None))
        per_batch = {label: sum(project_config(est, c) for c in cfgs) / 3600 for label, cfgs in matrix.items()}
        m1b = sum(h for label, h in per_batch.items() if label.startswith("py-m1b-"))
        total = sum(per_batch.values())
        out["projected"][hr] = {"batches": per_batch, "m1b": m1b, "rest": total - m1b, "total": total,
                                "sources": dict(est.sources)}  # fmt: skip
        print(f"projection {hr} (fallback {like.get(hr, '-')}): total {total:.1f} h, M1b {m1b:.1f} h, "
              f"rest {total - m1b:.1f} h; estimate sources {dict(est.sources)}")  # fmt: skip
        for label, h in per_batch.items():
            flag = "  > 12 h" if h > 12 else ""
            print(f"  {label:40} {h:7.2f} h{flag}")
    if args.json:
        args.json.write_text(json.dumps(out, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
