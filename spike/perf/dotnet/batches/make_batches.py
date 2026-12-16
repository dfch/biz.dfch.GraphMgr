"""Generator of the C# batch files (FEAT feat-1-spike-cs Task 145.140, Design Notes "Batches", owner decision 8).

Writes one launcher batch file (spike/perf/README.md section 9.3) per batch label into this directory:

- ``cs-m1``: M1 in ``st``, ``par``, ``par-sgc`` (M2 has no configuration: the M1 ``warm`` jobs write it);
- ``cs-m1b-<variant>-<lib>``: M1b, one batch per variant and library (6 batches);
- ``cs-write``: M3, M4 (part (s) in ``st``, part (h) in ``par``), M4b, M4c;
- ``cs-query``: M5, M6 (width 3 only);
- ``cs-sqlite``: M6d, M6w, M6c, M6c-o;
- ``cs-smoke-s10k``: every configuration of the groups above at size s10k only, including M3, M4 and M4c, which the
  matrix runs at s1m and s12m only (smoke run, TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0 S1; not a matrix batch).
- ``cs-probe-<group>`` (``cs-probe-m1``, ``cs-probe-m1b-<variant>-<lib>``, ``cs-probe-write``, ``cs-probe-query``,
  ``cs-probe-sqlite``): one probe batch per group with every configuration of the group at size s100k, plus size s1m
  for the configurations of the probe dataset (ratio 5, width 3: ``s1m-r5-c3``), M3, M4 and M4c included (probe runs,
  plan Task 150.111, TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0 S2; not matrix batches, never split).

The variants, sizes, widths and series per measurement follow the Design Notes variant table of the plan; the
separate check ``check_matrix.py batches`` compares the files with the ``csharp`` rows of README section 13.
``host_run`` is ``nxt`` in every file: ``remote_run.py run --host-run <host-run>`` sets it at submission.

Splitting (TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0 R3, R7): a group is split only at configuration boundaries, by
``--split <label>=<key>[+<key>...]`` with keys ``ratio`` (suffix ``r3``), ``width`` (``c2``), ``variant``, ``lib``
and ``measurement`` (lower case, e.g. ``m6c-o``); the suffixes are appended to the label, for example
``--split cs-sqlite=ratio`` writes ``cs-sqlite-r3``, ``cs-sqlite-r5`` and ``cs-sqlite-r10``. Every size and series
of a configuration stays in one batch.

    python3 spike/perf/dotnet/batches/make_batches.py [--split LABEL=KEYS ...]          # write the files
    python3 spike/perf/dotnet/batches/make_batches.py --check [--split LABEL=KEYS ...]  # compare, write nothing
    python3 spike/perf/dotnet/batches/make_batches.py --summary                          # jobs per batch

``make`` also deletes ``cs-*.json`` files of this directory that it no longer generates. Exit code 0, or 1 when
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
CACHE = [{"cache": "cold"}, {"cache": "warm"}]
WARM = [{"cache": "warm"}]
CACHE_CHANGES = [{"cache": c, "changes": n} for c in ("cold", "warm") for n in (1, 10, 100)]
LOAD = ["st", "par", "par-sgc"]
SQLITE = ["sqlite-mem", "sqlite-file"]
LIBS_M1B = ["jsonschema-net", "njsonschema"]
SMOKE = "cs-smoke-s10k"
PROBE = "cs-probe"
PROBE_S1M = (5, 3)  # (ratio, width) of the one s1m probe dataset per group
HOST_RUN = "nxt"
SPLIT_KEYS = ("ratio", "width", "variant", "lib", "measurement")


def config(meas: str, variant: str, lib: str, ratio: int, width: int, sizes: list[str], series: list[Any] | None):
    """One configuration of a batch file (README 9.3); ``series`` omitted when the measurement has none."""
    cfg: dict[str, Any] = {
        "measurement": meas,
        "variant": variant,
        "lib": lib,
        "ratio": ratio,
        "shard_chars": width,
        "sizes": sizes,
    }
    if series:
        cfg["series"] = series
    return cfg


def groups() -> Iterator[tuple[str, dict[str, Any]]]:
    """(group label, configuration) for every configuration of the C# matrix (plan Design Notes)."""
    for ratio in RATIOS:
        for width in WIDTHS:
            for v in LOAD:
                yield "cs-m1", config("M1", v, "none", ratio, width, ALL, CACHE)
    for v in LOAD:
        for lib in LIBS_M1B:
            for ratio in RATIOS:
                for width in WIDTHS:
                    yield f"cs-m1b-{v}-{lib}", config("M1b", v, lib, ratio, width, ALL, WARM)
    for ratio in RATIOS:
        for width in WIDTHS:
            yield "cs-write", config("M3", "st", "none", ratio, width, BIG, None)
            yield "cs-write", config("M4", "st", "none", ratio, width, BIG, None)
            yield "cs-write", config("M4", "par", "none", ratio, width, BIG, CACHE)
            yield "cs-write", config("M4b", "st", "none", ratio, width, ALL, None)
            yield "cs-write", config("M4c", "st", "fsw", ratio, width, BIG, None)
    for ratio in RATIOS:
        yield "cs-query", config("M5", "st", "none", ratio, 3, ALL, None)
        for v in SQLITE:
            yield "cs-query", config("M6", v, "none", ratio, 3, ALL, None)
    for ratio in RATIOS:
        for width in WIDTHS:
            for v in SQLITE:
                yield "cs-sqlite", config("M6d", v, "none", ratio, width, ALL, CACHE)
            for v in SQLITE:
                yield "cs-sqlite", config("M6w", v, "none", ratio, width, ALL, None)
            yield "cs-sqlite", config("M6c", "sqlite-file", "none", ratio, width, ALL, CACHE_CHANGES)
            yield "cs-sqlite", config("M6c-o", "sqlite-file", "none", ratio, width, ALL, CACHE_CHANGES)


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
    out: dict[str, list[dict[str, Any]]] = {}
    smoke: list[dict[str, Any]] = []
    probes: dict[str, list[dict[str, Any]]] = {}
    for group, cfg in groups():
        label = "-".join([group, *(suffix(cfg, k) for k in splits.get(group, []))])
        out.setdefault(label, []).append(cfg)
        smoke.append({**cfg, "sizes": ["s10k"]})
        s1m = ["s1m"] if (cfg["ratio"], cfg["shard_chars"]) == PROBE_S1M else []
        probes.setdefault(PROBE + group.removeprefix("cs"), []).append({**cfg, "sizes": ["s100k", *s1m]})
    unknown = set(splits) - {g for g, _ in groups()}
    if unknown:
        raise SystemExit(f"make_batches: --split for unknown groups {sorted(unknown)}")
    out[SMOKE] = smoke
    out.update(probes)
    return out


def render(label: str, configurations: list[dict[str, Any]]) -> str:
    """The batch file text: one configuration per line (as the batch files of spike/perf/scripts/batches/)."""
    head = json.dumps({"label": label, "lang": "csharp", "host_run": HOST_RUN})[:-1]
    lines = ",\n  ".join(json.dumps(c, separators=(",", ":")) for c in configurations)
    return f'{head},\n "configurations":[\n  {lines}]}}\n'


def jobs(cfg: dict[str, Any]) -> int:
    """Launcher jobs of one configuration: per size and process-level series one warm-up and the runs (README 9.1)."""
    series = len(cfg.get("series") or [{}])
    return sum(series * (1 + (3 if size == "s12m" else 5)) for size in cfg["sizes"])


def parse_splits(values: list[str]) -> dict[str, list[str]]:
    splits: dict[str, list[str]] = {}
    for value in values:
        label, _, keys = value.partition("=")
        parts = keys.split("+")
        if not label or not all(k in SPLIT_KEYS for k in parts):
            raise SystemExit(f"make_batches: --split {value!r}: expected LABEL=KEY[+KEY...], keys {SPLIT_KEYS}")
        splits[label] = parts
    return splits


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--split", action="append", default=[], help="LABEL=KEY[+KEY...]")
    parser.add_argument("--check", action="store_true", help="compare with the files, write nothing")
    parser.add_argument("--summary", action="store_true", help="print configurations and jobs per batch")
    parser.add_argument("--dir", type=Path, default=HERE, help="batch directory (default: this directory)")
    args = parser.parse_args()
    wanted = {f"{label}.json": render(label, cfgs) for label, cfgs in batches(parse_splits(args.split)).items()}
    if args.summary:
        for label, cfgs in batches(parse_splits(args.split)).items():
            print(f"{label:36} {len(cfgs):3} configurations {sum(map(jobs, cfgs)):6} jobs")
        return 0
    present = {p.name for p in args.dir.glob("cs-*.json")}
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
