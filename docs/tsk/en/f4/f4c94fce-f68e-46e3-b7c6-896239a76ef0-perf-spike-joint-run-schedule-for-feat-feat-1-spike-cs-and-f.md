---
classification: null
created: '2026-12-13T21:33:24.111+01:00'
id: f4c94fce-f68e-46e3-b7c6-896239a76ef0
status: active
type: tsk
updated: '2026-12-13T21:48:05.270+01:00'
version: 1.0.0
---

# Perf Spike Joint Run Schedule for FEAT feat-1-spike-cs and FEAT feat-2-spike-py

<!-- Binding run schedule for the smoke, probe and full runs of FEAT feat-1-spike-cs (C#, issue #1) and FEAT feat-2-spike-py (Python, issue #2) on the hosts nxt, jsys0 and jsys1. Source: owner decisions 1 to 12 of 2026-12-13, recorded in the Decisions Made of both plans. The contract is spike/perf/README.md (RM): one benchmark per host (RM section 2), launcher and batch files (RM 9.3), prepared caches (RM 9.6), stop policy (RM 9.7), expected-record matrix (RM 13), quick runtime summaries (RM 15). This schedule adds no contract rule; where it and RM differ, RM wins. Rules R1 to R9 hold for every submission; steps S1 to S9 are the order of the runs. Both plans link here (FEAT feat-1-spike-cs Task 150.114, FEAT feat-2-spike-py Task 150.117) and require following it. -->

- [ ] R1: C# first on every host. On each host, the C# batches of FEAT feat-1-spike-cs run before the Python batches of FEAT feat-2-spike-py of the same host run. Smoke and probe runs (S1, S2) may interleave, but each submission still follows R2.
- [ ] R2: One orchestrator submits the batches of a host one after another with `remote_run.py run --host-run <host-run> --batch <file> --commit <rev> --lock-wait 0`. The next batch of that host is submitted only after the previous one has finished and its results are fetched. Never leave several submissions waiting on the same per-host lock (`$GRAPHMGR_SPIKE_DATA/bench.lock`): `flock` is not FIFO, so the order of waiting submissions is undefined. A submission that does not get the lock is resubmitted later, not queued.
- [ ] R3: Batches are split only at configuration boundaries (RM 9.1: `lang`, `variant`, `lib`, `measurement`, `ratio`, `shard_chars`, `host_run`): all sizes and process-level series of one configuration stay in one batch, so the newest-batch rule of RM 12.1 never mixes batches. Batch groups (batch labels): C# `cs-m1` (M1; M2 is written by the M1 warm jobs and has no configuration of its own), `cs-m1b-<variant>-<lib>` (one batch per M1b variant and library), `cs-write` (M3, M4, M4b, M4c), `cs-query` (M5, M6), `cs-sqlite` (M6d, M6w, M6c, M6c-o); Python the same groups with the prefix `py-` (`py-m1` includes `cpython-st-slots` and `cpython-st-json`; `py-m1b-<variant>-<lib>`, `py-write`, `py-query`, `py-sqlite`). Every batch stays at about 12 h or less by the projection of quick summary (a); a group that is projected longer is split further at configuration boundaries (for example per ratio or variant), with the suffix appended to its label.
- [ ] R4: Smoke and probe runs use `--snapshot` and are not committed: their result files and logs are removed from `spike/perf/results/<lang>/` after the quick summary (a) of that spike. Measured full runs use `--commit` with a commit on the spike branch, so `bench_commit` stays reachable after the final merge (merge commit, not squash).
- [ ] R5: Hosts: jsys0 and jsys1 run in parallel, each under its own per-host lock; nxt runs last. On nxt the host run `nxt-w8` runs directly after `nxt` (they share the lock and never overlap). With R1 the nxt order is: C# `nxt`, C# `nxt-w8`, Python `nxt`, Python `nxt-w8`. `nxt-w8` keeps the full matrix (S9 of FEAT feat-3-spike-base unchanged).
- [ ] R6: nxt: the maximum batch length is 12 h, so every batch fits a night or weekend window the owner names; a batch starts only inside such a window. Quiet periods are preferred for the s12m configurations (the per-job memory limit of RM 9.7 follows the owner's own load on nxt).
- [ ] R7: Prepared SQLite caches (RM 9.6) are deleted by hand, per dataset, between batches: `$GRAPHMGR_SPIKE_DATA/sqlite-cache/<lang>/<dataset>/` is removed after the last M6c or M6c-o configuration of that dataset and language has run in that host's runs (on nxt after `nxt-w8`, because `nxt` and `nxt-w8` share the caches). A `py-sqlite` or `cs-sqlite` batch is split so that the caches it builds fit the free disk of the host by the projection of S2 (jsys1 `/work` has about 77 GB free).
- [ ] R8: Before the first full run on a host the pre-flight hash check runs (`--preflight auto`, RM 2). The machine load is recorded per job by the launcher; a host run that is disturbed (for example by another user's job on jsys0) is noted in the spike's RESULTS.md.
- [ ] R9: Rerun rules are those of RM 9.7 and 12.1 only: a whole configuration and size is rerun in a new batch; only the newest batch counts.
- [ ] S1: Smoke runs at s10k, `--snapshot`: FEAT feat-1-spike-cs Tasks 150.100 and 150.110 (nxt, then jsys0 and jsys1), FEAT feat-2-spike-py Tasks 150.100 and 150.110. Each spike's smoke phase also runs its untimed `check-identity` command over all s10k and s100k datasets (owner decision 1).
- [ ] S2: Probe runs, `--snapshot`: s100k and one s1m dataset per measurement group of R3, per spike (FEAT feat-1-spike-cs Task 150.111, FEAT feat-2-spike-py Task 150.112); they measure the prepared cache size and give the projected cache disk use per host.
- [ ] S3: Quick summary (a) per spike (RM 15; FEAT feat-1-spike-cs Task 150.112, FEAT feat-2-spike-py Task 150.115): measured time per group (M1b and the rest) and per host against the RM 15 estimate, updated projection for both RM 15 tables, projected hours per batch and cache disk use. Both go to the owner before any full run; the owner approves the batch split and names the nxt windows.
- [ ] S4: jsys0 and jsys1 in parallel: the C# host runs `jsys0` and `jsys1` (FEAT feat-1-spike-cs Task 150.116 for the first complete one, Task 150.120 for the other), batch by batch per R2.
- [ ] S5: Quick summary (b) for C# after its first complete host run (FEAT feat-1-spike-cs Task 150.118), to the owner.
- [ ] S6: jsys0 and jsys1 in parallel, after the C# host run of that host: the Python host runs `jsys0` and `jsys1` (FEAT feat-2-spike-py Task 150.118 for the first complete one, then its quick summary (b); Task 150.120 for the other).
- [ ] S7: nxt, last, in owner-named windows: C# `nxt`, C# `nxt-w8`, Python `nxt`, Python `nxt-w8` (FEAT feat-1-spike-cs Task 150.120, FEAT feat-2-spike-py Task 150.120).
- [ ] S8: After the last M6c and M6c-o batches of a host: all prepared caches of that host deleted (R7).
- [ ] S9: Before each spike's final report: `remote_run.py hashes --record ...` (cross-host hash check, RM 2), then the completeness self-check against RM 13 (FEAT feat-1-spike-cs Task 160.100, FEAT feat-2-spike-py Task 160.100).

## Recent Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-13 21:33:00.000+01:00 - Created

Created from the owner decisions 1 to 12 of 2026-12-13 (decision 4: the joint run schedule lives in one TSK document, binding for both language spikes). Rules R1 to R9 come from decisions 1 and 4 to 9 and 12; the steps S1 to S9 follow the Phase 150 and 160 tasks of FEAT feat-1-spike-cs and FEAT feat-2-spike-py.
