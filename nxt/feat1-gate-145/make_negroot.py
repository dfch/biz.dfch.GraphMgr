"""Builds the negative-test dataset root of the Phase 145 gate (feat-1-spike-cs).

Hard-link copies of s10k-r5-c3 and s10k-r5-c2; every file that is changed is first unlinked and written as a new
file, so the real datasets are never modified.
- s10k-r5-c3: writes/m4b.jsonl, writes/m4c.jsonl and writes/m6w.jsonl seq 0 get a wrong "old" -> "old check"
  failures in M4b, M4c and M6w. writes/m6c-10.jsonl: the last entry is replaced by another entity of the shard of
  entry 0 (its real old value, so the launcher can apply it) -> 9 changed shards -> "changed check" failure in M6c
  and M6c-o (changed_shards 9 != changes 10).
- s10k-r5-c2: expected/visited.jsonl, first neighbours line visited + 1 -> "neighbours check" failure in M6c and
  M6c-o.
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


def replace(path: Path, text: str) -> None:
    os.unlink(path)  # break the hard link first: never write through it
    path.write_text(text)


c3 = neg / "s10k-r5-c3"
for name in ("m4b", "m4c", "m6w"):
    p = c3 / "writes" / f"{name}.jsonl"
    lines = p.read_text().splitlines()
    first = json.loads(lines[0])
    lines[0] = lines[0].replace(f'"old":"{first["old"]}"', '"old":"2000-01-01T00:00:00.000Z"')
    replace(p, "\n".join(lines) + "\n")
    print(f"c3: {name} seq 0 old {first['old']} -> 2000-01-01T00:00:00.000Z")

p = c3 / "writes/m6c-10.jsonl"
entries = [json.loads(line) for line in p.read_text().splitlines()]
shard = entries[0]["shard"]
for line in (c3 / shard).read_text().splitlines():
    e = json.loads(line)
    if e["id"] != entries[0]["id"]:
        break
last = entries[-1]
entries[-1] = {"seq": last["seq"], "kind": entries[0]["kind"], "id": e["id"], "shard": shard, "field": "updated",
               "old": e["updated"], "new": "2030-01-01T00:00:00.000Z"}
replace(p, "".join(json.dumps(x, separators=(",", ":")) + "\n" for x in entries))
print(f"c3: m6c-10 seq {last['seq']} ({last['shard']}) -> second entity of {shard}: 9 distinct shards")

p = neg / "s10k-r5-c2/expected/visited.jsonl"
lines = p.read_text().splitlines()
e = json.loads(lines[0])
assert e["query"] == "neighbours"
lines[0] = lines[0].replace(f'"visited":{e["visited"]}}}', f'"visited":{e["visited"] + 1}}}')
replace(p, "\n".join(lines) + "\n")
print(f"c2: neighbours {e['start_id']}: visited {e['visited']} -> {e['visited'] + 1}")
