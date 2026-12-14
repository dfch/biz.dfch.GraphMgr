"""Generator of the Python batch files (FEAT feat-2-spike-py Task 150.105, Design Notes "Batches", decision 8).

Writes one launcher batch file (spike/perf/README.md, "RM", section 9.3) per batch label into this directory:

- ``py-m1``: M1 in ``cpython-st``, ``cpython-pp``, ``cpython-ft-st``, ``cpython-ft-tp``, ``cpython-st-json`` (all
  sizes, both widths) and ``cpython-st-slots`` (s1m, s12m, ratio 5, width 3); M2 has no configuration (the M1
  ``warm`` jobs write it);
- ``py-m1b-<variant>-<lib>``: M1b, one batch per variant and library (4 x 3 = 12 batches), cache ``warm`` only;
- ``py-write``: M3 (``cpython-st``, ``cpython-ft-st``), M4 part (s) (``cpython-st``, no series), M4 part (h)
  (``cpython-pp``, ``cpython-ft-tp``, cache cold and warm), M4b (``cpython-st``, ``cpython-ft-st``), M4c
  (``cpython-st``, ``watchdog`` and ``inotify-simple``);
- ``py-query``: M5 (``cpython-st``, ``cpython-ft-st``) and M6 (``sqlite-mem``, ``sqlite-file``), width 3 only;
- ``py-sqlite``: M6d, M6w (``sqlite-mem``, ``sqlite-file``), M6c and M6c-o (``sqlite-file``, cache x changes 1, 10,
  100), ordered by dataset (ratio, width), so the M6c and M6c-o configurations of a dataset run back to back;
- ``py-smoke-s10k``: every configuration of the groups above at size s10k only, including M3, M4, M4c and
  ``cpython-st-slots``, which the matrix runs at s1m and s12m only (smoke run, TSK
  f4c94fce-f68e-46e3-b7c6-896239a76ef0 S1; not a matrix batch);
- ``py-probe-<family>`` (``py-probe-m1``, ``py-probe-m1b``, ``py-probe-write``, ``py-probe-query``,
  ``py-probe-sqlite``): every configuration of the family at size s100k, plus s1m for the configurations of the one
  probe dataset ``s1m-r5-c3`` (probe runs, Task 150.112, TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0 S2; not matrix
  batches, never split). All twelve M1b groups share one probe batch.

Every configuration lists its process-level series explicitly (RM 9.3): ``[{"cache":"cold"},{"cache":"warm"}]``,
``[{"cache":"warm"}]``, the six cache x changes pairs, or ``[{}]`` for measurements without a process-level series
(M3, M4 (s), M4b, M4c, M5, M6, M6w: their series are in-process). ``host_run`` is ``nxt`` in every file:
``remote_run.py run --host-run <host-run>`` sets it at submission. ``check_matrix.py batches`` compares the files
with the ``python`` rows of RM 13, independently of this generator.

Splitting (TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0 R3, R7): a group is split only at configuration boundaries, by
``--split <label>=<key>[+<key>...]`` with keys ``ratio`` (suffix ``r3``), ``width`` (``c2``), ``variant``, ``lib``
and ``measurement`` (lower case, e.g. ``m6c-o``); the suffixes are appended to the label, for example
``--split py-sqlite=ratio`` writes ``py-sqlite-r3``, ``py-sqlite-r5`` and ``py-sqlite-r10``. Every size and series
of a configuration stays in one batch.

    python3 spike/perf/python/batches/make_batches.py [--split LABEL=KEYS ...]          # write the files
    python3 spike/perf/python/batches/make_batches.py --check [--split LABEL=KEYS ...]  # compare, write nothing
    python3 spike/perf/python/batches/make_batches.py --summary [--split ...]           # jobs per batch

``make`` also deletes ``py-*.json`` files of this directory that it no longer generates. Exit code 0, or 1 when
``--check`` finds a difference. Standard library only.
"""

import argparse
import json
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ALL = ["s10k", "s100k", "s1m", "s12m"]
BIG = ["s1m", "s12m"]
RATIOS = [3, 5, 10]
WIDTHS = [2, 3]
NONE: list[dict[str, Any]] = [{}]
CACHE = [{"cache": "cold"}, {"cache": "warm"}]
WARM = [{"cache": "warm"}]
CACHE_CHANGES = [{"cache": c, "changes": n} for c in ("cold", "warm") for n in (1, 10, 100)]
M1_VARIANTS = ["cpython-st", "cpython-pp", "cpython-ft-st", "cpython-ft-tp", "cpython-st-json"]
SLOTS = "cpython-st-slots"
SLOTS_DATASET = (5, 3)  # RM 13: cpython-st-slots at ratio 5, width 3 only
M1B_VARIANTS = ["cpython-st", "cpython-pp", "cpython-ft-st", "cpython-ft-tp"]
M1B_LIBS = ["jsonschema", "fastjsonschema", "jsonschema-rs"]
ST = ["cpython-st", "cpython-ft-st"]  # M3, M4b, M5
PAR = ["cpython-pp", "cpython-ft-tp"]  # M4 part (h)
M4C_LIBS = ["watchdog", "inotify-simple"]
SQLITE = ["sqlite-mem", "sqlite-file"]
SMOKE = "py-smoke-s10k"
PROBE = "py-probe-"
PROBE_S1M = (5, 3)  # (ratio, width) of the one s1m probe dataset: s1m-r5-c3
HOST_RUN = "nxt"
SPLIT_KEYS = ("ratio", "width", "variant", "lib", "measurement")


def config(meas: str, variant: str, lib: str, ratio: int, width: int, sizes: list[str], series: list[Any]):
    """One configuration of a batch file (RM 9.3), with its process-level series listed explicitly."""
    return {
        "measurement": meas,
        "variant": variant,
        "lib": lib,
        "ratio": ratio,
        "shard_chars": width,
        "sizes": sizes,
        "series": series,
    }


def groups() -> Iterator[tuple[str, dict[str, Any]]]:
    """(group label, configuration) for every configuration of the Python matrix (plan Design Notes, RM 13)."""
    for ratio in RATIOS:
        for width in WIDTHS:
            for v in M1_VARIANTS:
                yield "py-m1", config("M1", v, "none", ratio, width, ALL, CACHE)
            if (ratio, width) == SLOTS_DATASET:
                yield "py-m1", config("M1", SLOTS, "none", ratio, width, BIG, CACHE)
    for v in M1B_VARIANTS:
        for lib in M1B_LIBS:
            for ratio in RATIOS:
                for width in WIDTHS:
                    yield f"py-m1b-{v}-{lib}", config("M1b", v, lib, ratio, width, ALL, WARM)
    for ratio in RATIOS:
        for width in WIDTHS:
            for v in ST:
                yield "py-write", config("M3", v, "none", ratio, width, BIG, NONE)
            yield "py-write", config("M4", "cpython-st", "none", ratio, width, BIG, NONE)
            for v in PAR:
                yield "py-write", config("M4", v, "none", ratio, width, BIG, CACHE)
            for v in ST:
                yield "py-write", config("M4b", v, "none", ratio, width, ALL, NONE)
            for lib in M4C_LIBS:
                yield "py-write", config("M4c", "cpython-st", lib, ratio, width, BIG, NONE)
    for ratio in RATIOS:
        for v in ST:
            yield "py-query", config("M5", v, "none", ratio, 3, ALL, NONE)
        for v in SQLITE:
            yield "py-query", config("M6", v, "none", ratio, 3, ALL, NONE)
    for ratio in RATIOS:
        for width in WIDTHS:
            for v in SQLITE:
                yield "py-sqlite", config("M6d", v, "none", ratio, width, ALL, CACHE)
            for v in SQLITE:
                yield "py-sqlite", config("M6w", v, "none", ratio, width, ALL, NONE)
            yield "py-sqlite", config("M6c", "sqlite-file", "none", ratio, width, ALL, CACHE_CHANGES)
            yield "py-sqlite", config("M6c-o", "sqlite-file", "none", ratio, width, ALL, CACHE_CHANGES)


def family(group: str) -> str:
    """The probe family of a group: ``py-m1b-<variant>-<lib>`` -> ``m1b``, else the group without ``py-``."""
    return "m1b" if group.startswith("py-m1b-") else group.removeprefix("py-")


def suffix(cfg: dict[str, Any], key: str) -> str:
    """The label suffix of a configuration for one split key."""
    return {
        "ratio": f"r{cfg['ratio']}",
        "width": f"c{cfg['shard_chars']}",
        "variant": cfg["variant"],
        "lib": cfg["lib"],
        "measurement": cfg["measurement"].lower(),
    }[key]


def batches(splits: dict[str, list[str]]) -> dict[str, list[dict[str, Any]]]:
    """Label -> configurations, in generation order; the smoke batch and the probe batches last."""
    known = {g for g, _ in groups()}
    unknown = set(splits) - known
    if unknown:
        raise SystemExit(f"make_batches: --split for unknown groups {sorted(unknown)}")
    out: dict[str, list[dict[str, Any]]] = {}
    smoke: list[dict[str, Any]] = []
    probes: dict[str, list[dict[str, Any]]] = {}
    for group, cfg in groups():
        label = "-".join([group, *(suffix(cfg, k) for k in splits.get(group, []))])
        out.setdefault(label, []).append(cfg)
        smoke.append({**cfg, "sizes": ["s10k"]})
        s1m = ["s1m"] if (cfg["ratio"], cfg["shard_chars"]) == PROBE_S1M else []
        probes.setdefault(PROBE + family(group), []).append({**cfg, "sizes": ["s100k", *s1m]})
    out[SMOKE] = smoke
    out.update(probes)
    return out


def render(label: str, configurations: list[dict[str, Any]]) -> str:
    """The batch file text: one configuration per line (as the batch files of spike/perf/scripts/batches/)."""
    head = json.dumps({"label": label, "lang": "python", "host_run": HOST_RUN}, separators=(",", ":"))[:-1]
    lines = ",\n  ".join(json.dumps(c, separators=(",", ":")) for c in configurations)
    return f'{head},\n "configurations":[\n  {lines}]}}\n'


def jobs(cfg: dict[str, Any]) -> int:
    """Launcher jobs of one configuration: per size and process-level series one warm-up and the runs (RM 9.1)."""
    series = len(cfg.get("series") or [{}])
    return sum(series * (1 + (3 if size == "s12m" else 5)) for size in cfg["sizes"])


def parse_splits(values: list[str]) -> dict[str, list[str]]:
    """``LABEL=KEY[+KEY...]`` options -> {label: keys}."""
    splits: dict[str, list[str]] = {}
    for value in values:
        label, _, keys = value.partition("=")
        parts = keys.split("+")
        if not label or not all(k in SPLIT_KEYS for k in parts):
            raise SystemExit(f"make_batches: --split {value!r}: expected LABEL=KEY[+KEY...], keys {SPLIT_KEYS}")
        splits[label] = parts
    return splits


def main() -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--split", action="append", default=[], help="LABEL=KEY[+KEY...]")
    parser.add_argument("--check", action="store_true", help="compare with the files, write nothing")
    parser.add_argument("--summary", action="store_true", help="print configurations and jobs per batch")
    parser.add_argument("--dir", type=Path, default=HERE, help="batch directory (default: this directory)")
    args = parser.parse_args()
    planned = batches(parse_splits(args.split))
    if args.summary:
        for label, cfgs in planned.items():
            print(f"{label:38} {len(cfgs):3} configurations {sum(map(jobs, cfgs)):6} jobs")
        return 0
    wanted = {f"{label}.json": render(label, cfgs) for label, cfgs in planned.items()}
    present = {p.name for p in args.dir.glob("py-*.json")}
    if args.check:
        problems = [f"missing {n}" for n in sorted(set(wanted) - present)]
        problems += [f"not generated {n}" for n in sorted(present - set(wanted))]
        problems += [f"differs {n}" for n in sorted(set(wanted) & present) if (args.dir / n).read_text() != wanted[n]]
        for p in problems:
            print(p)
        print(f"make_batches --check: {len(wanted)} batch files, {len(problems)} differences")
        return 1 if problems else 0
    for name in sorted(present - set(wanted)):
        (args.dir / name).unlink()
        print(f"deleted {name}")
    for name, text in wanted.items():
        (args.dir / name).write_text(text)
    print(f"wrote {len(wanted)} batch files to {args.dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
