"""Remote run tool for the GraphMgr perf spike (FEAT feat-3-spike-base, REQ-010, REQ-017, REQ-019, README 2).

Runs on nxt. Every measured run goes through it, on nxt too. For a host run it:

1. ships the commit to the host without GitHub: ``git push`` over ssh (nxt: a local path) of the commit to
   ``refs/spike/<sha>`` in a private bare repository ``$GRAPHMGR_SPIKE_DATA/repo.git`` on that host, then checks it
   out into ``$GRAPHMGR_SPIKE_DATA/checkout/<sha>/`` (``git init`` + ``fetch`` + detached checkout; no branch is
   pushed). ``--snapshot`` ships a snapshot commit of the current working tree instead (tracked and untracked,
   not ignored files; built with a temporary index, so HEAD, the branch and the real index stay untouched); its
   sha is the ``bench_commit`` of the results;
2. runs the pre-flight cross-host dataset hash check (``hash_check.py``) before the first run on the host
   (``--preflight auto``: when ``<dataset root>/preflight-ok.json`` is missing or lists other datasets;
   ``always`` recomputes the hashes on every host; ``skip`` only for tests without datasets). The hashes of every
   host land in ``spike/perf/results/shared/hashes/<host>.json`` (or ``--hashes-dir``) and must be identical;
3. starts a detached job on the host (``setsid nohup``; survives a lost ssh connection) that takes the per-host
   lock ``$GRAPHMGR_SPIKE_DATA/bench.lock`` (``flock``, exclusive, for the whole batch; ``nxt`` and ``nxt-w8``
   share it), sources ``scripts/spike_env.sh`` (which sets ``GRAPHMGR_SPIKE_DATA``), builds the checkout's
   skeletons once (``setup_skeletons.sh``), runs the version check (``env_capture.py --no-write``) and then the
   batch through ``launcher.py`` (and so the watchdog);
4. waits, streaming the job output, and copies the result files back to ``spike/perf/results/<lang>/<host-run>/``
   on nxt (plus the job logs and the remote output in ``logs/<batch>/``), checks them with ``check_results.py``
   and deletes the remote run directory.

Usage (on nxt, after ``source spike/perf/scripts/spike_env.sh``):

    "$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/scripts/remote_run.py run --host-run jsys0 --batch FILE
        [--commit REV | --snapshot] [--preflight auto|always|skip] [--dataset-root DIR] [--lock-wait S]
        [--cap-seconds N --limit-bytes N --simulate-low-after S]     (launcher test options)
    ... remote_run.py fetch --host jsys0 --run-id ID          (collect a run whose wait was interrupted)
    ... remote_run.py hashes [--hosts nxt jsys0 jsys1] [--dataset-root DIR] [--commit REV | --snapshot]
        [--record FILE]                                       (e.g. results/csharp/hash-check-final-dgx2.json)
    ... remote_run.py exec --host jsys0 [--commit REV | --snapshot] [--no-lock] [--no-setup] -- 'shell command'
    ... remote_run.py clean --host jsys0 [--keep SHA]         (delete old checkouts)

``--dataset-root`` is relative to the host's data directory (default: the data directory itself). ``exec`` runs a
shell command in the checkout with the spike environment, under the lock (dataset generation, host tests);
``--no-setup`` leaves out the skeleton build (``setup_skeletons.sh``), for the toolchain bootstrap on a fresh host.
``hashes --record`` covers the hosts given with ``--hosts`` (default: all hosts of ``versions.json``), and the record
names them (``hosts``); it needs the default ``--hashes-dir`` and the default dataset root.

ssh transport (FEAT feat-5-spike-dgx2, REQ-004): a host is reached directly (``ssh -o BatchMode=yes <host> CMD``)
unless its ``versions.json`` entry has ``"ssh_via": "<jump host>"``; then every ssh use is nested,
``ssh -o BatchMode=yes -T <jump> 'ssh -o BatchMode=yes -T <host> CMD'``, with CMD shell-quoted once for the jump
host's login shell (``ssh_argv()``). ``git push`` to such a host runs git's ssh through this file
(``GIT_SSH_COMMAND``, mode ``_git-ssh``, ``GIT_SSH_VARIANT=ssh``), which builds the same nested argument list.
Standard library only.
"""

import argparse
import datetime
import io
import json
import os
import re
import shlex
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path
from typing import Any

from common import HOST_OF_RUN, batch_stamp
from dataset_stats import final_record, write_final

PERF = Path(__file__).resolve().parent.parent
REPO = PERF.parent.parent
RESULTS = PERF / "results"
LOCAL = "nxt"
EXIT_BUSY = 75
GIT_SSH_MODE = "_git-ssh"


def versions() -> dict[str, Any]:
    """spike/perf/versions.json."""
    return json.loads((PERF / "versions.json").read_text())


def data_dir_expr(host: str) -> str:
    """The host's data directory as a bash expression."""
    d = versions()["hosts"][host]["data_dir"]
    return '"$HOME"/' + shlex.quote(d[2:]) if d.startswith("~/") else shlex.quote(d)


def jump_host(host: str) -> str | None:
    """The jump host of a host (``ssh_via`` of its versions.json entry), or None for a direct host."""
    return versions()["hosts"][host].get("ssh_via")


def ssh_argv(host: str, cmd: str, inner_opts: tuple[str, ...] = ()) -> list[str]:
    """The ssh argument list that runs the remote command ``cmd`` on a host, directly or through its jump host.

    Through a jump host, the inner ssh command is joined with ``shlex.join``: the jump host's login shell parses
    it once, so ``cmd`` reaches the host's shell unchanged. ``BatchMode=yes`` on both hops, no terminal (``-T``).
    ``inner_opts`` are extra options for the last hop (the ``git push`` wrapper passes git's ssh options).
    """
    via = jump_host(host)
    if via is None:
        return ["ssh", "-o", "BatchMode=yes", *inner_opts, host, cmd]
    inner = ["ssh", "-o", "BatchMode=yes", "-T", *inner_opts, host, cmd]
    return ["ssh", "-o", "BatchMode=yes", "-T", via, shlex.join(inner)]


def git_ssh(argv: list[str]) -> int:
    """``GIT_SSH_COMMAND`` for hosts with a jump host (``GIT_SSH_VARIANT=ssh``): ``[options] <host> <command>``."""
    if len(argv) < 2:
        raise SystemExit(f"remote_run {GIT_SSH_MODE}: expected [options] <host> <command>, got {argv!r}")
    *opts, host, cmd = argv
    if host not in versions()["hosts"] or jump_host(host) is None:
        raise SystemExit(f"remote_run {GIT_SSH_MODE}: {host!r} is not a host with ssh_via in versions.json")
    full = ssh_argv(host, cmd, tuple(opts))
    os.execvp(full[0], full)


def git_ssh_env() -> dict[str, str]:
    """Environment of ``git push`` to a host with a jump host: git's ssh is ``remote_run.py _git-ssh``."""
    command = shlex.join([sys.executable, str(Path(__file__).resolve()), GIT_SSH_MODE])
    return os.environ | {"GIT_SSH_COMMAND": command, "GIT_SSH_VARIANT": "ssh"}


def push_url(host: str) -> str:
    """git URL of the host's bare repository."""
    d = versions()["hosts"][host]["data_dir"]
    path = d.removeprefix("~/")
    if host == LOCAL:
        return str(Path(os.path.expanduser(d)) / "repo.git")
    return f"{host}:{path}/repo.git"


def sh(host: str, script: str, *, capture: bool = False, check: bool = True) -> subprocess.CompletedProcess[bytes]:
    """Run a bash script on a host (nxt: locally). The script gets D (data dir) predefined."""
    full = f"set -euo pipefail\nD={data_dir_expr(host)}\n{script}"
    cmd = ["bash", "-s"] if host == LOCAL else ssh_argv(host, "bash -s")
    res = subprocess.run(cmd, check=False, input=full.encode(), stdout=subprocess.PIPE if capture else None)
    if check and res.returncode != 0:
        raise SystemExit(f"remote_run: script on {host} failed with exit code {res.returncode}")
    return res


def resolve_commit(args: argparse.Namespace) -> str:
    """The commit to run: --snapshot (working tree) or --commit (default HEAD)."""
    if getattr(args, "snapshot", False):
        return snapshot_commit()
    rev = getattr(args, "commit", None) or "HEAD"
    return subprocess.run(
        ["git", "-C", str(REPO), "rev-parse", "--verify", f"{rev}^{{commit}}"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


def snapshot_commit() -> str:
    """A commit object of the working tree (not on any branch; HEAD and the real index are untouched)."""
    with tempfile.TemporaryDirectory() as tmp:
        env = os.environ | {"GIT_INDEX_FILE": str(Path(tmp) / "index")}

        def git(*a: str) -> str:
            return subprocess.run(
                ["git", "-C", str(REPO), *a], env=env, capture_output=True, text=True, check=True
            ).stdout.strip()

        git("read-tree", "HEAD")
        git("add", "-A")
        tree = git("write-tree")
        sha = git("commit-tree", tree, "-p", "HEAD", "-m", "spike snapshot of the working tree (not on any branch)")
    print(f"snapshot commit {sha} (tree {tree}, parent HEAD)", flush=True)
    return sha


def ensure_checkout(host: str, sha: str) -> None:
    """Push the commit to the host's bare repository and check it out under checkout/<sha>/."""
    sh(host, 'mkdir -p "$D/checkout" "$D/tmp"; [ -d "$D/repo.git" ] || git init --quiet --bare "$D/repo.git"')
    push = ["git", "-C", str(REPO), "push", "--quiet", push_url(host), f"{sha}:refs/spike/{sha}"]
    if jump_host(host) is None:
        subprocess.run(push, check=True)
    else:
        subprocess.run(push, check=True, env=git_ssh_env())
    sh(
        host,
        f"""SHA={sha}
if [ ! -d "$D/checkout/$SHA/.git" ]; then
    tmp="$D/checkout/$SHA.tmp.$$"
    git init --quiet "$tmp"
    git -C "$tmp" fetch --quiet --no-tags "$D/repo.git" "refs/spike/$SHA"
    git -C "$tmp" -c advice.detachedHead=false checkout --quiet --detach "$SHA"
    mv "$tmp" "$D/checkout/$SHA"
fi
test "$(git -C "$D/checkout/$SHA" rev-parse HEAD)" = "$SHA"
""",
    )
    print(f"{host}: checkout/{sha[:12]} ready", flush=True)


def lock_prefix(wait: float | None) -> str:
    """Bash lines that take the per-host lock (fd 9) or exit 75."""
    flag = "" if wait is None else f"-w {wait:g}"
    return (
        'exec 9>"$D/bench.lock"\n'
        'if ! flock -n 9; then echo "lock $D/bench.lock is held; waiting" >&2; '
        f"flock {flag} 9 || {{ echo 'lock busy' >&2; exit {EXIT_BUSY}; }}; fi\n"
    )


def env_prefix(host: str, sha: str) -> str:
    """Bash lines that enter the checkout and source the spike environment."""
    return f'cd "$D/checkout/{sha}"\nexport GRAPHMGR_SPIKE_HOST={host}\nsource spike/perf/scripts/spike_env.sh\n'


SETUP = (
    "if [ ! -e .spike-setup-ok ]; then\n"
    '    echo "building the skeletons of this checkout (setup_skeletons.sh)"\n'
    '    mkdir -p "$D/tmp"; spike/perf/scripts/setup_skeletons.sh > "$D/tmp/setup-$$.log" 2>&1 '
    '|| { tail -20 "$D/tmp/setup-$$.log"; exit 10; }\n'
    '    rm -f "$D/tmp/setup-$$.log"; touch .spike-setup-ok\n'
    "fi\n"
)


def root_expr(dataset_root: str | None) -> str:
    """Dataset root on the host as a bash expression."""
    return '"$D"' if not dataset_root else '"$D"/' + shlex.quote(dataset_root)


# -- pre-flight hash check -----------------------------------------------------------------------------------------


COMPUTE_S = re.compile(rb", ([0-9.]+) s -> ")


def compute_hashes(
    host: str, sha: str, dataset_root: str | None, hashes_dir: Path, lock_wait: float | None
) -> tuple[Path, float | None]:
    """Compute the dataset hashes on a host (under its lock) and copy them to hashes_dir/<host>.json.

    Returns the path and the compute time reported by ``hash_check.py compute`` (seconds).
    """
    ensure_checkout(host, sha)
    out = f'"$D/tmp/hashes-{host}.json"'
    res = sh(
        host,
        lock_prefix(lock_wait)
        + env_prefix(host, sha)
        + f'"$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/scripts/hash_check.py compute --root {root_expr(dataset_root)}'
        f" --out {out}\n",
        capture=True,
    )
    sys.stdout.write(res.stdout.decode(errors="replace"))
    m = COMPUTE_S.search(res.stdout)
    data = sh(host, f"cat {out}; rm -f {out}", capture=True).stdout
    hashes_dir.mkdir(parents=True, exist_ok=True)
    target = hashes_dir / f"{host}.json"
    target.write_bytes(data)
    return target, float(m.group(1)) if m else None


def hash_check(
    hosts: list[str],
    recompute: set[str],
    sha: str,
    dataset_root: str | None,
    hashes_dir: Path,
    lock_wait: dict[str, float | None],
    compute_s: dict[str, float | None] | None = None,
) -> bool:
    """Cross-host check: recompute where asked or missing (under each host's lock), then compare all hosts.

    ``compute_s`` receives the compute time per recomputed host.
    """
    files = []
    for host in hosts:
        target = hashes_dir / f"{host}.json"
        if host in recompute or not target.exists():
            print(f"{host}: computing dataset hashes", flush=True)
            _, took = compute_hashes(host, sha, dataset_root, hashes_dir, lock_wait.get(host))
            if compute_s is not None:
                compute_s[host] = took
        else:
            print(f"{host}: reusing {target}", flush=True)
        files.append(str(target))
    res = subprocess.run([sys.executable, str(PERF / "scripts/hash_check.py"), "compare", *files], check=False)
    return res.returncode == 0


def preflight(args: argparse.Namespace, host: str, sha: str) -> None:
    """README 2: cross-host hash check before the first run on a host."""
    if args.preflight == "skip":
        print("pre-flight hash check skipped (--preflight skip)", flush=True)
        return
    root = root_expr(args.dataset_root)
    listing = sh(
        host,
        f"cd {root}; ls -d s*-r*-c? 2>/dev/null | grep -E '^s(10k|100k|1m|12m)-r(3|5|10)-c[23]$' || true; "
        "echo ---; cat preflight-ok.json 2>/dev/null || true",
        capture=True,
    ).stdout.decode()
    names, _, marker = listing.partition("---\n")
    current = names.split()
    if args.preflight == "auto" and marker.strip():
        done = json.loads(marker)
        if done.get("datasets") == current:
            print(f"pre-flight hash check already passed on {host} ({done.get('time')}); skipped", flush=True)
            return
    hosts = list(versions()["hosts"])
    recompute = set(hosts) if args.preflight == "always" else {host}
    waits = {h: (args.lock_wait if h == host else args.other_lock_wait) for h in hosts}
    if not hash_check(hosts, recompute, sha, args.dataset_root, Path(args.hashes_dir), waits):
        raise SystemExit("remote_run: pre-flight hash check FAILED; batch not started")
    marker = {
        "hosts": hosts,
        "datasets": current,
        "commit": sha,
        "time": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
    }
    sh(host, f"cat > {root}/preflight-ok.json <<'EOF'\n{json.dumps(marker)}\nEOF")
    print(f"pre-flight hash check passed; marker written on {host}", flush=True)


# -- run, wait, fetch ----------------------------------------------------------------------------------------------


def start(args: argparse.Namespace, host: str, sha: str, batch: dict[str, Any]) -> str:
    """Start the detached job on the host; returns the run id."""
    run_id = batch_stamp() + f"-{batch['host_run']}-{batch['label']}"
    opts = []
    if args.dataset_root:
        opts += ["--dataset-root", f'"$D"/{shlex.quote(args.dataset_root)}']
    for name in ("cap_seconds", "limit_bytes", "simulate_low_after"):
        if getattr(args, name) is not None:
            opts += ["--" + name.replace("_", "-"), str(getattr(args, name))]
    job = (
        "set -uo pipefail\n"
        f'RUN="$D/tmp/remote-run-{run_id}"\n'
        'echo waiting-lock > "$RUN/status"\n'
        + lock_prefix(args.lock_wait).replace(
            f"exit {EXIT_BUSY}", f'echo "done {EXIT_BUSY}" > "$RUN/status"; exit {EXIT_BUSY}'
        )
        + 'echo running > "$RUN/status"\n'
        + 'echo "lock held: $D/bench.lock (pid $$, $(date -u +%FT%TZ))"\n'
        + env_prefix(host, sha)
        + 'echo "GRAPHMGR_SPIKE_DATA=$GRAPHMGR_SPIKE_DATA"\n'
        + 'finish() { echo "done $1" > "$RUN/status"; exit "$1"; }\n'
        + SETUP.replace("exit 10", "finish 10")
        + 'uv run --no-project --python "$GRAPHMGR_SPIKE_PY" spike/perf/scripts/env_capture.py --no-write '
        + '> "$RUN/env_check.log" 2>&1 || { cat "$RUN/env_check.log"; finish 11; }\n'
        + 'tail -1 "$RUN/env_check.log"\n'
        + '"$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/scripts/launcher.py "$RUN/batch.json" '
        + '--results-dir "$RUN/results" '
        + " ".join(opts)
        + "\nfinish $?\n"
    )
    script = (
        f'RUN="$D/tmp/remote-run-{run_id}"\nmkdir -p "$RUN/results"\n'
        f"cat > \"$RUN/batch.json\" <<'EOF_BATCH'\n{json.dumps(batch)}\nEOF_BATCH\n"
        f"cat > \"$RUN/job.sh\" <<'EOF_JOB'\nD={data_dir_expr(host)}\n{job}EOF_JOB\n"
        'echo starting > "$RUN/status"\n'
        'setsid nohup bash "$RUN/job.sh" > "$RUN/out.log" 2>&1 < /dev/null &\n'
    )
    sh(host, script)
    print(f"{host}: started run {run_id}", flush=True)
    return run_id


def wait(host: str, run_id: str, poll: float) -> int:
    """Stream the job output until it is done; returns its exit code."""
    offset = 0
    while True:
        res = sh(
            host,
            f'RUN="$D/tmp/remote-run-{run_id}"; cat "$RUN/status"; tail -c +{offset + 1} "$RUN/out.log"',
            capture=True,
            check=False,
        )
        if res.returncode != 0:
            print(f"(status of {host} not readable; retrying)", flush=True)
            time.sleep(poll)
            continue
        status, _, text = res.stdout.partition(b"\n")
        sys.stdout.write(text.decode(errors="replace"))
        sys.stdout.flush()
        offset += len(text)
        word = status.decode().split()
        if word and word[0] == "done":
            return int(word[1])
        time.sleep(poll)


def fetch(host: str, run_id: str, keep: bool) -> list[Path]:
    """Copy the result files and logs of a run to spike/perf/results/ on nxt; check them."""
    blob = sh(host, f'RUN="$D/tmp/remote-run-{run_id}"; tar -C "$RUN" -cf - results out.log', capture=True).stdout
    written: list[Path] = []
    out_log = b""
    with tarfile.open(fileobj=io.BytesIO(blob)) as tar:
        for member in tar.getmembers():
            if not member.isfile():
                continue
            data = tar.extractfile(member).read()  # type: ignore[union-attr]
            if member.name == "out.log":
                out_log = data
                continue
            rel = Path(member.name).relative_to("results")
            if rel.is_absolute() or ".." in rel.parts:
                raise SystemExit(f"remote_run: unsafe path in archive: {member.name}")
            target = RESULTS / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            written.append(target)
    batches = [p for p in written if p.suffix == ".jsonl" and "logs" not in p.parts]
    for b in batches:
        log_dir = b.parent / "logs" / b.stem
        log_dir.mkdir(parents=True, exist_ok=True)
        (log_dir / "remote_run.log").write_bytes(out_log)
    print(f"fetched {len(written)} files from {host}: {', '.join(str(b.relative_to(REPO)) for b in batches)}")
    if batches:
        subprocess.run([sys.executable, str(PERF / "scripts/check_results.py"), *map(str, batches)], check=False)
    if not keep:
        sh(host, f'rm -rf "$D/tmp/remote-run-{run_id}"')
    return batches


# -- commands ------------------------------------------------------------------------------------------------------


def cmd_run(args: argparse.Namespace) -> int:
    """run: ship, pre-flight, start, wait, fetch."""
    batch = json.loads(Path(args.batch).read_text())
    if args.host_run:
        batch["host_run"] = args.host_run
    host = HOST_OF_RUN[batch["host_run"]]
    sha = resolve_commit(args)
    ensure_checkout(host, sha)
    preflight(args, host, sha)
    run_id = start(args, host, sha, batch)
    if args.no_wait:
        print(f"not waiting; collect later with: remote_run.py fetch --host {host} --run-id {run_id}")
        return 0
    try:
        rc = wait(host, run_id, args.poll)
    except KeyboardInterrupt:
        print(
            f"\ninterrupted; the run continues on {host}. Collect: remote_run.py fetch --host {host} --run-id {run_id}"
        )
        return 130
    print(f"{host}: run {run_id} finished with exit code {rc}", flush=True)
    if rc == EXIT_BUSY:
        return rc
    fetch(host, run_id, args.keep_remote)
    return rc


def cmd_fetch(args: argparse.Namespace) -> int:
    """fetch: collect a finished run."""
    status = sh(args.host, f'cat "$D/tmp/remote-run-{args.run_id}/status"', capture=True).stdout.decode().strip()
    if not status.startswith("done"):
        print(f"run {args.run_id} on {args.host} is not finished: {status}")
        return 1
    fetch(args.host, args.run_id, args.keep_remote)
    return int(status.split()[1])


def cmd_hashes(args: argparse.Namespace) -> int:
    """hashes: recompute on all given hosts and compare (final report, REQ-017); --record writes the summary of the
    hosts listed (FEAT feat-5-spike-dgx2, O1 decision)."""
    if args.record and (
        Path(args.hashes_dir).resolve() != (RESULTS / "shared" / "hashes").resolve() or args.dataset_root
    ):
        raise SystemExit("remote_run: --record needs the default --hashes-dir and the default dataset root")
    if len(set(args.hosts)) != len(args.hosts):
        raise SystemExit("remote_run: --hosts lists a host twice")
    sha = resolve_commit(args)
    waits = dict.fromkeys(args.hosts, args.lock_wait)
    compute_s: dict[str, float | None] = {}
    started = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%MZ")
    ok = hash_check(args.hosts, set(args.hosts), sha, args.dataset_root, Path(args.hashes_dir), waits, compute_s)
    if args.record:
        rec = final_record(
            hosts=args.hosts,
            tool=f"remote_run.py hashes --commit {sha} (hash_check.py compute + compare, XXH3-64)",
            time=started,
            commit=sha,
            compute_s={h: compute_s.get(h) for h in args.hosts},
        )
        write_final(Path(args.record), rec)
        print(f"wrote {args.record}: {rec['verdict']}")
    return 0 if ok else 1


def cmd_exec(args: argparse.Namespace) -> int:
    """exec: run a shell command in the checkout with the spike environment (under the lock by default)."""
    sha = resolve_commit(args)
    ensure_checkout(args.host, sha)
    script = ("" if args.no_lock else lock_prefix(args.lock_wait)) + env_prefix(args.host, sha)
    script += "" if args.no_setup else SETUP
    script += 'mkdir -p "$TMPDIR"\n' + " ".join(args.command) + "\n"
    return sh(args.host, script, check=False).returncode


def cmd_clean(args: argparse.Namespace) -> int:
    """clean: delete checkouts (except --keep) and the bare repository's spike refs."""
    keep = args.keep or ""
    sh(
        args.host,
        f"""cd "$D/checkout" 2>/dev/null || exit 0
for c in *; do [ -e "$c" ] || continue; [ "$c" = "{keep}" ] || {{ echo "rm checkout/$c"; rm -rf "$c"; }}; done
if [ -d "$D/repo.git" ]; then
    git -C "$D/repo.git" for-each-ref --format='%(refname)' refs/spike | while read -r r; do
        [ "$r" = "refs/spike/{keep}" ] || git -C "$D/repo.git" update-ref -d "$r"; done
    git -C "$D/repo.git" gc --quiet --prune=now
fi
""",
    )
    return 0


def main() -> int:
    """Command-line entry point."""
    if sys.argv[1:2] == [GIT_SSH_MODE]:
        return git_ssh(sys.argv[2:])
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)

    def commit_opts(p: argparse.ArgumentParser) -> None:
        g = p.add_mutually_exclusive_group()
        g.add_argument("--commit", help="commit to run (default HEAD)")
        g.add_argument("--snapshot", action="store_true", help="run a snapshot commit of the working tree")

    r = sub.add_parser("run")
    r.add_argument("--batch", required=True)
    r.add_argument("--host-run", choices=sorted(HOST_OF_RUN), help="overrides host_run of the batch file")
    commit_opts(r)
    r.add_argument("--preflight", choices=["auto", "always", "skip"], default="auto")
    r.add_argument("--dataset-root", help="relative to the data directory (tests)")
    r.add_argument("--hashes-dir", default=str(RESULTS / "shared" / "hashes"))
    r.add_argument("--lock-wait", type=float, default=None, help="seconds to wait for the lock (default: forever)")
    r.add_argument("--other-lock-wait", type=float, default=0, help="lock wait when hashing on other hosts")
    r.add_argument("--poll", type=float, default=5)
    r.add_argument("--no-wait", action="store_true")
    r.add_argument("--keep-remote", action="store_true")
    r.add_argument("--cap-seconds", type=int, default=None, help="launcher test option")
    r.add_argument("--limit-bytes", type=int, default=None, help="launcher test option")
    r.add_argument("--simulate-low-after", type=float, default=None, help="launcher test option")
    r.set_defaults(fn=cmd_run)

    f = sub.add_parser("fetch")
    f.add_argument("--host", required=True, choices=sorted(set(HOST_OF_RUN.values())))
    f.add_argument("--run-id", required=True)
    f.add_argument("--keep-remote", action="store_true")
    f.set_defaults(fn=cmd_fetch)

    h = sub.add_parser("hashes")
    h.add_argument("--hosts", nargs="+", default=list(versions()["hosts"]), choices=list(versions()["hosts"]))
    commit_opts(h)
    h.add_argument("--dataset-root")
    h.add_argument("--hashes-dir", default=str(RESULTS / "shared" / "hashes"))
    h.add_argument("--lock-wait", type=float, default=None)
    h.add_argument("--record", help="write the hash check summary (format of results/shared/hash-check-final.json)")
    h.set_defaults(fn=cmd_hashes)

    e = sub.add_parser("exec")
    e.add_argument("--host", required=True, choices=sorted(set(HOST_OF_RUN.values())))
    commit_opts(e)
    e.add_argument("--no-lock", action="store_true")
    e.add_argument("--no-setup", action="store_true", help="skip setup_skeletons.sh (toolchain bootstrap)")
    e.add_argument("--lock-wait", type=float, default=None)
    e.add_argument("command", nargs="+")
    e.set_defaults(fn=cmd_exec)

    c = sub.add_parser("clean")
    c.add_argument("--host", required=True, choices=sorted(set(HOST_OF_RUN.values())))
    c.add_argument("--keep")
    c.set_defaults(fn=cmd_clean)

    args = parser.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
