# GraphMgr Perf Spike: Shared Specification

This document is the shared specification of the GraphMgr storage performance spike (FEAT feat-3-spike-base,
REQ-001). The C# spike (FEAT feat-1-spike-cs), the Python spike (FEAT feat-2-spike-py) and the comparison
(FEAT feat-4-spike-cmp) are implemented from it, without reading another spike's code. Spike code is throwaway.

The key words "shall", "must" and "may" are normative. Where this document and a spike plan differ, this document
wins for everything shared; a difference is reported to the owner and fixed by the change rule (section 16).

Contents:

1. Overview and layout
2. Hosts, host runs and data directory
3. Toolchains, packages and 3.14t exclusions
4. Data specification
5. Canonical encoding
6. Dataset directory contents
7. Generator contract
8. Shared SQL contract
9. Measurement protocol and launcher contract
10. Measurement catalogue
11. Runtime settings
12. Result record format, metric vocabulary and naming scheme
13. Expected-record matrix
14. Thresholds
15. Runtime estimate
16. Change rule

## 1. Overview and layout

The spike measures the revised storage design: nodes and edges in sharded JSONL files (one entity per line, sorted
by id), the graph held in memory at runtime, one shard rewrite per write, git commits at stable states made by the
user. Both language spikes measure the identical bytes with the same protocol on the same hosts and tool versions;
each language uses its own libraries, including its own SQLite.

```
spike/perf/
  README.md               this specification
  versions.json           pinned versions and per-host overrides (REQ-005, REQ-006)
  global.json, nuget.config, Directory.Build.props   shared C# settings (no SDK roll-forward)
  generator/              C# data generator (spike-generator)
  dotnet/                 C# benchmark (spike-bench); code by FEAT feat-1-spike-cs; keep its "env" command
  python/                 Python benchmark (bench.py, one uv.lock for both builds); code by FEAT feat-2-spike-py
  sql/                    shared SQL definitions (section 8)
  scripts/                spike_env.sh, install_toolchain.sh, setup_skeletons.sh, env_capture.py, common.py,
                          launcher.py, evict.py, memwatch.py (memory watchdog), remote_run.py, hash_check.py,
                          dataset_stats.py, git_bench.py, check_results.py, make_results.py, dataset checks,
                          test benchmarks (trivial_bench.py, test_bench.py), test_remote_transport.py, batches/
  results/schema.json     JSON Schema of a result record (section 12)
  results/env/<host>.json environment capture
  results/shared/         <host-run>/*.jsonl (M7), hashes/<host>.json, datasets.json, hash-check-final.json,
                          report-notes.json (host-specific prose of RESULTS.md), RESULTS.md
  results/csharp/         <host-run>/*.jsonl, RESULTS.md (FEAT feat-1-spike-cs)
  results/python/         <host-run>/*.jsonl, RESULTS.md (FEAT feat-2-spike-py)
```

## 2. Hosts, host runs and data directory

| Host | `versions.json` hostname | CPU (logical CPUs) | RAM | Data directory (`GRAPHMGR_SPIKE_DATA`) |
|---|---|---|---|---|
| `nxt` | `nxt` | Intel Core Ultra 9 285HX (24) | 122 GiB | `~/graphmgr-spike-data` (ext4) |
| `jsys0` | `sys0` | Intel Xeon w9-3595X (120) | 502 GiB | `~/graphmgr-spike-data` (ext4 on RAID) |
| `jsys1` | `sys1` | AMD EPYC 9565 (72), VM | 235 GiB | `/work/graphmgr-spike-data` (ext4, `noatime`) |
| `dgx2` | `dgx2` | NVIDIA GB10, aarch64: 10 Cortex-X925 and 10 Cortex-A725 cores (20) | 121 GiB, shared with the GPU | `~/graphmgr-spike-data` (ext4) |

`results/env/<host>.json` is authoritative for the measured machine facts.

**Host runs.** Every result belongs to exactly one host run (`host_run`); each host run gets its own verdicts and
is its own deployment class in FEAT feat-4-spike-cmp.

| `host_run` | `host` | Parallel degree `P` | Settings |
|---|---|---|---|
| `nxt` | `nxt` | all logical CPUs (24) | defaults |
| `nxt-w8` | `nxt` | 8 | C#: `DOTNET_PROCESSOR_COUNT=8`, `DOTNET_GCNoAffinitize=1`; Python: pools of 8; git: `core.preloadIndex=false`, `index.threads=8`, `pack.threads=8`; no CPU pinning |
| `jsys0` | `jsys0` | all logical CPUs (120) | defaults |
| `jsys1` | `jsys1` | all logical CPUs (72) | defaults |
| `dgx2` | `dgx2` | all logical CPUs (20) | defaults; no CPU pinning (both core types) |

dgx2 and the host run `dgx2` were added by FEAT feat-5-spike-dgx2, which delivers their results (section 13).

**Access.** The remote run tool runs on nxt and reaches every other host by ssh in batch mode
(`ssh -o BatchMode=yes <host> ...`). dgx2 is reachable only from jsys0, so its `versions.json` host entry has
`"ssh_via": "jsys0"`, and every ssh use for dgx2 is nested through jsys0 (FEAT feat-5-spike-dgx2, option C):
`ssh -o BatchMode=yes -T jsys0 'ssh -o BatchMode=yes -T dgx2 ...'`, the inner command quoted once for jsys0's login
shell. Each hop uses its existing key: nxt's key for jsys0, jsys0's own `Host dgx2` entry and identity file for dgx2;
there is no nxt key on dgx2, no TCP or agent forwarding and no change on jsys0. `git push` to dgx2 runs git's ssh
through `remote_run.py _git-ssh` (`GIT_SSH_COMMAND`, `GIT_SSH_VARIANT=ssh`), which builds the same nested call. A
detached job survives a lost hop; a lost wait is collected with `remote_run.py fetch`. Hosts without `ssh_via` are
reached directly, as before.

`P` is passed to every benchmark process in the job file (`parallelism`, section 9.3). Every parallel step (thread
pool, process pool, parallel loops, hash sweeps) uses exactly `P` workers.

**One benchmark per host (REQ-019).** Only one benchmark process runs per host at a time, across all spike
features. The remote run tool holds the per-host lock `$GRAPHMGR_SPIKE_DATA/bench.lock` (`flock`, exclusive) for
the whole batch; `nxt` and `nxt-w8` share the lock and never overlap. Every measured run, on `nxt` too, goes through
the remote run tool, which checks out the given commit under the data directory, sources `scripts/spike_env.sh`,
passes `GRAPHMGR_SPIKE_DATA`, runs the batch through the launcher and the watchdog, and copies the result files
back to `spike/perf/results/<lang>/<host-run>/` on nxt. Before the first full run on a host, and again before the
final report, it runs the cross-host dataset hash check (REQ-010, REQ-017).

**Data directory layout (REQ-007).** All working files live under the data directory; nothing is written elsewhere
except the toolchains in the home directory (section 3).

```
$GRAPHMGR_SPIKE_DATA/
  <dataset>/                      24 datasets, e.g. s1m-r5-c3 (section 6), read-only after generation
  sqlite-cache/<lang>/<dataset>/cache.db   prepared SQLite cache files for M6c and M6c-o (section 9.6)
  tmp/run-<job_id>/               per-process work directory (run copies, temporary databases), deleted after the process
  m7/                             M7 repository copies, one at a time
  checkout/<commit>/              repository checkouts of the remote run tool
  cache/{uv,nuget}/               uv and NuGet caches
  venv/cpython-<version>/         Python environments (GIL and free-threaded)
  bench.lock                      per-host lock
```

## 3. Toolchains, packages and 3.14t exclusions

Pinned in `versions.json`, installed in the home directory without administrator rights (REQ-005), checked by
`scripts/env_capture.py` before every batch (REQ-006): .NET SDK 10.0.405 (runtime 10.0.16) in `~/.dotnet`;
uv 0.13.15, CPython 3.14.11 and 3.14.11t under `~/.graphmgr-spike/`; git 2.53.0 (system git on nxt and jsys1, built
from source on jsys0 and dgx2 under `~/.graphmgr-spike/git/2.53.0`). The .NET SDK, uv and CPython are the builds of
the host's architecture: x86_64, and aarch64 on dgx2 (.NET linux-arm64; CPython `aarch64-unknown-linux-gnu`; uv from
`uv_url_aarch64` and `uv_sha256_aarch64` of `versions.json`, which `install_toolchain.sh` selects by `uname -m`). A run
starts only if the check passes; a deviation that cannot be removed needs a per-host override entry in
`versions.json` (`{"<host>": [{"item", "actual", "reason"}]}`), which is copied into `results/env/<host>.json` and
into `params.override` of every result of that host.

**Compare-only overrides.** `scripts/env_capture.py --compare` checks that the env files of all hosts show the same
identity keys (versions, build strings of both CPython builds, packages, lock files). An identity key that differs
for a reason that cannot be removed (for example the build stamp `cpython_build` of the aarch64 CPython build) needs
an owner-approved entry in the section `compare_overrides` of `versions.json`
(`{"<host>": [{"item", "actual", "reason"}]}`, `item` an identity key of `env_capture.py --compare`, `actual` the
host's value). It is compare-only: `--compare` reports the key as `OVERRIDE` instead of a mismatch; it has no effect
on the version check and is not copied into `params.override` (the launcher reads `overrides` only). The capture
copies the host's entries into `results/env/<host>.json` (key `compare_overrides`, written only when the host has
entries) as evidence.

Packages (locked; changes only by pull request into `dev`):

| Project | Packages (versions in the lock file) | Lock |
|---|---|---|
| `dotnet/` | System.IO.Hashing 10.0.16, Microsoft.Data.Sqlite 10.0.16, JsonSchema.Net 9.7.2, NJsonSchema 11.6.2 | `packages.lock.json` |
| `generator/` | none | `packages.lock.json` |
| `python/` | xxhash 4.1.0, jsonschema 4.26.0, fastjsonschema 2.22.3, jsonschema-rs 0.66.0, watchdog 7.1.1, inotify-simple 2.0.1; orjson 3.13.0 in extra `gil` | one `uv.lock` |

SQLite is recorded, not pinned: Microsoft.Data.Sqlite bundles SQLite 3.54.0, Python `sqlite3` uses 3.55.0 (both
builds), identical on the x86_64 hosts; dgx2's versions are those of its env capture. The difference is a known
limitation of every SQLite comparison.

**3.14t lock mechanism and exclusions (REQ-015).** One `uv.lock` serves both builds. Packages without a cp314t wheel
are only in the optional extra `gil`: the GIL environment is synced with `--extra gil`, the free-threaded one
without it (`uv sync --locked --no-build`). Excluded for 3.14t:

| Package | Reason | Affected variants | Affected measurements | Handling |
|---|---|---|---|---|
| orjson 3.13.0 | no cp314t wheel | `cpython-ft-st`, `cpython-ft-tp` | M1, M1b, M2, M4b, M5 (parser); M3 (serializer) | stdlib `json` is used as parser and serializer; nothing is skipped; the conditional variant `cpython-st-json` is therefore **needed** (FEAT feat-2-spike-py REQ-016) |

All other packages, including the transitive `rpds-py`, have cp314t or pure wheels, and the free-threaded
interpreter keeps the GIL disabled after importing all of them. xxhash, jsonschema, fastjsonschema, jsonschema-rs,
watchdog and inotify-simple are therefore available in the free-threaded variants. On aarch64 (dgx2) the same
`uv.lock` installs the manylinux aarch64 wheels of the same versions (`manylinux_2_28`; glibc 2.39), with the same
exclusion (orjson only); the env capture checks that the free-threaded interpreter keeps the GIL disabled there too.

## 4. Data specification

The generator (section 7) is the reference implementation of this section. The language spikes rely only on the
properties stated here, never on the exact text values.

### 4.1 Datasets

- Sizes (total number of entities, nodes plus edges, fixed across ratios): `s10k` = 10 000, `s100k` = 100 000,
  `s1m` = 1 000 000, `s12m` = 12 000 000.
- Node-to-edge ratios 1:3, 1:5, 1:10, written as the integer `ratio` = 3, 5, 10 (edges per node).
- Shard widths 2 and 3 hex characters (`shard_chars` = 2, 3).
- Dataset name `<size>-r<ratio>-c<chars>`, e.g. `s1m-r5-c3`, `s12m-r10-c2`. 4 × 3 × 2 = 24 datasets per host.
- Counts: `nodes = floor(N / (1 + ratio))`, `edges = N - nodes`. Example: `s12m-r10`: 1 090 909 nodes and
  10 909 091 edges.
- The entity content depends only on seed, size and ratio. Both shard widths of a size and ratio contain the
  identical entities with identical bytes per line; only the split into files differs. Concatenating all shards of a
  directory in file-name order gives the same byte sequence at both widths.

### 4.2 Types and counts

Node types and their share of `nodes`: `person` 0.15, `document` 0.10, `thread` 0.15, `tag` 0.02, `folder` 0.03,
`email` = the remainder (about 0.55). Each count except `email` is `floor(nodes × share)`.

Edge types (src type → dst type):

| Edge type | src | dst | Per entity |
|---|---|---|---|
| `from` | email | person | exactly 1 per email |
| `to` | email | person | 1 per email, plus variable |
| `cc` | email | person | variable |
| `in_thread` | email | thread | exactly 1 per email |
| `in_folder` | email or document | folder | exactly 1 per email and per document |
| `tagged` | email | tag | variable |
| `has_attachment` | email | document | variable |
| `authored_by` | document | person | exactly 1 per document |

Fixed edges: `4 × emails + 2 × documents`. Variable edges: `V = edges - fixed` (always ≥ 0, e.g. about 0.6 × nodes
at 1:3, 2.6 × nodes at 1:5, 7.6 × nodes at 1:10). Each of the `V` variable edges picks its email uniformly at random
and its type with the weights `to` 0.45, `cc` 0.30, `tagged` 0.15, `has_attachment` 0.10. This gives the exact
total and a Poisson-like number of variable edges per email (mean about 1.1 at 1:3, 4.7 at 1:5, 13.8 at 1:10).

### 4.3 Degree distribution

- Person popularity follows a Zipf law with exponent 1.0 over the persons in creation order (person `k`, 1-based,
  has weight `1/k`). It applies to the dst of `from`, `to`, `cc` and `authored_by`. The first persons are hubs.
- Folders (dst of `in_folder`) and tags (dst of `tagged`): Zipf with exponent 1.0 over creation order.
- Threads (dst of `in_thread`) and documents (dst of `has_attachment`): uniform.
- Within one email, the person dsts of `from`, `to` and `cc` are pairwise distinct, the tags are distinct and the
  documents are distinct; a colliding draw is repeated. There are no duplicate edges.

### 4.4 Ids, timestamps, seed

- Seed: **20261213** for every dataset.
- Random numbers: xoshiro256** seeded through SplitMix64. Every purpose has its own stream, seeded with
  `SplitMix64(seed XOR FNV-1a-64(key))`, where `key` is an ASCII string. The generator's keys, for example for
  `s1m-r5`: `s1m-r5/nodes` (node timestamps and a content seed per node; the node text comes from a stream seeded
  with that content seed), `s1m-r5/edges`, `s1m-r5/ids` (all node ids in creation order, then all edge ids),
  `s1m-r5/writes/<list>` (content write lists, e.g. `s1m-r5/writes/m3-fsync`), and the width-dependent
  `s1m-r5-c3/writes/m6c-<n>` and `s1m-r5-c3/samples`. Streams for entity content never include the shard width;
  streams for shard-dependent lists (M6c, samples) do. Never the clock, never `Guid.NewGuid()`.
- Ids: random UUIDv4 from the stream (version nibble 4, variant bits `10`), written as lowercase
  `xxxxxxxx-xxxx-4xxx-[89ab]xxx-xxxxxxxxxxxx`; a collision is redrawn. Nodes and edges have ids from the same space.
- Timestamps: UTC, exactly `yyyy-MM-ddTHH:mm:ss.fffZ` (24 characters). Node `created` is uniform in
  2016-01-01T00:00:00.000Z to 2025-12-31T23:59:59.999Z; node `updated` = `created` + uniform 0 to 30 days (ms
  resolution). Edge `created` = `updated` = the `created` of its src node.
- `schema_version` is the integer `1` for every entity.

### 4.5 Line format

Node line keys, in this fixed order: `id`, `type`, `schema_version`, `created`, `updated`, `name`, `description`
(optional), `ref` (optional), `attrs`.

Edge line keys, in this fixed order: `id`, `type`, `src`, `dst`, `directed`, `schema_version`, `created`,
`updated`, `attrs`. `directed` is `true` for every generated edge.

`attrs` is an object; its keys are in the order listed below. Text values use printable ASCII (0x20 to 0x7E) only;
there are no floats and no `null` values; integers are non-negative and below 2^31.

| Type | `name` | `description` | `ref` | `attrs` (key: type) |
|---|---|---|---|---|
| email | subject, 12 to 60 chars | 50 %, 30 to 100 chars | 30 %, `imap://mail.example.org/<folder>/<uid>` | `message_id`: `<32 hex>@mail.example.org`; `size`: int 1 000 to 5 000 000; `seen`: bool; `flags`: array of 0 to 3 distinct values of `answered`, `flagged`, `draft`, `forwarded` |
| person | `First Last`, 5 to 30 chars | 20 %, 10 to 60 chars | none | `email`: `<first>.<last>.<n>@example.org`; `org`: 3 to 30 chars; `phone`: `+41 44 ddd dd dd` |
| document | `<word>-<word>.<ext>`, ext `pdf`, `docx`, `xlsx`, `txt` | 30 %, 20 to 80 chars | 50 %, `store://attachments/<16 hex>` | `mime`: one of 4 MIME types matching ext; `size`: int 100 to 50 000 000; `sha256`: 64 hex |
| thread | subject, 12 to 60 chars | none | none | `last_activity`: timestamp |
| tag | word, 3 to 16 chars | none | none | `color`: `#rrggbb` (lowercase hex); `system`: bool |
| folder | word, 3 to 20 chars | none | none | `path`: `/<word>[/<word>]`, 2 to 60 chars; `unread`: int 0 to 1 000 000 |
| `tagged` edge | | | | `by`: `user` or `rule` |
| `has_attachment` edge | | | | `index`: int 0 to 1 000 (0-based attachment position in the email) |
| other edges | | | | empty object `{}` |

To exercise every serializer, the generator deliberately puts characters that some encoders escape by default into
some values: about 5 % of email subjects contain a quoted word (`"`), 5 % contain `<draft>`, 3 % contain ` & `;
about 5 % of person names contain `'`; about 5 % of document names contain `+`; about 10 % of folder paths contain
`\`; paths and refs contain `/`.

Resulting line sizes (mean bytes per line including `\n`, measured at s100k; Task 120.130 checks them): email ~387,
document ~380, person ~293, thread ~257, tag ~211, folder ~217 (all nodes ~344); edges ~272. Edges cannot reach the
planned 200 bytes, because three UUIDs and two timestamps alone take 156 bytes.

Example lines (wrapped and with some ids shortened for reading only; a real line has no line break):

```
{"id":"0a3f4c2e-9b1d-4e7a-8c55-1f2e3d4c5b6a","type":"tag","schema_version":1,"created":"2019-03-07T10:15:42.381Z",
"updated":"2019-03-21T08:02:11.004Z","name":"urgent","attrs":{"color":"#c0392b","system":false}}
{"id":"0a3f9e11-2c4b-4d6f-9a10-7b8c9d0e1f20","type":"tagged","src":"5e6f...","dst":"0a3f4c2e-...","directed":true,
"schema_version":1,"created":"2021-11-02T17:44:09.120Z","updated":"2021-11-02T17:44:09.120Z","attrs":{"by":"rule"}}
```

### 4.6 Sharding and sorting

- An entity's shard is the first 2 or 3 characters of its id: `nodes/<prefix>.jsonl` for nodes,
  `edges/<prefix>.jsonl` for edges (e.g. `nodes/0a3.jsonl`, `edges/0a.jsonl`).
- Lines within a shard are sorted by id in ordinal (byte) order; file names sort the same way.
- Only non-empty shards are written. The "known shard file list" of a dataset is the list of all `nodes/*.jsonl` and
  `edges/*.jsonl` files, taken once at load.

## 5. Canonical encoding

Every shard file, and every line any spike writes, follows this encoding; serializing an unchanged shard reproduces
it byte for byte (byte-identity check).

- UTF-8 without BOM; since all data is printable ASCII, the file is ASCII.
- Compact JSON: no whitespace outside strings; separators `,` and `:`.
- Keys in the fixed order of section 4.5 (top level and `attrs`).
- Strings: only `"` (as `\"`) and `\` (as `\\`) are escaped. All other printable ASCII characters, including `/`,
  `<`, `>`, `&`, `'` and `+`, are written as they are. Any `\u` escape a writer emits uses lowercase hex (the data
  contains no character that needs one).
- Optional keys (`description`, `ref`) are left out when absent, never written as `null`. Empty `attrs` is `{}`,
  an empty array is `[]`.
- Integers in plain decimal without sign, exponent, fraction or leading zeros; booleans `true` and `false`.
- `\n` after every line, including the last. No `\r`.

Library notes: orjson's default compact output and Python's `json.dumps(obj, separators=(",", ":"))` match this
encoding. .NET's `Utf8JsonWriter` with the default encoder does not (it escapes `<`, `>`, `&`, `'`, `+`); the C#
spike must use an encoder that escapes only `"` and `\` (for example `JavaScriptEncoder.UnsafeRelaxedJsonEscaping`,
verified by the byte-identity check) and write timestamps as the original 24-character strings.

## 6. Dataset directory contents

Every dataset directory `$GRAPHMGR_SPIKE_DATA/<dataset>/` is self-contained and read-only after generation (REQ-017):

| Path | Content | Format |
|---|---|---|
| `nodes/<prefix>.jsonl`, `edges/<prefix>.jsonl` | the shards | section 4, 5 |
| `schemas/draft-07/node/<type>.json`, `schemas/draft-07/edge/<type>.json` | one JSON Schema per node type (6) and edge type (8), draft 7 copy | 6.1 |
| `schemas/draft-2020-12/node/<type>.json`, `schemas/draft-2020-12/edge/<type>.json` | the same, draft 2020-12 copy | 6.1 |
| `fixtures/invalid-lines.jsonl` | invalid-line fixtures with expected verdicts (plus valid control lines) | 6.2 |
| `start/neighbours.txt`, `start/hop2.txt`, `start/hop3.txt` | query start lists | 6.3 |
| `writes/<list>.jsonl` | write lists for every writing measurement | 6.4 |
| `samples/byte-identity.txt` | shards for the byte-identity check | 6.5 |
| `expected/visited.jsonl` | reference visited counts | 6.6 |
| `expected/counts.json` | entity counts per type, shard counts, bytes | 6.6 |
| `manifest.json` | generator parameters and every file with bytes and line count | 6.7 |

All text files of this table end every line with `\n`, use the canonical encoding where they hold JSON, and are
byte-identical on every host (cross-host hash check, XXH3-64 of every file).

### 6.1 Schemas (REQ-004)

- The two copies differ only in the `$schema` value: `http://json-schema.org/draft-07/schema#` and
  `https://json-schema.org/draft/2020-12/schema`. No `$id`, no `$ref`, no `$defs`.
- Allowed keywords only: `type`, `properties`, `required`, `enum`, `pattern`, `additionalProperties`, `minLength`,
  `maximum`, and `items` with a single schema.
- Every object (entity and `attrs`) has `"additionalProperties": false` and `required` listing every non-optional
  key; `type` has `"enum": ["<type>"]`; `schema_version` has `"type": "integer"`, `"enum": [1]`; `directed` is
  `boolean`; strings that are not patterned have `"minLength": 1`; integers have `maximum` (the bounds of 4.5).
- `pattern` uses only the portable subset: anchors `^` `$`, ASCII character classes such as `[0-9a-f]`, literal
  characters, `{n}` and `{n,m}` quantifiers; a literal dot is written `[.]`; no lookaround, no `\d`, `\w`, `\s`.
  Patterns: id, src, dst `^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$`; timestamps
  `^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}[.][0-9]{3}Z$`; plus `message_id`, `sha256`, `color`.
- Schema selection: a line from `nodes/` is validated against `node/<type>.json`, a line from `edges/` against
  `edge/<type>.json`, where `<type>` is the line's `type` value. `in_folder` has one schema for both src types.
- Library to copy: JsonSchema.Net, `jsonschema`, `jsonschema-rs` use the draft 2020-12 copy; NJsonSchema and
  `fastjsonschema` use the draft 7 copy.

### 6.2 Invalid-line fixtures

`fixtures/invalid-lines.jsonl`, one case per line:

```
{"case":"node-person-schema-version-string","kind":"node","schema":"person","expected":"invalid","entity":{...}}
```

`kind` is `node` or `edge`, `schema` the schema to validate against (independent of `entity.type`), `expected` is
`valid` or `invalid`, `entity` the parsed entity. Cases: one valid control line per node and edge type (14), and at
least these invalid cases: wrong JSON type (`schema_version` as string, `directed` as string, `attrs.size` as
string), missing required field (email without `name`, `to` edge without `dst`, document `attrs` without `sha256`),
invalid enum value (`type` = `e-mail`, flag `deleted`), pattern violation (uppercase id, timestamp without
milliseconds, invalid `message_id`), unknown property (top level, inside `attrs`, on an edge), optional key written
as `null` (`description: null`), `maximum` exceeded, empty `name`. A library passes the fixture check only if its
verdict equals `expected` for every case; otherwise it gets a `failed` record with reason `fixture check: <case>`
and is not timed (FEAT feat-1-spike-cs REQ-004, FEAT feat-2-spike-py REQ-004). Reference verdicts come from
`jsonschema` (ACC-010).

### 6.3 Query start lists (REQ-003)

Plain text, one id per line. `L` is the sorted list of all node ids (neighbours) or all person ids (hop2, hop3);
with `k' = min(k, len(L))`, the evenly spaced part takes `L[floor(i × len(L) / k')]` for `i = 0 .. k'-1`; then the
10 persons with the highest degree (all incident edges of any type, ties by id ascending) are appended in descending
degree order, skipping ids already in the list. No list contains an id twice; where `len(L) < k` (at s10k: hop2 at
every ratio, neighbours at ratio 10) the evenly spaced part is all of `L`.

| File | Evenly spaced `k` over | Plus |
|---|---|---|
| `start/neighbours.txt` | 1 000 over all nodes | 10 top-degree persons |
| `start/hop2.txt` | 500 over persons | 10 top-degree persons |
| `start/hop3.txt` | 100 over persons | 10 top-degree persons |

### 6.4 Write lists (REQ-003)

JSONL, one change per line, all lines of one file name distinct entities:

```
{"seq":0,"kind":"node","id":"<uuid>","shard":"nodes/0a3.jsonl","field":"updated","old":"2019-03-21T08:02:11.004Z","new":"2026-04-02T11:05:59.317Z"}
```

`seq` is 0-based; `kind` is `node` or `edge`; `shard` is the path relative to the dataset directory; `field` is
always `updated`; `old` is the current value; `new` = `old` + uniform 1 s to 365 days (ms). Since both values have
24 characters, a change keeps the line length. Applying a change means: set the entity's `updated` to `new`; the
expected shard bytes are the original bytes with the substring `"updated":"<old>"` of that line replaced by
`"updated":"<new>"`. A benchmark checks `old` before applying and records `failed` on a mismatch.

**Several writes to one shard.** A job may write the same shard more than once (M3, M4b, M4c and M6w: 100 to 500
entries over 256 or 4 096 shards per kind). The expected bytes of a write are then the shard's bytes after all
earlier writes of the job to that shard (in the same run copy), with the substring of that write's line replaced;
the first write to a shard starts from the original bytes. The shared checks (`check_sql.py`, `spike-bench
check-sql`) compare this way.

**Lists in one process.** The entries of one file name distinct entities; two different lists may name the same
entity (the lists come from independent streams). M3 applies `m3-nofsync.jsonl` and then `m3-fsync.jsonl` in one
process: the `m3-fsync` series starts from a fresh run copy (`<work_dir>/data-fsync/`, section 9.5) and a fresh
setup load (after the store of the `m3-nofsync` series is released), so both lists apply to the original bytes and
every `old` value holds. No other two lists are applied to the same run copy: M4b, M4c and M6w use one list per job,
M6c and M6c-o one list per job (`changes`), and every M7 change step starts from the reset to the initial commit.
`scripts/check_dataset.py` checks this rule (overlaps across fresh starts are reported for information).

| File | Entries | Selection | Used by |
|---|---|---|---|
| `writes/m3-nofsync.jsonl` | 500 | alternating node, edge (starting with node), uniform without replacement | M3 without fsync |
| `writes/m3-fsync.jsonl` | 500 | same, own stream | M3 with fsync |
| `writes/m4b.jsonl` | 100 | same | M4b |
| `writes/m4c.jsonl` | 100 | same | M4c |
| `writes/m6w.jsonl` | 500 | same | M6w |
| `writes/m6c-1.jsonl`, `m6c-10.jsonl`, `m6c-100.jsonl` | 1, 10, 100 | that many distinct shard files, uniform over all node and edge shards; one uniform entity per shard | M6c, M6c-o (changed shards) |
| `writes/m7-1.jsonl`, `m7-100.jsonl`, `m7-10000.jsonl` | 1, 100, 10 000 | uniform over all entities without replacement | M7 |

All lists exist in every dataset (also where the measurement does not run at that size; M7 tests use s10k). Content
lists are identical at both shard widths except for the `shard` value; the M6c lists depend on the width.

### 6.5 Byte-identity sample list

`samples/byte-identity.txt`, one shard path per line (relative to the dataset directory): for `s10k` and `s100k`
every shard file of the dataset; for `s1m` and `s12m` 64 seeded distinct shards (32 from `nodes/`, 32 from
`edges/`), sorted.

### 6.6 Expected results (REQ-014)

`expected/visited.jsonl`: one line per start id and query, in start-list order, queries in the order `neighbours`,
`hop2`, `hop3`:

```
{"start_id":"<uuid>","query":"hop2","visited":12345}
```

`visited` is computed by a single-threaded breadth-first search with the query definitions of M5 (section 10).

`expected/counts.json`:

```
{"size":"s1m","ratio":5,"shard_chars":3,"seed":20261213,"entities":1000000,"nodes":166666,"edges":833334,
 "node_types":{"email":91670,...},"edge_types":{"from":91670,...},"node_shards":4096,"edge_shards":4096,
 "node_bytes":...,"edge_bytes":...}
```

The entity-count check after load compares `nodes`, `edges`, `node_types` and `edge_types`.

### 6.7 Manifest

`manifest.json`: `{"generator":"spike-generator","seed":20261213,"size":...,"ratio":...,"shard_chars":...,
"files":[{"path":"nodes/000.jsonl","bytes":...,"lines":...},...]}`, files sorted by path, no timestamps, so it is
byte-identical on every host. Hashes are not in the manifest; the hash check tool writes
`results/shared/hashes/<host>.json` (`{"<dataset>/<path>": "<xxh3-64 hex>"}`) and compares hosts.

## 7. Generator contract

`spike/perf/generator/` (`spike-generator`, C#, single implementation, so byte identity across hosts follows from
the pinned runtime). Phase 120 implements:

```
spike-generator generate --data <dir> --size <s10k|s100k|s1m|s12m> --ratio <3|5|10> --chars <2|3>
spike-generator generate --data <dir> --all
```

The seed is fixed (20261213) and not a parameter. A dataset is written into `<dir>/<dataset>.partial/` and renamed
to `<dir>/<dataset>/` when complete; an existing dataset is not overwritten. The generator writes every file of
section 6, including the BFS reference counts. Determinism is checked by two runs with identical hashes (ACC-002).

## 8. Shared SQL contract

`spike/perf/sql/` (Phase 120, REQ-013) is used unchanged by both language spikes. Parameters use the `:name`
style, which both Microsoft.Data.Sqlite and Python `sqlite3` bind. SQLite JSON functions are not used.

| File | Content |
|---|---|
| `README.md` | build procedure: PRAGMAs, insert order (file order, nodes then edges), transaction size 100 000 rows, indexes after the bulk insert, journal mode of file databases |
| `schema.sql` | tables `node`, `edge`, `shard` (no indexes) |
| `pragmas.sql` | PRAGMAs for building and querying |
| `indexes.sql` | indexes, created after the bulk insert |
| `insert_node.sql`, `insert_edge.sql`, `insert_shard.sql` | prepared inserts |
| `query_neighbours.sql`, `query_hop2.sql`, `query_hop3.sql` | M5 queries (`WITH RECURSIVE` where needed), parameter `:start`; each returns the distinct visited node ids as rows |
| `m6w_update_node.sql`, `m6w_update_edge.sql` | update `updated` of one row by id |
| `select_shard_nodes.sql`, `select_shard_edges.sql` | all rows of one shard in id order (M6w read-back) |
| `select_all_nodes.sql`, `select_all_edges.sql` | all rows (M6c-o; M6c-o only reads the cache) |
| `select_shards.sql` | recorded shard stats for the stat sweep (M6c, M6c-o) |
| `delete_shard_nodes.sql`, `delete_shard_edges.sql`, `update_shard.sql` | M6c reconcile (M6c only) |

Columns: `node(id, shard, type, schema_version, created, updated, name, description, ref, attrs)` and
`edge(id, shard, type, src, dst, directed, schema_version, created, updated, attrs)`, with `attrs` as the canonical
JSON text, `description` and `ref` `NULL` when absent, so a shard can be serialized back canonically from its rows.
`shard(path, size, mtime_ns)` holds the stat of every shard file when the cache was built or last reconciled.
Every M6 result records `select sqlite_version()` in `params.sqlite_version`.

## 9. Measurement protocol and launcher contract

### 9.1 Process model

- A **job** is one benchmark process: one repetition of one measurement in one configuration, at one size, for one
  process-level series value (`cache`, `changes`). Every repetition, including the warm-up, runs in a new process
  started by the launcher (`scripts/`, REQ-020). No state is carried between processes except the OS page cache and
  the files the protocol provides (datasets, prepared SQLite caches).
- T1 therefore includes process start: runtime start and JIT for C#, interpreter start and imports for Python.
- A **configuration** (REQ-018) is `lang`, `variant`, `lib`, `measurement`, `ratio`, `shard_chars`, `host_run`.
- A **cell** is configuration plus `size`, series values and `run`.
- Repetitions per configuration, size and process-level series: one discarded warm-up (`run` 0, never written),
  then `run` 1 to 5 at s10k, s100k and s1m, and 1 to 3 at s12m. M7 has its own design (section 10).
- Order within a configuration: sizes ascending; within a size, process-level series in the order of section 13
  (`cold` before `warm`, `changes` 1, 10, 100); within a series: warm-up, then runs 1 to R.
- Before every job, before its preparation, eviction or pre-read, the launcher records the machine load
  (`/proc/loadavg`) in `params.machine_load`.
- Reports give minimum, median and maximum over the runs; latency measurements give p50, p95 and p99 over their
  operations within one run (nearest rank: the value at index `ceil(q × n) - 1` of the sorted durations).
- Durations are measured with the monotonic clock (`CLOCK_MONOTONIC`) and written in `ms` with up to three decimals.

### 9.2 Cache state

- `cold`: before T0, the launcher evicts every data file the job reads (dataset shards; for M6c and M6c-o also the
  cache copy) with `fdatasync` then `posix_fadvise(POSIX_FADV_DONTNEED)` (REQ-009); runtimes and libraries stay
  cached. On jsys1 the hypervisor cache cannot be evicted (see `env`).
- `warm`: before T0, the launcher reads every data file the job reads once, sequentially, to the end.
- In both cases the launcher measures the cached share of those files with `mincore` just before T0 and writes it to
  `params.cached_share` (fraction 0 to 1). Measurements without a `cache` series run warm without pre-read
  (`params.cache` = `null`, `cached_share` = `null`), except M4 part (s) and M7, which are warm by their definition:
  the launcher pre-reads their data files (M7: the dataset's shards, before the repository copy) and records
  `cached_share`, with `params.cache` = `null`.

### 9.3 Launcher contract (REQ-020)

Input: a **batch file** (JSON), written by the language spike or by hand:

```
{"label":"m1-load","lang":"csharp","host_run":"nxt-w8",
 "configurations":[{"measurement":"M1","variant":"par","lib":"none","ratio":5,"shard_chars":3,
                    "sizes":["s10k","s100k","s1m","s12m"],"series":[{"cache":"cold"},{"cache":"warm"}]}]}
```

`series` lists the process-level series values; omitted keys are `null`. The launcher derives the command, the
environment, the preparation and the parallel degree from `lang`, `variant`, `measurement` and `host_run`.

For every job the launcher:

1. records the machine load (9.1), prepares the work directory `$GRAPHMGR_SPIKE_DATA/tmp/run-<job_id>/` (run copy,
   cache copy, section 9.5; prepared cache, 9.6), evicts or pre-reads (9.2), measures `cached_share`, writes the job
   file `<work_dir>/job.json` and computes the job's memory limit (9.7); if any part of this step fails (for
   example a missing dataset, a failed hard link, an `old` mismatch of an M6c change, a failed preparation job), it
   writes one `failed` record (metric `run`, reason `prepare: ...`) for the cell and goes on with the batch;
2. records `t0_ns` (`CLOCK_MONOTONIC`, ns) immediately before starting the process;
3. starts the benchmark in a new process with `oom_score_adj` 1000 (inherited by its children), the environment of
   the table below plus `GRAPHMGR_SPIKE_T0_NS=<t0_ns>` and `GRAPHMGR_SPIKE_READY_FD=<fd>` (write end of a pipe), and
   the job file path as the last argument;
4. attaches the memory watchdog to the process tree (REQ-008) and enforces the time cap (9.7);
5. receives the ready signal and logs its receive time;
6. after exit: on exit code 0 or 3, fills the launcher fields into every record of `<work_dir>/records.jsonl`
   (`params.limit_bytes`, `peak_pss_bytes`, `peak_rss_bytes`, `peak_hwm_bytes`, `machine_load`, `cached_share`,
   `bench_commit`, `override`), validates them against `results/schema.json` and appends them to the batch result
   file; otherwise discards them and writes one `stopped` or `failed` record (metric `run`); applies the stop policy
   (9.7) and writes the `skipped` records;
7. deletes the work directory and keeps a short log (exit code, signal, last 50 lines of stderr) in
   `results/<lang>/<host-run>/logs/<batch>/<job_id>.log`.

Commands (always the built or installed artefact, never `dotnet run` or `uv run`, so that T1 contains no build or
sync step):

| `lang` | Variants | Command | Extra environment |
|---|---|---|---|
| `csharp` | `st`, `par`, `sqlite-mem`, `sqlite-file` | `spike/perf/dotnet/bin/Release/net10.0/spike-bench run <job.json>` | `nxt-w8`: `DOTNET_PROCESSOR_COUNT=8`, `DOTNET_GCNoAffinitize=1` |
| `csharp` | `par-sgc` | same | additionally `DOTNET_gcServer=1` |
| `python` | `cpython-st`, `cpython-pp`, `cpython-st-slots`, `cpython-st-json`, `sqlite-mem`, `sqlite-file` | `$GRAPHMGR_SPIKE_VENV/bin/python spike/perf/python/bench.py run <job.json>` | none |
| `python` | `cpython-ft-st`, `cpython-ft-tp` | `$GRAPHMGR_SPIKE_VENV_FT/bin/python spike/perf/python/bench.py run <job.json>` | none |
| `shared` | `git` | `$GRAPHMGR_SPIKE_VENV/bin/python spike/perf/scripts/git_bench.py run <job.json>` | none |

The C# benchmark is built once per batch (`dotnet build -c Release`, locked restore) before the first job. The
launcher sets no other runtime variables (no `PYTHON_GIL`, no `PYTHONHASHSEED`, no `DOTNET_TieredPGO` and so on).

**Job file** (`job.json`, written by the launcher, read by the benchmark):

```
{"job_id":"<uuid>","lang":"python","variant":"cpython-pp","lib":"none","measurement":"M1",
 "host":"nxt","host_run":"nxt-w8","size":"s1m","ratio":5,"shard_chars":3,"run":1,
 "series":{"cache":"warm","changes":null},"parallelism":8,"seed":20261213,
 "dataset_dir":"/home/.../graphmgr-spike-data/s1m-r5-c3",
 "data_dir":"<run copy or dataset_dir>","work_dir":".../tmp/run-<job_id>","cache_db":null,
 "records_path":".../tmp/run-<job_id>/records.jsonl","spike_perf_dir":".../checkout/<commit>/spike/perf"}
```

- `dataset_dir`: the shared dataset; lists, schemas, fixtures and expected files are read from here.
- `data_dir`: where the shards are read and written: the run copy for writing measurements, else `dataset_dir`.
- `cache_db`: path of the cache copy for M6c and M6c-o, else `null`.
- `work_dir`: scratch space (temporary SQLite files of M6, M6d, M6w go to `<work_dir>/db.sqlite`).

**Ready signal.** Every benchmark process signals ready exactly once: when its load or setup is complete and queries
can be answered (for M1 after indexing, for M1b after validation, for M6d after the indexes exist, for M6c after
reconcile, for M6c-o after the changed shards are applied; for all others after the setup load, before the measured
operations). It reads `t_ready_ns` from `CLOCK_MONOTONIC` (C#: `Stopwatch.GetTimestamp()`, which is
`CLOCK_MONOTONIC` in ns on Linux; the benchmark asserts `Stopwatch.Frequency == 1_000_000_000`; Python:
`time.clock_gettime_ns(time.CLOCK_MONOTONIC)`) and writes the ASCII line `ready <t_ready_ns>\n` to the file
descriptor `GRAPHMGR_SPIKE_READY_FD` (C#: `new FileStream(new SafeFileHandle(fd, true), FileAccess.Write)`;
Python: `os.write(fd, ...)`). T1 is `(t_ready_ns - GRAPHMGR_SPIKE_T0_NS) / 1e6` ms and is written by the benchmark
as metric `t1` where section 10 lists it. The benchmark must compute `t1` from the same `t_ready_ns` value it writes
to the pipe (one clock read, not a second one). The launcher compares every `t1` record with the value computed
from the ready line and fails the job (reason `t1 <value> does not match the ready signal`) when they differ by
more than 0.002 ms, which allows only the rounding to three decimals. A process that exits without ready signal is
recorded as `failed` (reason `no ready signal`).

**Exit codes.** 0: success, records written. 3: the benchmark detected a failure (fixture check, count check,
byte-identity check, visited check, `old` mismatch) and wrote at least one `failed` record with the reason; its
other records are kept. Any other code or a signal: the launcher writes a `failed` record (reason
`exit code <n>` or `signal <name>` plus the last stderr line).

**Records written by the benchmark.** Appended to `records_path`, one compact JSON line each, all fields of section
12; launcher fields may be omitted or `null`, the launcher fills them.

### 9.4 Correctness checks (run outside every timed region)

- Entity counts after every load equal `expected/counts.json`.
- Byte identity: serializing each shard of `samples/byte-identity.txt` from memory reproduces the file bytes (once
  per serializer, in the M3 job of run 1; C#: `Utf8JsonWriter`; Python: orjson in `cpython-st`, stdlib `json` in
  `cpython-ft-st`).
- Writes: the first 10 shards written by M3, M4c and M6w equal the expected bytes of section 6.4 (after all
  earlier writes of the job to that shard).
- Queries: every visited count of M5 and M6 equals `expected/visited.jsonl`; M6c and M6c-o check the first 10 ids
  of `start/neighbours.txt` after ready.

A failed check gives a `failed` record (metric `run` or the affected metric) with the reason, and exit code 3.

### 9.5 Per-run copies (REQ-017)

No job writes into a dataset directory. For M3, M4b, M4c, M6w, M6c and M6c-o the launcher creates the run copy
`<work_dir>/data/` with `nodes/` and `edges/` holding **hard links** to every shard of the dataset; the benchmark
reads from and writes to it. For M3 the launcher also creates a second run copy `<work_dir>/data-fsync/` with the
same hard links, used by the `m3-fsync` series (section 6.4, 10). Every write replaces a shard by temporary file
and rename, which breaks the link and never modifies the shared file. In-place writes to shard files are forbidden. For M6c and M6c-o the launcher, before
T0, applies the job's `writes/m6c-<changes>.jsonl` to the run copy (byte replacement of section 6.4, temporary file
and rename, so those shards get a new mtime) and copies the prepared cache to `<work_dir>/cache.db`. M7 uses its own
repository copies (section 10). The hash check before the final report proves that the datasets are unchanged.

### 9.6 Prepared SQLite caches

Before the first M6c or M6c-o job of a dataset and language, the launcher runs a preparation job
(`measurement` = `prep-cache`, not timed, no records) that builds `$GRAPHMGR_SPIKE_DATA/sqlite-cache/<lang>/<dataset>/cache.db`
with the M6d file procedure and fills the `shard` table from the stat (`st_size`, `st_mtime_ns`) of the dataset's
shard files. The hard links of the run copy share the stat of the dataset files, so only the shards changed by the
launcher differ. Caches are per language because the SQLite versions differ; `nxt` and `nxt-w8` share them.

Preparation job contract: the same command, environment and job file as a measured job of the configuration
(`variant`, `lib` of the M6c or M6c-o configuration that needs it), with `measurement` = `prep-cache`, `run` 0,
`series` all `null`, `data_dir` = `dataset_dir` (the dataset itself, read only), and `cache_db` = the target path
above, where the job creates the database. No ready signal and no records are expected; the job succeeds when it
exits with code 0, `cache_db` exists and no non-empty `cache.db-wal` is left next to it. Because `pragmas.sql` sets
WAL and only `cache.db` is copied into the jobs, the job must run `PRAGMA wal_checkpoint(TRUNCATE)` (or switch to
`PRAGMA journal_mode = DELETE`) after the last write and close every connection before it exits (C#: dispose the
connections and call `SqliteConnection.ClearAllPools()`, because Microsoft.Data.Sqlite pools connections). The
launcher rejects a preparation with a leftover non-empty `-wal` file, deletes the partial cache and records the
measured job as `failed` (`prepare: prep-cache failed: ...`, section 9.3 step 1); the next job of that dataset tries
the preparation again.

### 9.7 Cap and stop policy (REQ-018) and memory limit (REQ-008)

- Every job, the warm-up included, is capped at 30 minutes from T0 to exit; at the cap the launcher kills the
  process tree (`SIGKILL`) and records `stopped` with reason `time cap 1800 s`.
- The watchdog (`scripts/memwatch.py`) polls the benchmark's process tree every 100 ms. Every poll reads
  `VmRSS` and `VmHWM` from `/proc/<pid>/status` of every process of the tree. A full PSS sample (`Pss` and `Rss`
  from `/proc/<pid>/smaps_rollup` of every process) runs whenever it fits a budget of 10 % of one core (the next
  full sample is due ten times its own duration after it started, so small trees get one every poll), and always
  when the RSS sum of the poll exceeds the limit. Stop decisions use the PSS sum: the tree is stopped (`SIGKILL`)
  when the PSS sum of a full sample exceeds the limit (computed per job by the launcher at job start, after the
  preparation and before T0: `MemAvailable` minus 5 % of `MemTotal`; REQ-008),
  reason `memory limit: pss <bytes> > <limit>`. Because PSS <= RSS for every process, an RSS sum at or below the
  limit proves that the PSS sum is too, so this equals a PSS check at every poll; only the PSS peak of large trees
  is sampled less often. The number of full PSS samples is logged as `pss_polls`. Every poll that did not stop
  for the limit also reads `MemAvailable` from `/proc/meminfo` and stops the tree when it is below 5 % of
  `MemTotal`, reason `system memory below 5 %`. Recorded: the limit, the PSS peak over the full samples, the RSS peak
  over all polls and the sum of the last `VmHWM` seen per process. A stop for the limit (reason `memory limit: ...`)
  whose PSS peak is within 5 % of the job's limit is rerun once; only the rerun is recorded. A stop for low system
  memory is not rerun.
- The warm-up does not count: a stopped warm-up is logged, writes no record and triggers nothing; the measured runs
  follow as planned.
- After a measured run is stopped, all not yet run jobs of the same configuration at that size (all remaining runs
  and process-level series) and at all larger sizes are not run; the launcher writes a `skipped` record (metric
  `run`) per skipped cell with reason `stop policy: <host_run>/<measurement>/<size>/run <n>: <stop reason>`.
- `failed` does not trigger the stop policy.
- dgx2 (NVIDIA GB10) has unified memory: the GPU and the CPU share the 121 GiB, so GPU allocations would lower
  `MemAvailable` and with it the memory limit. dgx2 is dedicated to the spike during its runs (owner decision of
  2026-12-16, FEAT feat-5-spike-dgx2): no GPU jobs and no other users; `nvidia-smi` and the logged-in users are read
  before each submission.

## 10. Measurement catalogue

Common rules: "all sizes" means s10k, s100k, s1m, s12m; every measurement runs for all three ratios and all four
host runs; "both widths" means 2 and 3. M5 and M6 run with 3-character shards only: they do not depend on shard
width, because entity order is identical at both widths, so the object store and a database built from it are
identical; their results stand for both widths. A "setup load" is a load with the `st` procedure of the language
(C#: `st`, Python: `cpython-st`, or `cpython-ft-st` for its own jobs) that is not timed for the measurement.

The in-memory store (both languages) holds: entities by id, outgoing and incoming adjacency per node (edge ids or
neighbour ids with edge type), ids by type, and entities per shard in file order.

| Id | Definition | Parallelism | Sizes / widths | Series |
|---|---|---|---|---|
| M1 | Load: read, parse and index all shards from `data_dir`. Parse phase: wall time from opening the first file until all lines are parsed (in parallel variants until the parent holds all parsed shards; Python `cpython-pp`: including pool start with `forkserver`, pickling and unpickling). Index phase: wall time of building or merging the global indexes. Ready after the index phase. | `st`: 1 thread; `par`, `par-sgc`: `P` threads over shards; `cpython-pp`: `P` processes; `cpython-ft-tp`: `P` threads | all / both | cache `cold`, `warm` |
| M1b | Load as M1 with JSON Schema validation of every entity against its schema (6.1). Per shard: parse all lines, then validate the parsed entities of that shard; in parallel variants inside the worker that parsed the shard, in single-threaded variants serially. Schemas are prepared once per process or worker. The fixture check (6.2) runs first, untimed. Ready after load and validation. | as M1 | all / both | `warm` |
| M2 | Memory after load, in the M1 `warm` job, after ready: C#: `VmRSS` (`/proc/self/status`) and managed heap (`GC.GetGCMemoryInfo().HeapSizeBytes`) after `GC.Collect(2, GCCollectionMode.Forced, true, true)`; Python: `VmRSS` after `gc.collect()` and `gc.freeze()` (their time is `post_load_gc`); `cpython-pp`: `VmRSS` of the parent after the pool shut down, and T2 uses the tree's PSS peak `params.peak_pss_bytes` of the same record. The M1 `warm` job writes these records with `measurement` = `M2` (and `params.cache` = `warm`); the launcher accepts `M2` records only from M1 jobs with cache `warm`. | as M1 | all / both | `warm` |
| M3 | Single write: setup load into memory from the run copy; for each entry of the list: set `updated`, serialize the entity's whole shard to `<shard>.tmp` in the same directory, without fsync: rename; with fsync: `fsync` the temporary file, rename, `fsync` the directory. Timed per operation from before the mutation to after the rename (with fsync after the directory fsync). `m3-nofsync.jsonl` first, on `data_dir`; then the store is released and the `m3-fsync.jsonl` series starts from a fresh run copy (`<work_dir>/data-fsync/`, 9.5) with a fresh setup load (untimed), so both lists apply to the original bytes (6.4). | 1 thread | s1m, s12m / both | in-process: `fsync` × `kind` |
| M4 | Change detection. Part (s): 1 000 stat sweeps (`stat` of every file of the known shard file list, keeping size and mtime) and 100 XXH3-64 hashes of the median shard (all shard files sorted by size then path, index `floor(n/2)`), warm. Part (h): one XXH3-64 hash sweep over all shard files. | (s): 1 thread; (h): `P` threads or processes | s1m, s12m / both | (s): none; (h): cache `cold`, `warm` |
| M4b | Reload one shard: setup load from the run copy; for each entry of `m4b.jsonl`, untimed: apply the change to the shard file (6.4); timed: read and parse that shard, remove its old entities and their adjacency from all indexes, insert the new ones. | 1 thread | all / both | none |
| M4c | Watcher latency: setup load from the run copy; start the watcher on `data_dir/nodes` and `data_dir/edges` (non-recursive); for each entry of `m4c.jsonl`: write the shard as in M3 without fsync; `t_w` = immediately before `rename`; notify latency = first watcher event whose path or destination path is the shard file, minus `t_w`; notify-reload latency = end of the M4b reload of that shard, triggered by the event, minus `t_w`; wait 20 ms after the reload before the next entry. | writer and watcher in one process | s1m, s12m / both | none |
| M5 | Traversal in memory: setup load; per query, one untimed pass over the start list, then one timed pass; each query returns the set of distinct visited node ids (start excluded); visited = set size. `neighbours`: distance 1 over all edge types, both directions, for `start/neighbours.txt`. `hop2`, `hop3`: distance 1 to 2 or 1 to 3 over `from`, `to`, `cc` edges only, ignoring direction, for `start/hop2.txt`, `start/hop3.txt`. | 1 thread | all / 3 | in-process: `query` |
| M6 | SQLite built from the loaded object store: setup load; build: execute the `sql/` build procedure (`:memory:` or `<work_dir>/db.sqlite`), inserting from the store, timed from opening the connection to the end of index creation; `VmRSS` before and after (after a full GC, as M2); then the M5 queries in SQL (`sql/query_*.sql`) with the M5 protocol. | 1 thread | all / 3 | in-process: `query` (and none for build metrics) |
| M6d | SQLite-only model: parse the JSONL files of `data_dir` in the host language and insert through the prepared statements of `sql/` (`:memory:` or file), no object store; ready after index creation. | 1 thread | all / both | cache `cold`, `warm` |
| M6w | SQLite write path: setup as M6d (untimed); for each entry of `m6w.jsonl`: update the row (`m6w_update_*.sql`), read the shard's rows back (`select_shard_*.sql`), serialize them canonically and write the shard to the run copy by temporary file and rename, without fsync; each step timed. | 1 thread | all / both | in-process: `kind` |
| M6c | Reopen a SQLite cache: open `cache_db`, stat sweep over the shard files of `data_dir` against table `shard`, for every changed shard delete its rows, parse the file, insert its rows and update `shard`, commit; ready when SQL queries work. | 1 thread | all / both | cache `cold`, `warm` × changes 1, 10, 100 |
| M6c-o | Objects from cache: open `cache_db`, read all rows (`select_all_*.sql`) into the in-memory store, stat sweep as M6c, reload every changed shard into the store as in M4b; ready when in-memory queries work. | 1 thread | all / both | cache `cold`, `warm` × changes 1, 10, 100 |
| M7 | Git (`scripts/git_bench.py`, REQ-011): see below. | git defaults; `nxt-w8` settings of section 2 | s1m both widths, s12m width 3 | in-process: `changes` 1, 100, 10 000 |

**Variants per measurement** are in section 13. In the SQLite variants, C# uses Microsoft.Data.Sqlite and workstation
GC; Python uses `sqlite3` on CPython 3.14 (GIL) with orjson.

**M7 procedure.** Repository under `$GRAPHMGR_SPIKE_DATA/m7/`, created by copying the dataset's `nodes/` and
`edges/` (outside the timed region), with the pinned configuration: `core.fsmonitor=false`,
`core.untrackedCache=false`, `feature.manyFiles=false`, `core.preloadIndex=true` (`nxt-w8`: `false`,
`index.threads=8`, `pack.threads=8`), `gc.auto=0`, `maintenance.auto=false`, `commit.gpgsign=false`, no hooks,
`user.name=graphmgr-spike`, `user.email=spike@example.invalid`. Steps: `git add -A` and `git commit` of everything
(timed separately); `git status` on the clean tree; then for 1, 100 and 10 000 changes: `git reset --hard` to the
initial commit, then outside the timed region `git reflog expire --expire=now --all` and `git gc --prune=now`;
apply `writes/m7-<n>.jsonl` (byte replacement, 6.4); time `git status`, `git add -A`, `git commit` separately;
measure the size of `.git` (sum of the apparent sizes of all regular files) after the commit minus its size after
the restore (reset, reflog expire, gc) of that step, measured before the changes are applied; the size after the
initial commit is the baseline `baseline_bytes` (loose objects; the first `gc` packs them, so the change steps do not
start from it). At s1m, after the 10 000-change commit: timed `git gc` and the resulting `.git` size. Warm cache
(the dataset is pre-read). No warm-up repetition. s1m: 3 runs, each with a fresh repository (one job per run).
s12m: run 1 includes the initial commit; runs 2 and 3 reuse that repository and repeat only the change steps after
the reset. One repository copy exists at a time; it is deleted after the last run of a dataset.

## 11. Runtime settings

Every record carries `params.runtime`, read by the benchmark at run time:

| `lang` | Keys of `params.runtime` |
|---|---|
| `csharp` | `runtime_version`, `gc_server` (`GCSettings.IsServerGC`), `gc_concurrent` (effective, `System.GC.Concurrent` or the default `true`), `tiered_compilation` (effective, default `true`), `tiered_pgo` (effective, default `true`), `ready_to_run` (`false`: the app is not ReadyToRun-compiled; the framework's own ReadyToRun images are used as shipped), `processor_count` (`Environment.ProcessorCount`), `gc_no_affinitize` (`DOTNET_GCNoAffinitize` value or `null`) |
| `python` | `version`, `free_threaded` (`sysconfig.get_config_var("Py_GIL_DISABLED") == 1`), `gil_enabled` (`sys._is_gil_enabled()`), `gc_policy` (`"disable-during-load,collect-freeze-after-ready"`), `gc_threshold` (`gc.get_threshold()`), `start_method` (`forkserver` in `cpython-pp`, else `null`) |
| `shared` | `git_version`, `git_config` (object of the pinned keys and values) |

C# settings: release build, tiered compilation, TieredPGO and concurrent GC at their defaults, no ReadyToRun for the
app, GC mode only through `DOTNET_gcServer`. Python settings: the GC policy above in every variant.

## 12. Result record format, metric vocabulary and naming scheme

### 12.1 Record (REQ-016)

One compact JSON line per value, keys in this order. `results/schema.json` (JSON Schema, draft 2020-12) defines it;
`scripts/check_results.py` validates collected results (Phase 130).

| Field | Type | Values |
|---|---|---|
| `lang` | string | `csharp`, `python`, `shared` |
| `variant` | string | section 12.3 |
| `lib` | string | section 12.3 |
| `host` | string | `nxt`, `jsys0`, `jsys1`, `dgx2` |
| `host_run` | string | `nxt`, `nxt-w8`, `jsys0`, `jsys1`, `dgx2` |
| `measurement` | string | `M1`, `M1b`, `M2`, `M3`, `M4`, `M4b`, `M4c`, `M5`, `M6`, `M6d`, `M6w`, `M6c`, `M6c-o`, `M7`; `M0` for infrastructure tests only (not in the matrix) |
| `metric` | string | section 12.2; `run` for records that cover a whole job |
| `size` | string | `s10k`, `s100k`, `s1m`, `s12m` |
| `ratio` | integer | 3, 5, 10 |
| `shard_chars` | integer | 2, 3 |
| `value` | number or null | `null` if and only if `status` is not `ok` |
| `unit` | string or null | `ms`, `bytes`, `count`; `null` if and only if `value` is `null` |
| `run` | integer | 1 to 5 (1 to 3 at s12m); the warm-up 0 is never written |
| `status` | string | `ok`; `stopped` (memory limit, system memory watchdog or time cap); `skipped` (not run because of the stop policy); `failed` (crash, no ready signal, correctness or fixture check failure) |
| `reason` | string or null | `null` if `status` is `ok`, else the reason |
| `timestamp` | string | UTC time of writing, `yyyy-MM-ddTHH:mm:ss.fffZ` |
| `params` | object | below; every key present, `null` where not applicable |

`params` keys:

| Key | Type | Meaning | Set by |
|---|---|---|---|
| `job_id` | string | job UUID, groups the records of one process | benchmark (from job) |
| `cache` | `cold`, `warm` or null | process-level series | benchmark |
| `changes` | integer or null | process-level series: changed shards (M6c, M6c-o) or changes (M7) | benchmark |
| `fsync` | boolean or null | in-process series (M3) | benchmark |
| `kind` | `node`, `edge` or null | in-process series (M3, M6w) | benchmark |
| `query` | `neighbours`, `hop2`, `hop3` or null | in-process series (M5, M6) | benchmark |
| `threads` | integer | threads used by the parallel step (1 if single-threaded) | benchmark |
| `workers` | integer | worker processes (0 without a process pool) | benchmark |
| `gc` | string | C#: `workstation` or `server`; Python: `disable-during-load`; shared: `none` | benchmark |
| `parser` | string or null | `system-text-json`, `orjson`, `json`, or null (M4, M7) | benchmark |
| `runtime` | object | section 11 | benchmark |
| `seed` | integer | 20261213 | benchmark |
| `sqlite_version` | string or null | `select sqlite_version()` in every SQLite variant | benchmark |
| `limit_bytes` | integer or null | watchdog limit | launcher |
| `peak_pss_bytes`, `peak_rss_bytes`, `peak_hwm_bytes` | integer or null | tree PSS peak, sampled tree RSS peak, sum of `VmHWM` | launcher |
| `machine_load` | object | `{"load1":..,"load5":..,"load15":..}` before the job | launcher |
| `cached_share` | number or null | 9.2 | launcher |
| `bench_commit` | string | 40-hex commit of the checkout | launcher |
| `override` | array | the host's override entries, `[]` if none | launcher |

Result files: `results/<lang>/<host-run>/<batch>.jsonl`, `<batch>` = `<yyyyMMddTHHmmssZ>-<label>` (batch start).
If cells of the same configuration and size appear in several batch files, only the newest batch counts (reruns,
FEAT feat-4-spike-cmp REQ-009): all cells of that configuration and size come from that batch, so a partial rerun
never mixes batches.

### 12.2 Metric vocabulary

Latency quantities `<q>` are always written as the four metrics `<q>_p50`, `<q>_p95`, `<q>_p99` (unit `ms`) and
`<q>_count` (unit `count`, number of operations).

| Measurement | Metric | Unit | Definition |
|---|---|---|---|
| M1, M1b, M6d, M6c, M6c-o | `t1` | ms | T0 to ready (9.3) |
| M1 | `parse_phase`, `index_phase` | ms | phase wall times (section 10) |
| M1, M1b | `load_phase` | ms | from opening the first file to ready |
| M1 | `entities` | count | entities loaded |
| M1 (`cpython-pp`) | `worker_parse_sum` | ms | sum of the workers' own parse times |
| M1b | `validate_sum` | ms | sum over shards of the validation time |
| M1b | `schema_prepare` | ms | schema preparation, maximum over processes or workers |
| M1b | `convert_sum` | ms | optional, where separable: conversion to the library's input form |
| M1b | `entities_validated` | count | entities validated (must equal `entities`; all valid) |
| M2 | `rss` | bytes | `VmRSS` after GC (section 10) |
| M2 (C#) | `managed_heap` | bytes | managed heap after GC |
| M2 (Python) | `post_load_gc` | ms | `gc.collect()` plus `gc.freeze()` |
| M3 | `write_*` | latency | per series `fsync`, `kind` |
| M4 (s) | `stat_sweep_*`, `hash_one_*` | latency | one sweep; one median-shard hash |
| M4 (s) | `shard_files` | count | files in the known shard file list |
| M4 (h) | `hash_sweep` | ms | full sweep wall time |
| M4 (h) | `hash_bytes` | bytes | bytes hashed |
| M4b | `reload_*` | latency | |
| M4c | `notify_*`, `notify_reload_*` | latency | |
| M5, M6 | `query_*` | latency | per series `query` |
| M5, M6 | `visited_sum` | count | sum of visited counts of the timed pass, per `query` |
| M6 | `build` | ms | build time |
| M6 | `rss_delta` | bytes | `VmRSS` after build minus before build |
| M6 (`sqlite-file`), M6d (`sqlite-file`) | `file_size` | bytes | database file plus `-wal` and `-journal` files |
| M6d | `load_phase` | ms | from opening the first file to ready |
| M6d | `rss` | bytes | `VmRSS` after ready (`warm` only) |
| M6w | `row_update_*`, `shard_read_*`, `shard_write_*`, `total_*` | latency | per series `kind` |
| M6c | `open`, `stat_sweep`, `apply` | ms | phase wall times |
| M6c-o | `read_rows`, `stat_sweep`, `apply` | ms | phase wall times |
| M6c, M6c-o | `changed_shards` | count | shards detected as changed (must equal `changes`) |
| M7 | `init_add`, `init_commit`, `status_clean` | ms | initial steps (s12m: run 1 only) |
| M7 | `baseline_bytes` | bytes | `.git` size after the initial commit (s12m: run 1 only) |
| M7 | `status`, `add`, `commit` | ms | per series `changes` |
| M7 | `git_bytes_delta` | bytes | `.git` size after the commit minus the size after the restore (reset, reflog expire, gc) of that step, per `changes` |
| M7 | `gc`, `gc_bytes` | ms, bytes | s1m only, after the 10 000-change commit |
| all | `run` | null | only for `stopped`, `skipped`, `failed` records covering a whole job |

A record with `status` not `ok` covers the cell it names: `metric` = `run` covers every metric and every in-process
series of that job; another metric covers that metric (and its in-process series value). A launcher-written M1
record with cache `warm` (metric `run`) also covers the M2 cells of that job.

### 12.3 Naming scheme

`lang`: `csharp`, `python`, `shared`. Names use `[a-z0-9-]`, with `-` as separator.

| `lang` | Variant | Meaning |
|---|---|---|
| `csharp` | `st` | single-threaded, workstation GC |
| `csharp` | `par` | parallel (`P` threads), workstation GC |
| `csharp` | `par-sgc` | parallel, server GC (extra run, information) |
| `python` | `cpython-st` | CPython 3.14 (GIL), orjson, single-threaded |
| `python` | `cpython-pp` | CPython 3.14 (GIL), orjson, process pool (`forkserver`) |
| `python` | `cpython-ft-st` | CPython 3.14t, stdlib `json`, single-threaded |
| `python` | `cpython-ft-tp` | CPython 3.14t, stdlib `json`, thread pool |
| `python` | `cpython-st-slots` | as `cpython-st` with `__slots__` classes and int ids (optional extra run) |
| `python` | `cpython-st-json` | as `cpython-st` with stdlib `json` (conditional; needed, section 3) |
| both | `sqlite-mem`, `sqlite-file` | SQLite `:memory:` / file database |
| `shared` | `git` | M7 |

Pattern: C# `<mode>[-<option>]`; Python `cpython[-ft]-<mode>[-<option>]` with mode `st`, `pp`, `tp`. Composite
names for hybrid verdicts (D2 model b) are `<load variant>+<sqlite variant>`, e.g. `par+sqlite-file`; they appear
only in reports, never in records.

`lib`: `none` where the measurement compares no libraries; M1b: `jsonschema-net`, `njsonschema` (C#),
`jsonschema`, `fastjsonschema`, `jsonschema-rs` (Python); M4c: `fsw` (C# `FileSystemWatcher`), `watchdog`,
`inotify-simple` (Python).

## 13. Expected-record matrix

The completeness check of FEAT feat-4-spike-cmp expands each row over: ratios 3, 5, 10; host runs `nxt`, `nxt-w8`,
`jsys0`, `jsys1`, `dgx2`; the listed sizes and widths; the series; and runs 1 to 5 (1 to 3 at s12m). The `dgx2` cells
of every row (`csharp`, `python` and `shared`) are delivered by FEAT feat-5-spike-dgx2; FEAT feat-1-spike-cs, FEAT
feat-2-spike-py and FEAT feat-3-spike-base deliver the cells of the other four host runs. A cell is complete when
every required metric has an `ok` record, or a covering `stopped`, `skipped` or `failed` record exists (12.2).
Optional metrics (`convert_sum`) are not required. Both parts of M4 use `measurement` = `M4`; the variant tells
them apart.

**`csharp`:**

| Measurement | Variants | `lib` | Sizes | Widths | Series | Required metrics |
|---|---|---|---|---|---|---|
| M1 | `st`, `par`, `par-sgc` | `none` | all | 2, 3 | cache cold, warm | `t1`, `parse_phase`, `index_phase`, `load_phase`, `entities` |
| M2 | `st`, `par`, `par-sgc` | `none` | all | 2, 3 | cache warm | `rss`, `managed_heap` |
| M1b | `st`, `par`, `par-sgc` | `jsonschema-net`, `njsonschema` | all | 2, 3 | cache warm | `t1`, `load_phase`, `validate_sum`, `schema_prepare`, `entities_validated` |
| M3 | `st` | `none` | s1m, s12m | 2, 3 | fsync false, true × kind node, edge | `write_*` |
| M4 (s) | `st` | `none` | s1m, s12m | 2, 3 | none | `stat_sweep_*`, `hash_one_*`, `shard_files` |
| M4 (h) | `par` | `none` | s1m, s12m | 2, 3 | cache cold, warm | `hash_sweep`, `hash_bytes` |
| M4b | `st` | `none` | all | 2, 3 | none | `reload_*` |
| M4c | `st` | `fsw` | s1m, s12m | 2, 3 | none | `notify_*`, `notify_reload_*` |
| M5 | `st` | `none` | all | 3 | query neighbours, hop2, hop3 | `query_*`, `visited_sum` |
| M6 | `sqlite-mem`, `sqlite-file` | `none` | all | 3 | none; query neighbours, hop2, hop3 | `build`, `rss_delta`, `file_size` (file only); per query `query_*`, `visited_sum` |
| M6d | `sqlite-mem`, `sqlite-file` | `none` | all | 2, 3 | cache cold, warm | `t1`, `load_phase`; warm also `rss`, and `file_size` (file only) |
| M6w | `sqlite-mem`, `sqlite-file` | `none` | all | 2, 3 | kind node, edge | `row_update_*`, `shard_read_*`, `shard_write_*`, `total_*` |
| M6c | `sqlite-file` | `none` | all | 2, 3 | cache cold, warm × changes 1, 10, 100 | `t1`, `open`, `stat_sweep`, `apply`, `changed_shards` |
| M6c-o | `sqlite-file` | `none` | all | 2, 3 | cache cold, warm × changes 1, 10, 100 | `t1`, `read_rows`, `stat_sweep`, `apply`, `changed_shards` |

**`python`:** as `csharp`, with these variants and differences:

| Measurement | Variants | `lib` | Sizes | Widths | Series | Required metrics |
|---|---|---|---|---|---|---|
| M1 | `cpython-st`, `cpython-pp`, `cpython-ft-st`, `cpython-ft-tp`, `cpython-st-json` | `none` | all | 2, 3 | cache cold, warm | as C#; `cpython-pp` also `worker_parse_sum` |
| M1 | `cpython-st-slots` | `none` | s1m, s12m | 3 (ratio 5 only) | cache cold, warm | as C# |
| M2 | the six M1 variants (`cpython-st-slots`: s1m, s12m, width 3, ratio 5) | `none` | as M1 | as M1 | cache warm | `rss`, `post_load_gc` |
| M1b | `cpython-st`, `cpython-pp`, `cpython-ft-st`, `cpython-ft-tp` | `jsonschema`, `fastjsonschema`, `jsonschema-rs` | all | 2, 3 | cache warm | as C# |
| M3 | `cpython-st`, `cpython-ft-st` | `none` | s1m, s12m | 2, 3 | as C# | as C# |
| M4 (s) | `cpython-st` | `none` | s1m, s12m | 2, 3 | none | as C# |
| M4 (h) | `cpython-pp`, `cpython-ft-tp` | `none` | s1m, s12m | 2, 3 | cache cold, warm | as C# |
| M4b | `cpython-st`, `cpython-ft-st` | `none` | all | 2, 3 | none | as C# |
| M4c | `cpython-st` | `watchdog`, `inotify-simple` | s1m, s12m | 2, 3 | none | as C# |
| M5 | `cpython-st`, `cpython-ft-st` | `none` | all | 3 | as C# | as C# |
| M6, M6d, M6w, M6c, M6c-o | as C# | `none` | as C# | as C# | as C# | as C# |

**`shared`:**

| Measurement | Variant | `lib` | Sizes | Widths | Series | Runs | Required metrics |
|---|---|---|---|---|---|---|---|
| M7 | `git` | `none` | s1m | 2, 3 | none; changes 1, 100, 10 000 | 1 to 3 | `init_add`, `init_commit`, `status_clean`, `baseline_bytes`, `gc`, `gc_bytes`; per changes `status`, `add`, `commit`, `git_bytes_delta` |
| M7 | `git` | `none` | s12m | 3 | none; changes 1, 100, 10 000 | init metrics run 1; changes runs 1 to 3 | as s1m without `gc`, `gc_bytes` |

Nothing is excluded for 3.14t (section 3). A variant or library added later enters the matrix only by the change
rule (section 16).

## 14. Thresholds

Confirmed by the owner on 2026-12-13; memory in GiB. D2 models: (a) objects only, (b) hybrid (objects plus SQLite
index), (c) SQLite only.

| Id | Metric | s1m | s12m | Judged on |
|---|---|---|---|---|
| T1 | Cold start until queries work | ≤ 10 s | ≤ 60 s | (a) M1 cold; (b) M1 cold + M6 build; (c) M6d cold; cache options M6c / M6c-o at 10 changed shards |
| T2 | Memory after load | ≤ 2 GiB | ≤ 16 GiB | (a) M2; (b) M2 + M6 memory increase; (c) M6d |
| T3 | Single write, p99, without fsync | ≤ 20 ms | ≤ 50 ms | (a) M3; (b) M3 + the row update of M6w; (c) M6w |
| T4 | Neighbour query, p99 | ≤ 1 ms | ≤ 5 ms | (a) M5; (b) the faster of M5 and M6 queries; (c) M6 queries |
| T5 | 2-hop query, p99 | ≤ 50 ms | ≤ 500 ms | as T4 |
| T6 | Change check before a read (stat sweep over all shards) | ≤ 2 ms | ≤ 2 ms | M4 part (s) |
| T7 | `git status` / `git add -A` plus `git commit` (sum) after 100 changes | ≤ 2 s / ≤ 10 s | ≤ 5 s / ≤ 30 s | M7; both parts must pass |

Exact records each threshold judges (value = median over the runs of the cell; sums are sums of medians):

| Id | Model | Variants judged | Records |
|---|---|---|---|
| T1 | (a) | every M1 load variant | M1 `t1`, cache cold |
| T1 | (b) | `<load variant>+sqlite-mem`, `+sqlite-file` | M1 `t1` cold + M6 `build` (M6 from width 3 for both widths) |
| T1 | (c) | `sqlite-mem`, `sqlite-file` | M6d `t1`, cache cold |
| T1 | cache options | `sqlite-file` (M6c: SQLite models; M6c-o: objects) | M6c `t1` and M6c-o `t1`, cache cold, changes 10 |
| T1 | information | every M1b variant and library | M1b `t1` (warm, with validation) |
| T2 | (a) | every M2 variant | M2 `rss`; `cpython-pp`: `params.peak_pss_bytes` of its M2 `rss` record |
| T2 | (b) | composites | M2 value of (a) + M6 `rss_delta` |
| T2 | (c) | `sqlite-mem`, `sqlite-file` | M6d `rss` (warm) |
| T3 | (a) | M3 variants | max over `kind` of M3 `write_p99` with `fsync` false |
| T3 | (b) | composites `<M3 variant>+<sqlite variant>` | max over `kind` of (M3 `write_p99` + M6w `row_update_p99`) |
| T3 | (c) | `sqlite-mem`, `sqlite-file` | max over `kind` of M6w `total_p99` |
| T4 | (a) / (b) / (c) | M5 variants / composites / SQLite variants | `query_p99` with `query` neighbours: M5 / min(M5, M6) / M6 (width 3 stands for both widths) |
| T5 | (a) / (b) / (c) | as T4 | as T4 with `query` hop2 |
| T6 | all | M4 (s) variants | M4 `stat_sweep_p99` |
| T7 | git | `git` | M7 `status` with changes 100; M7 `add` + `commit` with changes 100; both must pass |

Rules: thresholds are decision criteria, not gates; a miss does not stop the spike, and the margin is reported. A verdict (pass, fail, stopped, skipped, not measured) is
given per host run, ratio, shard width, variant and library, for s1m and s12m only; s10k and s100k show scaling and
are not judged. The hybrid values (b) are sums of separately measured parts and are labelled as an approximation.
T1 is judged without validation and reported a second time including M1b, per library, for information. Writes with
fsync, 3-hop queries, M4b, M4c and the combined latency of a check plus a read have no threshold and are reported
for information. How verdicts become recommendations is defined in FEAT feat-4-spike-cmp.

The margin is reported as threshold minus value and as value divided by threshold.

## 15. Runtime estimate

Rough, from assumed throughputs (C# load about 1.6 µs per entity per thread, Python 7 to 11 µs; validation per
entity and core: JsonSchema.Net 15 µs, NJsonSchema 30 µs, `jsonschema` 80 µs, `fastjsonschema` and `jsonschema-rs`
8 µs; SQLite insert about 5 to 7 µs per row). It counts every job of section 13 including warm-ups. The smoke runs
at s10k replace these assumptions with measured values before the full runs are scheduled.

| Per host run | C# | Python | M7 |
|---|---|---|---|
| Expected | about 17 h (M1b about 5 h) | about 75 to 80 h (M1b about 25 h) | about 2.5 h |
| Worst case of M1b | about 50 h | about 130 h | |

Worst case of M1b: every M1b configuration hits the 30-minute cap at s12m, so its warm-up and run 1 take 30 minutes
each and runs 2 and 3 are skipped: 1 h per configuration, 36 configurations in C# (3 variants × 2 libraries × 3
ratios × 2 widths) and 72 in Python (4 × 3 × 3 × 2), on top of the expected time of the smaller sizes.

Per host (one benchmark per host at a time; C#, Python and M7 run one after the other; nxt carries two host runs):

| Host | Expected | Worst case of M1b |
|---|---|---|
| nxt (`nxt` + `nxt-w8`) | about 200 h (8 to 9 days) | about 360 h (15 days) |
| jsys0 | about 100 h (4 days) | about 180 h (7 to 8 days) |
| jsys1 | about 100 h (4 days) | about 180 h (7 to 8 days) |
| dgx2 | about 100 h (4 days); FEAT feat-5-spike-dgx2 projects about 2 to 4 days from the measured x86 host runs (C# about 14 to 23 h, Python about 27 to 58 h) | about 180 h (7 to 8 days) |

Quick runtime summaries (owner decision, 2026-12-13): after the first runs, a short summary compares the measured
wall time with this estimate and is reported to the owner. Required at least: (a) after the s10k smoke runs of each
language spike, before its full runs are scheduled; (b) after the first complete host run of each language spike,
per measurement group (M1b and the rest); (c) in FEAT feat-3-spike-base, after the dataset generation on the first
host and after the first M7 host run. Each summary lists, per group, the estimated and the measured hours, and the
resulting updated projection per host (both tables above). It does not change the cap and stop policy or S9.

## 16. Change rule

Until the intermediate pull request (FEAT feat-3-spike-base, Task 140.120) is merged, this document changes with
the base feature. After that merge, this document, the naming scheme (12.3), the metric vocabulary (12.2), the
expected-record matrix (13), `results/schema.json` and the shared files it defines (datasets, lists, `sql/`, the
launcher contract) change only by a pull request into `dev` with owner approval. A language spike that needs a
change opens such a pull request and does not work around this document.
