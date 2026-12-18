"""Offline test of the per-host ssh transport of ``remote_run.py`` (FEAT feat-5-spike-dgx2, REQ-004, ACC-014).

No ssh and no remote host: ``subprocess.run`` is replaced by a stub that records every call. Checks:

1. For the direct hosts (every ``versions.json`` host without ``ssh_via``), every recorded call (argument list,
   keyword arguments, whether an ``env`` is passed, the ``bash -s`` script on stdin) of ``sh``, ``ensure_checkout``
   (ssh and ``git push``), ``exec`` without ``--no-setup`` (lock wait forever, lock wait 0, ``--no-lock``), ``clean``,
   ``start`` and ``wait`` is identical to that of the base commit (``BASE``, extracted with ``git archive``), so the
   transport change leaves these hosts unchanged.
2. For a jump host (``ssh_via``): the nested argument list, the quoting round trip of a command with blanks, quotes,
   ``$``, a backslash and a newline (``shlex.split`` of the outer command gives back the inner ssh call), and the
   ``git push`` environment (``GIT_SSH_COMMAND`` mode ``_git-ssh``, ``GIT_SSH_VARIANT=ssh``).
3. ``exec --no-setup`` gives the default ``exec`` script minus ``SETUP``.
4. The ``_git-ssh`` wrapper passes git's options to the inner hop with git's command unchanged and rejects a direct
   host.

    python3 spike/perf/scripts/test_remote_transport.py      # exit 0 and "RESULT: PASS" when every check passes

Standard library only; needs ``git`` and the base commit in the local repository.
"""

import argparse
import contextlib
import io
import json
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import remote_run as rr

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent.parent
# Base of FEAT feat-5-spike-dgx2 (branch point of feat-5-spike-dgx2 on dev): remote_run.py before the transport change.
BASE = "fa45ce1"

# Runs in a separate interpreter per tree: imports remote_run.py of argv[1], stubs subprocess.run and prints the
# recorded calls of each probe per host (argv[2:]) as JSON.
PROBE = r"""
import argparse, contextlib, importlib, io, json, pathlib, subprocess, sys

SHA = "0123456789abcdef0123456789abcdef01234567"
scripts, hosts = sys.argv[1], sys.argv[2:]
sys.path.insert(0, scripts)
rr = importlib.import_module("remote_run")
calls = []


def fake_run(cmd, **kw):
    env = kw.pop("env", None)
    inp = kw.pop("input", None)
    calls.append({
        "argv": list(cmd),
        "kwargs": {k: repr(v) for k, v in sorted(kw.items())},
        "env_passed": env is not None,
        "git_env": {k: v for k, v in (env or {}).items() if k.startswith("GIT_SSH")},
        "input": inp.decode() if inp is not None else None,
    })
    out = b"done 0\n" if kw.get("stdout") is subprocess.PIPE else b""
    return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr=b"")


rr.subprocess.run = fake_run
rr.REPO = pathlib.Path("/REPO")  # the two trees differ only in location
rr.resolve_commit = lambda _a: SHA
rr.batch_stamp = lambda: "20261216T000000Z"
ns = argparse.Namespace
result = {}
for host in hosts:
    per = {}

    def probe(name, fn):
        calls.clear()
        with contextlib.redirect_stdout(io.StringIO()):
            fn()
        per[name] = list(calls)

    probe("sh", lambda: rr.sh(host, "echo 'a b' \"$X\" \\\\"))
    probe("sh_capture", lambda: rr.sh(host, "true", capture=True, check=False))
    probe("ensure_checkout", lambda: rr.ensure_checkout(host, SHA))
    for i, (no_lock, wait) in enumerate([(False, None), (False, 0.0), (True, None)]):
        base = {"host": host, "no_lock": no_lock, "lock_wait": wait, "command": ["echo", "ok;", "uname", "-m"]}
        probe(f"exec{i}", lambda b=base: rr.cmd_exec(ns(**b, no_setup=False)))
    probe("clean", lambda: rr.cmd_clean(ns(host=host, keep=SHA)))
    probe("start", lambda: rr.start(
        ns(dataset_root="x y", lock_wait=0.0, cap_seconds=5, limit_bytes=None, simulate_low_after=None),
        host, SHA, {"host_run": host, "label": "m0-trivial", "jobs": []}))
    probe("wait", lambda: rr.wait(host, "RID", 0))
    result[host] = per
print(json.dumps(result, sort_keys=True))
"""


def probe(scripts: Path, hosts: list[str]) -> dict[str, Any]:
    """Recorded calls per host and probe for the remote_run.py of ``scripts``."""
    out = subprocess.run(
        [sys.executable, "-I", "-B", "-c", PROBE, str(scripts), *hosts], capture_output=True, text=True, check=True
    ).stdout
    return json.loads(out)


def main() -> int:
    """Run all checks; exit 0 when every check passes."""
    hosts = rr.versions()["hosts"]
    direct = [h for h in hosts if "ssh_via" not in hosts[h]]
    jump = [h for h in hosts if "ssh_via" in hosts[h]]
    fail = 0

    def check(label: str, ok: bool) -> None:
        nonlocal fail
        print(f"{'ok  ' if ok else 'FAIL'} {label}")
        fail += not ok

    # 1. direct hosts: identical calls to the base commit
    with tempfile.TemporaryDirectory(prefix="test-remote-transport-") as tmp:
        archive = subprocess.run(
            ["git", "-C", str(REPO), "archive", BASE, "spike/perf/scripts", "spike/perf/versions.json"],
            capture_output=True,
            check=True,
        ).stdout
        subprocess.run(["tar", "-x", "-C", tmp], input=archive, check=True)
        old = probe(Path(tmp) / "spike/perf/scripts", direct)
    new = probe(HERE, direct)
    for h in direct:
        for name in old[h]:
            calls = new[h][name]
            check(
                f"{h:6} {name:16} {len(calls)} calls identical to {BASE} (ssh/bash "
                f"{sum(c['argv'][0] in ('ssh', 'bash') for c in calls)}, git {sum(c['argv'][0] == 'git' for c in calls)})",
                old[h][name] == calls,
            )

    # 2. jump hosts: nested argument list, quoting round trip, git push environment
    cmd = "printf '%s' \"a b\" 'it'\\''s' '$X' 'b\\s'\nnext"
    for h in jump:
        via = hosts[h]["ssh_via"]
        argv = rr.ssh_argv(h, cmd)
        check(f"{h} outer hop: {argv[:-1]}", argv[:-1] == ["ssh", "-o", "BatchMode=yes", "-T", via])
        inner = shlex.split(argv[-1])  # what the jump host's login shell hands to the inner ssh
        check(f"{h} inner hop: {inner[:-1]}", inner[:-1] == ["ssh", "-o", "BatchMode=yes", "-T", h])
        check(f"{h} nested quoting round trip", inner[-1] == cmd)
        calls = probe(HERE, [h])[h]["ensure_checkout"]
        push = [c for c in calls if c["argv"][0] == "git"]
        check(
            f"{h} git push through the wrapper: {push[0]['git_env'] if push else None}",
            len(push) == 1
            and push[0]["git_env"].get("GIT_SSH_VARIANT") == "ssh"
            and push[0]["git_env"].get("GIT_SSH_COMMAND", "").endswith(f"remote_run.py {rr.GIT_SSH_MODE}"),
        )

    # 3. exec --no-setup: the default script minus SETUP
    scripts: dict[bool, str] = {}
    stdin: list[bytes] = []

    def fake_run(c: list[str], **k: Any) -> subprocess.CompletedProcess[bytes]:
        stdin.append(k.get("input") or b"")
        return subprocess.CompletedProcess(c, 0, b"", b"")

    rr.subprocess.run = fake_run  # type: ignore[assignment]
    rr.resolve_commit = lambda _a: "f" * 40  # type: ignore[assignment]
    for no_setup in (False, True):
        stdin.clear()
        with contextlib.redirect_stdout(io.StringIO()):
            rr.cmd_exec(
                argparse.Namespace(host=direct[0], no_lock=False, lock_wait=None, command=["true"], no_setup=no_setup)
            )
        scripts[no_setup] = stdin[-1].decode()
    check(
        "exec --no-setup script == default script minus SETUP",
        rr.SETUP in scripts[False] and scripts[False].replace(rr.SETUP, "", 1) == scripts[True],
    )

    # 4. the _git-ssh wrapper (os.execvp stubbed)
    seen: list[list[str]] = []
    rr.os.execvp = lambda _f, a: seen.append(list(a))  # type: ignore[assignment]
    git_cmd = "git-receive-pack 'p q'\\''r.git'"
    for h in jump:
        seen.clear()
        rr.git_ssh(["-o", "SendEnv=GIT_PROTOCOL", "-p", "22", h, git_cmd])
        inner = shlex.split(seen[0][-1])
        check(
            f"{h} wrapper: git options on the inner hop, command unchanged",
            inner[-1] == git_cmd and inner[-2] == h and "-p" in inner and "SendEnv=GIT_PROTOCOL" in inner,
        )
    try:
        rr.git_ssh([direct[0], "git-receive-pack 'x'"])
        check("wrapper rejects a direct host", False)
    except SystemExit as e:
        check(f"wrapper rejects a direct host ({e})", True)

    print("RESULT:", "PASS" if fail == 0 else f"FAIL ({fail})")
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
