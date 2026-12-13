"""Cross-host dataset hash check for the GraphMgr perf spike (FEAT feat-3-spike-base, REQ-007, REQ-017).

``compute`` hashes every file of every dataset directory (``<size>-r<ratio>-c<chars>``, complete datasets only)
under a root with XXH3-64 and writes ``{"<dataset>/<path>": "<xxh3-64 hex>"}`` (README 6.7; normally
``results/shared/hashes/<host>.json``). ``compare`` checks that several such files (one per host) hold the same
file set with the same hashes. ``scripts/remote_run.py`` runs both as the pre-flight step before the first run on
a host and on request before the final report.

    "$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/scripts/hash_check.py compute --root DIR --out FILE
    "$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/scripts/hash_check.py compare FILE...

Needs the ``xxhash`` package of the locked Python environment. Exit code 0 on success, 1 on a mismatch.
"""

import argparse
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import xxhash

DATASET = re.compile(r"^s(10k|100k|1m|12m)-r(3|5|10)-c[23]$")
THREADS = 8


def datasets(root: Path) -> list[Path]:
    """Complete dataset directories under root (``.partial`` and other names are ignored)."""
    return sorted(p for p in root.iterdir() if p.is_dir() and DATASET.match(p.name))


def hash_file(path: Path) -> tuple[str, int]:
    """(XXH3-64 hex, bytes) of one file."""
    h = xxhash.xxh3_64()
    n = 0
    with open(path, "rb", buffering=0) as fh:
        while chunk := fh.read(1 << 20):
            h.update(chunk)
            n += len(chunk)
    return h.hexdigest(), n


def compute(root: Path, out: Path) -> int:
    """Hash every file of every dataset under root."""
    t = time.monotonic()
    files = [f for d in datasets(root) for f in sorted(d.rglob("*")) if f.is_file()]
    if not files:
        print(f"hash_check: no datasets under {root}", file=sys.stderr)
        return 1
    with ThreadPoolExecutor(THREADS) as pool:
        results = list(pool.map(hash_file, files))
    hashes = {f.relative_to(root).as_posix(): h for f, (h, _) in zip(files, results, strict=True)}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(dict(sorted(hashes.items())), indent=0) + "\n")
    total = sum(n for _, n in results)
    names = sorted({k.split("/", 1)[0] for k in hashes})
    print(f"hash_check compute: {len(names)} datasets, {len(hashes)} files, {total} bytes, "
          f"{time.monotonic() - t:.1f} s -> {out}")  # fmt: skip
    return 0


def compare(paths: list[Path]) -> int:
    """Compare the hash files of several hosts."""
    loaded = {p: json.loads(p.read_text()) for p in paths}
    ref_path, ref = next(iter(loaded.items()))
    problems: list[str] = []
    if len(paths) < 2:
        problems.append("need at least two hash files")
    for p, h in loaded.items():
        if not h:
            problems.append(f"{p}: empty")
        if p == ref_path:
            continue
        for key in sorted(ref.keys() - h.keys()):
            problems.append(f"{p}: missing {key}")
        for key in sorted(h.keys() - ref.keys()):
            problems.append(f"{p}: extra {key}")
        for key in sorted(ref.keys() & h.keys()):
            if ref[key] != h[key]:
                problems.append(f"{p}: {key} {h[key]} != {ref[key]} ({ref_path.name})")
    for line in problems[:50]:
        print(line)
    if len(problems) > 50:
        print(f"... {len(problems) - 50} more")
    names = sorted({k.split("/", 1)[0] for k in ref})
    verdict = "PASS" if not problems else "FAIL"
    print(f"hash_check compare: {verdict}: {len(paths)} hosts ({', '.join(p.stem for p in paths)}), "
          f"{len(names)} datasets, {len(ref)} files, {len(problems)} problems")  # fmt: skip
    return 0 if not problems else 1


def main() -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("compute")
    c.add_argument("--root", type=Path, required=True)
    c.add_argument("--out", type=Path, required=True)
    k = sub.add_parser("compare")
    k.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    if args.cmd == "compute":
        return compute(args.root, args.out)
    return compare(args.files)


if __name__ == "__main__":
    sys.exit(main())
