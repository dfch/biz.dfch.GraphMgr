"""Job wall times from launcher job logs (scratch tool for feat-1 Task 150.112, not part of the repo).

usage: analyze.py jobs LOGDIR... > jobs.json      one entry per job (warm-up included)
       analyze.py groups jobs.json...           wall time per batch, group, measurement and size
       analyze.py project SMOKE.json PROBE.json... [--host H]   projection per matrix batch
Job time = start of the next job minus start of this job (preparation, eviction, pre-read and prep-cache
included); the last job of a batch: its wall ms plus 0.3 s.
"""

import datetime
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

SIZES = ["s10k", "s100k", "s1m", "s12m"]
N = {"s10k": 1e4, "s100k": 1e5, "s1m": 1e6, "s12m": 12e6}
CAP = 1800.0


def ts(s):
    return datetime.datetime.strptime(s, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=datetime.UTC).timestamp()


def group_of(meas, variant, lib):
    if meas == "M1":
        return "cs-m1"
    if meas == "M1b":
        return f"cs-m1b-{variant}-{lib}"
    if meas in ("M3", "M4", "M4b", "M4c"):
        return "cs-write"
    if meas in ("M5", "M6"):
        return "cs-query"
    return "cs-sqlite"


def parse_dir(d):
    jobs = []
    for f in Path(d).glob("*.log"):
        if f.name == "remote_run.log":
            continue
        t = f.read_text(errors="replace")
        m = re.search(r"^cell: (\{.*?\}) config: (\{.*\})$", t, re.M)
        if not m:
            continue
        cell, cfg = json.loads(m.group(1)), json.loads(m.group(2))
        started = ts(re.search(r"started: (\S+)", t).group(1))
        wall = re.search(r"wall ms \(t0 to exit seen\): ([0-9.]+)", t)
        wd = re.search(r"^watchdog: (\{.*\})$", t, re.M)
        out = re.search(r"^outcome: (\S+); reason: (.*)$", t, re.M)
        jobs.append({
            "batch": Path(d).name, "measurement": cfg["measurement"], "variant": cfg["variant"],
            "lib": cfg.get("lib", "none"), "ratio": cfg["ratio"], "width": cfg["shard_chars"],
            "size": cell["size"], "series": cell["series"], "run": cell["run"], "started": started,
            "wall_ms": float(wall.group(1)) if wall else None,
            "peak_pss": json.loads(wd.group(1)).get("peak_pss_bytes") if wd else None,
            "outcome": out.group(1) if out else None, "reason": out.group(2) if out else None,
            "prep": "prep-cache" in t,
        })
    jobs.sort(key=lambda j: j["started"])
    for a, b in zip(jobs, jobs[1:]):
        a["secs"] = b["started"] - a["started"]
    if jobs:
        last = jobs[-1]
        last["secs"] = (last["wall_ms"] or 0) / 1000 + 0.3
    for j in jobs:
        j["group"] = group_of(j["measurement"], j["variant"], j["lib"])
    return jobs


def cmd_jobs(dirs):
    out = []
    for d in dirs:
        out += parse_dir(d)
    json.dump(out, sys.stdout)


def load(files):
    jobs = []
    for f in files:
        jobs += json.loads(Path(f).read_text())
    return jobs


def cmd_groups(files):
    jobs = load(files)
    by = defaultdict(lambda: [0, 0.0])
    for j in jobs:
        for k in [(j["batch"], "TOTAL", ""), (j["batch"], j["group"], j["size"]),
                  (j["batch"], j["group"] + ":" + j["measurement"] + "/" + j["variant"], j["size"])]:
            by[k][0] += 1
            by[k][1] += j["secs"]
    for k in sorted(by, key=lambda k: (k[0], k[1] != "TOTAL", k[1], SIZES.index(k[2]) if k[2] else 0)):
        n, s = by[k]
        print(f"{k[0]:42} {k[1]:48} {k[2]:6} {n:5} jobs {s:9.1f} s {s / 3600:6.2f} h  {s / n:7.2f} s/job")


def series_key(s):
    return (s.get("cache"), s.get("changes"))


def per_cell(jobs):
    """(meas, variant, lib, ratio, width, size, series) -> mean seconds per job, max pss."""
    acc = defaultdict(list)
    for j in jobs:
        acc[(j["measurement"], j["variant"], j["lib"], j["ratio"], j["width"], j["size"], series_key(j["series"]))].append(j)
    return {k: (sum(x["secs"] for x in v) / len(v), max((x["peak_pss"] or 0) for x in v)) for k, v in acc.items()}


def cmd_project(args):
    smoke, probes = args[0], args[1:]
    cells = per_cell(load([smoke]) + load(probes))
    perf = Path(__file__).resolve()
    batches_dir = Path(sys.argv[0]).resolve().parent  # unused
    bdir = Path("/home/user/src/biz.dfch.GraphMgr.tree/feat-1-spike-cs/spike/perf/dotnet/batches")
    total = defaultdict(float)
    m1b_capped = []
    for f in sorted(bdir.glob("cs-*.json")):
        b = json.loads(f.read_text())
        if b["label"].startswith(("cs-smoke", "cs-probe")):
            continue
        for cfg in b["configurations"]:
            meas, var, lib = cfg["measurement"], cfg["variant"], cfg.get("lib", "none")
            r, w = cfg["ratio"], cfg["shard_chars"]
            for s in cfg.get("series") or [{}]:
                sk = series_key(s)
                # probe dataset factor for this measurement/variant/lib/series: s1m vs s100k on r5-c3
                p100 = cells.get((meas, var, lib, 5, 3, "s100k", sk))
                p1m = cells.get((meas, var, lib, 5, 3, "s1m", sk))
                c100 = cells.get((meas, var, lib, r, w, "s100k", sk))
                for size in cfg["sizes"]:
                    njobs = 1 + (3 if size == "s12m" else 5)
                    if size in ("s10k", "s100k"):
                        t = cells[(meas, var, lib, r, w, size, sk)][0]
                    elif size == "s1m":
                        own = cells.get((meas, var, lib, r, w, "s1m", sk))
                        t = own[0] if own else c100[0] * p1m[0] / p100[0]
                    else:
                        own1m = cells.get((meas, var, lib, r, w, "s1m", sk))
                        t1m = own1m[0] if own1m else c100[0] * p1m[0] / p100[0]
                        slope = max(t1m - c100[0], 0) / (N["s1m"] - N["s100k"])
                        t = t1m + slope * (N["s12m"] - N["s1m"])
                        if t > CAP:
                            m1b_capped.append((b["label"], meas, var, lib, r, w, sk, round(t)))
                            total[(b["label"], "s12m")] += 2 * CAP  # warm-up and run 1 capped, rest skipped
                            total[(b["label"], "s12m-worst")] += 2 * CAP
                            continue
                        total[(b["label"], "s12m-worst")] += (2 * CAP if meas == "M1b" else njobs * t)
                    total[(b["label"], size)] += njobs * t
    labels = sorted({k[0] for k in total})
    grand = defaultdict(float)
    print(f"{'batch':32} {'s10k':>7} {'s100k':>7} {'s1m':>7} {'s12m':>7} {'total h':>8} {'M1b worst h':>11}")
    for lab in labels:
        vals = [total[(lab, s)] / 3600 for s in SIZES]
        tot = sum(vals)
        worst = tot - vals[3] + total[(lab, "s12m-worst")] / 3600
        for s, v in zip(SIZES, vals):
            grand[s] += v
        grand["tot"] += tot
        grand["worst"] += worst
        print(f"{lab:32} {vals[0]:7.2f} {vals[1]:7.2f} {vals[2]:7.2f} {vals[3]:7.2f} {tot:8.2f} {worst:11.2f}")
    print(f"{'TOTAL':32} {grand['s10k']:7.2f} {grand['s100k']:7.2f} {grand['s1m']:7.2f} {grand['s12m']:7.2f} "
          f"{grand['tot']:8.2f} {grand['worst']:11.2f}")
    for c in m1b_capped:
        print("capped (projected s12m job > 1800 s):", c)


if __name__ == "__main__":
    cmd = sys.argv[1]
    {"jobs": cmd_jobs, "groups": cmd_groups, "project": cmd_project}[cmd](sys.argv[2:])
