"""Builds the negative-test dataset root of the Phase 140 gate (feat-1-spike-cs).

Hard-link copy of s10k-r5-c3; expected/visited.jsonl is first unlinked and then written as a new file, so the real
dataset is never modified. The first hop2 line gets visited + 1 -> "visited check" failure in M5 and M6.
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
shutil.copytree(src / "s10k-r5-c3", neg / "s10k-r5-c3", copy_function=os.link)

p = neg / "s10k-r5-c3/expected/visited.jsonl"
lines = p.read_text().splitlines()
for i, line in enumerate(lines):
    e = json.loads(line)
    if e["query"] == "hop2":
        lines[i] = line.replace(f'"visited":{e["visited"]}}}', f'"visited":{e["visited"] + 1}}}')
        print(f"hop2 {e['start_id']}: visited {e['visited']} -> {e['visited'] + 1}")
        break
os.unlink(p)  # break the hard link first: never write through it
p.write_text("\n".join(lines) + "\n")
