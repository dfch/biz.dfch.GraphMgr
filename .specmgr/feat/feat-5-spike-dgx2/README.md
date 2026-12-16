---
classification: null
created: '2026-12-16T07:19:55.833+01:00'
id: feat-5-spike-dgx2
status: planning
type: feat
updated: '2026-12-16T07:19:55.833+01:00'
version: 1.0.0
---

# Feature: Perf Spike: Additional Host dgx2 (aarch64)

## Plan

### Overview

The perf spike of the revised GraphMgr storage design has run on three x86_64 hosts (nxt, jsys0, jsys1) and four host runs (`nxt`, `nxt-w8`, `jsys0`, `jsys1`): the shared base FEAT feat-3-spike-base (issue #3, done), the C# spike FEAT feat-1-spike-cs (issue #1, done, merged as PR #10, merge commit 523cc8c) and the Python spike FEAT feat-2-spike-py (issue #2, full runs in progress on its own branch). The owner decided on 2026-12-16 to run the tests also on the host dgx2: an aarch64 NVIDIA GB10 system with heterogeneous cores (Cortex-X925 and Cortex-A725), reached only through jsys0.

This feature adds dgx2 as a fourth host and `dgx2` as a fifth host run, and runs the full RM 13 matrix of both language spikes there, so that FEAT feat-4-spike-cmp (issue #4) can compare C# and Python on ARM as on the other hosts. It covers:

- the base part (one owner-approved pull request into `dev`, RM 16): host entry and arm64 downloads in `versions.json`, ssh access from nxt through jsys0, arm64 toolchains, the host run in the shared scripts, the result schema and RM, the datasets on dgx2 and the cross-host hash check over four hosts, `results/env/dgx2.json`;
- the spike-side code change for linux-arm64 (C# `Posix.cs`; Python is checked for equivalents);
- the C# and Python runs on dgx2 (smoke, probe, quick summaries (a) and (b), full host runs);
- the regenerated C# and Python RESULTS.md with the new host run.

Everything shared (data specification, catalogue, protocol, launcher contract, result format, thresholds) is defined by FEAT feat-3-spike-base and `spike/perf/README.md` (RM below); this plan does not repeat it. Where this plan and RM differ, RM wins (RM 16).

### Requirements

- REQ-001: dgx2 shall be a host of the spike with exactly one host run, `dgx2` (`P` = all 20 logical CPUs, default settings, no CPU pinning), unless the owner decides otherwise (open question Q3).
- REQ-002: All changes to files that RM 16 calls shared (RM, `versions.json`, `results/schema.json`, the scripts of `spike/perf/scripts/`, the datasets and their hash files, the launcher contract) shall be made in one pull request into `dev` with owner approval, before the first measured full run on dgx2. `spike/perf/scripts/launcher.py` shall stay byte-identical (owner decision 4); issue #11 is not fixed here.
- REQ-003: `spike/perf/versions.json` shall contain a host entry `dgx2` (hostname as reported by dgx2, data directory `~/graphmgr-spike-data`, `"git": "build"` unless the system git matches the pin) and arm64 download entries (uv `aarch64-unknown-linux-gnu` URL and SHA-256), and `install_toolchain.sh` shall select the download by `uname -m`; the x86_64 entries and their behaviour shall stay unchanged.
- REQ-004: The remote run tool shall reach dgx2 from nxt through jsys0 for every operation it uses (`ssh ... bash -s`, `git push` to the bare repository, the tar fetch of results), with `BatchMode=yes`; the detached job on dgx2 shall keep running when the jump connection is lost, and a lost wait shall be recoverable with `remote_run.py fetch`.
- REQ-005: dgx2 shall use the same pinned versions as the other hosts: .NET SDK 10.0.405 (runtime 10.0.16, linux-arm64) in `~/.dotnet` pinned by `global.json` without roll-forward; uv 0.13.15; CPython 3.14.11 and 3.14.11t (aarch64); git 2.53.0; the unchanged lock files `generator/packages.lock.json`, `dotnet/packages.lock.json` and `python/uv.lock` (binary-only installs). A deviation that cannot be removed shall be a per-host override entry (RM 3), named to the owner.
- REQ-006: The RM 3 exclusions shall hold on aarch64 as on x86_64: orjson only in the GIL environment (extra `gil`); every other package, including `rpds-py`, installed from a cp314t or pure wheel; the free-threaded interpreter shall keep the GIL disabled after importing all of them (`cpython_ft_gil_disabled_after_imports`). A difference shall be recorded in RM 3 with the affected variants.
- REQ-007: The 24 datasets shall exist under the dgx2 data directory, generated on dgx2 by the unchanged generator (Design Notes, "Datasets"); the cross-host XXH3-64 hash check over nxt, jsys0, jsys1 and dgx2 shall pass before the first full run on dgx2 and again before each final report (RM 2, REQ-017 of FEAT feat-3-spike-base).
- REQ-008: `results/env/dgx2.json` shall be captured after the skeletons exist, pass the version check, and compare identical with the other three hosts (`env_capture.py --compare`), except for documented overrides. The capture shall record the CPU model and the core types on aarch64 (today `model name` of `/proc/cpuinfo` is missing there), the page size, and the CPU frequency limits per core.
- REQ-009: RM 2 (host and host-run tables), RM 3, RM 12.1 (`host` and `host_run` values), RM 13 (host runs of the expansion), RM 15 (dgx2 estimate) and `results/schema.json` shall name dgx2; `common.py` (`HOST_OF_RUN`), `check_results.py`, `dataset_stats.py`, both `check_matrix.py` tools (C# `spike/perf/dotnet/batches/`, Python `spike/perf/python/batches/`), the Python runtime projection and both RESULTS.md generators shall accept the host run `dgx2`. With dgx2 absent from the data they shall reproduce the current committed outputs byte for byte (`--check` modes).
- REQ-010: The C# benchmark shall run on linux-arm64: `Posix.CheckPlatform` shall accept x64 and arm64 Linux, the `open` flags shall be the values of the running architecture (aarch64: `O_DIRECTORY` = `0x4000`, `O_CLOEXEC` = `0x80000`), and the `struct stat` offsets used (`st_dev` 0, `st_ino` 8, `st_size` 48, `st_mtim` 88) shall be verified on dgx2 against the system headers; the untimed check of the M4 job against `FileInfo` stays. No other measured C# code shall change.
- REQ-011: The Python benchmark shall run unchanged on aarch64; its platform-dependent calls (`os.stat`, `os.O_DIRECTORY`, `os.posix_fadvise`, inotify through `watchdog` and `inotify_simple`) shall be checked on dgx2, and a needed change shall be recorded and made with owner approval.
- REQ-012: The dgx2 runs shall use a new `bench_commit` per language. For C#, `git diff d84fe46 <bench_commit> -- spike/perf/dotnet/*.cs` shall show only the REQ-010 change; for Python, the diff against the final `bench_commit` of FEAT feat-2-spike-py over `spike/perf/python/*.py` shall be empty (or show only an owner-approved REQ-011 change). The existing x86_64 results stay as they are and are not rerun.
- REQ-013: The runs on dgx2 shall follow RM 9 and RM 15 and the rules of TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0: smoke runs at s10k and probe runs with `--snapshot` (not committed), quick summary (a) per language before its full run and (b) after it, C# before Python (R1), one submission at a time with `--lock-wait 0` (R2), batches split only at configuration boundaries (R3), prepared caches deleted per dataset after their last M6c/M6c-o configuration (R7). dgx2 has its own lock; its runs may overlap with runs on other hosts.
- REQ-014: The Python dgx2 runs shall start only after the Python code of FEAT feat-2-spike-py is final: merged into `dev` (recommended) or, with owner approval, the final commit on its branch (open question Q9).
- REQ-015: The results shall go to `spike/perf/results/csharp/dgx2/` and `spike/perf/results/python/dgx2/`; `check_results.py` shall report 0 problems and the completeness checks shall report every `dgx2` cell of the `csharp` and `python` rows of RM 13 complete.
- REQ-016: `results/csharp/RESULTS.md` and `results/python/RESULTS.md` shall be regenerated by their existing generators extended for `dgx2` (all four existing host runs unchanged, `dgx2` added to every table, verdict and finding), with `--check` passing; the cross-host hash check over four hosts shall be recorded and named in both.
- REQ-017: If the owner decides that M7 runs on dgx2 (open question Q2), it shall run as in FEAT feat-3-spike-base REQ-011 and `results/shared/RESULTS.md` shall be regenerated with `dgx2`; otherwise RM 13 shall state that the `shared` rows expand over the four original host runs only.

### Acceptance Criteria

- [ ] ACC-001: The shared pull request of REQ-002 is approved by the owner and merged into `dev` before the first measured full run on dgx2; `git diff fa45ce1 <merge> -- spike/perf/scripts/launcher.py` is empty.
- [ ] ACC-002: From nxt, `remote_run.py exec --host dgx2` runs a command on dgx2 through jsys0, and `remote_run.py run --host-run dgx2 --batch spike/perf/scripts/batches/m0-trivial.json` runs through the launcher and watchdog with the lock held and the result fetched to nxt, `check_results.py` 0 problems (as ACC-006 of FEAT feat-3-spike-base).
- [ ] ACC-003: `results/env/dgx2.json` shows `version_check` pass, the pinned versions of REQ-005, the lock-file SHA-256 values of the other hosts, the free-threaded GIL disabled after imports, the CPU model and core types, and `env_capture.py --compare` over the four env files passes (or names an approved override).
- [ ] ACC-004: The memory watchdog test (`test_memwatch.py`) and the eviction check (cached share below 1 % after eviction) pass on dgx2, as ACC-005 and ACC-009 of FEAT feat-3-spike-base.
- [ ] ACC-005: All 24 datasets exist on dgx2, and `remote_run.py hashes --hosts nxt jsys0 jsys1 dgx2` passes with 0 problems (24 datasets, 95 146 files, 22 439 133 603 bytes); `results/shared/hashes/dgx2.json` and the dgx2 entry of `datasets.json` are committed.
- [ ] ACC-006: The `struct stat` offsets and the `open` flags of REQ-010 are verified on dgx2 (header or `offsetof` output recorded in Updates); `spike-bench check-identity` passes on all 12 s10k and s100k datasets on dgx2, and Python `bench.py check-identity` passes with both interpreters.
- [ ] ACC-007: The C# smoke batch `cs-smoke-s10k` on dgx2 gives only `ok` records (0 `failed` from the launcher contract), and the C# probe batches complete; quick summary (a) for C# is reported to the owner before the C# full run.
- [ ] ACC-008: The C# full host run `dgx2` is complete: `check_matrix.py results spike/perf/results/csharp --host-runs dgx2` reports every cell complete and 0 `params` problems (`P` = 20), `check_results.py` 0 problems; quick summary (b) for C# is reported to the owner.
- [ ] ACC-009: As ACC-007 and ACC-008 for Python (smoke batch, probes, summary (a), full host run `dgx2`, summary (b)), after REQ-014 holds.
- [ ] ACC-010: The `bench_commit` diffs of REQ-012 are as required and recorded in Updates.
- [ ] ACC-011: Both RESULTS.md are regenerated with `dgx2` (REQ-016), `--check` passes, the four-host hash check is named, and the owner has reviewed them.
- [ ] ACC-012: If M7 runs on dgx2 (Q2): M7 results for all ratios, s1m both widths and s12m width 3, and the regenerated `results/shared/RESULTS.md` with a T7 verdict for `dgx2`.
- [ ] ACC-013: The final pull request is merged into `dev` with a merge commit (not a squash), so every dgx2 `bench_commit` stays reachable.

### Scope

#### Included

- Host entry, arm64 downloads, ssh access through jsys0, toolchains and skeletons on dgx2.
- The `dgx2` host run in RM, the result schema, the shared scripts, both spikes' batch checkers, runtime projection and report generators.
- Datasets on dgx2, the four-host hash check, `results/env/dgx2.json`.
- `Posix.cs` for linux-arm64; the aarch64 check of the Python benchmark.
- Smoke, probe and full runs of C# and Python on dgx2; quick summaries (a) and (b); regenerated RESULTS.md of both spikes.
- M7 on dgx2 only if the owner decides so (Q2).

#### Explicitly Out Of Scope

- Changes to `launcher.py` and the fix of issue #11 (owner decision 4).
- Reruns of x86_64 results, and any change of measured code beyond REQ-010 (and an approved REQ-011 change).
- New measurements, variants or libraries; GPU use; CPU pinning or a reduced-processor host run (unless the owner decides otherwise, Q3 and Q4).
- The comparison and the DECs (FEAT feat-4-spike-cmp).
- System-wide installation on dgx2 (no `sudo`), and any change on jsys0 beyond what the jump needs.

### Dependencies

#### Depends On

- FEAT feat-3-spike-base (done; PR #5 dbb6c02, PR #6 f91eec6): the shared base this feature extends.
- FEAT feat-1-spike-cs (done; PR #10, merge commit 523cc8c): the C# code and its `bench_commit` d84fe46, the base of the dgx2 C# code.
- FEAT feat-2-spike-py: its final Python code is a precondition of the Python dgx2 runs (REQ-014); its batch tools and report generator are extended here after its merge. Related otherwise: it runs in parallel on the other hosts and must stay compatible with the shared pull request (Design Notes, "Compatibility with FEAT feat-2-spike-py").
- TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0: the run rules applied to dgx2 (REQ-013).
- Owner action: nxt's ssh key authorized on dgx2, or another access path (Q1).
- Related, not a dependency: GitHub issue #11 (launcher cache copy); not fixed here, so warm M6c on dgx2 carries the same caveat as on the other hosts.

#### Blocks

- FEAT feat-4-spike-cmp: its comparison needs the `dgx2` results and the regenerated RESULTS.md of both spikes (Task 190.130); its REQ-002 host-run list and its completeness check (RM 13) include `dgx2` after the shared pull request.

### Design Notes

**dgx2 (checked read-only by the orchestrator on 2026-12-16):**

| Host | CPU (logical CPUs) | RAM | Data directory | Notes |
|---|---|---|---|---|
| dgx2 | NVIDIA GB10, aarch64: Cortex-X925 performance cores and Cortex-A725 efficiency cores (20) | 121 GiB, unified with the GPU | `~/graphmgr-spike-data` on `/` (about 840 GB free) | Ubuntu 24.04.5, glibc 2.39; reachable only from jsys0 (`Host dgx2`, 192.168.1.138, user `user`, own identity file on jsys0); nothing installed |

To verify read-only in Task 100.110: short hostname, filesystem and mount options of `/`, page size (`getconf PAGE_SIZE`; 4 KiB or 64 KiB kernel), split of the 20 cores into X925 and A725 (`lscpu`, `/sys/devices/system/cpu/cpu*/cpufreq/cpuinfo_max_freq`), system git version (Ubuntu 24.04 ships 2.43, so a source build is expected), `gcc` and `make` (for the git build), `python3`, `curl`, `flock`, `setsid`, `/usr/bin/time` (used for the generation timing), internet access to github.com, dot.net, PyPI, NuGet and the python-build-standalone releases, GPU use (`nvidia-smi`), other users, `O_DIRECTORY` and the `struct stat` layout from the glibc headers, and on jsys0 whether `sshd` allows TCP forwarding (needed for ProxyJump).

**Host run name: `dgx2` only (recommendation; Q3).** Reasons: (1) `P` = 20 is close to `nxt` (24), and the worker-count effect is already measured by `nxt` against `nxt-w8`; (2) a second host run doubles the dgx2 time (about 14 to 23 h C# plus 27 to 58 h Python per host run); (3) the variant that would answer an ARM-specific question, "performance cores only", needs CPU pinning, which RM 2 excludes ("no CPU pinning") and which would need a launcher change against owner decision 4. nxt (Core Ultra 9 285HX, 8 performance and 16 efficiency cores) is itself heterogeneous, so `dgx2` with all cores unpinned is the like-for-like counterpart.

**Access through jsys0 (REQ-004).** `remote_run.py` calls `ssh -o BatchMode=yes <host> bash -s` (`remote_run.py:88`) and pushes to `<host>:<data_dir>/repo.git` (`remote_run.py:82`); everything uses the bare alias. Options:

| Option | How | Pros | Cons |
|---|---|---|---|
| A (recommended) | `Host dgx2` block in nxt's `~/.ssh/config`: `HostName 192.168.1.138`, `User user`, `ProxyJump jsys0`, `IdentityFile` of a key that dgx2 accepts, `ControlMaster auto`, `ControlPath`, `ControlPersist 10m`, `ServerAliveInterval 30` | no transport code change; `ssh`, `git push` (git uses ssh with the config) and the tar fetch work unchanged; one multiplexed connection for the polls | nxt's public key must be authorized on dgx2 (`~/.ssh/authorized_keys`, a write on dgx2: owner, Q1); jsys0 must allow TCP forwarding; the config lives outside the repo (documented in RM 2) |
| B | `ssh -J jsys0` from code: an optional `ssh` entry per host in `versions.json`, translated by `remote_run.py` into `-o ProxyJump=...` and `GIT_SSH_COMMAND` for `git push` | self-contained in the repo | the target address must be committed (with ProxyJump, jsys0's `sshd` resolves the name, not jsys0's `~/.ssh/config`); same key requirement as A; code change in `remote_run.py` |
| C | nested command `ssh jsys0 ssh dgx2 bash -s` with jsys0's identity | no new key on dgx2 | `git push` needs a wrapper for `git-receive-pack` with double quoting; every call pays two handshakes; code change in `remote_run.py` |

With A, no `rsync` is used (`remote_run.py` ships code by `git push` and fetches results by `tar` over ssh). Long runs: the job on dgx2 is started with `setsid nohup` (`remote_run.py:308`), so it survives a lost jump; `wait` retries on a failed poll (`remote_run.py:325-328`); a lost wait is collected with `remote_run.py fetch --host dgx2 --run-id ...`. To keep the traffic on jsys0 small while jsys0 measures, dgx2 submissions use `--poll 60` (or `--no-wait` plus `fetch`).

**Toolchains on aarch64 (REQ-005, REQ-006).**

- .NET: `dotnet-install.sh --version 10.0.405` detects the architecture and installs the linux-arm64 SDK; `global.json` pins it without roll-forward. No project has a `RuntimeIdentifier`, so the build stays framework-dependent and the restore uses the unchanged `packages.lock.json`; `SQLitePCLRaw.lib.e_sqlite3` 2.1.14 brings the linux-arm64 native SQLite (3.54.0, as on x86_64; checked in the env capture).
- uv: `versions.json` has only the x86_64 tarball (`versions.json:12-13`) and `install_toolchain.sh:108-109` uses it unconditionally. New keys `uv_url_aarch64` and `uv_sha256_aarch64` (the published `.sha256` of the uv 0.13.15 release), selected by `uname -m`; the x86_64 keys stay.
- CPython: `uv python install 3.14.11 3.14.11t` fetches the aarch64-unknown-linux-gnu builds. Their build options (for example PGO and LTO) may differ from x86_64; `env_capture.py` records `build` and `compiler`, and `identity()` compares `cpython_build` across hosts, so a difference shows up in the compare (then an override with reason, REQ-005).
- Wheels: `python/uv.lock` already lists manylinux aarch64 wheels for every binary package (jsonschema-rs 0.66.0 cp310-abi3 and cp314t `manylinux_2_28_aarch64`; orjson 3.13.0 cp314 only; rpds-py 2026.9.1 cp314 and cp314t; xxhash 4.1.0 cp314 and cp314t; watchdog 7.1.1 `py3-none-manylinux`); attrs, fastjsonschema, inotify-simple, jsonschema, jsonschema-specifications and referencing are pure. glibc 2.39 satisfies `manylinux_2_28`. So the lock does not change and RM 3's exclusion table stays (orjson only); `setup_skeletons.sh` with `--no-build` proves it on dgx2.
- git: Ubuntu 24.04 ships git 2.43; the pin is 2.53.0, so `"git": "build"` as on jsys0 (`install_toolchain.sh` builds zlib and git without curl, expat, gettext, Perl or Python). Without `gcc`/`make` on dgx2: an override entry with the system git (Q10). `env_capture.py:209` checks git on every submission, whether or not M7 runs.

**Datasets (REQ-007): generate on dgx2 (recommended) or copy through jsys0.**

| Option | Time | Load on other hosts | Evidence |
|---|---|---|---|
| Generate on dgx2 with `remote_run.py exec --host dgx2` (one `spike-generator generate` per dataset, ascending size, as FEAT feat-3-spike-base Task 140.100) | about 3 to 5 minutes (nxt 261 s, jsys0 169 s, jsys1 184 s) | none | the hash check then also proves that the generator is deterministic on aarch64 (it uses integer arithmetic only: xoshiro256**, `Math.BigMul`); gives the dgx2 `gen_wall_s` and `gen_peak_rss_bytes` of `datasets.json` |
| Copy 22.4 GB (95 146 files) from jsys0 with `rsync` over the LAN | depends on the link, at least minutes to hours | reads 22 GB from jsys0's disk while FEAT feat-2-spike-py may measure on jsys0 | the hash check proves the copy only; no generation figures for `datasets.json` |
| Copy from nxt through the jump | slowest (all bytes through jsys0) | network and ssh load on jsys0 | as above |

Recommendation: generate on dgx2. If the hash check fails, the generator's aarch64 output is a finding (reported to the owner); the fallback is the copy from jsys0 in a window without jsys0 runs. If `/usr/bin/time` is missing on dgx2, the timing uses a small wrapper that reads `resource.getrusage(RUSAGE_CHILDREN)` (untimed infrastructure, not a shared file).

**Hash check over four hosts.** `preflight` uses all hosts of `versions.json` (`remote_run.py:255`), recomputes only the target host and reuses the committed hash files of the others, so the first dgx2 run compares four files. The `--record` mode demands all hosts (`remote_run.py:414-419`) and builds its summary with `dataset_stats.py`, whose host list is fixed to three (`dataset_stats.py:48`); its `final --check` and `datasets --check` must keep reproducing the committed three-host files. Design: `dataset_stats.py` takes the host list from `versions.json` for new records, and from the `hosts` field of the file being checked in `--check`. Where the four-host final records go is Q7.

**Shared changes (one pull request, REQ-002, REQ-009):**

| File | Change |
|---|---|
| `spike/perf/README.md` | RM 2: dgx2 in both tables, the ssh prerequisite (option A); RM 3: dgx2 builds git, uv per architecture, the aarch64 wheel statement; RM 12.1: `dgx2` in `host` and `host_run`; RM 13: `dgx2` in the expansion (and Q2 for the `shared` rows); RM 15: dgx2 estimate; RM 9.7: note on unified memory |
| `spike/perf/versions.json` | host `dgx2`; `uv_url_aarch64`, `uv_sha256_aarch64` |
| `spike/perf/results/schema.json` | `dgx2` in the `host` and `host_run` enums (lines 12 and 13) |
| `scripts/common.py` | `HOST_OF_RUN["dgx2"] = "dgx2"` (line 10; used by `launcher.py:141`, `check_results.py:123` and the `remote_run.py` host choices) |
| `scripts/install_toolchain.sh` | download selected by `uname -m` |
| `scripts/env_capture.py` | aarch64 CPU model and core types (lscpu `Model name` per cluster, nested `children` of `lscpu -J`), page size, per-core maximum frequency; unchanged output keys on x86_64 except the added ones |
| `scripts/dataset_stats.py` | host list from `versions.json` or from the checked file |
| `scripts/make_results.py` | `dgx2` in `HOSTS` and `HOST_RUNS` only if M7 runs there (Q2) |
| `scripts/remote_run.py` | no change with option A; option B or C changes it |
| `results/shared/hashes/dgx2.json`, `results/shared/datasets.json`, `results/env/dgx2.json` | new data |
| `spike/perf/dotnet/batches/check_matrix.py` | `dgx2` in `HOST_RUNS` (line 60); `P` from `results/env/dgx2.json` |
| `spike/perf/dotnet/results_report.py` | `dgx2` in `HOSTS`, `HOST_RUNS` (lines 37-38), the `FileSystemWatcher` counts (lines 66-69, from the dgx2 `cs-write` job logs), the `cs-sqlite` projection (line 74, from the dgx2 summary (a)), the `P` prose (line 490) and the `stat` API prose (line 1940) |
| `spike/perf/dotnet/Posix.cs` | REQ-010 |
| TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0 | dgx2 steps, if the owner chooses Q6 (a) |

The report generator and check tools change in the first pull request only where `--check` keeps reproducing the committed outputs; the dgx2 constants that need dgx2 data are added in the final pull request.

**C# on linux-arm64 (REQ-010).** `Posix.CheckPlatform` (`Posix.cs:58-65`) throws on every non-x64 process; it is called by M4 (`Change.cs:124`), M6 (`SqliteMeasurements.cs:26`) and M6d, M6w, M6c, M6c-o and `prep-cache` (`SqliteModels.cs:26, 68, 155, 194, 251`), so these jobs would all fail. `FsyncDirectory` (`Posix.cs:97-111`, called by `Writes.cs:159` in the M3 fsync series) is not guarded and uses `ODirectory = 0x10000` (`Posix.cs:22`): on aarch64 that value is `O_DIRECT`, and `O_DIRECTORY` is `040000` (`0x4000`). `O_CLOEXEC` is `02000000` on both. The aarch64 glibc `struct stat` (generic layout, 128 bytes) has `st_dev` at 0, `st_ino` at 8, `st_size` at 48 and `st_mtim` at 88 (`tv_nsec` at 96), the same offsets as x86_64 (144 bytes); the 144-byte buffer stays (larger than the 128 bytes written). Change: accept `Architecture.X64` and `Architecture.Arm64` on Linux; pick `O_DIRECTORY` per architecture; comments name both layouts. Verification on dgx2: the glibc headers (`bits/struct_stat.h`, `fcntl` values) or a compiled `offsetof`/`O_DIRECTORY` print if `gcc` exists, plus an untimed comparison of `Posix.Stat` with Python `os.stat` (`st_size`, `st_mtime_ns`) over every shard of one s10k dataset; the existing untimed check against `FileInfo` in the M4 job stays. `SqlCheck.cs` (`link`) and `/proc/self/status` reading are architecture-neutral.

**Python on aarch64 (REQ-011).** The Python code of FEAT feat-2-spike-py uses `os.stat`, `os.open(..., os.O_RDONLY | os.O_DIRECTORY)` (`bench_m3.py:135`, the constant comes from the running platform), and the watcher packages, whose inotify constants are architecture-neutral. `scripts/evict.py` uses `os.sysconf("SC_PAGE_SIZE")` and `ctypes` `mmap`/`mincore` with portable types; `launcher.py` uses `prctl(PR_SET_CHILD_SUBREAPER)` (same number on aarch64). No Python change is expected; the smoke run and `check-identity` with both interpreters confirm it. The host-run lists of `python/batches/check_matrix.py` (line 80 on the feat-2 branch) and `project_runtime.py` (line 48), and the Python report generator, are extended after FEAT feat-2-spike-py is merged.

**Compatibility with FEAT feat-2-spike-py.** FEAT feat-2-spike-py touches none of the shared files (its branch diff against `dev` has no change under `spike/perf/scripts`, RM, `schema.json` or the lock files), so the shared pull request does not conflict with it. If feat-2 merges `dev` after the shared pull request: its `hashes --record` (its Task 160.100) would include dgx2 (all hosts of `versions.json`) and wait on the dgx2 lock with its `--lock-wait`; this is the intended four-host check if the dgx2 datasets exist by then. Its own completeness check keeps its fixed four host runs. The order of the merges is agreed with the owner (Q9).

**Schedule (REQ-013, REQ-014).** dgx2 has its own `bench.lock`; its runs may overlap with jsys0, jsys1 and nxt. Order on dgx2: datasets and pre-flight; C# smoke and probes (snapshot); C# summary (a); C# full run batch by batch (`cs-m1`, six `cs-m1b-*`, `cs-write`, `cs-query`, `cs-sqlite`, split only if summary (a) projects a batch above 12 h); C# summary (b); then Python smoke, probes, summary (a), full run (`py-m1`, twelve `py-m1b-*`, `py-write`, `py-query`, `py-sqlite-r3`, `-r5`, `-r10`), summary (b); M7 if Q2 (a). Prepared caches per dataset are deleted after their last M6c/M6c-o configuration (R7); dgx2 has about 840 GB free, so no split for disk is needed (peak about 22 GB datasets plus 37 GB C# or 12 to 37 GB Python caches plus one per-run copy).

**Runtime projection.** RM 15 estimates about 17 h per C# host run and about 75 to 80 h per Python host run. Measured C# host runs (FEAT feat-1-spike-cs): `nxt` 14.0 h, `nxt-w8` 13.9 h, `jsys0` 16.6 h, `jsys1` 22.9 h, that is 0.82 to 1.35 times the RM 15 figure and 1.25 to 1.29 times the summary (a) projections. For dgx2: C# about 14 to 23 h (17 h × 0.82 to 1.35); Python about 27 to 39 h by the feat-2 summary (a) projection (up to about 58 h with its margin of 1.5; RM 15: about 78 h). The dgx2 summaries (a) replace these figures, scaled by the factor of summary (b) over summary (a) measured on the x86 hosts. Total on dgx2: about 2 to 4 days of runs.

**Results and reports.** Records go to `results/csharp/dgx2/` and `results/python/dgx2/`. Both RESULTS.md are regenerated by their generators; the x86 numbers do not change (verified by diffing the regenerated file: only added `dgx2` rows, columns and prose, plus the four-host hash check). The M6c warm anomaly (C# RESULTS.md 6.9, issue #11) is expected on dgx2 too and is reported with the same caveat.

**Open questions for the owner (Q1 to Q10; the plan does not decide them):**

- Q1 (access): may nxt's public key be added to `~/.ssh/authorized_keys` on dgx2, so that option A (ProxyJump through jsys0) works? If not: option C (nested ssh with jsys0's key, needs a `remote_run.py` change) or B.
- Q2 (M7): (a) run M7 on dgx2 too (about 0.5 h; git 2.53.0 is needed anyway) and regenerate `results/shared/RESULTS.md`, so that FEAT feat-4-spike-cmp D6 covers ARM and RM 13 stays uniform (recommended); or (b) RM 13 limits the `shared` rows to the four original host runs.
- Q3 (host runs): `dgx2` only (recommended), or also a reduced-processor host run such as `dgx2-w8`?
- Q4 (pinning): no CPU pinning, topology recorded (recommended, RM 2); optionally an untimed diagnostic outside the matrix (via `remote_run.py exec` with `taskset`) of one single-threaded M1 job on an X925 core against an A725 core, reported as information only?
- Q5 (dedicated host): is dgx2 free of other users and GPU jobs during the runs, or does the owner name windows? GPU allocations reduce `MemAvailable` and so the RM 9.7 limit, and share the memory bandwidth.
- Q6 (schedule document): (a) add the dgx2 steps to TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0 (recommended), or (b) keep them in this plan only.
- Q7 (hash-check records): rewrite `results/csharp/hash-check-final.json` and the Python one with the four-host check (the three-host versions stay in git history; recommended), or add new files `hash-check-final-dgx2.json`?
- Q8 (decision 4): confirm that "the shared launcher stays unchanged" means `launcher.py` byte-identical, while `common.py` (`HOST_OF_RUN`, imported by the launcher) and `schema.json` (used by the launcher to validate records) gain `dgx2`.
- Q9 (Python precondition and merge order): Python dgx2 runs only after FEAT feat-2-spike-py is merged into `dev` (recommended), or on its final branch commit; and whether the shared pull request may merge before feat-2's final report (feat-2's four-host hash check then includes dgx2).
- Q10 (git): build git 2.53.0 on dgx2 (needs `gcc` and `make` there), or an override entry with the system git 2.43 (then M7, if run, measures another git version)?

**Risks:**

- Heterogeneous cores: with `P` = 20 the parallel steps mix X925 and A725 cores. Statically partitioned steps (the C# adjacency step 2 partitions by `hash(id) % P`) wait for the slowest worker; single-threaded jobs may migrate between core types. Mitigation: no pinning (as on nxt, also heterogeneous), topology recorded in `env`, spread reported; Q4.
- Unified memory: GPU allocations and the driver's reservation lower `MemAvailable`, so the per-job limit of RM 9.7 (`MemAvailable` minus 5 % of `MemTotal`) may vary with GPU use. Mitigation: `nvidia-smi` read before each submission and noted in Updates; Q5. Largest PSS peak so far: 13.05 GiB (C#, M6 s12m); 121 GiB is about the RAM of nxt.
- ARM JIT and runtime maturity: .NET 10 on arm64 and CPython 3.14 aarch64 builds are supported platforms, but code paths (SIMD in System.Text.Json and `XxHash3`, interpreter build options) differ from x86_64; differences are measured, not avoided.
- Weaker memory ordering on ARM can expose data races that x86's ordering hides (C# `par`, `par-sgc`; Python `cpython-ft-tp`). Detection: the count, visited and write checks; a failure is a `failed` record and a finding; a fix would change measured code and needs owner approval.
- Python 3.14t aarch64 wheels: present in the lock for every binary package; risk only if a cp314t aarch64 module re-enables the GIL (checked by the env capture) or a wheel is yanked (the uv cache keeps it after the first sync).
- Jump-host reliability over long runs: the detached job survives; the wait retries; ControlMaster reduces handshakes; a jsys0 reboot interrupts only the wait. jsys0 load from the jump is small (one multiplexed connection, polls every 60 s).
- Internet access on dgx2 is unchecked; without it, the toolchains, wheels and NuGet packages must be staged through jsys0 (Task 100.110 checks it).
- Thermal or power limits of a compact system may throttle during long runs; recorded through the per-batch wall times and the spread.
- Disk: about 840 GB free against a peak of about 60 GB; no risk.
- The generator's output on aarch64 differs (hash check fails): fallback copy from jsys0, finding to the owner.

### Related Decisions

- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: overall approach; data-driven JSON Schemas (the reason for M1b).
- DEC 4a3b078a-852c-4a4e-87b5-816e17dd0a44: derived state and query layer; revisited by D2 and D5.
- DEC 3cccd4cb-f488-4a6f-8005-f38d2b5e92ef: change detection; revisited by D4.
- DEC a6235507-22fa-4aed-a45e-d9707c0f13bd: storage layout; revisited by D3.

### Task List

#### Phase 100: Preparation and Owner Questions

- [ ] Task 100.100: Create branch `feat-5-spike-dgx2` from `origin/dev` at fa45ce1 (contains the merge of PR #10, 523cc8c, and of PR #12).
- [ ] Task 100.110: Read-only checks on dgx2 through jsys0 and on jsys0 (Design Notes, "To verify"); record the results in Updates; no write on either host.
- [ ] Task 100.120: Owner answers to Q1 to Q10; record them in Decisions Made and adjust the affected tasks (insert tasks between numbers, never renumber).

#### Phase 110: Access through jsys0

- [ ] Task 110.100: Set up the access of the chosen option (Q1): with option A the `Host dgx2` block with ProxyJump and ControlMaster in nxt's `~/.ssh/config`, and the owner-authorized key on dgx2; test `ssh -o BatchMode=yes dgx2 true`, a `bash -s` script, a `git push` to a scratch bare repository under the data directory and a tar round trip; remove the scratch repository.
- [ ] Task 110.110: With option B or C only: implement the jump in `remote_run.py` (REQ-004) and test it on all four hosts.

#### Phase 120: Shared Base Changes

- [ ] Task 120.100: `versions.json` (host `dgx2`, aarch64 uv download with the published SHA-256) and `install_toolchain.sh` (download by `uname -m`) (REQ-003).
- [ ] Task 120.110: `common.py`, `results/schema.json`, `dataset_stats.py` (host list from `versions.json`, or from the checked file in `--check`) and, if Q2 (a), `make_results.py` (REQ-009).
- [ ] Task 120.120: `env_capture.py`: aarch64 CPU model and core types, page size, per-core maximum frequency (REQ-008); the x86_64 env files are not recaptured.
- [ ] Task 120.130: RM 2, 3, 9.7 (note), 12.1, 13 and 15 for dgx2, per the answers to Q2, Q3 and Q8 (REQ-009).
- [ ] Task 120.140: C# `dotnet/batches/check_matrix.py` (`dgx2` in `HOST_RUNS`) and the host lists of `dotnet/results_report.py` that need no dgx2 data (REQ-009).
- [ ] Task 120.150: `Posix.cs` for linux-arm64 (REQ-010).
- [ ] Task 120.160: Gate on nxt: `uvx ruff check` and `uvx ruff format --check` (line length 120) on the changed scripts; `check_results.py` over `results/shared` and `results/csharp` 0 problems; `check_matrix.py results spike/perf/results/csharp` 16 296 of 16 296 cells complete for the four existing host runs; `results_report.py --check`, `make_results.py --check`, `dataset_stats.py datasets --check` and `final --check` reproduce the committed files; `dotnet build` of `dotnet/` without warnings; the M0 trivial batch on nxt passes.

#### Phase 130: Toolchains and Skeletons on dgx2

- [ ] Task 130.100: Run `install_toolchain.sh` on dgx2 through `remote_run.py exec --host dgx2 --snapshot` (or a commit of this branch): uv 0.13.15 aarch64, CPython 3.14.11 and 3.14.11t, .NET SDK 10.0.405 linux-arm64, git 2.53.0 build (or the override of Q10) (REQ-005).
- [ ] Task 130.110: `setup_skeletons.sh` on dgx2: locked restore and build of `generator/` and `dotnet/`, `uv sync --locked --no-build` of both Python environments, import smoke; lock files unchanged (REQ-005, REQ-006).
- [ ] Task 130.120: Capture `results/env/dgx2.json`; run `env_capture.py --compare` over the four env files; record any override with its reason (REQ-008, ACC-003).

#### Phase 140: Run Infrastructure on dgx2

- [ ] Task 140.100: `test_memwatch.py` and the eviction check on dgx2 (ACC-004); the M0 trivial batch through `remote_run.py run --host-run dgx2 --preflight skip` (ACC-002).

#### Phase 150: Datasets and Hash Check

- [ ] Task 150.100: Generate the 24 datasets on dgx2 with `remote_run.py exec --host dgx2` (one `spike-generator generate` per dataset, ascending size, timed); report generation time and sizes to the owner (RM 15 rule (c) analogue) (REQ-007).
- [ ] Task 150.110: Cross-host hash check over nxt, jsys0, jsys1 and dgx2 (`remote_run.py hashes --hosts nxt jsys0 jsys1 dgx2`, one submission per host lock, lock wait per the rules of TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0 and the Phase 160 decision of FEAT feat-1-spike-cs); add the dgx2 entry to `datasets.json` with `dataset_stats.py datasets --host dgx2`; write the pre-flight marker on dgx2 (ACC-005).

#### Phase 160: Platform Checks and Intermediate Pull Request

- [ ] Task 160.100: Verify the `struct stat` offsets and `O_DIRECTORY` on dgx2; compare `Posix.Stat` with Python `os.stat` over every shard of one s10k dataset; run `spike-bench check-identity` and both `bench.py check-identity` (the latter only once FEAT feat-2-spike-py is available, else in Task 180.110) over all s10k and s100k datasets (ACC-006).
- [ ] Task 160.110: Owner review of Phases 100 to 160; open the shared pull request into `dev` (REQ-002) and merge it after approval with a merge commit (ACC-001).

#### Phase 170: C# Runs on dgx2

- [ ] Task 170.100: C# smoke batch `cs-smoke-s10k` on dgx2 with `--snapshot` (not committed) (ACC-007).
- [ ] Task 170.110: C# probe batches `cs-probe-*` with `--snapshot`; measure the prepared cache size; delete the probe caches.
- [ ] Task 170.120: Quick summary (a) for C# per RM 15: time per group and the projection for `dgx2`, scaled as in Design Notes; to the owner before the full run (ACC-007).
- [ ] Task 170.130: C# full host run `dgx2` with `--commit <C# bench_commit>` (a commit of this branch after Task 160.110), batch by batch per REQ-013, `nvidia-smi` read before each submission; delete the C# caches per dataset after `cs-sqlite` (ACC-008).
- [ ] Task 170.140: Quick summary (b) for C# per measurement group (M1b and the rest), with the updated projection for Python on dgx2; to the owner (ACC-008).

#### Phase 180: Python Runs on dgx2

- [ ] Task 180.100: Precondition REQ-014: FEAT feat-2-spike-py final; merge `dev` into this branch; extend `python/batches/check_matrix.py`, `project_runtime.py` and the Python report generator's host lists for `dgx2` (REQ-009); record the `bench_commit` diff of REQ-012.
- [ ] Task 180.110: Python smoke batch with `--snapshot`, and `bench.py check-identity` with both interpreters, if not done in Task 160.100 (ACC-009).
- [ ] Task 180.120: Python probe batches with `--snapshot`; cache size; delete the probe caches.
- [ ] Task 180.130: Quick summary (a) for Python; to the owner before the full run (ACC-009).
- [ ] Task 180.140: Python full host run `dgx2` with `--commit <Python bench_commit>`, batch by batch per REQ-013; delete the Python caches per dataset after each `py-sqlite-*` batch (ACC-009).
- [ ] Task 180.150: Quick summary (b) for Python; to the owner (ACC-009).

#### Phase 185: M7 on dgx2 (only if Q2 (a))

- [ ] Task 185.100: Run `scripts/batches/m7-git.json` with `--host-run dgx2`; regenerate `results/shared/RESULTS.md` with `make_results.py` (ACC-012).

#### Phase 190: Reports and Close-Out

- [ ] Task 190.100: Cross-host hash check over four hosts with `--record` (Q7) (REQ-016).
- [ ] Task 190.110: Completeness and record checks: both `check_matrix.py results ... --host-runs dgx2`, `check_results.py` over `results/csharp` and `results/python` (REQ-015, ACC-008, ACC-009); record the `bench_commit` diffs (ACC-010).
- [ ] Task 190.120: Add the dgx2 constants to `dotnet/results_report.py` (watcher counts, `cs-sqlite` projection) and regenerate both RESULTS.md; check that the x86 parts are unchanged (the diff only adds `dgx2`); `--check` passes (REQ-016).
- [ ] Task 190.130: Owner review of both RESULTS.md (ACC-011); notify FEAT feat-4-spike-cmp (its REQ-002 host-run list includes `dgx2`).
- [ ] Task 190.140: Open the final pull request into `dev` and merge it after approval with a merge commit, not a squash (ACC-013).

## Progress

### Current Status

**As of 2026-12-16**: Plan drafted, status `planning`; not reviewed by the owner yet. Nothing is implemented, nothing runs, nothing is installed on dgx2. Open questions Q1 to Q10 (Design Notes) wait for the owner. Next: owner review of this plan and the answers to Q1 to Q10 (Task 100.120).

### Blockers

- [ ] Owner review of this plan.
- [ ] Owner answers to Q1 to Q10 (Design Notes), above all Q1 (ssh key on dgx2), before Phase 110.
- [ ] Python runs (Phase 180): FEAT feat-2-spike-py final (REQ-014).

### Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

#### 2026-12-16 07:20:00.000+01:00 - Created

Plan drafted from the owner decisions of 2026-12-16 (Decisions Made), the plans of FEAT feat-3-spike-base, feat-1-spike-cs, feat-2-spike-py and feat-4-spike-cmp, RM, TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0, the shared scripts, `Posix.cs` and issue #11. Blocking findings in the base (Design Notes): `common.py:10` and `schema.json:12-13` lack `dgx2` (the launcher would reject the batch and every record); `versions.json:12-13` and `install_toolchain.sh:108-109` install the x86_64 uv only; `versions.json` has no `dgx2` host (`spike_env.sh:28-29` exits); `Posix.cs:60` rejects arm64 and `Posix.cs:22` uses the x86_64 `O_DIRECTORY` value, which is `O_DIRECT` on aarch64; `dataset_stats.py:48` and `remote_run.py:414-419` fix the hash-check record to three hosts; `env_capture.py:81-88` finds no CPU model on aarch64; git 2.43 of Ubuntu 24.04 fails the version check at `env_capture.py:209`. No GitHub issue was created.

### Decisions Made

<!-- Newest entry first -- prepend new entries directly below this comment. -->

#### 2026-12-16 07:20:00.000+01:00 - Owner decisions of 2026-12-16 on dgx2

Owner decisions of 2026-12-16, relayed by the orchestrator: (1) Run the tests on the additional host dgx2, reached via jsys0. (2) dgx2 is its own new FEAT (this one), after the merge of FEAT feat-1-spike-cs (PR #10, merge commit 523cc8c), not a phase of feat-1 (also recorded there, Decisions Made of 2026-12-16, item 4). (3) Scope: C# and Python; both spikes run their full RM 13 matrix on dgx2, so FEAT feat-4-spike-cmp can compare the languages on ARM as on the other hosts. (4) The shared launcher stays unchanged; issue #11 is not fixed here. The recommendations of this plan (host run `dgx2` only, access option A, datasets generated on dgx2, M7 on dgx2) are proposals until the owner answers Q1 to Q10.

### Related PRs / Commits

- [Issue #1](https://github.com/dfch/biz.dfch.GraphMgr/issues/1), [Issue #2](https://github.com/dfch/biz.dfch.GraphMgr/issues/2), [Issue #3](https://github.com/dfch/biz.dfch.GraphMgr/issues/3), [Issue #4](https://github.com/dfch/biz.dfch.GraphMgr/issues/4): the spike features.
- [PR #10](https://github.com/dfch/biz.dfch.GraphMgr/pull/10) (523cc8c): FEAT feat-1-spike-cs; `bench_commit` d84fe46 of the x86 C# results.
- [Issue #11](https://github.com/dfch/biz.dfch.GraphMgr/issues/11): the launcher cache copy, not fixed here.
- fa45ce1: base of branch `feat-5-spike-dgx2` (merge of PR #12).

### More Information

No GitHub issue exists for this feature yet; the owner decides whether one is created.
