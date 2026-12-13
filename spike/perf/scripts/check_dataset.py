"""Structural check of generated datasets for the GraphMgr perf spike (FEAT feat-3-spike-base, Task 120.130).

Checks one or more dataset directories against spike/perf/README.md sections 4 to 6, independently of the C#
generator: file set and manifest, ASCII and line endings, canonical encoding and key order of every line, id format,
sharding and sorting, entity counts per type (formula and counts.json), the edge rules (endpoint types, fixed edges,
distinct dsts per email, attachment index, timestamps), line sizes per type, start lists (recomputed), write lists
(and the cross-list rule of the lists applied in one process, README 6.4 and 10), sample list, fixture format, and
the reference visited counts (recomputed with an independent BFS). If the dataset of the other shard width exists
next to it, it also checks that both widths hold identical entities and lists.

Reads every line, so it is meant for s10k and s100k. Run with the pinned CPython (GIL environment):

    source spike/perf/scripts/spike_env.sh
    "$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/scripts/check_dataset.py "$GRAPHMGR_SPIKE_DATA"/s10k-r5-c3 ...

Exit code 0 if every dataset passes. Standard library only.
"""

import argparse
import datetime
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from common import SEED

SIZES = {"s10k": 10_000, "s100k": 100_000, "s1m": 1_000_000, "s12m": 12_000_000}
NODE_KEYS = ["id", "type", "schema_version", "created", "updated", "name", "description", "ref", "attrs"]
EDGE_KEYS = ["id", "type", "src", "dst", "directed", "schema_version", "created", "updated", "attrs"]
OPTIONAL = {"email": {"description", "ref"}, "person": {"description"}, "document": {"description", "ref"}}
NODE_ATTRS = {
    "email": ["message_id", "size", "seen", "flags"],
    "person": ["email", "org", "phone"],
    "document": ["mime", "size", "sha256"],
    "thread": ["last_activity"],
    "tag": ["color", "system"],
    "folder": ["path", "unread"],
}
EDGE_ATTRS = {"tagged": ["by"], "has_attachment": ["index"]}
SHARE_PERCENT = {"person": 15, "document": 10, "thread": 15, "tag": 2, "folder": 3}
NODE_ORDER = ["email", "person", "document", "thread", "tag", "folder"]
EDGE_ORDER = ["from", "to", "cc", "in_thread", "in_folder", "tagged", "has_attachment", "authored_by"]
ENDPOINTS = {
    "from": ({"email"}, "person"),
    "to": ({"email"}, "person"),
    "cc": ({"email"}, "person"),
    "in_thread": ({"email"}, "thread"),
    "in_folder": ({"email", "document"}, "folder"),
    "tagged": ({"email"}, "tag"),
    "has_attachment": ({"email"}, "document"),
    "authored_by": ({"document"}, "person"),
}
# Mean line sizes in bytes from README section 4.5 (measured at s100k); a type's mean must lie within +-15 % of them.
LINE_SIZE = {
    "email": 387,
    "document": 380,
    "person": 293,
    "thread": 257,
    "tag": 211,
    "folder": 217,
    "edge": 272,
}
LINE_SIZE_TOLERANCE = 0.15
CONTENT_LISTS = {"m3-nofsync": 500, "m3-fsync": 500, "m4b": 100, "m4c": 100, "m6w": 500}
M7_LISTS = {"m7-1": 1, "m7-100": 100, "m7-10000": 10_000}
M6C_LISTS = {"m6c-1": 1, "m6c-10": 10, "m6c-100": 100}
# Write lists applied in one benchmark process (README 6.4, 9.5, 10). A process is a list of segments; each segment
# starts from original shard bytes (a fresh run copy and setup load, a fresh job, or M7's reset to the initial
# commit). Lists of one segment must name distinct entities, or the ``old`` check of 6.4 would fail; lists of
# different segments may overlap (reported for information).
PROCESS_LISTS = {
    "M3": [["m3-nofsync"], ["m3-fsync"]],  # the fsync series starts from a fresh run copy and setup load
    "M4b": [["m4b"]],
    "M4c": [["m4c"]],
    "M6w": [["m6w"]],
    "M6c/M6c-o changes 1": [["m6c-1"]],  # one job (fresh run copy) per changes value
    "M6c/M6c-o changes 10": [["m6c-10"]],
    "M6c/M6c-o changes 100": [["m6c-100"]],
    "M7": [["m7-1"], ["m7-100"], ["m7-10000"]],  # every change step starts with a reset to the initial commit
}
WRITE_KEYS = ["seq", "kind", "id", "shard", "field", "old", "new"]
QUERIES = {"neighbours": 1000, "hop2": 500, "hop3": 100}
FIXTURE_KEYS = ["case", "kind", "schema", "expected", "entity"]
REQUIRED_INVALID_CASES = {
    "node-person-schema-version-string",
    "edge-from-directed-string",
    "node-email-attrs-size-string",
    "node-email-missing-name",
    "edge-to-missing-dst",
    "node-document-attrs-missing-sha256",
    "node-email-type-enum",
    "node-email-flag-enum",
    "node-person-id-uppercase",
    "node-thread-created-without-ms",
    "node-email-message-id-pattern",
    "node-tag-unknown-property",
    "node-folder-attrs-unknown-property",
    "edge-tagged-unknown-property",
    "node-email-description-null",
    "node-document-size-maximum",
    "node-tag-name-empty",
}
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")
TIMESTAMP = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z$")
NAME = re.compile(r"^(s10k|s100k|s1m|s12m)-r(3|5|10)-c(2|3)$")
DAY_MS = 86_400_000
CREATED_MIN = "2016-01-01T00:00:00.000Z"
CREATED_MAX = "2025-12-31T23:59:59.999Z"
EPOCH = datetime.datetime(1970, 1, 1, tzinfo=datetime.UTC)


def ms(ts: str) -> int:
    """Milliseconds since the epoch of a yyyy-MM-ddTHH:mm:ss.fffZ timestamp."""
    return (datetime.datetime.fromisoformat(ts) - EPOCH) // datetime.timedelta(milliseconds=1)


def canonical(obj: Any) -> bytes:
    """README section 5: compact, keys in object order, only '"' and '\\' escaped (data is printable ASCII)."""
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=True).encode("ascii") + b"\n"


def plain(value: Any) -> bool:
    """No floats and no nulls anywhere (README section 4.5)."""
    if value is None or isinstance(value, float):
        return False
    if isinstance(value, dict):
        return all(plain(v) for v in value.values())
    if isinstance(value, list):
        return all(plain(v) for v in value)
    return True


class Checker:
    """Checks one dataset directory; errors are collected, the first few of each kind printed."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.errors: list[str] = []
        m = NAME.match(path.name)
        if not m:
            raise SystemExit(f"{path}: not a dataset directory name")
        self.size, self.ratio, self.chars = m.group(1), int(m.group(2)), int(m.group(3))
        self.nodes: dict[str, dict[str, Any]] = {}
        self.edges: dict[str, dict[str, Any]] = {}
        self.node_ids: list[str] = []
        self.edge_ids: list[str] = []
        self.shard_files: list[str] = []
        self.line_sizes: dict[str, list[int]] = defaultdict(list)

    def fail(self, message: str) -> None:
        self.errors.append(message)
        if len(self.errors) <= 20:
            print(f"  FAIL {message}")

    def lines(self, rel: str) -> list[bytes]:
        return (self.path / rel).read_bytes().splitlines(keepends=True)

    def run(self) -> bool:
        print(f"{self.path.name}:")
        self.check_files()
        self.check_shards("nodes")
        self.check_shards("edges")
        self.check_edges()
        self.check_counts()
        self.check_line_sizes()
        self.check_start_and_visited()
        self.check_writes()
        self.check_cross_lists()
        self.check_samples()
        self.check_fixtures()
        self.check_other_width()
        print(f"  {'ok' if not self.errors else f'{len(self.errors)} errors'}")
        return not self.errors

    def check_files(self) -> None:
        """File set (README section 6), manifest (6.7), ASCII text with '\\n' after every line."""
        actual = sorted(p.relative_to(self.path).as_posix() for p in self.path.rglob("*") if p.is_file())
        required = {"manifest.json", "fixtures/invalid-lines.jsonl", "samples/byte-identity.txt"}
        required |= {f"start/{q}.txt" for q in QUERIES}
        required |= {f"expected/{n}" for n in ("visited.jsonl", "counts.json")}
        required |= {f"writes/{n}.jsonl" for n in (*CONTENT_LISTS, *M7_LISTS, *M6C_LISTS)}
        for draft in ("draft-07", "draft-2020-12"):
            required |= {f"schemas/{draft}/node/{t}.json" for t in NODE_ATTRS}
            required |= {f"schemas/{draft}/edge/{t}.json" for t in ENDPOINTS}
        shard = re.compile(rf"^(nodes|edges)/[0-9a-f]{{{self.chars}}}\.jsonl$")
        self.shard_files = [p for p in actual if shard.match(p)]
        for p in sorted(required - set(actual)):
            self.fail(f"missing file {p}")
        for p in sorted(set(actual) - required - set(self.shard_files)):
            self.fail(f"unexpected file {p}")
        for p in actual:
            data = (self.path / p).read_bytes()
            if not data.endswith(b"\n") or b"\r" in data or b"\n\n" in data:
                self.fail(f"{p}: line endings")
            if any(b != 0x0A and not 0x20 <= b <= 0x7E for b in data):
                self.fail(f"{p}: not printable ASCII")
        manifest = json.loads((self.path / "manifest.json").read_bytes())
        if (self.path / "manifest.json").read_bytes() != canonical(manifest):
            self.fail("manifest.json: not canonical")
        head = {k: manifest.get(k) for k in ("generator", "seed", "size", "ratio", "shard_chars")}
        if head != {
            "generator": "spike-generator",
            "seed": SEED,
            "size": self.size,
            "ratio": self.ratio,
            "shard_chars": self.chars,
        }:
            self.fail(f"manifest.json: header {head}")
        paths = [f["path"] for f in manifest["files"]]
        if paths != sorted(paths) or paths != [p for p in actual if p != "manifest.json"]:
            self.fail("manifest.json: file list differs from the directory or is not sorted")
        for f in manifest["files"]:
            data = (self.path / f["path"]).read_bytes() if (self.path / f["path"]).is_file() else b""
            if f["bytes"] != len(data) or f["lines"] != data.count(b"\n") or list(f) != ["path", "bytes", "lines"]:
                self.fail(f"manifest.json: wrong entry {f}")

    def check_shards(self, kind: str) -> None:
        """Canonical encoding, key order, id format, shard prefix, ordinal sort (README sections 4.5, 4.6, 5)."""
        previous = ""
        for rel in (p for p in self.shard_files if p.startswith(kind + "/")):
            prefix = rel.split("/")[1][: self.chars]
            for raw in self.lines(rel):
                obj = json.loads(raw)
                if raw != canonical(obj):
                    self.fail(f"{rel}: not canonical: {raw[:80]!r}")
                if not plain(obj):
                    self.fail(f"{rel}: float or null in {raw[:80]!r}")
                ident = obj.get("id", "")
                if not UUID.match(ident) or not ident.startswith(prefix) or ident <= previous:
                    self.fail(f"{rel}: id {ident!r} bad, in wrong shard or not sorted")
                previous = ident
                if kind == "nodes":
                    self.check_node(rel, obj, len(raw))
                else:
                    self.check_edge_line(rel, obj, len(raw))

    def check_node(self, rel: str, obj: dict[str, Any], size: int) -> None:
        t = obj.get("type")
        if t not in NODE_ATTRS:
            self.fail(f"{rel}: unknown node type {t!r}")
            return
        expected = [k for k in NODE_KEYS if k in obj and (k not in ("description", "ref") or k in OPTIONAL.get(t, ()))]
        required = [k for k in NODE_KEYS if k not in ("description", "ref")]
        if list(obj) != expected or not set(required) <= set(obj) or len(expected) != len(obj):
            self.fail(f"{rel}: node keys {list(obj)}")
        attrs = obj.get("attrs", {})
        if list(attrs) != NODE_ATTRS[t]:
            self.fail(f"{rel}: {t} attrs keys {list(attrs)}")
        created, updated = obj.get("created", ""), obj.get("updated", "")
        if not (TIMESTAMP.match(created) and TIMESTAMP.match(updated)) or obj.get("schema_version") != 1:
            self.fail(f"{rel}: timestamps or schema_version of {obj.get('id')}")
        elif not (CREATED_MIN <= created <= CREATED_MAX and 0 <= ms(updated) - ms(created) <= 30 * DAY_MS):
            self.fail(f"{rel}: created/updated out of range for {obj.get('id')}")
        if t == "thread" and attrs.get("last_activity") != updated:
            self.fail(f"{rel}: thread last_activity")
        self.nodes[obj["id"]] = {"type": t, "created": created, "updated": updated}
        self.node_ids.append(obj["id"])
        self.line_sizes[t].append(size)

    def check_edge_line(self, rel: str, obj: dict[str, Any], size: int) -> None:
        t = obj.get("type")
        if t not in ENDPOINTS or list(obj) != EDGE_KEYS:
            self.fail(f"{rel}: edge type {t!r} or keys {list(obj)}")
            return
        if list(obj["attrs"]) != EDGE_ATTRS.get(t, []) or obj["directed"] is not True or obj["schema_version"] != 1:
            self.fail(f"{rel}: edge attrs, directed or schema_version of {obj['id']}")
        self.edges[obj["id"]] = obj
        self.edge_ids.append(obj["id"])
        self.line_sizes["edge"].append(size)

    def check_edges(self) -> None:
        """Endpoint types, timestamps, fixed edges, distinct dsts per email, attachment index (README 4.2-4.4)."""
        per_src: dict[str, list[dict[str, Any]]] = defaultdict(list)
        triples = set()
        for e in self.edges.values():
            src, dst = self.nodes.get(e["src"]), self.nodes.get(e["dst"])
            src_types, dst_type = ENDPOINTS[e["type"]]
            if src is None or dst is None or src["type"] not in src_types or dst["type"] != dst_type:
                self.fail(f"edge {e['id']}: endpoints do not resolve or have wrong types")
                continue
            if e["created"] != src["created"] or e["updated"] != src["created"]:
                self.fail(f"edge {e['id']}: timestamps differ from the src created")
            triples.add((e["type"], e["src"], e["dst"]))
            per_src[e["src"]].append(e)
        if len(triples) != len(self.edges):
            self.fail("duplicate edges (type, src, dst)")
        for node_id, node in self.nodes.items():
            out = per_src.get(node_id, [])
            types = Counter(e["type"] for e in out)
            if node["type"] == "email":
                if types["from"] != 1 or types["to"] < 1 or types["in_thread"] != 1 or types["in_folder"] != 1:
                    self.fail(f"email {node_id}: fixed edges {dict(types)}")
                for group in (("from", "to", "cc"), ("tagged",), ("has_attachment",)):
                    dsts = [e["dst"] for e in out if e["type"] in group]
                    if len(dsts) != len(set(dsts)):
                        self.fail(f"email {node_id}: duplicate {group} dst")
                indices = sorted(e["attrs"]["index"] for e in out if e["type"] == "has_attachment")
                if indices != list(range(len(indices))):
                    self.fail(f"email {node_id}: attachment indices {indices}")
            elif node["type"] == "document":
                if dict(types) != {"in_folder": 1, "authored_by": 1}:
                    self.fail(f"document {node_id}: edges {dict(types)}")
            elif out:
                self.fail(f"{node['type']} {node_id}: has outgoing edges")

    def check_counts(self) -> None:
        """Counts per type from the formula of README 4.1/4.2 and counts.json (6.6)."""
        total = SIZES[self.size]
        nodes = total // (1 + self.ratio)
        types = {t: nodes * p // 100 for t, p in SHARE_PERCENT.items()}
        types = {"email": nodes - sum(types.values()), **types}
        actual_nodes = Counter(n["type"] for n in self.nodes.values())
        actual_edges = Counter(e["type"] for e in self.edges.values())
        if dict(actual_nodes) != types or len(self.edges) != total - nodes:
            self.fail(f"counts: nodes {dict(actual_nodes)} (expected {types}), edges {len(self.edges)}")
        fixed = 4 * types["email"] + 2 * types["document"]
        if (actual_edges["from"], actual_edges["in_thread"], actual_edges["authored_by"]) != (
            types["email"],
            types["email"],
            types["document"],
        ) or actual_edges["in_folder"] != types["email"] + types["document"]:
            self.fail(f"counts: fixed edge types {dict(actual_edges)}")
        node_shards = [p for p in self.shard_files if p.startswith("nodes/")]
        expected = {
            "size": self.size,
            "ratio": self.ratio,
            "shard_chars": self.chars,
            "seed": SEED,
            "entities": total,
            "nodes": nodes,
            "edges": total - nodes,
            "node_types": {t: actual_nodes[t] for t in NODE_ORDER},
            "edge_types": {t: actual_edges[t] for t in EDGE_ORDER},
            "node_shards": len(node_shards),
            "edge_shards": len(self.shard_files) - len(node_shards),
            "node_bytes": sum(sum(self.line_sizes[t]) for t in NODE_ATTRS),
            "edge_bytes": sum(self.line_sizes["edge"]),
        }
        raw = (self.path / "expected/counts.json").read_bytes()
        counts = json.loads(raw)
        if counts != expected or list(counts) != list(expected) or raw != canonical(counts):
            self.fail(f"expected/counts.json: {counts} != {expected}")
        variable = total - nodes - fixed
        print(
            f"  counts: nodes {nodes} { {t: actual_nodes[t] for t in NODE_ORDER} }; edges {total - nodes} "
            f"{ {t: actual_edges[t] for t in EDGE_ORDER} }; fixed {fixed}, variable {variable} "
            f"({variable / types['email']:.2f} per email); edges per node {(total - nodes) / nodes:.3f}; "
            f"shards {len(node_shards)} + {expected['edge_shards']}"
        )

    def check_line_sizes(self) -> None:
        """Mean line size per type within +-15 % of the means of README section 4.5."""
        parts = []
        for t, nominal in LINE_SIZE.items():
            sizes = self.line_sizes[t]
            mean = sum(sizes) / len(sizes)
            parts.append(f"{t} {min(sizes)}/{mean:.0f}/{max(sizes)}")
            if not nominal * (1 - LINE_SIZE_TOLERANCE) <= mean <= nominal * (1 + LINE_SIZE_TOLERANCE):
                self.fail(f"line size: {t} mean {mean:.0f} outside {nominal} +-15 %")
        node_sizes = [s for t in NODE_ATTRS for s in self.line_sizes[t]]
        print(f"  line bytes min/mean/max: {', '.join(parts)}; all nodes {sum(node_sizes) / len(node_sizes):.0f}")

    def check_start_and_visited(self) -> None:
        """Start lists recomputed (README 6.3) and visited counts recomputed with a BFS (6.6, M5 definitions)."""
        all_adj: dict[str, list[str]] = defaultdict(list)
        social: dict[str, list[str]] = defaultdict(list)
        for e in self.edges.values():
            all_adj[e["src"]].append(e["dst"])
            all_adj[e["dst"]].append(e["src"])
            if e["type"] in ("from", "to", "cc"):
                social[e["src"]].append(e["dst"])
                social[e["dst"]].append(e["src"])
        node_ids = sorted(self.node_ids)
        persons = [i for i in node_ids if self.nodes[i]["type"] == "person"]
        top = sorted(persons, key=lambda i: (-len(all_adj[i]), i))[:10]
        expected_visited = []
        lengths: list[str] = []
        for query, k in QUERIES.items():
            pool = node_ids if query == "neighbours" else persons
            spaced = min(k, len(pool))  # README 6.3: k' = min(k, len(L))
            expected = [pool[i * len(pool) // spaced] for i in range(spaced)]
            expected += [t for t in top if t not in expected]
            actual = [line.decode().rstrip("\n") for line in self.lines(f"start/{query}.txt")]
            if actual != expected:
                self.fail(f"start/{query}.txt differs from the recomputed list")
            if len(set(actual)) != len(actual):
                self.fail(f"start/{query}.txt contains {len(actual) - len(set(actual))} duplicate ids")
            lengths.append(
                f"{query} {len(actual)} (k' {spaced} of {len(pool)} candidates, {len(set(actual))} distinct)"
            )
            graph, depth = (all_adj, 1) if query == "neighbours" else (social, int(query[-1]))
            for start in actual:
                expected_visited.append({"start_id": start, "query": query, "visited": bfs(graph, start, depth)})
        actual_lines = self.lines("expected/visited.jsonl")
        if actual_lines != [canonical(v) for v in expected_visited]:
            self.fail("expected/visited.jsonl differs from the recomputed BFS counts")
        sums = Counter()
        for v in expected_visited:
            sums[v["query"]] += v["visited"]
        print(f"  start lists: {'; '.join(lengths)}")
        print(f"  visited: {len(actual_lines)} lines, sums {dict(sums)}, top person degree {len(all_adj[top[0]])}")

    def check_writes(self) -> None:
        """Write lists (README 6.4): format, entity and shard, old value, new - old in [1 s, 365 d], selection."""
        for name, count in {**CONTENT_LISTS, **M7_LISTS, **M6C_LISTS}.items():
            rel = f"writes/{name}.jsonl"
            entries = [json.loads(line) for line in self.lines(rel)]
            if len(entries) != count or self.lines(rel) != [canonical(e) for e in entries]:
                self.fail(f"{rel}: {len(entries)} entries or not canonical")
            for seq, e in enumerate(entries):
                entity = self.nodes.get(e["id"]) if e["kind"] == "node" else self.edges.get(e["id"])
                prefix = f"{'nodes' if e['kind'] == 'node' else 'edges'}/{e['id'][: self.chars]}.jsonl"
                if list(e) != WRITE_KEYS or e["seq"] != seq or entity is None or e["shard"] != prefix:
                    self.fail(f"{rel}: entry {seq} format, entity or shard")
                    continue
                shift = ms(e["new"]) - ms(e["old"])
                if e["field"] != "updated" or e["old"] != entity["updated"] or not 1000 <= shift <= 365 * DAY_MS:
                    self.fail(f"{rel}: entry {seq} field, old or new")
                if name in CONTENT_LISTS and e["kind"] != ("node" if seq % 2 == 0 else "edge"):
                    self.fail(f"{rel}: entry {seq} does not alternate node, edge")
            if len({e["id"] for e in entries}) != len(entries):
                self.fail(f"{rel}: entities not distinct")
            if name in M6C_LISTS and len({e["shard"] for e in entries}) != len(entries):
                self.fail(f"{rel}: shards not distinct")

    def check_cross_lists(self) -> None:
        """Lists applied in one process (PROCESS_LISTS): no shared entity within a segment; overlaps across segments
        are information (README 6.4: M3's fsync series starts from a fresh run copy)."""
        ids = {
            name: {json.loads(line)["id"] for line in self.lines(f"writes/{name}.jsonl")}
            for name in (*CONTENT_LISTS, *M7_LISTS, *M6C_LISTS)
        }
        info = []
        for proc, segments in PROCESS_LISTS.items():
            for seg in segments:
                for i, a in enumerate(seg):
                    for b in seg[i + 1 :]:
                        if ids[a] & ids[b]:
                            self.fail(f"{proc}: {a} and {b} share {len(ids[a] & ids[b])} entities in one segment")
            for i, seg_a in enumerate(segments):
                for seg_b in segments[i + 1 :]:
                    for a in seg_a:
                        for b in seg_b:
                            info.append(f"{proc} {a}/{b} {len(ids[a] & ids[b])}")
        print(f"  cross-list overlaps across fresh segments (allowed): {'; '.join(info)}")

    def check_samples(self) -> None:
        """Byte-identity sample list (README 6.5)."""
        actual = [line.decode().rstrip("\n") for line in self.lines("samples/byte-identity.txt")]
        if self.size in ("s10k", "s100k"):
            ok = actual == self.shard_files
        else:
            ok = (
                actual == sorted(set(actual))
                and set(actual) <= set(self.shard_files)
                and sum(p.startswith("nodes/") for p in actual) == 32
                and sum(p.startswith("edges/") for p in actual) == 32
            )
        if not ok:
            self.fail("samples/byte-identity.txt: wrong shard list")

    def check_fixtures(self) -> None:
        """Fixture format (README 6.2); the verdicts are checked by check_validity.py."""
        rel = "fixtures/invalid-lines.jsonl"
        cases = [json.loads(line) for line in self.lines(rel)]
        if self.lines(rel) != [canonical(c) for c in cases] or any(list(c) != FIXTURE_KEYS for c in cases):
            self.fail(f"{rel}: not canonical or wrong keys")
        valid = {(c["kind"], c["schema"]) for c in cases if c["expected"] == "valid"}
        expected_valid = {("node", t) for t in NODE_ATTRS} | {("edge", t) for t in ENDPOINTS}
        names = {c["case"] for c in cases if c["expected"] == "invalid"}
        if valid != expected_valid or sum(c["expected"] == "valid" for c in cases) != 14:
            self.fail(f"{rel}: valid control lines {sorted(valid)}")
        if not REQUIRED_INVALID_CASES <= names or len(names) != sum(c["expected"] == "invalid" for c in cases):
            self.fail(f"{rel}: invalid cases missing: {sorted(REQUIRED_INVALID_CASES - names)}")

    def check_other_width(self) -> None:
        """Both widths: identical entity bytes in file order, identical width-independent files (README 4.1, 6.4)."""
        other = self.path.with_name(f"{self.size}-r{self.ratio}-c{5 - self.chars}")
        if not other.is_dir():
            print(f"  width check skipped: {other.name} not found")
            return
        for kind in ("nodes", "edges"):
            digests = []
            for d in (self.path, other):
                h = hashlib.sha256()
                for p in sorted((d / kind).glob("*.jsonl")):
                    h.update(p.read_bytes())
                digests.append(h.hexdigest())
            if digests[0] != digests[1]:
                self.fail(f"width check: concatenated {kind} differ from {other.name}")
        same = ["fixtures/invalid-lines.jsonl", "expected/visited.jsonl", *(f"start/{q}.txt" for q in QUERIES)]
        same += [p.relative_to(self.path).as_posix() for p in (self.path / "schemas").rglob("*.json")]
        for rel in same:
            if (self.path / rel).read_bytes() != (other / rel).read_bytes():
                self.fail(f"width check: {rel} differs from {other.name}")
        for name in (*CONTENT_LISTS, *M7_LISTS):
            mine, theirs = (
                [
                    {k: v for k, v in json.loads(line).items() if k != "shard"}
                    for line in d.joinpath(f"writes/{name}.jsonl").read_bytes().splitlines()
                ]
                for d in (self.path, other)
            )
            if mine != theirs:
                self.fail(f"width check: writes/{name}.jsonl differs from {other.name} beyond the shard")
        print(f"  width check against {other.name}: done")


def bfs(graph: dict[str, list[str]], start: str, depth: int) -> int:
    """Distinct nodes at distance 1..depth from start (start excluded)."""
    seen = {start}
    frontier = [start]
    for _ in range(depth):
        nxt = []
        for u in frontier:
            for v in graph.get(u, ()):
                if v not in seen:
                    seen.add(v)
                    nxt.append(v)
        frontier = nxt
    return len(seen) - 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("datasets", nargs="+", type=Path, help="dataset directories")
    args = parser.parse_args()
    results = [Checker(d).run() for d in args.datasets]
    print(f"{sum(results)} of {len(results)} datasets pass")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
