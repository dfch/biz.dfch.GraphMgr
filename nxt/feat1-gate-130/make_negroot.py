"""Builds the negative-test dataset root of the Phase 130 gate (feat-1-spike-cs).

Hard-link copies of s10k-r5-c3 and s10k-r5-c2; every file that is changed is first unlinked and written as a new
file, so the real datasets are never modified.
- s10k-r5-c3: writes/m3-fsync.jsonl seq 0 gets a wrong "old" -> "old check" failure in the fsync series.
- s10k-r5-c2: in the shard of writes/m3-nofsync.jsonl seq 0, the first character of one "name" is written as a
  \\u00XX escape (same entity, non-canonical bytes) -> "byte identity" failure in run 1 and "write check" failure
  in the other runs (that shard is the first one M3 writes).
Usage: python3 make_negroot.py <dataset_root> <neg_root>
"""
import json
import os
import shutil
import sys
from pathlib import Path

src, neg = Path(sys.argv[1]), Path(sys.argv[2])
shutil.rmtree(neg, ignore_errors=True)
neg.mkdir(parents=True)
for ds in ("s10k-r5-c3", "s10k-r5-c2"):
    shutil.copytree(src / ds, neg / ds, copy_function=os.link)


def replace(path: Path, data: bytes) -> None:
    os.unlink(path)  # break the hard link first: never write through it
    path.write_bytes(data)


p = neg / "s10k-r5-c3/writes/m3-fsync.jsonl"
lines = p.read_bytes().split(b"\n")
first = json.loads(lines[0])
lines[0] = lines[0].replace(f'"old":"{first["old"]}"'.encode(), b'"old":"2000-01-01T00:00:00.000Z"')
replace(p, b"\n".join(lines))
print(f"c3: m3-fsync seq 0 old {first['old']} -> 2000-01-01T00:00:00.000Z")

entry = json.loads((neg / "s10k-r5-c2/writes/m3-nofsync.jsonl").read_text().splitlines()[0])
shard = neg / "s10k-r5-c2" / entry["shard"]
lines = shard.read_bytes().split(b"\n")
for i, line in enumerate(lines):
    at = line.find(b'"name":"') + 8
    if at >= 8 and chr(line[at]).isalpha():
        lines[i] = line[:at] + f"\\u{line[at]:04x}".encode() + line[at + 1:]
        break
replace(shard, b"\n".join(lines))
print(f"c2: {entry['shard']} line {i + 1}: name starts with a \\u escape")
