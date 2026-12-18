"""M4c (watcher latency) (FEAT feat-2-spike-py, REQ-011, REQ-009; spike/perf/README.md 6.4, 9.4, 9.5, 10, 12.2, 13).

Variant (README 13): ``cpython-st`` (orjson) with ``lib`` = ``watchdog`` (``watchdog.observers.Observer``, the
inotify observer on Linux) or ``inotify-simple`` (``inotify_simple.INotify`` read by a thread of the benchmark),
s1m and s12m, both widths, no series. ``data_dir`` is the run copy of the launcher (hard links, README 9.5).

Order of one job:

1. ``writes/m4c.jsonl`` is read (untimed).
2. Setup load of ``data_dir`` (``bench_store.setup_load``, untimed), entity-count check.
3. The watcher is started on ``data_dir/nodes`` and ``data_dir/edges`` (non-recursive); ready signal (after the
   setup, before the measured operations; no ``t1``, README 12.2).
4. Per entry: untimed, the ``old`` check (README 6.4) and, for the first 10 entries, the expected bytes (README 6.4,
   9.4: the bytes after all earlier writes of the job to that shard, the first write starting from the original
   bytes in ``dataset_dir``); the watcher is armed with the shard file; the shard is written as in M3 without fsync
   (set ``updated``, serialize the whole shard, write ``<shard>.tmp``); ``t_w`` = clock read immediately before
   ``rename``; rename. The watcher thread takes the first event whose path or destination path is the shard file
   (events of ``<shard>.tmp`` do not count; the event time is read when the thread sees it), then runs the M4b
   reload of that shard (``Store.reload_shard``) and reads the clock at its end. ``notify`` = event time - ``t_w``;
   ``notify_reload`` = end of the reload - ``t_w``. Untimed: the first 10 written files are compared with the
   expected bytes; the entity's ``updated`` equals ``new`` after the reload. Then 20 ms wait after the end of the
   reload before the next entry.
5. Records: ``notify_p50``/``_p95``/``_p99``/``_count`` and ``notify_reload_*``.

Watchers: ``watchdog`` delivers its events in the observer's dispatch thread (``FileSystemEventHandler``); the
handler does the matching and the reload there. ``inotify-simple``: one thread blocks in ``INotify.read`` (100 ms
timeout to notice the stop) on watches with the mask ``IN_CREATE | IN_DELETE | IN_MODIFY | IN_MOVED_FROM |
IN_MOVED_TO | IN_CLOSE_WRITE`` (the events of a content change), path = watched directory + event name. GC is on.
A missing event within 10 s is a ``failed`` record (exit 3).
"""

import os
import threading
import time

from bench_contract import Bench, CheckFailed

M4C_VARIANTS = ("cpython-st",)
LIBS = ("watchdog", "inotify-simple")
CHECKED_WRITES = 10  # README 9.4: the first 10 shards written are checked against the expected bytes
PAUSE_NS = 20_000_000  # README 10: wait 20 ms after the reload before the next entry
EVENT_TIMEOUT_S = 10.0


class Reloader:
    """Matching rule and reload, run in the watcher's thread (README 10, M4c).

    The writer arms it with the shard file before writing; the first event whose path or destination path equals
    that file (while armed) is taken: event time, M4b reload, end time, then ``done`` is set. Unarmed events and
    events of other paths (``<shard>.tmp``, the directory) are ignored.
    """

    def __init__(self, store, data_dir: str, parser: str) -> None:
        self.store = store
        self.data_dir = data_dir
        self.parser = parser
        self.target: str | None = None
        self.rel: str | None = None
        self.done = threading.Event()
        self.t_event = 0
        self.t_reloaded = 0
        self.error: Exception | None = None

    def arm(self, rel: str, path: str) -> None:
        """Expect the next event of ``path`` (the shard ``rel``)."""
        self.done.clear()
        self.error = None
        self.rel = rel
        self.target = path

    def hit(self, path: str, dest: str | None) -> None:
        """One watcher event (called in the watcher's thread)."""
        target = self.target
        if target is None or (path != target and dest != target):
            return
        t = time.monotonic_ns()
        self.target = None
        try:
            self.store.reload_shard(self.data_dir, self.rel, self.parser)
        except (OSError, ValueError, KeyError) as e:  # reported by the writer thread
            self.error = e
        self.t_event = t
        self.t_reloaded = time.monotonic_ns()
        self.done.set()


class WatchdogWatcher:
    """``watchdog``: the platform observer (inotify on Linux), one non-recursive watch per directory."""

    def __init__(self, dirs: list[str], reloader: Reloader) -> None:
        from watchdog.events import FileSystemEventHandler
        from watchdog.observers import Observer

        class Handler(FileSystemEventHandler):
            def on_any_event(self, event) -> None:  # watchdog's dispatch thread
                reloader.hit(event.src_path, event.dest_path or None)

        self.observer = Observer()
        handler = Handler()
        for d in dirs:
            self.observer.schedule(handler, d, recursive=False)
        self.name = type(self.observer).__name__

    def start(self) -> None:
        self.observer.start()

    def stop(self) -> None:
        self.observer.stop()
        self.observer.join()


class InotifySimpleWatcher:
    """``inotify_simple``: one ``INotify`` with a watch per directory, read by a thread of the benchmark."""

    def __init__(self, dirs: list[str], reloader: Reloader) -> None:
        from inotify_simple import INotify, flags

        self.inotify = INotify()
        mask = flags.CREATE | flags.DELETE | flags.MODIFY | flags.MOVED_FROM | flags.MOVED_TO | flags.CLOSE_WRITE
        self.dirs = {self.inotify.add_watch(d, mask): d for d in dirs}
        self.reloader = reloader
        self.stopping = False
        self.thread = threading.Thread(target=self.loop, name="inotify-simple", daemon=True)
        self.name = "INotify"

    def loop(self) -> None:
        read, dirs, join, hit = self.inotify.read, self.dirs, os.path.join, self.reloader.hit
        while not self.stopping:
            for ev in read(timeout=100):
                d = dirs.get(ev.wd)
                if d is not None and ev.name:
                    hit(join(d, ev.name), None)

    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        self.stopping = True
        self.thread.join()
        self.inotify.close()


def run(bench: Bench) -> int:
    """One M4c job."""
    from bench_m3 import expected_after, first_difference, read_list
    from bench_m4b import check_new, check_old
    from bench_store import EDGES, NODES, serializer_of, setup_load

    job = bench.job
    if job.variant not in M4C_VARIANTS or job.lib not in LIBS:
        bench.write(bench.failed(f"M4c is not measured in variant {job.variant} with lib {job.lib} (README 13)"))
        return 3
    entries = read_list(job.dataset_dir, "m4c.jsonl")
    serialize = serializer_of(job.parser)
    data_dir = job.data_dir

    store = setup_load(data_dir, bench)
    reloader = Reloader(store, data_dir, job.parser)
    dirs = [os.path.join(data_dir, NODES), os.path.join(data_dir, EDGES)]
    watcher = (WatchdogWatcher if job.lib == "watchdog" else InotifySimpleWatcher)(dirs, reloader)
    watcher.start()
    bench.ready()

    clock = time.monotonic_ns
    notify, notify_reload = [], []
    expected: dict[str, bytes] = {}  # shard -> bytes after the job's earlier checked writes to it
    try:
        for n, entry in enumerate(entries):
            check_old(store, entry, "m4c")
            rel = entry["shard"]
            checked = n < CHECKED_WRITES
            if checked:
                before = expected.get(rel)
                if before is None:
                    with open(os.path.join(job.dataset_dir, rel), "rb") as fh:
                        before = fh.read()
                expected[rel] = expected_after(before, entry)
            path = os.path.join(data_dir, rel)
            tmp = path + ".tmp"
            entity = store.entities[entry["id"]]
            reloader.arm(rel, path)

            entity["updated"] = entry["new"]
            data = serialize(store.shards[rel])
            with open(tmp, "wb") as fh:
                fh.write(data)
            t_w = clock()
            os.rename(tmp, path)
            if not reloader.done.wait(EVENT_TIMEOUT_S):
                raise CheckFailed(
                    f"watcher ({job.lib}): no event for {rel} within {EVENT_TIMEOUT_S:g} s (m4c seq {entry['seq']})"
                )
            if reloader.error is not None:
                raise reloader.error
            notify.append(reloader.t_event - t_w)
            notify_reload.append(reloader.t_reloaded - t_w)

            if checked:
                with open(path, "rb") as fh:
                    written = fh.read()
                if written != expected[rel]:
                    raise CheckFailed(
                        f"write check: m4c seq {entry['seq']}: {rel} differs from the expected bytes of README 6.4 "
                        f"({first_difference(written, expected[rel])})"
                    )
            check_new(store, entry, "m4c")
            left = reloader.t_reloaded + PAUSE_NS - clock()
            if left > 0:
                time.sleep(left / 1e9)
    finally:
        watcher.stop()

    bench.write(*bench.latency("notify", notify), *bench.latency("notify_reload", notify_reload))
    return 0
