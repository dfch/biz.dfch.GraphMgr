"""Git benchmark M7 (FEAT feat-3-spike-base, REQ-011, README sections 10, 11, 12.2, 13).

Started by the launcher only (README 9.3, ``lang`` ``shared``, variant ``git``, ``lib`` ``none``):

    "$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/scripts/git_bench.py run <job.json>

One job is one run (no warm-up). The repository lives in ``$GRAPHMGR_SPIKE_DATA/m7/<dataset>/`` (one copy at a
time, every other copy is deleted first) and is created by copying the dataset's ``nodes/`` and ``edges/``.

- Fresh mode (every size except s12m; the matrix has s1m only, s10k is the test size): every run creates a fresh
  repository and deletes it at the end. Steps: initial ``git add -A`` and ``git commit`` (timed separately),
  ``git status`` on the clean tree, the ``.git`` size baseline; then for 1, 100 and 10 000 changes the change step
  (below); then a timed ``git gc`` and the resulting ``.git`` size.
- Reuse mode (s12m): run 1 creates the repository and measures the initial steps; runs 2 and 3 reuse it and repeat
  only the change steps. The repository is deleted after run 3 (and by the launcher after the configuration).

Change step for ``n`` changes, outside the timed region: ``git reset --hard`` to the initial commit, ``git reflog
expire --expire=now --all``, ``git gc --prune=now``, ``git update-index -q --refresh`` (settles racily clean index
entries left by the reset), the size of ``.git`` as the restored baseline, then ``writes/m7-<n>.jsonl`` applied by
byte replacement (README 6.4; all changes of a shard in one temporary file and rename; ``old`` checked). Timed
separately: ``git status``, ``git add -A``, ``git commit``. Then, untimed: ``.git`` size, the committed paths must
equal the changed shards and the tree must be clean. ``git_bytes_delta`` = size after the commit minus the restored
baseline (``baseline_bytes`` is the size right after the initial commit, with loose objects; the first
``gc --prune=now`` packs them, so the initial-commit size is not the state the change steps start from).

The git configuration is pinned (README 10): system and global configuration are ignored
(``GIT_CONFIG_NOSYSTEM=1``, ``GIT_CONFIG_GLOBAL=/dev/null``), the repository is initialised without templates (so
without hooks), and the pinned keys are set locally and read back; they are recorded in ``params.runtime``. Every
git call is timed with ``CLOCK_MONOTONIC`` around the process (start to exit); output goes to ``/dev/null``.
``git commit`` runs with ``--quiet`` (no summary diffstat). ``.git`` size = sum of the apparent sizes of all
regular files below ``.git``.

Exit codes (README 9.3): 0 success; 3 a correctness check or git command failed (a ``failed`` record is written).
Standard library only.
"""

import datetime
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

CHANGES = (1, 100, 10000)
USER_NAME = "graphmgr-spike"
USER_EMAIL = "spike@example.invalid"
REUSE_SIZE = "s12m"
REUSE_LAST_RUN = 3


class BenchFailure(Exception):
    """A correctness check or a git command failed (recorded as failed, exit code 3)."""


def git_config(host_run: str) -> dict[str, str]:
    """The pinned git configuration (README 10; nxt-w8 settings of README 2)."""
    cfg = {
        "core.fsmonitor": "false",
        "core.untrackedCache": "false",
        "feature.manyFiles": "false",
        "core.preloadIndex": "true",
        "gc.auto": "0",
        "maintenance.auto": "false",
        "commit.gpgsign": "false",
        "user.name": USER_NAME,
        "user.email": USER_EMAIL,
    }
    if host_run == "nxt-w8":
        cfg |= {"core.preloadIndex": "false", "index.threads": "8", "pack.threads": "8"}
    return cfg


def git_env() -> dict[str, str]:
    """Environment for every git call: no system or global configuration, fixed locale."""
    env = os.environ | {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "LC_ALL": "C"}
    for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_CONFIG", "GIT_CONFIG_PARAMETERS"):
        env.pop(k, None)
    return env


class Repo:
    """The M7 repository."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.env = git_env()

    def run(self, *args: str, capture: bool = False) -> str:
        """Run git in the repository; raise BenchFailure on a non-zero exit."""
        res = subprocess.run(
            ["git", *args],
            cwd=self.path,
            env=self.env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            check=False,
        )
        if res.returncode != 0:
            err = res.stderr.decode(errors="replace").strip().splitlines()
            raise BenchFailure(f"git {' '.join(args)}: exit code {res.returncode}: {err[-1] if err else ''}")
        return res.stdout.decode() if capture else ""

    def timed(self, *args: str) -> float:
        """Run git and return its wall time in ms (CLOCK_MONOTONIC, process start to exit)."""
        t = time.clock_gettime_ns(time.CLOCK_MONOTONIC)
        self.run(*args)
        return round((time.clock_gettime_ns(time.CLOCK_MONOTONIC) - t) / 1e6, 3)

    def git_bytes(self) -> int:
        """Sum of the apparent sizes of all regular files below .git."""
        total = 0
        for root, _, files in os.walk(self.path / ".git"):
            for f in files:
                st = os.lstat(os.path.join(root, f))
                if (st.st_mode & 0o170000) == 0o100000:
                    total += st.st_size
        return total


class GitBench:
    """One M7 job."""

    def __init__(self, job: dict[str, Any]) -> None:
        self.job = job
        self.dataset = f"{job['size']}-r{job['ratio']}-c{job['shard_chars']}"
        self.m7 = Path(os.environ["GRAPHMGR_SPIKE_DATA"]) / "m7"
        self.repo = Repo(self.m7 / self.dataset)
        self.reuse = job["size"] == REUSE_SIZE
        self.config = git_config(job["host_run"])
        self.records: list[dict[str, Any]] = []
        self.git_version = subprocess.run(
            ["git", "--version"], env=self.repo.env, capture_output=True, text=True, check=True
        ).stdout.strip()

    # -- records ------------------------------------------------------------------------------------------------

    def record(
        self, metric: str, value: float | None, unit: str | None, changes: int | None = None, reason: str | None = None
    ) -> None:
        """Append a record of README 12.1 (launcher fields null)."""
        job = self.job
        self.records.append(
            {
                "lang": job["lang"],
                "variant": job["variant"],
                "lib": job["lib"],
                "host": job["host"],
                "host_run": job["host_run"],
                "measurement": job["measurement"],
                "metric": metric,
                "size": job["size"],
                "ratio": job["ratio"],
                "shard_chars": job["shard_chars"],
                "value": value,
                "unit": unit,
                "run": job["run"],
                "status": "ok" if reason is None else "failed",
                "reason": reason,
                "timestamp": datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
                "params": {
                    "job_id": job["job_id"],
                    "cache": job["series"].get("cache"),
                    "changes": changes,
                    "fsync": None,
                    "kind": None,
                    "query": None,
                    "threads": job["parallelism"],
                    "workers": 0,
                    "gc": "none",
                    "parser": None,
                    "runtime": {"git_version": self.git_version, "git_config": self.config},
                    "seed": job["seed"],
                    "sqlite_version": None,
                    "limit_bytes": None,
                    "peak_pss_bytes": None,
                    "peak_rss_bytes": None,
                    "peak_hwm_bytes": None,
                    "machine_load": None,
                    "cached_share": None,
                    "bench_commit": None,
                    "override": None,
                },
            }
        )

    def flush(self) -> None:
        """Append the collected records to records_path."""
        with open(self.job["records_path"], "a") as fh:
            fh.writelines(json.dumps(r, separators=(",", ":")) + "\n" for r in self.records)
        self.records = []

    # -- setup --------------------------------------------------------------------------------------------------

    def remove_other_copies(self, keep_own: bool) -> None:
        """One repository copy at a time: delete every copy under m7/ (except our own when it is reused)."""
        self.m7.mkdir(parents=True, exist_ok=True)
        for entry in self.m7.iterdir():
            if keep_own and entry == self.repo.path:
                continue
            if entry.is_dir() and not entry.is_symlink():
                shutil.rmtree(entry)
            else:
                entry.unlink()

    def create(self) -> None:
        """Copy nodes/ and edges/ into a new repository and pin the configuration."""
        src = Path(self.job["dataset_dir"])
        path = self.repo.path
        path.mkdir(parents=True)
        for sub in ("nodes", "edges"):
            (path / sub).mkdir()
            for f in sorted((src / sub).iterdir()):
                shutil.copyfile(f, path / sub / f.name)
        self.repo.run("init", "--quiet", "--template=", "--initial-branch=main")
        for k, v in self.config.items():
            self.repo.run("config", "--local", k, v)
        self.check_config()

    def check_config(self) -> None:
        """Read the pinned keys back; no hooks may exist."""
        for k, v in self.config.items():
            got = self.repo.run("config", "--get", k, capture=True).strip()
            if got != v:
                raise BenchFailure(f"git config {k} is {got!r}, pinned {v!r}")
        hooks = self.repo.path / ".git" / "hooks"
        if hooks.exists() and any(hooks.iterdir()):
            raise BenchFailure("hooks directory is not empty")

    def shard_count(self) -> int:
        """Shard files in the working tree."""
        return sum(1 for sub in ("nodes", "edges") for _ in (self.repo.path / sub).glob("*.jsonl"))

    # -- steps --------------------------------------------------------------------------------------------------

    def initial(self) -> None:
        """Initial add and commit, status on the clean tree, size baseline."""
        self.record("init_add", self.repo.timed("add", "-A"), "ms")
        self.record("init_commit", self.repo.timed("commit", "--quiet", "--no-verify", "-m", "initial"), "ms")
        self.record("status_clean", self.repo.timed("status"), "ms")
        self.record("baseline_bytes", self.repo.git_bytes(), "bytes")
        tracked = len(self.repo.run("ls-files", "-z", capture=True).split("\0")) - 1
        if tracked != self.shard_count():
            raise BenchFailure(f"initial commit tracks {tracked} files, the dataset has {self.shard_count()}")
        self.repo.run("tag", "m7-initial")
        self.check_clean()

    def check_clean(self) -> None:
        """The working tree must be clean (untimed)."""
        out = self.repo.run("status", "--porcelain", capture=True)
        if out:
            raise BenchFailure(f"working tree not clean: {out.splitlines()[0]}")

    def restore(self) -> int:
        """Reset to the initial commit and restore the size baseline (untimed); returns the restored .git size."""
        self.repo.run("reset", "--quiet", "--hard", "m7-initial")
        self.repo.run("reflog", "expire", "--expire=now", "--all")
        self.repo.run("gc", "--quiet", "--prune=now")
        self.repo.run("update-index", "-q", "--refresh")
        self.check_clean()
        return self.repo.git_bytes()

    def apply(self, n: int) -> set[str]:
        """Apply writes/m7-<n>.jsonl by byte replacement (README 6.4); returns the changed shard paths."""
        changes: dict[str, list[dict[str, Any]]] = {}
        path = Path(self.job["dataset_dir"]) / "writes" / f"m7-{n}.jsonl"
        lines = path.read_text().splitlines()
        if len(lines) != n:
            raise BenchFailure(f"{path.name} has {len(lines)} entries, expected {n}")
        for line in lines:
            c = json.loads(line)
            if c["field"] != "updated":
                raise BenchFailure(f"{path.name} seq {c['seq']}: field {c['field']}")
            changes.setdefault(c["shard"], []).append(c)
        for shard, entries in changes.items():
            file = self.repo.path / shard
            data = file.read_bytes().split(b"\n")
            index = {line[7:43]: i for i, line in enumerate(data) if line}
            for c in entries:
                i = index.get(c["id"].encode())
                if i is None:
                    raise BenchFailure(f"m7-{n} seq {c['seq']}: id {c['id']} not in {shard}")
                old = f'"updated":"{c["old"]}"'.encode()
                if data[i].count(old) != 1:
                    raise BenchFailure(f"m7-{n} seq {c['seq']}: old value mismatch in {shard}")
                data[i] = data[i].replace(old, f'"updated":"{c["new"]}"'.encode())
            tmp = file.with_name(file.name + ".tmp")
            tmp.write_bytes(b"\n".join(data))
            os.rename(tmp, file)
        return set(changes)

    def change_step(self, n: int) -> None:
        """One change step: restore, apply, timed status / add / commit, size and checks."""
        restored = self.restore()
        shards = self.apply(n)
        self.record("status", self.repo.timed("status"), "ms", n)
        self.record("add", self.repo.timed("add", "-A"), "ms", n)
        self.record("commit", self.repo.timed("commit", "--quiet", "--no-verify", "-m", f"m7 {n} changes"), "ms", n)
        self.record("git_bytes_delta", self.repo.git_bytes() - restored, "bytes", n)
        out = self.repo.run("diff-tree", "--no-commit-id", "--name-only", "-r", "-z", "HEAD~1", "HEAD", capture=True)
        committed = set(out.split("\0")) - {""}
        if committed != shards:
            raise BenchFailure(f"m7-{n}: commit changed {len(committed)} paths, expected {len(shards)} shards")
        self.check_clean()

    def final_gc(self) -> None:
        """Timed git gc after the 10 000-change commit and the resulting .git size (not in reuse mode)."""
        self.record("gc", self.repo.timed("gc", "--quiet"), "ms")
        self.record("gc_bytes", self.repo.git_bytes(), "bytes")

    # -- job ----------------------------------------------------------------------------------------------------

    def run(self) -> int:
        """The whole job; returns the exit code."""
        run = self.job["run"]
        first = not self.reuse or run == 1
        last = not self.reuse or run >= REUSE_LAST_RUN
        try:
            try:
                self.remove_other_copies(keep_own=not first)
                if first:
                    self.create()
                elif not (self.repo.path / ".git").is_dir():
                    raise BenchFailure(f"repository of run 1 missing: {self.repo.path}")
                else:
                    self.check_config()
                ready()
                if first:
                    self.initial()
                for n in CHANGES:
                    self.change_step(n)
                if not self.reuse:
                    self.final_gc()
            except (BenchFailure, OSError, subprocess.SubprocessError) as e:
                self.flush()
                self.record("run", None, None, reason=f"{type(e).__name__}: {e}"[:500])
                self.flush()
                print(f"git_bench: failed: {e}", file=sys.stderr)
                return 3
            self.flush()
            return 0
        finally:
            if last:
                shutil.rmtree(self.repo.path, ignore_errors=True)


def ready() -> None:
    """Write the ready line (README 9.3): after the setup, before the measured operations."""
    t = time.clock_gettime_ns(time.CLOCK_MONOTONIC)
    os.write(int(os.environ["GRAPHMGR_SPIKE_READY_FD"]), f"ready {t}\n".encode("ascii"))


def main() -> int:
    """Entry point: ``git_bench.py run <job.json>``."""
    if len(sys.argv) != 3 or sys.argv[1] != "run":
        print("usage: git_bench.py run <job.json>", file=sys.stderr)
        return 2
    job = json.loads(Path(sys.argv[2]).read_text())
    if job["measurement"] != "M7" or job["variant"] != "git":
        print(f"git_bench: unexpected job {job['measurement']}/{job['variant']}", file=sys.stderr)
        return 2
    return GitBench(job).run()


if __name__ == "__main__":
    sys.exit(main())
