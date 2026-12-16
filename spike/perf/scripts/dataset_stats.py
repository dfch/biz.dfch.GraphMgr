"""Dataset summary files of the GraphMgr perf spike (FEAT feat-3-spike-base, Task 170.180, REQ-007, REQ-012, REQ-017).

Regenerates the two committed summary files that ``make_results.py`` reads, from the committed hash files
``results/shared/hashes/<host>.json``, the datasets on this host and their ``manifest.json``:

``datasets`` writes ``results/shared/datasets.json``: per dataset and host the file count, bytes and line count of
all files (read from disk and checked against ``manifest.json``; the files not listed there are ``manifest.json``
itself), the shard counts, shard bytes and shard lines, the digest (XXH3-64 over the sorted lines
``<dataset>/<path> <xxh3-64>\\n`` of the host's hash file) and ``identical`` (same digest on every host); the Phase 140
hash check verdict and counts (``hash_check``), recomputed from the hash files of the hosts that block lists (it stays
the record of that check); totals per host. The hosts are those of the existing file; ``--add-host HOST
--host-values FILE`` adds a host (or replaces its host-only values) with its host-only values per dataset from FILE
(``{"<dataset>": {"gen_wall_s": ..., "gen_peak_rss_bytes": ..., "disk_bytes": ...}}``). The stats are read on
this host only and apply to every host whose digest equals this host's (the hash check proves identical bytes); a
host with a different digest is an error. Host-only fields cannot be recomputed from committed files and are kept
from the existing file: ``gen_wall_s`` and ``gen_peak_rss_bytes`` (``/usr/bin/time`` of the generator run on that
host), ``disk_bytes`` (``du`` on that host), and the run metadata ``comment``, ``generator_commit`` and the ``tool``,
``time`` and ``commit`` of ``hash_check``.

``final`` writes ``results/shared/hash-check-final.json`` or ``--file PATH`` (the hash check before a final report,
Task 160.100): verdict, datasets, files and problems from comparing the hash files of the hosts the record lists
(``hosts``; the first one is the reference), bytes from ``datasets.json`` (``totals`` of ``nxt`` if listed, else of
the first listed host there), the SHA-256 of the hash files. The run metadata (``comment``, ``tool``, ``time``,
``commit``, ``compute_s``) and the host list are kept from the existing file; ``remote_run.py hashes --record FILE``
writes a new file with the metadata and the hosts of its own run (``final_record``).

    source spike/perf/scripts/spike_env.sh
    "$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/scripts/dataset_stats.py datasets [--data DIR] [--host HOST]
        [--add-host HOST --host-values FILE] [--check]
    "$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/scripts/dataset_stats.py final [--file PATH] [--check]

``--check`` exits 1 if the regenerated text differs from the committed file (nothing is written). ``datasets``
needs the ``xxhash`` package of the locked Python environment and reads every dataset file (about 22 GB);
``final`` and ``final_record`` use the standard library only.
"""

import argparse
import hashlib
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from common import SEED

PERF = Path(__file__).resolve().parent.parent
SHARED = PERF / "results" / "shared"
HASHES = SHARED / "hashes"
DATASETS_JSON = SHARED / "datasets.json"
FINAL_JSON = SHARED / "hash-check-final.json"
# The reference host of the bytes field of a final record, when listed (FEAT feat-5-spike-dgx2, REQ-002).
BYTES_HOST = "nxt"
SIZES = ["s10k", "s100k", "s1m", "s12m"]
RATIOS = [3, 5, 10]
NAMES = [f"{s}-r{r}-c{c}" for s in SIZES for r in RATIOS for c in (2, 3)]
HOST_ONLY = ("gen_wall_s", "gen_peak_rss_bytes", "disk_bytes")
THREADS = 8
FINAL_COMMENT = (
    "Cross-host hash check repeated before the final report (FEAT feat-3-spike-base, REQ-017). remote_run.py hashes "
    "recomputed the XXH3-64 of every dataset file on each host under its lock and compared the hash files "
    "results/shared/hashes/<host>.json with hash_check.py compare."
)


# -- output format -----------------------------------------------------------------------------------------------


def _scalar(v: Any) -> bool:
    return not isinstance(v, (dict, list))


def dump(obj: Any, indent: int, level: int = 0) -> str:
    """JSON with objects and arrays of scalars on one line, everything else expanded (format of the committed files)."""
    if _scalar(obj) or all(_scalar(v) for v in (obj.values() if isinstance(obj, dict) else obj)):
        return json.dumps(obj, separators=(", ", ": "))
    pad, inner = " " * (indent * level), " " * (indent * (level + 1))
    if isinstance(obj, dict):
        items = [f"{inner}{json.dumps(k)}: {dump(v, indent, level + 1)}" for k, v in obj.items()]
        return "{\n" + ",\n".join(items) + "\n" + pad + "}"
    items = [f"{inner}{dump(v, indent, level + 1)}" for v in obj]
    return "[\n" + ",\n".join(items) + "\n" + pad + "]"


def version_hosts() -> list[str]:
    """The hosts of versions.json, in file order."""
    return list(json.loads((PERF / "versions.json").read_text())["hosts"])


def load_hashes(hosts: list[str]) -> dict[str, dict[str, str]]:
    """results/shared/hashes/<host>.json of the given hosts."""
    return {h: json.loads((HASHES / f"{h}.json").read_text()) for h in hosts}


def compare(hashes: dict[str, dict[str, str]], hosts: list[str]) -> int:
    """Number of problems as counted by ``hash_check.py compare`` (missing, extra and differing files); the first
    listed host is the reference."""
    ref = hashes[hosts[0]]
    problems = 0
    for h in hosts[1:]:
        other = hashes[h]
        problems += len(ref.keys() - other.keys()) + len(other.keys() - ref.keys())
        problems += sum(ref[k] != other[k] for k in ref.keys() & other.keys())
    return problems


# -- datasets.json -----------------------------------------------------------------------------------------------


def digest(hashes: dict[str, str], name: str) -> str:
    """XXH3-64 over the sorted lines '<dataset>/<path> <xxh3-64>\\n' of one dataset in a host's hash file."""
    import xxhash  # only the datasets command needs the package

    h = xxhash.xxh3_64()
    for key in sorted(k for k in hashes if k.startswith(name + "/")):
        h.update(f"{key} {hashes[key]}\n".encode())
    return h.hexdigest()


def file_stat(path: Path) -> tuple[int, int]:
    """(bytes, lines) of one file, read from disk."""
    size = lines = 0
    with open(path, "rb", buffering=0) as fh:
        while chunk := fh.read(1 << 22):
            size += len(chunk)
            lines += chunk.count(b"\n")
    return size, lines


def local_stats(dataset: Path) -> dict[str, int]:
    """Stats of one dataset on this host; bytes and lines must equal manifest.json."""
    files = sorted(f for f in dataset.rglob("*") if f.is_file())
    with ThreadPoolExecutor(THREADS) as pool:
        stats = dict(zip(files, pool.map(file_stat, files), strict=True))
    manifest = json.loads((dataset / "manifest.json").read_text())
    listed = {e["path"]: (e["bytes"], e["lines"]) for e in manifest["files"]}
    actual = {f.relative_to(dataset).as_posix(): s for f, s in stats.items() if f.name != "manifest.json"}
    if actual != listed:
        raise SystemExit(f"dataset_stats: {dataset.name}: files on disk differ from manifest.json")
    shards = {k: v for k, v in actual.items() if k.startswith(("nodes/", "edges/")) and k.endswith(".jsonl")}
    return {
        "files": len(files),
        "bytes": sum(b for b, _ in stats.values()),
        "lines": sum(n for _, n in stats.values()),
        "node_shards": sum(k.startswith("nodes/") for k in shards),
        "edge_shards": sum(k.startswith("edges/") for k in shards),
        "shard_bytes": sum(b for b, _ in shards.values()),
        "shard_lines": sum(n for _, n in shards.values()),
    }


def load_host_values(path: Path) -> dict[str, dict[str, Any]]:
    """Host-only values of an added host per dataset: {"<dataset>": {gen_wall_s, gen_peak_rss_bytes, disk_bytes}}."""
    values = json.loads(path.read_text())
    if sorted(values) != sorted(NAMES) or any(sorted(v) != sorted(HOST_ONLY) for v in values.values()):
        raise SystemExit(
            f"dataset_stats: {path}: needs exactly the keys {list(HOST_ONLY)} for each of the {len(NAMES)} datasets"
        )
    return values


def datasets_record(
    data: Path,
    local_host: str,
    existing: dict[str, Any],
    added: tuple[str, dict[str, dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """The content of datasets.json: the hosts of the existing file, plus an added host with its host-only values."""
    host_list = list(existing["totals"])
    if added and added[0] not in host_list:
        host_list.append(added[0])
    if local_host not in host_list:
        raise SystemExit(f"dataset_stats: --host {local_host} is not a host of {DATASETS_JSON.name}")
    check_hosts = existing["hash_check"]["hosts"]
    hashes = load_hashes(list(dict.fromkeys(host_list + check_hosts)))
    out_sets: dict[str, Any] = {}
    for name in NAMES:
        stats = local_stats(data / name)
        digests = {h: digest(hashes[h], name) for h in host_list}
        hosts: dict[str, Any] = {}
        for h in host_list:
            if digests[h] != digests[local_host]:
                raise SystemExit(f"dataset_stats: {name}: digest of {h} differs from {local_host}; stats unknown")
            kept = added[1][name] if added and h == added[0] else existing["datasets"][name]["hosts"][h]
            hosts[h] = {**stats, "digest": digests[h], **{k: kept[k] for k in HOST_ONLY}}
        out_sets[name] = {"identical": len(set(digests.values())) == 1, "hosts": hosts}
    totals = {}
    for h in host_list:
        per = [out_sets[n]["hosts"][h] for n in NAMES]
        totals[h] = {
            "files": sum(p["files"] for p in per),
            "bytes": sum(p["bytes"] for p in per),
            "lines": sum(p["lines"] for p in per),
            "disk_bytes": sum(p["disk_bytes"] for p in per),
            "gen_wall_s": round(sum(p["gen_wall_s"] for p in per), 2),
        }
    old = existing["hash_check"]  # the Phase 140 check of FEAT feat-3-spike-base: its hosts only
    problems = compare(hashes, check_hosts)
    hash_check = {
        "verdict": "PASS" if problems == 0 else "FAIL",
        "tool": old["tool"],
        "time": old["time"],
        "commit": old["commit"],
        "hosts": check_hosts,
        "datasets": len({k.split("/", 1)[0] for k in hashes[local_host]}),
        "files": len(hashes[local_host]),
        "bytes": totals[local_host]["bytes"],
        "problems": problems,
    }
    return {
        "comment": existing["comment"],
        "seed": SEED,
        "generator_commit": existing["generator_commit"],
        "hash_check": hash_check,
        "totals": totals,
        "datasets": out_sets,
    }


# -- hash-check-final.json ---------------------------------------------------------------------------------------


def bytes_host(hosts: list[str], totals: dict[str, Any]) -> str:
    """Reference host of the bytes field: ``nxt`` if listed, else the first listed host in ``datasets.json`` totals."""
    if BYTES_HOST in hosts:
        return BYTES_HOST
    for h in hosts:
        if h in totals:
            return h
    raise SystemExit(f"dataset_stats: none of the hosts {hosts} is in the totals of {DATASETS_JSON.name}")


def final_record(
    *,
    hosts: list[str],
    tool: str,
    time: str,
    commit: str,
    compute_s: dict[str, float],
    comment: str = FINAL_COMMENT,
):
    """The content of hash-check-final.json for the current hash files of the given hosts (standard library only)."""
    hashes = load_hashes(hosts)
    problems = compare(hashes, hosts)
    shas = {h: hashlib.sha256((HASHES / f"{h}.json").read_bytes()).hexdigest() for h in hosts}
    ds = json.loads(DATASETS_JSON.read_text())
    ref = hashes[hosts[0]]
    return {
        "comment": comment,
        "verdict": "PASS" if problems == 0 else "FAIL",
        "tool": tool,
        "time": time,
        "commit": commit,
        "hosts": hosts,
        "datasets": len({k.split("/", 1)[0] for k in ref}),
        "files": len(ref),
        "bytes": ds["totals"][bytes_host(hosts, ds["totals"])]["bytes"],
        "problems": problems,
        "compute_s": compute_s,
        "hash_files_sha256": shas[hosts[0]] if len(set(shas.values())) == 1 else shas,
    }


def write_final(path: Path, record: dict[str, Any]) -> None:
    """Write hash-check-final.json in the committed format."""
    path.write_text(dump(record, 2) + "\n")


# -- command line ------------------------------------------------------------------------------------------------


def emit(path: Path, text: str, check: bool) -> int:
    """Write text to path, or with check compare it with the file."""
    if check:
        same = path.exists() and path.read_text() == text
        print(f"{path}: {'reproduced byte for byte' if same else 'DIFFERS from the regenerated text'}")
        return 0 if same else 1
    path.write_text(text)
    print(f"wrote {path}")
    return 0


def main() -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("datasets")
    d.add_argument("--data", type=Path, default=None, help="dataset root (default $GRAPHMGR_SPIKE_DATA)")
    hosts = version_hosts()
    d.add_argument("--host", default=os.environ.get("GRAPHMGR_SPIKE_HOST", "nxt"), choices=hosts)
    d.add_argument("--add-host", choices=hosts, help="add this host (or replace its host-only values)")
    d.add_argument("--host-values", type=Path, help="JSON file with the host-only values of --add-host per dataset")
    d.add_argument("--check", action="store_true")
    f = sub.add_parser("final")
    f.add_argument("--file", type=Path, default=FINAL_JSON, help="the record (default results/shared/...final.json)")
    f.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.cmd == "datasets":
        if (args.add_host is None) != (args.host_values is None):
            parser.error("--add-host and --host-values go together")
        added = (args.add_host, load_host_values(args.host_values)) if args.add_host else None
        data = args.data or Path(os.environ["GRAPHMGR_SPIKE_DATA"])
        existing = json.loads(DATASETS_JSON.read_text())
        return emit(DATASETS_JSON, dump(datasets_record(data, args.host, existing, added), 1) + "\n", args.check)
    old = json.loads(args.file.read_text())
    rec = final_record(
        hosts=old["hosts"],
        tool=old["tool"],
        time=old["time"],
        commit=old["commit"],
        compute_s=old["compute_s"],
        comment=old["comment"],
    )
    return emit(args.file, dump(rec, 2) + "\n", args.check)


if __name__ == "__main__":
    sys.exit(main())
