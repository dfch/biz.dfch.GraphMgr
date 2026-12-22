"""Generate the comparison of the GraphMgr perf spike (FEAT feat-4-spike-cmp, Tasks 120.100 and 120.110, REQ-002 and
REQ-003; Design Notes "Comparison layout").

Read-only, standard library only, deterministic. Inputs (all committed): the result records
``spike/perf/results/{csharp,python,shared}/<host-run>/*.jsonl`` (RM 12.1: per host run, configuration and size only
the newest batch counts; the configuration key of each report generator is used, so C# folds M2 into M1 and Python
does not), ``completeness.md`` of this folder (Task 110.100), the hash-check records, and the hand-written prose
``comparison-prose.md`` of this folder. The prose is a template: each ``{{gen:<key>}}`` line is replaced by a block
of generated tables, so regenerating the tables never loses the prose. Output: ``comparison.md`` of this folder, a
TXT body (Task 120.140 stores it as the TXT "Perf Spike: Comparison").

Frozen: ``spike/`` was removed from ``dev`` in Task 140.100 (REQ-006). This tool runs only on a checkout of the
annotated tag ``spike-perf-results`` (commit 83f1e28b); its output is frozen in TXT
477c41a8-79fb-4fb5-8334-fbe3e7ea702d (Perf Spike: Comparison).

Verdicts and thresholds are those of RM 14, computed the way the report generators compute them, and formatted with
their own formatters (C#: ``dotnet/results_report.py``; Python: ``python/make_results.py``; M7:
``scripts/make_results.py``), which are imported read-only. Self-check (fails loudly, exit 1, nothing written):

- every verdict cell (word, value, margin text) equals the verdict engine of the generator of its language;
- every row of section 5 (verdict summary) of ``results/csharp/RESULTS.md`` and ``results/python/RESULTS.md``
  (counts per size and width, worst value / limit) and every row of the T7 table of ``results/shared/RESULTS.md``
  equals the counts and values computed here;
- every measurement cell that RM 13 expects has a value (no ``n/m`` cell).

Run from the repository root:

    python3 -I .specmgr/feat/feat-4-spike-cmp/make_comparison.py           # write comparison.md
    python3 -I .specmgr/feat/feat-4-spike-cmp/make_comparison.py --check   # exit 1 if comparison.md is stale
"""

import argparse
import datetime
import importlib.util
import json
import math
import re
import statistics
import subprocess
import sys
from collections import Counter, defaultdict
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PERF = ROOT / "spike" / "perf"
RESULTS = PERF / "results"
OUT = HERE / "comparison.md"
PROSE = HERE / "comparison-prose.md"
COMPLETENESS = HERE / "completeness.md"
TAG = "spike-perf-results"


def load_module(name: str, path: Path) -> ModuleType:
    """Import a report generator read-only under its own module name (its ``main`` is not run)."""
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


CS = load_module("feat4_cs_report", PERF / "dotnet" / "results_report.py")
PY = load_module("feat4_py_report", PERF / "python" / "make_results.py")
SH = sys.modules["make_results"]  # spike/perf/scripts/make_results.py, imported by the C# generator

HOST_RUNS = ["nxt", "nxt-w8", "jsys0", "jsys1", "dgx2"]
LANGS = ["csharp", "python", "shared"]
SIZES = ["s10k", "s100k", "s1m", "s12m"]
JUDGED = ["s1m", "s12m"]
RATIOS = [3, 5, 10]
WIDTHS = [2, 3]
SERIES_KEYS = ("cache", "changes", "fsync", "kind", "query")
GIB = float(2**30)
MIB = float(2**20)
PFX = {"csharp": "cs", "python": "py", "shared": "git"}
CS_LOAD = ["st", "par", "par-sgc"]
PY_LOAD = ["cpython-st", "cpython-pp", "cpython-ft-st", "cpython-ft-tp", "cpython-st-json", "cpython-st-slots"]
CS_LIBS = ["jsonschema-net", "njsonschema"]
PY_LIBS = ["jsonschema", "fastjsonschema", "jsonschema-rs"]
PY_M1B = ["cpython-st", "cpython-pp", "cpython-ft-st", "cpython-ft-tp"]
PY_ST = ["cpython-st", "cpython-ft-st"]
SQL = ["sqlite-mem", "sqlite-file"]
QUERIES = ["neighbours", "hop2", "hop3"]
KINDS = ["node", "edge"]
CHANGES = [1, 10, 100]
M7_CHANGES = [1, 100, 10000]
M7_CONFIGS = [("s1m", 2), ("s1m", 3), ("s12m", 3)]
LABELS = {  # extra and conditional runs (RM 12.3), labelled in every column header
    "par-sgc": " (extra)",
    "cpython-st-slots": " (extra)",
    "cpython-st-json": " (cond.)",
}
LIMIT_UNITS = {"T1": "s", "T2": "GiB", "T3": "ms", "T4": "ms", "T5": "ms", "T6": "ms"}
MAX_COLS = 12

Row = tuple[str, str, int, int]  # host run, size, ratio, width
Tri = tuple[float, float, float]  # median, run minimum, run maximum (in the unit of the expression)


# -- formatting --------------------------------------------------------------------------------------------------


def vname(lang: str, var: str, lib: str = "none") -> str:
    """Column name with language prefix (layout: `cs st`, `py cpython-st`) and the extra / conditional label."""
    name = f"{PFX[lang]} {var}" + (f" {lib}" if lib != "none" else "")
    return f"`{name}`{LABELS.get(var, '')}"


def fmt(lang: str, unit: str, v: float) -> str:
    """A value (in record units: ms, bytes, count) formatted as in the RESULTS report of its language."""
    if unit == "count":
        return SH.group(round(v))
    if lang == "csharp":
        return {"s": CS.sec, "GiB": CS.gib, "MiB": CS.mib, "ms": CS.lat}[unit](v)
    if lang == "python":
        return PY.num(v / {"s": 1000.0, "GiB": GIB, "MiB": MIB, "ms": 1.0}[unit])
    return {"ms": SH.ms, "MB": SH.mb}[unit](v)


def table(header: list[str], rows: list[list[str]], left: int = 1) -> list[str]:
    """A Markdown table, the first ``left`` columns left-aligned, the others right-aligned."""
    return SH.table(header, rows, ["l"] * left + ["r"] * (len(header) - left))


def fac(a: float | None, b: float | None) -> str:
    """a / b with two decimals, ``-`` if not available."""
    return "-" if a is None or b is None or b == 0 else f"{a / b:.2f}"


def rng(values: list[str]) -> str:
    """'a to b' over formatted values (already ordered by their numbers), or the single value."""
    return values[0] if values[0] == values[-1] else f"{values[0]} to {values[-1]}"


# -- records -----------------------------------------------------------------------------------------------------


class Records:
    """All counted records; per language, host run, configuration and size only the newest batch counts."""

    def __init__(self) -> None:
        self.vals: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
        self.bad: list[dict[str, Any]] = []
        self.files: dict[tuple[str, str], list[str]] = defaultdict(list)
        self.jobs: dict[tuple[str, str], dict[str, Any]] = {}
        self.span_h: dict[tuple[str, str], float] = defaultdict(float)
        self.window: dict[tuple[str, str], tuple[str, str]] = {}
        self.sqlite: dict[str, set[str]] = defaultdict(set)
        self.commits: dict[tuple[str, str], set[str]] = defaultdict(set)
        self.count = 0
        for lang in LANGS:
            for hr in HOST_RUNS:
                newest: dict[tuple[Any, ...], tuple[str, list[dict[str, Any]]]] = {}
                for path in sorted((RESULTS / lang / hr).glob("*.jsonl")):
                    per_cfg: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
                    for line in path.read_text(encoding="utf-8").splitlines():
                        rec = json.loads(line)
                        if rec["measurement"] == "M0":
                            continue
                        meas = "M1" if lang == "csharp" and rec["measurement"] == "M2" else rec["measurement"]
                        key = (meas, rec["variant"], rec["lib"], rec["ratio"], rec["shard_chars"], rec["size"])
                        per_cfg[key].append(rec)
                    if per_cfg:
                        self.files[(lang, hr)].append(path.name)
                    for cfg, recs in per_cfg.items():
                        newest[cfg] = (path.name, recs)
                spans: dict[str, str] = {}
                for name, recs in newest.values():
                    for rec in recs:
                        self.add(lang, hr, rec)
                        spans[name] = max(spans.get(name, ""), rec["timestamp"])
                for name, last in sorted(spans.items()):
                    self.span_h[(lang, hr)] += hours(name, last)
                    lo, hi = self.window.get((lang, hr), (iso(name), last))
                    self.window[(lang, hr)] = (min(lo, iso(name)), max(hi, last))

    def add(self, lang: str, hr: str, rec: dict[str, Any]) -> None:
        p = rec["params"]
        self.count += 1
        if rec["status"] != "ok":
            self.bad.append(rec)
            return
        key = (lang, hr, rec["measurement"], rec["variant"], rec["lib"], rec["size"], rec["ratio"], rec["shard_chars"])
        self.vals[key + (rec["metric"],) + tuple(p[k] for k in SERIES_KEYS)].append(rec)
        self.jobs.setdefault((lang, p["job_id"]), {"rec": rec, "load1": p["machine_load"]["load1"]})
        if p["sqlite_version"] is not None:
            self.sqlite[lang].add(p["sqlite_version"])
        self.commits[(lang, hr)].add(p["bench_commit"][:12])

    def get(self, lang: str, row: Row, meas: str, var: str, lib: str, metric: str, **kw: Any) -> list[float]:
        """Values (or ``params[field]``) of one cell and metric over the runs."""
        field = kw.pop("field", None)
        hr, size, ratio, chars = row
        key = (lang, hr, meas, var, lib, size, ratio, chars, metric) + tuple(kw.get(k) for k in SERIES_KEYS)
        return [float(r["params"][field] if field else r["value"]) for r in self.vals.get(key, [])]

    def med(self, lang: str, row: Row, meas: str, var: str, lib: str, metric: str, **kw: Any) -> float | None:
        xs = self.get(lang, row, meas, var, lib, metric, **kw)
        return statistics.median(xs) if xs else None


def iso(batch: str) -> str:
    """Batch start stamp ``yyyyMMddTHHmmssZ`` as ``yyyy-MM-ddTHH:mm``."""
    return f"{batch[0:4]}-{batch[4:6]}-{batch[6:8]}T{batch[9:11]}:{batch[11:13]}"


def hours(batch: str, last: str) -> float:
    """Hours from the batch start (file name stamp, UTC) to the last record of the batch."""
    start = datetime.datetime.strptime(batch[:16], "%Y%m%dT%H%M%SZ").replace(tzinfo=datetime.UTC)
    end = datetime.datetime.strptime(last, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=datetime.UTC)
    return (end - start).total_seconds() / 3600.0


# -- verdicts (RM 14) --------------------------------------------------------------------------------------------

Expr = Callable[[Row], Tri | None]


class Part:
    """One measured cell behind a verdict value, scaled like the generator of its language scales it."""

    def __init__(self, recs: Records, lang: str, meas: str, var: str, lib: str, metric: str, **kw: Any) -> None:
        self.recs, self.lang, self.meas, self.var, self.lib, self.metric = recs, lang, meas, var, lib, metric
        self.w3 = kw.pop("w3", False)
        self.scale = kw.pop("scale", 1.0)
        self.kw = kw

    def __call__(self, row: Row) -> Tri | None:
        r = (row[0], row[1], row[2], 3) if self.w3 else row
        xs = self.recs.get(self.lang, r, self.meas, self.var, self.lib, self.metric, **self.kw)
        if not xs:
            return None
        return statistics.median(xs) / self.scale, min(xs) / self.scale, max(xs) / self.scale


def comb(op: Callable[[list[float]], float], *parts: Expr) -> Expr:
    """Combine parts with ``op`` (sum, max, min) over the medians, and over the run minima and maxima."""

    def fn(row: Row) -> Tri | None:
        vs = [p(row) for p in parts]
        if any(v is None for v in vs):
            return None
        tris = [v for v in vs if v is not None]
        return op([t[0] for t in tris]), op([t[1] for t in tris]), op([t[2] for t in tris])

    return fn


class Spec:
    """One verdict column: threshold, model, language, display name, generator name, value expression."""

    def __init__(self, t: str, model: str, lang: str, var: str, ref: str, expr: Expr, **kw: Any) -> None:
        self.t, self.model, self.lang, self.var, self.ref, self.expr = t, model, lang, var, ref, expr
        self.both = kw.get("both", False)  # M5/M6-based: width 3 stands for both widths
        self.slots = kw.get("slots", False)  # cpython-st-slots: ratio 5, width 3 only
        self.group = kw.get("group", "")  # split key of the detail tables
        self.name = vname(lang, var) if not kw.get("label") else kw["label"]

    def applies(self, row: Row) -> bool:
        return not self.slots or (row[2] == 5 and row[3] == 3)

    def limit(self, size: str) -> float:
        return (CS.LIMITS if self.lang == "csharp" else PY.LIMITS)[self.t][size]


class Verdict:
    def __init__(self, sp: Spec, row: Row) -> None:
        self.sp, self.row = sp, row
        self.applies = sp.applies(row)
        self.word, self.value, self.q, self.border = "n/a", None, None, False
        if not self.applies:
            return
        tri = sp.expr(row)
        if tri is None:
            self.word = "not measured"
            return
        lim = sp.limit(row[1])
        self.value = tri[0]
        self.q = tri[0] / lim
        self.word = "pass" if tri[0] <= lim else "fail"
        self.border = (tri[2] > lim) if self.word == "pass" else (tri[1] <= lim)

    def fv(self, v: float) -> str:
        if self.sp.lang == "csharp":
            return {"T1": CS.sec, "T2": CS.gib}.get(self.sp.t, CS.lat)(v)
        return PY.num(v)

    def text(self) -> str:
        """'pass 1.85 (+8.15; 0.19)' as in the RESULTS reports, with a leading ``~`` if borderline."""
        if self.value is None or self.q is None:
            return self.word
        margin = self.sp.limit(self.row[1]) - self.value
        sign = "+" if margin >= 0 else "-"
        mark = "~" if self.border else ""
        return f"{mark}{self.word} {self.fv(self.value)} ({sign}{self.fv(abs(margin))}; {self.q:.2f})"


def specs(recs: Records) -> list[Spec]:
    """Every verdict column of RM 14 for both languages, in the order and with the names of the generators."""
    out: list[Spec] = []

    def P(lang: str, meas: str, var: str, lib: str, metric: str, **kw: Any) -> Part:
        return Part(recs, lang, meas, var, lib, metric, **kw)

    py_s = 1000.0
    for lang, loads, sc in [("csharp", CS_LOAD, 1.0), ("python", PY_LOAD, py_s)]:
        lib_ = CS_LIBS if lang == "csharp" else PY_LIBS
        m1b = CS_LOAD if lang == "csharp" else PY_M1B
        cs = lang == "csharp"

        def ref(var: str, cs: bool = cs) -> str:
            return var if cs else f"`{var}`"

        for v in loads:
            out.append(
                Spec(
                    "T1",
                    "(a)",
                    lang,
                    v,
                    ref(v),
                    P(lang, "M1", v, "none", "t1", cache="cold", scale=sc),
                    slots=v == "cpython-st-slots",
                )
            )
        for q in SQL:
            out.append(Spec("T1", "(c)", lang, q, ref(q), P(lang, "M6d", q, "none", "t1", cache="cold", scale=sc)))
        for q in SQL:
            for v in loads:
                e = comb(
                    sum,
                    P(lang, "M1", v, "none", "t1", cache="cold", scale=sc),
                    P(lang, "M6", q, "none", "build", w3=True, scale=sc),
                )
                out.append(
                    Spec("T1", "(b)", lang, f"{v}+{q}", ref(f"{v}+{q}"), e, slots=v == "cpython-st-slots", group=q)
                )
        for m in ["M6c", "M6c-o"]:
            e = P(lang, m, "sqlite-file", "none", "t1", cache="cold", changes=10, scale=sc)
            out.append(
                Spec(
                    "T1",
                    "cache options",
                    lang,
                    f"{m} sqlite-file",
                    f"{m} sqlite-file" if cs else f"{m} `sqlite-file`",
                    e,
                    label=f"`{PFX[lang]} {m} sqlite-file`",
                )
            )
        for lib in lib_:
            for v in m1b:
                e = P(lang, "M1b", v, lib, "t1", cache="warm", scale=sc)
                out.append(
                    Spec(
                        "T1",
                        "information (M1b)",
                        lang,
                        f"{v} {lib}",
                        f"{v} {lib}" if cs else f"`{v}` `{lib}`",
                        e,
                        label=vname(lang, v, lib),
                        group=lang,
                    )
                )
        gs = 1.0 if cs else GIB
        for v in loads:
            fld = "peak_pss_bytes" if v == "cpython-pp" else None
            out.append(
                Spec(
                    "T2",
                    "(a)",
                    lang,
                    v,
                    ref(v),
                    P(lang, "M2", v, "none", "rss", cache="warm", field=fld, scale=gs),
                    slots=v == "cpython-st-slots",
                )
            )
        for q in SQL:
            out.append(Spec("T2", "(c)", lang, q, ref(q), P(lang, "M6d", q, "none", "rss", cache="warm", scale=gs)))
        for q in SQL:
            for v in loads:
                fld = "peak_pss_bytes" if v == "cpython-pp" else None
                e = comb(
                    sum,
                    P(lang, "M2", v, "none", "rss", cache="warm", field=fld, scale=gs),
                    P(lang, "M6", q, "none", "rss_delta", w3=True, scale=gs),
                )
                out.append(
                    Spec("T2", "(b)", lang, f"{v}+{q}", ref(f"{v}+{q}"), e, slots=v == "cpython-st-slots", group=q)
                )
        sts = ["st"] if cs else PY_ST

        def w99(v: str, k: str, lang: str = lang) -> Part:
            return P(lang, "M3", v, "none", "write_p99", fsync=False, kind=k)

        for v in sts:
            out.append(Spec("T3", "(a)", lang, v, ref(v), comb(max, *[w99(v, k) for k in KINDS])))
        for v in sts:
            for q in SQL:
                e = comb(
                    max, *[comb(sum, w99(v, k), P(lang, "M6w", q, "none", "row_update_p99", kind=k)) for k in KINDS]
                )
                out.append(Spec("T3", "(b)", lang, f"{v}+{q}", ref(f"{v}+{q}"), e))
        for q in SQL:
            out.append(
                Spec(
                    "T3",
                    "(c)",
                    lang,
                    q,
                    ref(q),
                    comb(max, *[P(lang, "M6w", q, "none", "total_p99", kind=k) for k in KINDS]),
                )
            )
        for t, qu in [("T4", "neighbours"), ("T5", "hop2")]:

            def q5(v: str, qu: str = qu, lang: str = lang) -> Part:
                return P(lang, "M5", v, "none", "query_p99", query=qu, w3=True)

            def q6(q: str, qu: str = qu, lang: str = lang) -> Part:
                return P(lang, "M6", q, "none", "query_p99", query=qu, w3=True)

            for v in sts:
                out.append(Spec(t, "(a)", lang, v, ref(v), q5(v), both=True))
            for v in sts:
                for q in SQL:
                    out.append(Spec(t, "(b)", lang, f"{v}+{q}", ref(f"{v}+{q}"), comb(min, q5(v), q6(q)), both=True))
            for q in SQL:
                out.append(Spec(t, "(c)", lang, q, ref(q), q6(q), both=True))
        v6 = "st" if cs else "cpython-st"
        out.append(Spec("T6", "all", lang, v6, ref(v6), P(lang, "M4", v6, "none", "stat_sweep_p99")))
    return out


def judged_rows(sp: Spec, hr: str) -> list[Row]:
    return [(hr, s, r, w) for s in JUDGED for r in RATIOS for w in ([3] if sp.both else WIDTHS)]


# -- self-check --------------------------------------------------------------------------------------------------


class SelfCheck:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.cells = 0
        self.rows = 0

    def fail(self, msg: str) -> None:
        self.errors.append(msg)


def check_generators(all_specs: list[Spec], chk: SelfCheck) -> None:
    """Every verdict cell against the verdict engines of the two language generators."""
    pyd = PY.Data()
    py_specs = {(sp.t, sp.model, sp.name): sp for sp in PY.specs(pyd)}
    res = CS.Results()
    _, vd = CS.section_verdicts(res)
    cs_cells = {}
    for (tid, model, name, size), cells in vd.cells.items():
        for hr, ratio, wlabel, verdict, value in cells:
            cs_cells[(tid, model, name, hr, size, ratio, wlabel)] = (verdict, value)
    for sp in all_specs:
        for hr in HOST_RUNS:
            for row in judged_rows(sp, hr):
                mine = Verdict(sp, row)
                if sp.lang == "python":
                    ref = py_specs.get((sp.t, sp.model, sp.ref))
                    if ref is None:
                        chk.fail(f"python spec {sp.t} {sp.model} {sp.ref} unknown to make_results.py")
                        return
                    theirs = PY.Verdict(ref, row)
                    got = (theirs.word, theirs.text() if theirs.applies else "n/a")
                    want = (mine.word, mine.text().lstrip("~") if mine.applies else "n/a")
                else:
                    wl = "2, 3" if sp.both else str(row[3])
                    c = cs_cells.get((sp.t, sp.model, sp.ref, hr, row[1], row[2], wl))
                    if c is None:
                        chk.fail(f"csharp cell {sp.t} {sp.model} {sp.ref} {row} unknown to results_report.py")
                        continue
                    got, want = c, (mine.word, mine.value)
                chk.cells += 1
                if got != want:
                    chk.fail(f"{sp.lang} {sp.t} {sp.model} {sp.ref} {row}: generator {got} != here {want}")


def tally(sp: Spec, size: str, width: str) -> Counter[str]:
    c: Counter[str] = Counter()
    for hr in HOST_RUNS:
        for row in judged_rows(sp, hr):
            if row[1] == size and (sp.both or str(row[3]) == width):
                v = Verdict(sp, row)
                if v.applies:
                    c[v.word] += 1
    return c


def worst(sp: Spec, size: str) -> Verdict | None:
    best: Verdict | None = None
    for hr in HOST_RUNS:
        for row in judged_rows(sp, hr):
            v = Verdict(sp, row)
            if row[1] == size and v.q is not None and (best is None or best.q is None or v.q > best.q):
                best = v
    return best


def counts_text(c: Counter[str]) -> str:
    order = ["pass", "fail", "stopped", "skipped", "not measured (failed)", "not measured"]
    return ", ".join(f"{k} {c[k]}" for k in sorted(c, key=lambda k: order.index(k) if k in order else 9)) or "n/a"


def section5(path: Path) -> dict[tuple[str, str, str], list[str]]:
    """Rows of the section 5 verdict summary table of a language RESULTS.md: (threshold, model, variant) -> cells."""
    text = path.read_text(encoding="utf-8")
    body = text.split("## 5. Verdict summary", 1)[1].split("\n## ", 1)[0]
    out = {}
    for line in body.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 9 and cells[0].startswith("T") and cells[0][1:].isdigit():
            out[(cells[0], cells[1], cells[2])] = cells[3:]
    return out


def check_reports(all_specs: list[Spec], chk: SelfCheck) -> None:
    """Every row of section 5 of both language reports against the counts and worst values computed here."""
    for lang, report in [("csharp", "csharp"), ("python", "python")]:
        rows = section5(RESULTS / report / "RESULTS.md")
        seen = set()
        for sp in [s for s in all_specs if s.lang == lang]:
            key = (sp.t, sp.model, f"`{sp.ref}`" if lang == "csharp" else sp.ref)
            cells = rows.get(key)
            if cells is None:
                chk.fail(f"{lang} RESULTS.md section 5 has no row {key}")
                continue
            seen.add(key)
            chk.rows += 1
            for i, size in enumerate(JUDGED):
                w2, w3, wst = cells[3 * i : 3 * i + 3]
                if sp.both:
                    want = [counts_text(tally(sp, size, "3"))]
                    got = [w2 if lang == "csharp" else w3]
                else:
                    want = [counts_text(tally(sp, size, "2")), counts_text(tally(sp, size, "3"))]
                    got = [w2, w3]
                w = worst(sp, size)
                if w is not None and w.q is not None and w.value is not None:
                    want.append(f"{w.q:.2f} ({w.fv(w.value)})")
                    got.append(wst)
                if got != want:
                    chk.fail(f"{lang} RESULTS.md section 5 {key} {size}: report {got} != here {want}")
        if set(rows) - seen:
            chk.fail(f"{lang} RESULTS.md section 5 rows not computed here: {sorted(set(rows) - seen)}")


# -- M7 / T7 -----------------------------------------------------------------------------------------------------


def m7(recs: Records, hr: str, size: str, ratio: int, chars: int, metric: str, changes: int | None) -> list[float]:
    return recs.get("shared", (hr, size, ratio, chars), "M7", "git", "none", metric, changes=changes)


def t7_parts(recs: Records, hr: str, size: str, ratio: int, chars: int, changes: int) -> tuple[float, float] | None:
    """(status median, add median + commit median) at a number of changes (RM 14 T7 at 100)."""
    st = m7(recs, hr, size, ratio, chars, "status", changes)
    ad = m7(recs, hr, size, ratio, chars, "add", changes)
    co = m7(recs, hr, size, ratio, chars, "commit", changes)
    if not (st and ad and co):
        return None
    return statistics.median(st), statistics.median(ad) + statistics.median(co)


def check_t7(recs: Records, chk: SelfCheck) -> None:
    text = (RESULTS / "shared" / "RESULTS.md").read_text(encoding="utf-8")
    body = text.split("## 5. T7 verdict", 1)[1].split("\n## ", 1)[0]
    seen = 0
    for line in body.splitlines():
        c = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(c) != 11 or c[0] not in HOST_RUNS:
            continue
        hr, size, ratio, chars = c[0], c[1], int(c[2]), int(c[3])
        p = t7_parts(recs, hr, size, ratio, chars, 100)
        lim = SH.T7_LIMITS[size]
        want = [SH.ms(p[0]), SH.ms(p[1])] if p else ["?", "?"]
        verdict = "pass" if p and p[0] <= lim[0] and p[1] <= lim[1] else "fail"
        got = [c[4], c[7]]
        seen += 1
        chk.rows += 1
        if got != want or c[10] != f"**{verdict}**":
            chk.fail(
                f"shared RESULTS.md T7 {hr} {size} r{ratio} c{chars}: report {got} {c[10]} != here {want} {verdict}"
            )
    if seen != len(HOST_RUNS) * len(M7_CONFIGS) * len(RATIOS):
        chk.fail(f"shared RESULTS.md T7 table has {seen} rows")


# -- section 2: sources and completeness -------------------------------------------------------------------------


def git_short(path: str) -> str:
    """Last commit of a generator file (read-only ``git log``).

    The hash length is fixed (``--abbrev=7``): git's automatic abbreviation grows with the object count of the
    repository, which would make the output depend on unrelated refs (for example ``archive/spike-perf-raw``).
    """
    out = subprocess.run(
        ["git", "log", "-1", "--abbrev=7", "--format=%h %cs", "--", path],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return out.stdout.strip() or "uncommitted"


def gen_sources(recs: Records, chk: SelfCheck) -> list[str]:
    comp = COMPLETENESS.read_text(encoding="utf-8")
    parts = re.split(r"^## ", comp, flags=re.MULTILINE)
    out = [
        (
            f"Tag of the raw results: `{TAG}` (created and pushed in Task 120.140, REQ-008; the tag names the commit "
            "that holds every record listed in section 9)."
        ),
        "",
        (
            "Completeness check (Task 110.100, REQ-001): `.specmgr/feat/feat-4-spike-cmp/check_completeness.py`, "
            "committed output `completeness.md`. Its tables follow (headings shifted down by two levels)."
        ),
        "",
    ]
    for p in parts[1:]:
        title, _, rest = p.partition("\n")
        num, _, name = title.partition(". ")
        out += [f"#### 2.{num} {name}", ""] + [x for x in rest.strip("\n").splitlines()] + [""]
    out += [
        (
            "Gap table (RM 13): no gap. Every expected cell of the five host runs is complete, and no record in M1 to "
            "M7 is `stopped`, `skipped` or `failed`, so no rerun was needed (Task 110.110)."
        ),
        "",
    ]
    out += table(
        ["Host run", "Language", "Measurement", "Cell", "Status", "Reason", "Closed by rerun / explained"],
        [["-", "-", "-", "none", "-", "-", "-"]],
        7,
    )
    out += ["", "Report generators imported by this comparison (last commit of the file):", ""]
    gens = [
        ("csharp", "spike/perf/dotnet/results_report.py"),
        ("python", "spike/perf/python/make_results.py"),
        ("shared", "spike/perf/scripts/make_results.py"),
    ]
    out += table(["Report", "Generator", "Last commit"], [[a, f"`{b}`", git_short(b)] for a, b in gens], 3)
    out += [
        "",
        (
            "This comparison: `.specmgr/feat/feat-4-spike-cmp/make_comparison.py` with the prose "
            "`comparison-prose.md`; the completeness check: `check_completeness.py` (both in the folder of FEAT "
            "feat-4-spike-cmp, at the commit of the tag)."
        ),
    ]
    out += [
        "",
        (
            f"Self-check of this generator: {chk.cells} verdict cells equal the verdict engines of the two language "
            f"generators, and {chk.rows} summary rows (section 5 of the C# and Python RESULTS reports, the T7 table of "
            "the shared report) equal the counts, worst values and T7 values computed here."
        ),
        "",
    ]
    return out


# -- section 3: verdicts -----------------------------------------------------------------------------------------

GROUPS = [  # (threshold, model, title, C# RESULTS section, Python RESULTS section)
    ("T1", "(a)", "T1 (a) objects only: M1 `t1` cold (s)", "4.1", "4.1"),
    ("T1", "(b)", "T1 (b) hybrid: M1 `t1` cold + M6 `build` (s, approximation)", "4.2", "4.2, 4.3"),
    ("T1", "(c)", "T1 (c) SQLite only: M6d `t1` cold (s)", "4.1", "4.1"),
    ("T1", "cache options", "T1 cache options: M6c / M6c-o `t1`, cold, 10 changed shards (s)", "4.3", "4.4"),
    ("T1", "information (M1b)", "T1 including validation (information): M1b `t1` warm (s)", "4.4", "4.5 to 4.7"),
    ("T2", "(a)", "T2 (a) objects only: M2 `rss` (`py cpython-pp`: PSS peak) (GiB)", "4.5", "4.8"),
    (
        "T2",
        "(b)",
        "T2 (b) hybrid: M2 value of (a) + M6 `rss_delta` (GiB, approximation, upper bound)",
        "4.6",
        "4.9, 4.10",
    ),
    ("T2", "(c)", "T2 (c) SQLite only: M6d `rss` warm (GiB)", "4.5", "4.8"),
    ("T3", "(a)", "T3 (a) objects only: max over `kind` of M3 `write_p99`, no fsync (ms)", "4.7", "4.11"),
    (
        "T3",
        "(b)",
        "T3 (b) hybrid: max over `kind` of M3 `write_p99` + M6w `row_update_p99` (ms, approximation)",
        "4.7",
        "4.11",
    ),
    ("T3", "(c)", "T3 (c) SQLite only: max over `kind` of M6w `total_p99` (ms)", "4.7", "4.11"),
    ("T4", "(a)", "T4 (a) objects only: M5 neighbours `query_p99` (ms)", "4.8", "4.12"),
    ("T4", "(b)", "T4 (b) hybrid: the faster of M5 and M6 neighbours (ms, approximation)", "4.8", "4.12"),
    ("T4", "(c)", "T4 (c) SQLite only: M6 neighbours `query_p99` (ms)", "4.8", "4.12"),
    ("T5", "(a)", "T5 (a) objects only: M5 hop2 `query_p99` (ms)", "4.9", "4.13"),
    ("T5", "(b)", "T5 (b) hybrid: the faster of M5 and M6 hop2 (ms, approximation)", "4.9", "4.13"),
    ("T5", "(c)", "T5 (c) SQLite only: M6 hop2 `query_p99` (ms)", "4.9", "4.13"),
    ("T6", "all", "T6 change check before a read: M4 part (s) `stat_sweep_p99` (ms; all D2 models)", "4.10", "4.14"),
]


def gen_overview(all_specs: list[Spec]) -> list[str]:
    out = [
        "Per threshold and D2 model, one row per variant or composite (C# first, then Python). Each cell: pass / fail "
        "count over the three ratios, then the worst value / limit of the cell group in brackets; `~n` = n of the "
        "judged cells are borderline (section 3.2). `n/a` = not in RM 13 (`py cpython-st-slots`: ratio 5, width 3 "
        "only). T4 and T5 have one column per size and host run, because width 3 stands for both widths. Limits: "
        + "; ".join(
            f"{t} s1m {PY.LIMITS[t]['s1m']:g}, s12m {PY.LIMITS[t]['s12m']:g} {u}" for t, u in LIMIT_UNITS.items()
        )
        + "; T7 in section 3.3.",
        "",
    ]
    for t, model, title, _, _ in GROUPS:
        group = [sp for sp in all_specs if sp.t == t and sp.model == model]
        for size in JUDGED:
            out += [f"#### {title}, {size}", ""]
            header = ["Variant"]
            widths = ["3"] if group[0].both else ["2", "3"]
            for hr in HOST_RUNS:
                header += [f"`{hr}` w{w}" if not group[0].both else f"`{hr}`" for w in widths]
            rows = []
            for sp in group:
                cells = [sp.name]
                for hr in HOST_RUNS:
                    for w in widths:
                        vs = [Verdict(sp, (hr, size, r, int(w))) for r in RATIOS]
                        vs = [v for v in vs if v.applies]
                        if not vs:
                            cells.append("n/a")
                            continue
                        c = Counter(v.word for v in vs)
                        qs = [v.q for v in vs if v.q is not None]
                        b = sum(v.border for v in vs)
                        cell = f"{c['pass']}/{c['fail']}" + (f" ({max(qs):.2f})" if qs else "")
                        other = sum(n for k, n in c.items() if k not in ("pass", "fail"))
                        cells.append(cell + (f" ~{b}" if b else "") + (f" +{other} other" if other else ""))
                rows.append(cells)
            out += table(header, rows) + [""]
    return out


def gen_detail(all_specs: list[Spec]) -> list[str]:
    out = [
        (
            "One table per threshold, D2 model and host run. Rows: size × ratio × width (T4, T5: width 3, standing "
            "for both widths). Columns: all variants of both languages. Each cell: `verdict value (margin = limit "
            "minus value; value / limit)`, formatted as in the RESULTS report of its language (units as in the "
            "title). A leading `~` marks a borderline cell: its run minimum or maximum lies on the other side of the "
            "limit from its median (for sums, maxima and minima of parts: the same operation over the run minima, and "
            "over the run maxima); the verdict stays that of the median (owner decision of 2026-12-20, context only). "
            "Hybrid (b) values are sums of separately measured parts and are an approximation (RM 14). Run minimum "
            "and maximum of each part: the measurement tables of the RESULTS TXTs (sections named per table)."
        ),
        "",
    ]
    for t, model, title, cs_sec, py_sec in GROUPS:
        group = [sp for sp in all_specs if sp.t == t and sp.model == model]
        keys = list(dict.fromkeys(sp.group for sp in group))
        for hr in HOST_RUNS:
            for key in keys:
                cols = [sp for sp in group if sp.group == key]
                suffix = f", `{key}`" if key in SQL else (f", {key}" if key else "")
                out += [f"#### {title}{suffix}: `{hr}`", "", f"C# RESULTS {cs_sec}, Python RESULTS {py_sec}.", ""]
                rows = []
                for size in JUDGED:
                    for r in RATIOS:
                        for w in [3] if cols[0].both else WIDTHS:
                            row = (hr, size, r, w)
                            rows.append(
                                [size, str(r), "3 (both)" if cols[0].both else str(w)]
                                + [Verdict(sp, row).text() for sp in cols]
                            )
                out += table(["Size", "Ratio", "Width"] + [sp.name for sp in cols], rows, 3) + [""]
    return out


def gen_t7(recs: Records) -> list[str]:
    out = [
        (
            "T7 (RM 14): M7 `status` with 100 changes (limit 2 s at s1m, 5 s at s12m) and `add` + `commit` with 100 "
            "changes (sum of medians; 10 s at s1m, 30 s at s12m); both parts must pass. Each part: value ms (margin "
            "ms; value / limit), `~` = borderline as in section 3.2. Shared RESULTS 5 holds the same verdicts."
        ),
        "",
    ]
    rows = []
    for hr in HOST_RUNS:
        for size, chars in M7_CONFIGS:
            for r in RATIOS:
                cells = [hr, size, str(r), str(chars)]
                words = []
                for i, metrics in enumerate([["status"], ["add", "commit"]]):
                    lim = SH.T7_LIMITS[size][i]
                    runs = [m7(recs, hr, size, r, chars, m, 100) for m in metrics]
                    med = sum(statistics.median(x) for x in runs)
                    lo, hi = sum(min(x) for x in runs), sum(max(x) for x in runs)
                    word = "pass" if med <= lim else "fail"
                    border = hi > lim if word == "pass" else lo <= lim
                    words.append(word)
                    cells.append(f"{'~' if border else ''}{word} {SH.ms(med)} ({SH.ms(lim - med)}; {med / lim:.3f})")
                cells.append("pass" if all(w == "pass" for w in words) else "fail")
                rows.append(cells)
    out += table(["Host run", "Size", "Ratio", "Width", "`status`", "`add` + `commit`", "T7"], rows, 4) + [""]
    return out


# -- section 4: measurements -------------------------------------------------------------------------------------


class Col:
    """A measurement column: one language, variant, library, metric and series value."""

    def __init__(self, head: str, lang: str, meas: str, var: str, lib: str, metric: str, unit: str, **kw: Any):
        self.head, self.lang, self.meas, self.var, self.lib, self.metric, self.unit = (
            head,
            lang,
            meas,
            var,
            lib,
            metric,
            unit,
        )
        self.field = kw.pop("field", None)
        self.only = kw.pop("only", None)  # applicability: Row -> bool (RM 13 restrictions)
        self.series = kw


def slots_only(row: Row) -> bool:
    return row[1] in JUDGED and row[2] == 5 and row[3] == 3


class MTable:
    def __init__(self, title: str, cols: list[Col], sizes: list[str], widths: list[int], src: str, note: str = ""):
        self.title, self.cols, self.sizes, self.widths, self.src, self.note = title, cols, sizes, widths, src, note


def render_mtable(recs: Records, mt: MTable, hr: str, missing: list[str]) -> list[str]:
    rows = []
    for s in mt.sizes:
        for r in RATIOS:
            for w in mt.widths:
                row = (hr, s, r, w)
                cells = [s, str(r), str(w)]
                for c in mt.cols:
                    if c.only is not None and not c.only(row):
                        cells.append("-")
                        continue
                    kw = dict(c.series)
                    if c.field:
                        kw["field"] = c.field
                    xs = recs.get(c.lang, row, c.meas, c.var, c.lib, c.metric, **kw)
                    if not xs:
                        missing.append(f"{hr} {row} {c.lang} {c.meas} {c.var} {c.lib} {c.metric} {c.series}")
                        cells.append("n/m")
                        continue
                    cells.append(fmt(c.lang, c.unit, statistics.median(xs)))
                rows.append(cells)
    return table(["Size", "Ratio", "Width"] + [c.head for c in mt.cols], rows, 3)


def mtables() -> list[tuple[str, list[MTable]]]:
    """Every measurement table (RM 13 cells), grouped by measurement; columns split at 12 by series."""
    big, allsz = JUDGED, SIZES

    def load_cols(meas: str, metric: str, unit: str, **kw: Any) -> list[Col]:
        cols = [Col(vname("csharp", v), "csharp", meas, v, "none", metric, unit, **kw) for v in CS_LOAD]
        cols += [
            Col(
                vname("python", v),
                "python",
                meas,
                v,
                "none",
                metric,
                unit,
                only=slots_only if v == "cpython-st-slots" else None,
                **kw,
            )
            for v in PY_LOAD
        ]
        return cols

    def m1b_cols(metric: str, par: bool) -> list[Col]:
        csv = ["par", "par-sgc"] if par else ["st"]
        pyv = ["cpython-pp", "cpython-ft-tp"] if par else ["cpython-st", "cpython-ft-st"]
        cols = [
            Col(vname("csharp", v, lib), "csharp", "M1b", v, lib, metric, "s", cache="warm")
            for lib in CS_LIBS
            for v in csv
        ]
        cols += [
            Col(vname("python", v, lib), "python", "M1b", v, lib, metric, "s", cache="warm")
            for lib in PY_LIBS
            for v in pyv
        ]
        return cols

    st3 = [("csharp", "st"), ("python", "cpython-st"), ("python", "cpython-ft-st")]
    out: list[tuple[str, list[MTable]]] = []
    out.append(
        (
            "M1 load",
            [
                MTable(
                    "M1 `t1` (s), cache cold",
                    load_cols("M1", "t1", "s", cache="cold"),
                    allsz,
                    WIDTHS,
                    "C# RESULTS 3.1, Python RESULTS 3.1",
                ),
                MTable(
                    "M1 `t1` (s), cache warm",
                    load_cols("M1", "t1", "s", cache="warm"),
                    allsz,
                    WIDTHS,
                    "C# RESULTS 3.1, Python RESULTS 3.2",
                ),
                MTable(
                    "M1 `parse_phase` (s), cache warm",
                    load_cols("M1", "parse_phase", "s", cache="warm"),
                    big,
                    WIDTHS,
                    "C# RESULTS 3.2, Python RESULTS 3.3",
                ),
                MTable(
                    "M1 `index_phase` (s), cache warm",
                    load_cols("M1", "index_phase", "s", cache="warm"),
                    big,
                    WIDTHS,
                    "C# RESULTS 3.2, Python RESULTS 3.3",
                ),
                MTable(
                    "M1 `load_phase` (s), cache cold",
                    load_cols("M1", "load_phase", "s", cache="cold"),
                    big,
                    WIDTHS,
                    "records only",
                ),
                MTable(
                    "M1 `load_phase` (s), cache warm",
                    load_cols("M1", "load_phase", "s", cache="warm"),
                    big,
                    WIDTHS,
                    "records only",
                ),
                MTable(
                    "M1 `entities` and `py cpython-pp` `worker_parse_sum` (s), cache warm",
                    [
                        Col("`entities` (`cs st`)", "csharp", "M1", "st", "none", "entities", "count", cache="warm"),
                        Col(
                            "`py cpython-pp` `worker_parse_sum` cold",
                            "python",
                            "M1",
                            "cpython-pp",
                            "none",
                            "worker_parse_sum",
                            "s",
                            cache="cold",
                        ),
                        Col(
                            "`py cpython-pp` `worker_parse_sum` warm",
                            "python",
                            "M1",
                            "cpython-pp",
                            "none",
                            "worker_parse_sum",
                            "s",
                            cache="warm",
                        ),
                    ],
                    allsz,
                    WIDTHS,
                    "Python RESULTS 3.3",
                    "`entities` is the same in every M1 and M1b job of a dataset (checked by this generator).",
                ),
            ],
        )
    )
    out.append(
        (
            "M2 memory after load",
            [
                MTable(
                    "M2 `rss` (GiB), cache warm",
                    load_cols("M2", "rss", "GiB", cache="warm"),
                    allsz,
                    WIDTHS,
                    "C# RESULTS 3.3, Python RESULTS 3.4",
                ),
                MTable(
                    "M2 C# `managed_heap` (GiB), Python `post_load_gc` (s) and `py cpython-pp` PSS peak (GiB)",
                    [
                        Col(vname("csharp", v), "csharp", "M2", v, "none", "managed_heap", "GiB", cache="warm")
                        for v in CS_LOAD
                    ]
                    + [
                        Col(
                            vname("python", v),
                            "python",
                            "M2",
                            v,
                            "none",
                            "post_load_gc",
                            "s",
                            cache="warm",
                            only=slots_only if v == "cpython-st-slots" else None,
                        )
                        for v in PY_LOAD
                    ]
                    + [
                        Col(
                            "`py cpython-pp` PSS peak",
                            "python",
                            "M2",
                            "cpython-pp",
                            "none",
                            "rss",
                            "GiB",
                            cache="warm",
                            field="peak_pss_bytes",
                        )
                    ],
                    allsz,
                    WIDTHS,
                    "C# RESULTS 3.3, Python RESULTS 3.4, 3.5",
                ),
            ],
        )
    )
    out.append(
        (
            "M1b load with schema validation",
            [
                MTable(
                    "M1b `t1` (s), cache warm, single-threaded variants",
                    m1b_cols("t1", False),
                    allsz,
                    WIDTHS,
                    "C# RESULTS 3.4, Python RESULTS 3.7 to 3.9",
                ),
                MTable(
                    "M1b `t1` (s), cache warm, parallel variants",
                    m1b_cols("t1", True),
                    allsz,
                    WIDTHS,
                    "C# RESULTS 3.4, Python RESULTS 3.7 to 3.9",
                ),
                MTable(
                    "M1b `validate_sum` (s), single-threaded variants",
                    m1b_cols("validate_sum", False),
                    big,
                    WIDTHS,
                    "C# RESULTS 3.5, Python RESULTS 3.10 (s12m)",
                ),
                MTable(
                    "M1b `validate_sum` (s), parallel variants (busy time of all workers)",
                    m1b_cols("validate_sum", True),
                    big,
                    WIDTHS,
                    "C# RESULTS 3.5, Python RESULTS 3.10 (s12m)",
                ),
                MTable(
                    "M1b `schema_prepare` (s), single-threaded variants",
                    m1b_cols("schema_prepare", False),
                    big,
                    WIDTHS,
                    "C# RESULTS 3.5, Python RESULTS 3.10 (s12m)",
                ),
                MTable(
                    "M1b `schema_prepare` (s), parallel variants",
                    m1b_cols("schema_prepare", True),
                    big,
                    WIDTHS,
                    "Python RESULTS 3.10 (s12m); C# records only",
                ),
                MTable(
                    "M1b `load_phase` (s), single-threaded variants",
                    m1b_cols("load_phase", False),
                    big,
                    WIDTHS,
                    "records only",
                ),
                MTable(
                    "M1b `load_phase` (s), parallel variants",
                    m1b_cols("load_phase", True),
                    big,
                    WIDTHS,
                    "records only",
                    "`entities_validated` equals `entities` in every M1b job (checked by this generator).",
                ),
            ],
        )
    )
    m3 = []
    for fs in [False, True]:
        cols = [
            Col(f"{vname(lang, v)} {k} {p}", lang, "M3", v, "none", f"write_{p}", "ms", fsync=fs, kind=k)
            for lang, v in st3
            for k in KINDS
            for p in ["p50", "p99"]
        ]
        m3.append(
            MTable(
                f"M3 `write_p50` / `write_p99` (ms), {'with' if fs else 'without'} fsync",
                cols,
                big,
                WIDTHS,
                "C# RESULTS 3.6, Python RESULTS 3.11, 3.12",
                "p50 is context only; T3 is judged on p99 without fsync (RM 14)." if not fs else "",
            )
        )
    out.append(("M3 single write", m3))
    out.append(
        (
            "M4 change detection",
            [
                MTable(
                    "M4 part (s): `stat_sweep` and `hash_one` p50 / p99 (ms), `shard_files`",
                    [
                        Col(f"{vname(lang, v)} {m}", lang, "M4", v, "none", m, "ms")
                        for lang, v in [("csharp", "st"), ("python", "cpython-st")]
                        for m in ["stat_sweep_p50", "stat_sweep_p99", "hash_one_p50", "hash_one_p99"]
                    ]
                    + [Col("`shard_files`", "csharp", "M4", "st", "none", "shard_files", "count")],
                    big,
                    WIDTHS,
                    "C# RESULTS 3.7, Python RESULTS 3.13",
                ),
                MTable(
                    "M4 part (h): `hash_sweep` (ms), cache cold and warm, and `hash_bytes` (MiB)",
                    [
                        Col(f"{vname(lang, v)} {c}", lang, "M4", v, "none", "hash_sweep", "ms", cache=c)
                        for lang, v in [("csharp", "par"), ("python", "cpython-pp"), ("python", "cpython-ft-tp")]
                        for c in ["cold", "warm"]
                    ]
                    + [Col("`hash_bytes`", "csharp", "M4", "par", "none", "hash_bytes", "MiB", cache="warm")],
                    big,
                    WIDTHS,
                    "C# RESULTS 3.7, Python RESULTS 3.13",
                ),
            ],
        )
    )
    out.append(
        (
            "M4b reload one shard",
            [
                MTable(
                    "M4b `reload_p50` / `reload_p99` (ms)",
                    [
                        Col(f"{vname(lang, v)} {p}", lang, "M4b", v, "none", f"reload_{p}", "ms")
                        for lang, v in st3
                        for p in ["p50", "p99"]
                    ],
                    allsz,
                    WIDTHS,
                    "C# RESULTS 3.8, Python RESULTS 3.14",
                ),
            ],
        )
    )
    out.append(
        (
            "M4c watcher latency",
            [
                MTable(
                    "M4c `notify` and `notify_reload` p50 / p99 (ms)",
                    [
                        Col(
                            f"{vname(lang, 'st' if lang == 'csharp' else 'cpython-st', lib)} {m}",
                            lang,
                            "M4c",
                            "st" if lang == "csharp" else "cpython-st",
                            lib,
                            m,
                            "ms",
                        )
                        for lang, lib in [("csharp", "fsw"), ("python", "watchdog"), ("python", "inotify-simple")]
                        for m in ["notify_p50", "notify_p99", "notify_reload_p50", "notify_reload_p99"]
                    ],
                    big,
                    WIDTHS,
                    "C# RESULTS 3.8, Python RESULTS 3.15",
                ),
            ],
        )
    )
    m5 = [
        MTable(
            f"M5 `{q}` `query_p50` / `query_p99` (ms), width 3",
            [
                Col(f"{vname(lang, v)} {p}", lang, "M5", v, "none", f"query_{p}", "ms", query=q)
                for lang, v in st3
                for p in ["p50", "p99"]
            ],
            allsz,
            [3],
            "C# RESULTS 3.9, Python RESULTS 3.16",
        )
        for q in QUERIES
    ]
    m5.append(
        MTable(
            "M5 `visited_sum` (count), width 3",
            [
                Col(f"{vname(lang, v)} {q}", lang, "M5", v, "none", "visited_sum", "count", query=q)
                for lang, v in st3
                for q in QUERIES
            ],
            allsz,
            [3],
            "records only",
        )
    )
    out.append(("M5 traversal in memory", m5))
    sq4 = [(lang, q) for lang in ["csharp", "python"] for q in SQL]
    m6 = [
        MTable(
            "M6 `build` (s), `rss_delta` (MiB) and `file_size` (MiB), width 3",
            [Col(f"{vname(lang, q)} build", lang, "M6", q, "none", "build", "s") for lang, q in sq4]
            + [Col(f"{vname(lang, q)} `rss_delta`", lang, "M6", q, "none", "rss_delta", "MiB") for lang, q in sq4]
            + [
                Col(f"{vname(lang, 'sqlite-file')} `file_size`", lang, "M6", "sqlite-file", "none", "file_size", "MiB")
                for lang in ["csharp", "python"]
            ],
            allsz,
            [3],
            "C# RESULTS 3.10, Python RESULTS 3.17",
        )
    ]
    m6 += [
        MTable(
            f"M6 `{q}` `query_p50` / `query_p99` (ms), width 3",
            [
                Col(f"{vname(lang, v)} {p}", lang, "M6", v, "none", f"query_{p}", "ms", query=q)
                for lang, v in sq4
                for p in ["p50", "p99"]
            ],
            allsz,
            [3],
            "C# RESULTS 3.11 (p99), Python RESULTS 3.18",
        )
        for q in QUERIES
    ]
    m6.append(
        MTable(
            "M6 `visited_sum` (count), width 3",
            [
                Col(f"{vname(lang, v)} {q}", lang, "M6", v, "none", "visited_sum", "count", query=q)
                for lang, v in sq4
                for q in QUERIES
            ],
            allsz,
            [3],
            "records only",
        )
    )
    out.append(("M6 SQLite built from the store", m6))
    out.append(
        (
            "M6d SQLite-only model",
            [
                MTable(
                    "M6d `t1` (s), cache cold and warm",
                    [
                        Col(f"{vname(lang, q)} {c}", lang, "M6d", q, "none", "t1", "s", cache=c)
                        for lang, q in sq4
                        for c in ["cold", "warm"]
                    ],
                    allsz,
                    WIDTHS,
                    "C# RESULTS 3.12, Python RESULTS 3.19",
                ),
                MTable(
                    "M6d `rss` (GiB, warm) and `file_size` (MiB, warm)",
                    [
                        Col(f"{vname(lang, q)} `rss`", lang, "M6d", q, "none", "rss", "GiB", cache="warm")
                        for lang, q in sq4
                    ]
                    + [
                        Col(
                            f"{vname(lang, 'sqlite-file')} `file_size`",
                            lang,
                            "M6d",
                            "sqlite-file",
                            "none",
                            "file_size",
                            "MiB",
                            cache="warm",
                        )
                        for lang in ["csharp", "python"]
                    ],
                    allsz,
                    WIDTHS,
                    "C# RESULTS 3.12, Python RESULTS 3.19",
                ),
                MTable(
                    "M6d `load_phase` (s), cache cold and warm",
                    [
                        Col(f"{vname(lang, q)} {c}", lang, "M6d", q, "none", "load_phase", "s", cache=c)
                        for lang, q in sq4
                        for c in ["cold", "warm"]
                    ],
                    allsz,
                    WIDTHS,
                    "records only",
                ),
            ],
        )
    )
    m6w = []
    for k in KINDS:
        for q in SQL:
            m6w.append(
                MTable(
                    f"M6w p99 per step (ms), `kind` {k}, `{q}`",
                    [
                        Col(f"{vname(lang, q)} `{st}`", lang, "M6w", q, "none", f"{st}_p99", "ms", kind=k)
                        for lang in ["csharp", "python"]
                        for st in ["row_update", "shard_read", "shard_write", "total"]
                    ],
                    allsz,
                    WIDTHS,
                    "C# RESULTS 3.13 (`row_update`, `total`), Python RESULTS 3.20, 3.21",
                )
            )
    out.append(("M6w SQLite write path", m6w))
    for meas, what, cs_s, py_s, phases in [
        ("M6c", "reopen a SQLite cache", "3.14", "3.22", ["open", "stat_sweep", "apply"]),
        ("M6c-o", "objects from a SQLite cache", "3.15", "3.23", ["read_rows", "stat_sweep", "apply"]),
    ]:
        out.append(
            (
                f"{meas} {what}",
                [
                    MTable(
                        f"{meas} `t1` (s), `sqlite-file`, per cache and changed shards (warm values: issue #11, "
                        "suspect)",
                        [
                            Col(
                                f"`{PFX[lang]}` {c} {n}",
                                lang,
                                meas,
                                "sqlite-file",
                                "none",
                                "t1",
                                "s",
                                cache=c,
                                changes=n,
                            )
                            for lang in ["csharp", "python"]
                            for c in ["cold", "warm"]
                            for n in CHANGES
                        ],
                        allsz,
                        WIDTHS,
                        f"C# RESULTS {cs_s}, Python RESULTS {py_s}",
                    ),
                    MTable(
                        f"{meas} phases (s) and `changed_shards`, cache cold, 10 changed shards",
                        [
                            Col(
                                f"`{PFX[lang]}` `{ph}`",
                                lang,
                                meas,
                                "sqlite-file",
                                "none",
                                ph,
                                "s",
                                cache="cold",
                                changes=10,
                            )
                            for lang in ["csharp", "python"]
                            for ph in phases
                        ]
                        + [
                            Col(
                                f"`{PFX[lang]}` `changed_shards`",
                                lang,
                                meas,
                                "sqlite-file",
                                "none",
                                "changed_shards",
                                "count",
                                cache="cold",
                                changes=10,
                            )
                            for lang in ["csharp", "python"]
                        ],
                        big,
                        WIDTHS,
                        "C# RESULTS 3.16, Python RESULTS 3.24 (s12m)",
                        "`changed_shards` equals the number of changes in every job (checked by the benchmarks; RM "
                        "12.2).",
                    ),
                ],
            )
        )
    return out


def m7_tables(recs: Records, missing: list[str]) -> list[str]:
    out = []
    for hr in HOST_RUNS:
        out += [
            f"#### M7 change steps: `{hr}`",
            "",
            (
                "`status`, `add`, `commit` (ms) and `git_bytes_delta` (MB = 10^6 bytes) per number of changes. Shared "
                "RESULTS 4.2."
            ),
            "",
        ]
        rows = []
        for size, chars in M7_CONFIGS:
            for r in RATIOS:
                cells = [size, str(r), str(chars)]
                for m in ["status", "add", "commit", "git_bytes_delta"]:
                    for n in M7_CHANGES:
                        xs = m7(recs, hr, size, r, chars, m, n)
                        if not xs:
                            missing.append(f"M7 {hr} {size} {r} {chars} {m} {n}")
                        cells.append(
                            fmt("shared", "MB" if m == "git_bytes_delta" else "ms", statistics.median(xs))
                            if xs
                            else "n/m"
                        )
                rows.append(cells)
        head = [
            f"{m} {SH.group(n)}" for m in ["`status`", "`add`", "`commit`", "`git_bytes_delta`"] for n in M7_CHANGES
        ]
        out += table(["Size", "Ratio", "Width"] + head, rows, 3) + [""]
    out += [
        "#### M7 initial steps and `gc`",
        "",
        (
            "Initial `add`, `commit` and clean `status` (ms; s12m: run 1 only), `baseline_bytes` (MB), `gc` (ms) and "
            "`gc_bytes` (MB) after the 10 000-change commit (s1m only, RM 15). Shared RESULTS 4.1, 4.3."
        ),
        "",
    ]
    rows = []
    for hr in HOST_RUNS:
        for size, chars in M7_CONFIGS:
            for r in RATIOS:
                cells = [hr, size, str(r), str(chars)]
                for m in ["init_add", "init_commit", "status_clean", "baseline_bytes", "gc", "gc_bytes"]:
                    xs = m7(recs, hr, size, r, chars, m, None)
                    if not xs and not (size == "s12m" and m.startswith("gc")):
                        missing.append(f"M7 {hr} {size} {r} {chars} {m}")
                    unit = "MB" if m.endswith("bytes") else "ms"
                    cells.append(fmt("shared", unit, statistics.median(xs)) if xs else "-")
                rows.append(cells)
    out += table(
        [
            "Host run",
            "Size",
            "Ratio",
            "Width",
            "`init_add`",
            "`init_commit`",
            "`status_clean`",
            "`baseline_bytes`",
            "`gc`",
            "`gc_bytes`",
        ],
        rows,
        4,
    ) + [""]
    return out


def gen_measurements(recs: Records, missing: list[str]) -> list[str]:
    out = [
        (
            "Every RM 13 cell, per measurement and host run. Rows: size × ratio × width; columns: all variants and "
            "libraries of both languages side by side (`cs` = C#, `py` = Python; extra and conditional runs "
            "labelled). Each cell is the median over the runs (5 runs, 3 at s12m), formatted as in the RESULTS "
            "report of its language; minimum and maximum are in the RESULTS section named per table "
            '("records only": no RESULTS '
            "section shows the metric). `-` = not in RM 13 for that column. s = seconds, ms = milliseconds, GiB = "
            "2^30 bytes, MiB = 2^20 bytes, MB = 10^6 bytes. Latency quantities also have `_p95` and `_count` records, "
            "which are not shown."
        ),
        "",
    ]
    for n, (name, tables) in enumerate(mtables(), 1):
        out += [f"### 4.{n} {name}", ""]
        for mt in tables:
            for hr in HOST_RUNS:
                out += [
                    f"#### {mt.title}: `{hr}`",
                    "",
                    f"Min / max: {mt.src}." + (f" {mt.note}" if mt.note else ""),
                    "",
                ]
                out += render_mtable(recs, mt, hr, missing) + [""]
    out += [f"### 4.{len(mtables()) + 1} M7 git", ""] + m7_tables(recs, missing)
    return out


def check_invariants(recs: Records, chk: SelfCheck) -> None:
    """`entities` equal over all M1 jobs of a dataset; `entities_validated` equal to it."""
    ent: dict[tuple[str, int, int], set[float]] = defaultdict(set)
    for key, rs in recs.vals.items():
        size, ratio, chars, metric = key[5:9]
        if metric in ("entities", "entities_validated"):
            ent[(size, ratio, chars)].update(float(r["value"]) for r in rs)
    for k, v in sorted(ent.items()):
        if len(v) != 1:
            chk.fail(f"entities differ for {k}: {sorted(v)}")


# -- section 5: cross-cutting ------------------------------------------------------------------------------------


def scaling_rows() -> list[tuple[str, str, str, str, str, str, dict[str, Any]]]:
    """(label, lang, meas, var, lib, metric, series) for the scaling and worker-count factor tables."""
    rows = []
    for v in CS_LOAD:
        rows.append((f"M1 {vname('csharp', v)} `t1` cold", "csharp", "M1", v, "none", "t1", {"cache": "cold"}))
    for v in PY_LOAD:
        rows.append((f"M1 {vname('python', v)} `t1` cold", "python", "M1", v, "none", "t1", {"cache": "cold"}))
    for v in CS_LOAD:
        rows.append((f"M1 {vname('csharp', v)} `t1` warm", "csharp", "M1", v, "none", "t1", {"cache": "warm"}))
    for v in PY_LOAD:
        rows.append((f"M1 {vname('python', v)} `t1` warm", "python", "M1", v, "none", "t1", {"cache": "warm"}))
    for v in CS_LOAD:
        rows.append((f"M2 {vname('csharp', v)} `rss`", "csharp", "M2", v, "none", "rss", {"cache": "warm"}))
    for v in PY_LOAD:
        rows.append((f"M2 {vname('python', v)} `rss`", "python", "M2", v, "none", "rss", {"cache": "warm"}))
    for lib in CS_LIBS:
        for v in CS_LOAD:
            rows.append((f"M1b {vname('csharp', v, lib)} `t1`", "csharp", "M1b", v, lib, "t1", {"cache": "warm"}))
    for lib in PY_LIBS:
        for v in PY_M1B:
            rows.append((f"M1b {vname('python', v, lib)} `t1`", "python", "M1b", v, lib, "t1", {"cache": "warm"}))
    for lang, v in [("csharp", "st"), ("python", "cpython-st"), ("python", "cpython-ft-st")]:
        rows.append(
            (
                f"M3 {vname(lang, v)} edge `write_p99` no fsync",
                lang,
                "M3",
                v,
                "none",
                "write_p99",
                {"fsync": False, "kind": "edge"},
            )
        )
    for lang, v in [("csharp", "st"), ("python", "cpython-st")]:
        rows.append((f"M4 {vname(lang, v)} `stat_sweep_p99`", lang, "M4", v, "none", "stat_sweep_p99", {}))
    for lang, v in [("csharp", "par"), ("python", "cpython-pp"), ("python", "cpython-ft-tp")]:
        rows.append((f"M4 {vname(lang, v)} `hash_sweep` warm", lang, "M4", v, "none", "hash_sweep", {"cache": "warm"}))
    for lang, v in [("csharp", "st"), ("python", "cpython-st"), ("python", "cpython-ft-st")]:
        rows.append((f"M4b {vname(lang, v)} `reload_p99`", lang, "M4b", v, "none", "reload_p99", {}))
    for lang, lib in [("csharp", "fsw"), ("python", "watchdog"), ("python", "inotify-simple")]:
        v = "st" if lang == "csharp" else "cpython-st"
        rows.append((f"M4c {vname(lang, v, lib)} `notify_reload_p99`", lang, "M4c", v, lib, "notify_reload_p99", {}))
    for q in ["neighbours", "hop2"]:
        for lang, v in [("csharp", "st"), ("python", "cpython-st"), ("python", "cpython-ft-st")]:
            rows.append((f"M5 {vname(lang, v)} {q} `query_p99`", lang, "M5", v, "none", "query_p99", {"query": q}))
    for lang in ["csharp", "python"]:
        for q in SQL:
            rows.append((f"M6 {vname(lang, q)} `build`", lang, "M6", q, "none", "build", {}))
    for lang in ["csharp", "python"]:
        for q in SQL:
            rows.append(
                (f"M6 {vname(lang, q)} hop2 `query_p99`", lang, "M6", q, "none", "query_p99", {"query": "hop2"})
            )
    for lang in ["csharp", "python"]:
        for q in SQL:
            rows.append((f"M6d {vname(lang, q)} `t1` cold", lang, "M6d", q, "none", "t1", {"cache": "cold"}))
    for lang in ["csharp", "python"]:
        for q in SQL:
            rows.append(
                (f"M6w {vname(lang, q)} node `total_p99`", lang, "M6w", q, "none", "total_p99", {"kind": "node"})
            )
    for m in ["M6c", "M6c-o"]:
        for lang in ["csharp", "python"]:
            rows.append(
                (
                    f"{m} `{PFX[lang]} sqlite-file` `t1` cold, 10 changed",
                    lang,
                    m,
                    "sqlite-file",
                    "none",
                    "t1",
                    {"cache": "cold", "changes": 10},
                )
            )
    return rows


def gen_scaling(recs: Records) -> list[str]:
    ent = {s: recs.med("csharp", ("nxt", s, 5, 3), "M1", "st", "none", "entities", cache="warm") for s in SIZES}
    pairs = [("s10k", "s100k"), ("s100k", "s1m"), ("s1m", "s12m")]
    out = [
        (
            "Factor of the cell medians between neighbouring sizes at ratio 5, width 3 (M5 and M6 run at width 3), "
            "set against the entity factor (first row, from M1 `entities`). A factor above the entity factor is "
            "super-linear. M3, M4 and M4c run at s1m and s12m only; `py cpython-st-slots` at s1m and s12m only (`-`). "
            "M7 (git): `status` and `add` + `commit` with 100 changes, s12m / s1m at width 3."
        ),
        "",
    ]
    for hr in HOST_RUNS:
        out += [f"#### Scaling: `{hr}`", ""]
        rows = [["entities (factor)"] + [fac(ent[b], ent[a]) for a, b in pairs]]
        for label, lang, meas, var, lib, metric, ser in scaling_rows():
            m = {s: recs.med(lang, (hr, s, 5, 3), meas, var, lib, metric, **ser) for s in SIZES}
            rows.append([label] + [fac(m[b], m[a]) for a, b in pairs])
        for label, metrics in [("M7 `status` 100 changes", ["status"]), ("M7 `add` + `commit` 100", ["add", "commit"])]:
            a = sum(statistics.median(m7(recs, hr, "s1m", 5, 3, x, 100)) for x in metrics)
            b = sum(statistics.median(m7(recs, hr, "s12m", 5, 3, x, 100)) for x in metrics)
            rows.append([label, "-", "-", fac(b, a)])
        out += table(["Measurement", "s100k / s10k", "s1m / s100k", "s12m / s1m"], rows) + [""]
    return out


def load_stats(recs: Records) -> dict[tuple[str, str], dict[str, Any]]:
    """`load1` before each job (params.machine_load) per language and host run."""
    per: dict[tuple[str, str], list[float]] = defaultdict(list)
    st: dict[tuple[str, str], list[float]] = defaultdict(list)
    for (lang, _), job in sorted(recs.jobs.items()):
        r = job["rec"]
        per[(lang, r["host_run"])].append(job["load1"])
        if r["params"]["threads"] == 1 and r["params"]["workers"] == 0:
            st[(lang, r["host_run"])].append(job["load1"])
    out = {}
    for k, xs in per.items():
        xs.sort()
        out[k] = {
            "jobs": len(xs),
            "median": statistics.median(xs),
            "p95": xs[int(0.95 * (len(xs) - 1))],
            "max": xs[-1],
            "st": statistics.median(st[k]) if st[k] else None,
            "nst": len(st[k]),
        }
    return out


def gen_load(recs: Records, hrs: list[str] | None = None) -> list[str]:
    ls = load_stats(recs)
    rows = []
    for hr in hrs or HOST_RUNS:
        for lang in LANGS:
            s = ls[(lang, hr)]
            lo, hi = recs.window[(lang, hr)]
            rows.append(
                [
                    hr,
                    lang,
                    str(s["jobs"]),
                    f"{s['median']:.2f}",
                    f"{s['p95']:.2f}",
                    f"{s['max']:.2f}",
                    "-" if s["st"] is None else f"{s['st']:.2f} ({s['nst']})",
                    f"{recs.span_h[(lang, hr)]:.1f}",
                    f"{lo} to {hi[:16]}",
                ]
            )
    return table(
        [
            "Host run",
            "Language",
            "Jobs",
            "`load1` median",
            "`load1` p95",
            "`load1` max",
            "`load1` median, single-threaded jobs (jobs)",
            "Batch spans h",
            "Window (UTC)",
        ],
        rows,
        2,
    )


def gen_workers(recs: Records) -> list[str]:
    out = [
        (
            "Factor `nxt-w8` / `nxt` of the cell medians at ratio 5, width 3 (same machine; `P` 8 against 24; RM 2 "
            "settings). **Limit:** `nxt` and `nxt-w8` ran at different times, partly under the owner's own load (TSK "
            "f4c94fce R6 overridden by owner decision), so a factor mixes the worker count with the background load "
            "of that time; single-threaded rows are the control: their factor shows the run-to-run and load "
            "difference that has nothing to do with the worker count. The `load1` and run-time table follows."
        ),
        "",
    ]
    rows = []
    keep = ("M1 ", "M2 ", "M1b ", "M4 ", "M5 ", "M6 ", "M6d ", "M6c")
    for label, lang, meas, var, lib, metric, ser in scaling_rows():
        if not label.startswith(keep) or "stat_sweep" in label:
            continue
        cells = [label]
        for s in SIZES:
            a = recs.med(lang, ("nxt", s, 5, 3), meas, var, lib, metric, **ser)
            b = recs.med(lang, ("nxt-w8", s, 5, 3), meas, var, lib, metric, **ser)
            cells.append(fac(b, a))
        rows.append(cells)
    for label, metrics in [("M7 `status` 100 changes", ["status"]), ("M7 `add` + `commit` 100", ["add", "commit"])]:
        cells = [label, "-", "-"]
        for s in JUDGED:
            a = sum(statistics.median(m7(recs, "nxt", s, 5, 3, x, 100)) for x in metrics)
            b = sum(statistics.median(m7(recs, "nxt-w8", s, 5, 3, x, 100)) for x in metrics)
            cells.append(fac(b, a))
        rows.append(cells)
    out += table(["Measurement", "s10k", "s100k", "s1m", "s12m"], rows) + [""]
    out += [
        (
            "`load1` before the jobs (`params.machine_load`; a parallel job raises the `load1` of the jobs after it) "
            "and the sum of the batch spans (batch start to last record), per language:"
        ),
        "",
    ]
    out += gen_load(recs, ["nxt", "nxt-w8"]) + [""]
    return out


def gen_d4(recs: Records) -> list[str]:
    out = [
        (
            'Combined latency of a read guarded by a stat check (option "stat check before every read"): M4 part (s) '
            "`stat_sweep` plus M5 `neighbours` query, as the sum of p50 and the sum of p99 of the cell medians. "
            "**These are sums of separately measured parts and an approximation**, not a measured combined operation; "
            "the p99 of a sum is not the sum of the p99. M5 runs at width 3 and stands for both widths. No threshold "
            "(owner decision S3); T6 judges the stat sweep alone (section 3). Python M4 (s) runs in `cpython-st` only."
        ),
        "",
    ]
    for hr in HOST_RUNS:
        out += [f"#### D4 combined read latency (ms): `{hr}`", ""]
        rows = []
        for s in JUDGED:
            for r in RATIOS:
                for w in WIDTHS:
                    row = (hr, s, r, w)
                    cells = [s, str(r), str(w)]
                    for lang, v in [("csharp", "st"), ("python", "cpython-st")]:
                        for p in ["p50", "p99"]:
                            a = recs.med(lang, row, "M4", v, "none", f"stat_sweep_{p}")
                            b = recs.med(lang, (hr, s, r, 3), "M5", v, "none", f"query_{p}", query="neighbours")
                            assert a is not None and b is not None
                            cells += [fmt(lang, "ms", a), fmt(lang, "ms", b), fmt(lang, "ms", a + b)]
                    rows.append(cells)
        head = [
            f"`{PFX[lang]}` {p} {x}"
            for lang in ["csharp", "python"]
            for p in ["p50", "p99"]
            for x in ["stat", "M5", "sum"]
        ]
        out += table(["Size", "Ratio", "Width"] + head, rows, 3) + [""]
    out += [
        "#### D4 watcher staleness (ms)",
        "",
        (
            'Option "throttled check plus watcher": the staleness of a read is bounded by the watcher latency. M4c '
            "`notify` (event after the rename) and `notify_reload` (end of the reload of that shard) p50 / p99: range "
            "over ratios and widths of the cell medians (section 4.7 has every cell). Python `watchdog` is the "
            "production choice, `inotify-simple` the raw backend; C# `FileSystemWatcher` (`fsw`)."
        ),
        "",
    ]
    rows = []
    libs = [("csharp", "st", "fsw"), ("python", "cpython-st", "watchdog"), ("python", "cpython-st", "inotify-simple")]
    for hr in HOST_RUNS:
        for s in JUDGED:
            cells = [hr, s]
            for lang, v, lib in libs:
                for m in ["notify_p50", "notify_p99", "notify_reload_p50", "notify_reload_p99"]:
                    xs = sorted(
                        x
                        for r in RATIOS
                        for w in WIDTHS
                        if (x := recs.med(lang, (hr, s, r, w), "M4c", v, lib, m)) is not None
                    )
                    cells.append(rng([fmt(lang, "ms", x) for x in xs]))
            rows.append(cells)
    head = [f"`{lib}` {m}" for _, _, lib in libs for m in ["notify p50", "notify p99", "reload p50", "reload p99"]]
    out += table(["Host run", "Size"] + head, rows, 2) + [""]
    return out


M7_ENTITIES = {"s1m": 1_000_000, "s12m": 12_000_000}  # RM 4.1: nodes plus edges, fixed across ratios
M7_TOL = 0.06  # model check: |model - measured| at 100 changes, as a share of the T7 limit of that part
T7_PARTS = ("`status`", "`add`+`commit`")


def changed_shards(n: float, size: str, ratio: int, chars: int) -> float:
    """Expected number of distinct shard files that ``n`` M7 changes touch.

    The M7 lists pick entities uniformly over all entities without replacement (RM 6.4), so a kind gets the share
    ``nodes / N`` or ``edges / N`` of the changes (counts of RM 4.1), and its ``n_k`` changes fall uniformly on its
    ``S = 16 ** chars`` shard files: expected distinct shards ``S * (1 - exp(-n_k / S))`` per kind (the occupancy
    approximation; uuids spread evenly over the hex prefixes).
    """
    total = M7_ENTITIES[size]
    nodes = total // (1 + ratio)
    s = float(16**chars)
    return sum(s * (1.0 - math.exp(-n * k / total / s)) for k in (nodes, total - nodes))


def changes_for(shards: float, size: str, ratio: int, chars: int) -> float:
    """Inverse of ``changed_shards`` (bisection); ``shards`` must be below the number of shard files."""
    lo, hi = 0.0, 1e9
    for _ in range(200):
        mid = (lo + hi) / 2
        if changed_shards(mid, size, ratio, chars) < shards:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


class GitModel:
    """Shard-saturation model of one M7 part (``status`` or ``add`` + ``commit``) of one cell, information only.

    ``t(n) = a + b * D(n)`` with ``D`` = expected changed shards: ``a`` and ``b`` are fitted through the measured
    points at 1 and 10 000 changes; the point at 100 changes is the check.
    """

    def __init__(self, recs: Records, hr: str, size: str, ratio: int, chars: int, part: int) -> None:
        pts = {n: t7_parts(recs, hr, size, ratio, chars, n) for n in M7_CHANGES}
        vals = [p[part] if p else None for p in pts.values()]
        assert all(v is not None for v in vals), f"M7 {hr} {size} r{ratio} c{chars}"
        self.t1, self.t100, self.t10k = (float(v) for v in vals if v is not None)
        self.limit = SH.T7_LIMITS[size][part]
        self.size, self.ratio, self.chars = size, ratio, chars
        d1, d10k = (changed_shards(n, size, ratio, chars) for n in (1, 10000))
        self.b = (self.t10k - self.t1) / (d10k - d1)
        self.a = self.t1 - self.b * d1
        self.all_shards = 2 * 16**chars
        self.worst = self.at_shards(self.all_shards)
        self.model100 = self.at(100)
        self.dev100 = (self.model100 - self.t100) / self.limit
        target = (self.limit - self.a) / self.b if self.b > 0 else float("inf")
        self.volume = changes_for(target, size, ratio, chars) if target < self.all_shards else None

    def at_shards(self, d: float) -> float:
        return self.a + self.b * d

    def at(self, n: float) -> float:
        return self.at_shards(changed_shards(n, self.size, self.ratio, self.chars))

    def volume_text(self) -> str:
        if self.volume is None:
            return "not reached"
        return SH.group(round(self.volume)) + (" extrap." if self.volume > 10000 else "")


def git_models(recs: Records) -> dict[tuple[str, str, int, int], tuple[GitModel, GitModel]]:
    return {
        (hr, size, r, chars): (
            GitModel(recs, hr, size, r, chars, 0),
            GitModel(recs, hr, size, r, chars, 1),
        )
        for hr in HOST_RUNS
        for size, chars in M7_CONFIGS
        for r in RATIOS
    }


def check_d6_model(models: dict[tuple[str, str, int, int], tuple[GitModel, GitModel]], chk: SelfCheck) -> None:
    """Sanity check of the shard-saturation model: it reproduces the 10 000 point (fit) and the 100 point within
    ``M7_TOL`` of the T7 limit; the per-shard cost is positive; the expected shard counts lie in their bounds."""
    for key, parts in models.items():
        for i, m in enumerate(parts):
            chk.rows += 1
            if abs(m.at(10000) - m.t10k) > 1e-6 * max(1.0, m.t10k):
                chk.fail(f"D6 model {key} {T7_PARTS[i]}: does not reproduce the 10 000 point")
            if abs(m.dev100) > M7_TOL:
                chk.fail(f"D6 model {key} {T7_PARTS[i]}: 100 point off by {m.dev100:+.3f} of the limit")
            if m.b <= 0:
                chk.fail(f"D6 model {key} {T7_PARTS[i]}: per-shard cost {m.b} not positive")
        _, size, r, chars = key
        d100, d10k = changed_shards(100, size, r, chars), changed_shards(10000, size, r, chars)
        if not (80 < d100 <= 100 and 100 < d10k <= 2 * 16**chars):
            chk.fail(f"D6 model {key}: changed shards {d100:.1f} / {d10k:.1f} out of bounds")


def d6_summary(
    models: dict[tuple[str, str, int, int], tuple[GitModel, GitModel]], hr: str, size: str
) -> dict[str, Any]:
    """Per host run and size (width of M7_CONFIGS at s12m; both widths at s1m): the smallest volume at which a T7
    part reaches its limit (over ratios and parts) and the highest all-shards value / limit per part."""
    ms_ = [(k, p) for k, p in models.items() if k[0] == hr and k[1] == size]
    vols = [(m.volume, i, k) for k, p in ms_ for i, m in enumerate(p) if m.volume is not None]
    worst = [max(p[i].worst / p[i].limit for _, p in ms_) for i in (0, 1)]
    worst_v = [max(p[i].worst for _, p in ms_) for i in (0, 1)]
    return {"vols": sorted(vols), "worst_q": worst, "worst_v": worst_v, "widths": sorted({k[3] for k, _ in ms_})}


def gen_d6(models: dict[tuple[str, str, int, int], tuple[GitModel, GitModel]]) -> list[str]:
    parts = [m for p in models.values() for m in p]
    below = sum(m.model100 < m.t100 for m in parts)
    out = [
        (
            "**Change volume per stable state: no volume is assumed (owner decision of 2026-12-20).** The tables "
            "below give, per configuration, the change volume at which a T7 time would be reached and the time when "
            "every shard file holds a change (the worst case). This is **inferred (shard-saturation model)**, "
            "information only and not a verdict: T7 itself is defined and judged at 100 changes only (RM 14; "
            "margins in section 3.3)."
        ),
        "",
        (
            "Method. The M7 lists `writes/m7-<n>.jsonl` pick their changes uniformly over all entities without "
            "replacement (RM 6.4). Several changes can fall into one shard file, and git works per changed file, "
            "so the cost follows the number of **changed shard files**, which saturates. Per kind, with `S` = "
            "16^width shard files (4 096 at width 3, 256 at width 2) and `n_k` changes of that kind (its share of "
            "`n` from the counts of RM 4.1: `nodes = floor(N / (1 + ratio))`), the expected number of changed "
            "shards is `S * (1 - exp(-n_k / S))`; `D(n)` is the sum over nodes and edges, at most `2 * S` (8 192 "
            "at width 3, 512 at width 2). Model per part (`status`; `add` + `commit` as the sum of the medians): "
            "`t(n) = a + b * D(n)`, fitted per host run, size, ratio and width through the measured medians at 1 "
            "and 10 000 changes (`a` the fixed cost, `b` the cost per changed shard). Check: the model at 100 "
            f"changes lies within {M7_TOL:.2f} of the T7 limit of the measured value in every cell (column "
            f'"check"; the self-check of the generator enforces it). In {below} of {len(parts)} cell parts the '
            "measured 100 point lies above the model (inferred: the cost per changed shard is higher when few shards "
            "change), so the line through 1 and 10 000 is a lower estimate between those points and, if the cost "
            "per shard keeps falling, an upper estimate beyond 10 000 changes. A volume above 10 000 changes is "
            "beyond the measured "
            'range (marked `extrap.`). "not reached" = the worst case stays below the limit, so no change volume '
            "reaches it."
        ),
        "",
        "#### D6 summary per host run (inferred, shard-saturation model)",
        "",
        (
            "Smallest change volume at which a T7 part reaches its limit (over ratios and both parts; the part and "
            "ratio in brackets), and the worst case (every shard changed) as the highest value / limit over the "
            "ratios, per part. Limits (RM 14): s1m 2 s / 10 s, s12m 5 s / 30 s."
        ),
        "",
    ]
    rows = []
    for hr in HOST_RUNS:
        for size in JUDGED:
            s = d6_summary(models, hr, size)
            if s["vols"]:
                v, i, k = s["vols"][0]
                first = f"{SH.group(round(v))}{' extrap.' if v > 10000 else ''} ({T7_PARTS[i]}, r{k[2]})"
            else:
                first = "not reached"
            rows.append(
                [
                    hr,
                    size,
                    ", ".join(str(w) for w in s["widths"]),
                    first,
                    f"{SH.ms(s['worst_v'][0])} ({s['worst_q'][0]:.2f})",
                    f"{SH.ms(s['worst_v'][1])} ({s['worst_q'][1]:.2f})",
                ]
            )
    out += table(
        [
            "Host run",
            "Size",
            "Width",
            "Smallest volume at a T7 limit (changes)",
            "`status` all shards changed, ms (value / limit)",
            "`add`+`commit` all shards changed, ms (value / limit)",
        ],
        rows,
        3,
    ) + [""]
    out += [
        "#### D6 measured points and model check (ms)",
        "",
        (
            "Measured medians at 1, 100 and 10 000 changes (section 4.14; `add` + `commit` = sum of medians), the "
            "model at 100 changes, and the check = (model minus measured at 100) / T7 limit, the larger of the two "
            "parts in absolute value."
        ),
        "",
    ]
    rows = []
    for (hr, size, r, chars), (st, ac) in models.items():
        dev = max((st.dev100, ac.dev100), key=abs)
        rows.append(
            [hr, size, str(r), str(chars)]
            + [SH.ms(x) for x in (st.t1, st.t100, st.t10k, st.model100, ac.t1, ac.t100, ac.t10k, ac.model100)]
            + [f"{dev:+.3f}"]
        )
    head = [f"{p} {n}" for p in T7_PARTS[:1] for n in ("1", "100", "10 000", "model 100")]
    head += [f"{p} {n}" for p in T7_PARTS[1:] for n in ("1", "100", "10 000", "model 100")]
    out += table(["Host run", "Size", "Ratio", "Width"] + head + ["check"], rows, 4) + [""]
    out += [
        "#### D6 model: changed shards, cost per shard, volume at the T7 limit and worst case",
        "",
        (
            "Expected changed shards `D(n)` at 100 and 10 000 changes and the number of shard files (`2 * S`); per "
            "part the cost per changed shard `b` (ms), the change volume at which the part reaches its T7 limit, "
            "and the value when all shards are changed (ms, value / limit)."
        ),
        "",
    ]
    rows = []
    for (hr, size, r, chars), (st, ac) in models.items():
        cells = [hr, size, str(r), str(chars)]
        cells += [f"{changed_shards(n, size, r, chars):,.0f}".replace(",", " ") for n in (100, 10000)]
        cells.append(SH.group(st.all_shards))
        for m in (st, ac):
            cells += [f"{m.b:.3f}", m.volume_text(), f"{SH.ms(m.worst)} ({m.worst / m.limit:.2f})"]
        rows.append(cells)
    head = ["`D(100)`", "`D(10 000)`", "shard files"]
    head += [f"{p} {x}" for p in T7_PARTS for x in ("per shard", "limit reached at (changes)", "all shards")]
    out += table(["Host run", "Size", "Ratio", "Width"] + head, rows, 4) + [""]
    out += [
        (
            "Reading: at width 2 (s1m) 10 000 changes already touch nearly all 512 shard files, so the 10 000 point "
            "is close to the worst case. Not covered: git at width 2 for s12m, `gc` at s12m (RM 15), and the growth "
            "of `.git` over many stable states (`git_bytes_delta` per step and `gc` at s1m are in section 4.14)."
        ),
        "",
    ]
    return out


# -- section 6: evidence tables per question ---------------------------------------------------------------------

EvCol = tuple[str, str, str, str, str, list[int]]  # header, lang, threshold, model, variant, widths


def ev_cell(sp: Spec, hr: str, size: str, widths: list[int]) -> str:
    """'fail count / judged cells (worst value / limit)' over the ratios and the given widths."""
    vs = [Verdict(sp, (hr, size, r, w)) for r in RATIOS for w in ([3] if sp.both else widths)]
    vs = [v for v in vs if v.applies]
    qs = [v.q for v in vs if v.q is not None]
    b = sum(v.border for v in vs)
    return f"{sum(v.word == 'fail' for v in vs)}/{len(vs)} ({max(qs):.2f})" + (f" ~{b}" if b else "")


def evidence(all_specs: list[Spec], cols: list[EvCol]) -> list[str]:
    idx = {(sp.lang, sp.t, sp.model, sp.var): sp for sp in all_specs}
    rows = []
    for hr in HOST_RUNS:
        for size in JUDGED:
            rows.append([hr, size] + [ev_cell(idx[(c[1], c[2], c[3], c[4])], hr, size, c[5]) for c in cols])
    return table(["Host run", "Size"] + [c[0] for c in cols], rows, 2) + [""]


EV_NOTE = (
    "Each cell: failed / judged cells over the three ratios (and the widths named in the header; T4 and T5: width 3 "
    "for both), then the worst value / limit in brackets; `~n` = n borderline cells. Every cell is in the overview "
    "and detail tables of sections 3.1 and 3.2."
)


def gen_evidence(all_specs: list[Spec]) -> dict[str, list[str]]:
    w2, w3, wb = [2], [3], [2, 3]
    d1: list[EvCol] = [
        ("T1 (a) `cs par`", "csharp", "T1", "(a)", "par", wb),
        ("T1 (a) `py cpython-pp`", "python", "T1", "(a)", "cpython-pp", wb),
        ("T1 (a) `py cpython-st`", "python", "T1", "(a)", "cpython-st", wb),
        ("T2 (a) `cs par`", "csharp", "T2", "(a)", "par", wb),
        ("T2 (a) `py cpython-st`", "python", "T2", "(a)", "cpython-st", wb),
        ("T2 (a) `py cpython-pp`", "python", "T2", "(a)", "cpython-pp", wb),
        ("T3 (a) `cs st` w3", "csharp", "T3", "(a)", "st", w3),
        ("T3 (a) `py cpython-st` w3", "python", "T3", "(a)", "cpython-st", w3),
        ("T4 (a) `cs st`", "csharp", "T4", "(a)", "st", w3),
        ("T4 (a) `py cpython-st`", "python", "T4", "(a)", "cpython-st", w3),
        ("T5 (a) `cs st`", "csharp", "T5", "(a)", "st", w3),
        ("T5 (a) `py cpython-st`", "python", "T5", "(a)", "cpython-st", w3),
    ]
    d1b: list[EvCol] = [
        ("T1 (a) `py cpython-ft-tp`", "python", "T1", "(a)", "cpython-ft-tp", wb),
        ("T2 (a) `py cpython-ft-st`", "python", "T2", "(a)", "cpython-ft-st", wb),
        ("T2 (a) `py cpython-st-json` (cond.)", "python", "T2", "(a)", "cpython-st-json", wb),
        ("T2 (a) `py cpython-st-slots` (extra)", "python", "T2", "(a)", "cpython-st-slots", w3),
        ("T3 (a) `py cpython-ft-st` w3", "python", "T3", "(a)", "cpython-ft-st", w3),
        ("T4 (a) `py cpython-ft-st`", "python", "T4", "(a)", "cpython-ft-st", w3),
        ("T5 (a) `py cpython-ft-st`", "python", "T5", "(a)", "cpython-ft-st", w3),
        ("T1 M1b `cs par jsonschema-net`", "csharp", "T1", "information (M1b)", "par jsonschema-net", wb),
        ("T1 M1b `cs par-sgc njsonschema` (extra)", "csharp", "T1", "information (M1b)", "par-sgc njsonschema", wb),
        ("T1 M1b `py cpython-pp jsonschema-rs`", "python", "T1", "information (M1b)", "cpython-pp jsonschema-rs", wb),
    ]
    d3: list[EvCol] = [
        ("T3 (a) `cs st` w2", "csharp", "T3", "(a)", "st", w2),
        ("T3 (a) `cs st` w3", "csharp", "T3", "(a)", "st", w3),
        ("T3 (a) `py cpython-st` w2", "python", "T3", "(a)", "cpython-st", w2),
        ("T3 (a) `py cpython-st` w3", "python", "T3", "(a)", "cpython-st", w3),
        ("T3 (c) `cs sqlite-file` w2", "csharp", "T3", "(c)", "sqlite-file", w2),
        ("T3 (c) `cs sqlite-file` w3", "csharp", "T3", "(c)", "sqlite-file", w3),
        ("T3 (c) `py sqlite-file` w2", "python", "T3", "(c)", "sqlite-file", w2),
        ("T3 (c) `py sqlite-file` w3", "python", "T3", "(c)", "sqlite-file", w3),
        ("T6 `cs st` w2", "csharp", "T6", "all", "st", w2),
        ("T6 `cs st` w3", "csharp", "T6", "all", "st", w3),
        ("T6 `py cpython-st` w2", "python", "T6", "all", "cpython-st", w2),
        ("T6 `py cpython-st` w3", "python", "T6", "all", "cpython-st", w3),
    ]
    d5: list[EvCol] = [
        ("(a) `cs par`", "csharp", "T1", "(a)", "par", wb),
        ("(a) `py cpython-pp`", "python", "T1", "(a)", "cpython-pp", wb),
        ("(c) `cs sqlite-file`", "csharp", "T1", "(c)", "sqlite-file", wb),
        ("(c) `py sqlite-file`", "python", "T1", "(c)", "sqlite-file", wb),
        ("(b) `cs par+sqlite-file`", "csharp", "T1", "(b)", "par+sqlite-file", wb),
        ("(b) `py cpython-pp+sqlite-file`", "python", "T1", "(b)", "cpython-pp+sqlite-file", wb),
        ("cache M6c `cs`", "csharp", "T1", "cache options", "M6c sqlite-file", wb),
        ("cache M6c `py`", "python", "T1", "cache options", "M6c sqlite-file", wb),
        ("cache M6c-o `cs`", "csharp", "T1", "cache options", "M6c-o sqlite-file", wb),
        ("cache M6c-o `py`", "python", "T1", "cache options", "M6c-o sqlite-file", wb),
        ("M1b `cs par jsonschema-net`", "csharp", "T1", "information (M1b)", "par jsonschema-net", wb),
        ("M1b `py cpython-pp fastjsonschema`", "python", "T1", "information (M1b)", "cpython-pp fastjsonschema", wb),
    ]
    out = {
        "evidence_d1": [EV_NOTE, ""]
        + evidence(all_specs, d1)
        + ["Further Python variants and validation:", ""]
        + evidence(all_specs, d1b),
        "evidence_d3": [EV_NOTE, ""] + evidence(all_specs, d3),
        "evidence_d5": [
            EV_NOTE + " T1 (s): full rebuild per D2 model, the cache options at 10 changed shards (cold), "
            "and T1 including validation (information).",
            "",
        ]
        + evidence(all_specs, d5),
    }
    d2 = [
        (
            "Per language, D2 model and threshold: failed / judged cells over **all** variants (or composites) of "
            "that model, all ratios, width 3 (the width of the D3 recommendation; T4, T5: width 3 for both; width 2: "
            "section 6.3), then the range of the worst value / limit over the variants. No variant is selected as "
            "representative (R6a); the per-variant cells are in sections 3.1 and 3.2."
        ),
        "",
    ]
    for lang in ["csharp", "python"]:
        rows = []
        for hr in HOST_RUNS:
            for size in JUDGED:
                for model in ["(a)", "(b)", "(c)"]:
                    cells = [hr, size, model]
                    for t in ["T1", "T2", "T3", "T4", "T5"]:
                        group = [sp for sp in all_specs if sp.lang == lang and sp.t == t and sp.model == model]
                        vs = [v for sp in group for r in RATIOS if (v := Verdict(sp, (hr, size, r, 3))).applies]
                        worsts = sorted(
                            max(v.q for v in vs if v.sp is sp and v.q is not None)
                            for sp in group
                            if any(v.sp is sp for v in vs)
                        )
                        cells.append(
                            f"{sum(v.word == 'fail' for v in vs)}/{len(vs)} ({worsts[0]:.2f} to {worsts[-1]:.2f})"
                        )
                    rows.append(cells)
        d2 += [f"#### D2 evidence, {'C#' if lang == 'csharp' else 'Python'}", ""]
        d2 += table(["Host run", "Size", "Model", "T1", "T2", "T3", "T4", "T5"], rows, 3) + [""]
    out["evidence_d2"] = d2
    return out


# -- owner review of 2026-12-20: D2 option B, register U5, sizing ------------------------------------------------


M1B = "information (M1b)"


def spec_of(all_specs: list[Spec], lang: str, t: str, model: str, var: str) -> Spec:
    return next(sp for sp in all_specs if (sp.lang, sp.t, sp.model, sp.var) == (lang, t, model, var))


def q_range(
    all_specs: list[Spec], lang: str, t: str, model: str, var: str, hr: str, size: str, widths: list[int]
) -> str:
    """'lowest to highest value / limit' over the ratios and widths, with the failed count if any."""
    sp = spec_of(all_specs, lang, t, model, var)
    vs = [Verdict(sp, (hr, size, r, w)) for r in RATIOS for w in ([3] if sp.both else widths)]
    qs = sorted(v.q for v in vs if v.applies and v.q is not None)
    fails = sum(v.word == "fail" for v in vs)
    return rng([f"{q:.2f}" for q in qs]) + (f" ({fails} of {len(vs)} fail)" if fails else "")


def v_range(all_specs: list[Spec], lang: str, t: str, model: str, var: str, rows: list[Row]) -> str:
    """'lowest to highest' verdict value over the rows, formatted as in the verdict tables."""
    vs = sorted(
        (v for row in rows if (v := Verdict(spec_of(all_specs, lang, t, model, var), row)).value is not None),
        key=lambda v: v.value or 0.0,
    )
    return rng([v.fv(v.value) for v in vs if v.value is not None])


def med_range(recs: Records, lang: str, unit: str, cells: list[tuple[Row, str, str, str, str, dict[str, Any]]]) -> str:
    """'lowest to highest' cell median over the given cells (row, measurement, variant, lib, metric, series)."""
    xs = sorted(
        x for row, meas, v, lib, m, kw in cells if (x := recs.med(lang, row, meas, v, lib, m, **kw)) is not None
    )
    return rng([fmt(lang, unit, x) for x in xs])


def gen_d2b(recs: Records, all_specs: list[Spec]) -> list[str]:
    out = [
        (
            "Option B (owner decision of 2026-12-20) in C#, width 3, from measured parts: ready time = T1 (a) "
            "`cs par`; the SQL index is filled after ready, single-threaded (M6 `sqlite-mem` `build`, measured "
            'after a setup load, **not** as a background fill next to a serving process); "SQL ready after start" '
            "= T1 (b) `cs par+sqlite-mem`, a sum of medians (approximation). T2 (b) is an upper bound (section 7.4). "
            "Columns with value / limit give the range over the ratios. T4 and T5 equal (a): API queries run on the "
            "objects."
        ),
        "",
    ]
    rows = []
    for hr in HOST_RUNS:
        for size in JUDGED:
            r3 = [(hr, size, r, 3) for r in RATIOS]
            rows.append(
                [
                    hr,
                    size,
                    med_range(recs, "csharp", "s", [(row, "M1", "par", "none", "t1", {"cache": "cold"}) for row in r3]),
                    med_range(recs, "csharp", "s", [(row, "M6", "sqlite-mem", "none", "build", {}) for row in r3]),
                    v_range(all_specs, "csharp", "T1", "(b)", "par+sqlite-mem", r3),
                    q_range(all_specs, "csharp", "T1", "(b)", "par+sqlite-mem", hr, size, [3]),
                    q_range(all_specs, "csharp", "T2", "(a)", "par", hr, size, [3]),
                    q_range(all_specs, "csharp", "T2", "(b)", "par+sqlite-mem", hr, size, [3]),
                    q_range(all_specs, "csharp", "T2", "(c)", "sqlite-mem", hr, size, [3]),
                    q_range(all_specs, "csharp", "T3", "(a)", "st", hr, size, [3]),
                    q_range(all_specs, "csharp", "T3", "(b)", "st+sqlite-mem", hr, size, [3]),
                ]
            )
    out += table(
        [
            "Host run",
            "Size",
            "T1 (a) `cs par` = ready (s)",
            "index fill M6 `sqlite-mem` `build` (s)",
            "SQL ready after start (s)",
            "T1 (b) `cs par+sqlite-mem` value / limit",
            "T2 (a) `cs par`",
            "T2 (b) `cs par+sqlite-mem` (upper bound)",
            "T2 (c) `cs sqlite-mem`",
            "T3 (a) `cs st`",
            "T3 (b) `cs st+sqlite-mem`",
        ],
        rows,
        2,
    ) + [""]
    return out


def gen_u5(recs: Records) -> list[str]:
    out = [
        (
            "U5: M4b reload of one shard, C# `st` against Python `cpython-st`, width 3, p50 and p99 (ms; range of the "
            "cell medians over the ratios; section 4.6, C# RESULTS 3.8, Python RESULTS 3.14), the factor of the "
            "highest C# p99 over the highest Python p99, and M4c `fsw` `notify_reload` p99 (range over ratios and "
            "both widths; section 4.7)."
        ),
        "",
    ]
    rows = []
    for hr in HOST_RUNS:
        for size in JUDGED:
            cells = [hr, size]
            hi = []
            for lang, v in [("csharp", "st"), ("python", "cpython-st")]:
                for m in ["reload_p50", "reload_p99"]:
                    cs_ = [((hr, size, r, 3), "M4b", v, "none", m, {}) for r in RATIOS]
                    cells.append(med_range(recs, lang, "ms", cs_))
                hi.append(
                    max(x for r in RATIOS if (x := recs.med(lang, (hr, size, r, 3), "M4b", v, "none", "reload_p99")))
                )
            cells.append(f"{hi[0] / hi[1]:.1f}")
            fsw = [((hr, size, r, w), "M4c", "st", "fsw", "notify_reload_p99", {}) for r in RATIOS for w in WIDTHS]
            cells.append(med_range(recs, "csharp", "ms", fsw))
            rows.append(cells)
    out += table(
        [
            "Host run",
            "Size",
            "`cs st` p50",
            "`cs st` p99",
            "`py cpython-st` p50",
            "`py cpython-st` p99",
            "p99 factor C# / Python",
            "`cs fsw` `notify_reload` p99",
        ],
        rows,
        2,
    ) + [""]
    return out


def gen_sizing(
    recs: Records, all_specs: list[Spec], models: dict[tuple[str, str, int, int], tuple[GitModel, GitModel]]
) -> list[str]:
    out = [
        (
            "Per host run and size, C# (the D1 decision), from the tables of this document; ranges are the lowest to "
            "highest cell median over the ratios (and widths where named). **Inferred sizing guidance, not "
            "measured on other systems** (text below the table). Columns: memory of the objects (M2 `rss`, `cs st`, "
            "`par`, `par-sgc`, both widths); bytes per entity (M2 `rss` / entities, the three variants, ratio 5, "
            "width 3, as in section 7.4); memory added by the SQL index (M6 `sqlite-mem` `rss_delta`, an upper "
            "bound, section 7.4); objects plus index (the highest T2 (b) `cs <variant>+sqlite-mem` value, "
            "both widths); start-up (T1 (a) `cs par`, width 3); start-up with validation P-a (M1b `cs par "
            "jsonschema-net`, warm, width 3); one stat sweep of the throttled check at width 3 (M4 `stat_sweep` "
            "p50 to p99); git: the smallest change volume per stable state at which a T7 time is reached and the "
            "highest worst case (all shards changed) / limit (section 5.4, inferred)."
        ),
        "",
    ]
    rows = []
    for hr in HOST_RUNS:
        for size in JUDGED:
            ent = recs.med("csharp", (hr, size, 5, 3), "M1", "st", "none", "entities", cache="warm")
            assert ent
            all_rw = [(hr, size, r, w) for r in RATIOS for w in WIDTHS]
            r3 = [(hr, size, r, 3) for r in RATIOS]
            per_ent = sorted(
                x / ent
                for v in CS_LOAD
                if (x := recs.med("csharp", (hr, size, 5, 3), "M2", v, "none", "rss", cache="warm"))
            )
            both = [
                v.value
                for var in CS_LOAD
                for row in all_rw
                if (v := Verdict(spec_of(all_specs, "csharp", "T2", "(b)", f"{var}+sqlite-mem"), row)).value is not None
            ]
            sweep = sorted(
                x
                for row in r3
                for m in ["stat_sweep_p50", "stat_sweep_p99"]
                if (x := recs.med("csharp", row, "M4", "st", "none", m)) is not None
            )
            s = d6_summary(models, hr, size)
            git = (
                f"{SH.group(round(s['vols'][0][0]))}{' extrap.' if s['vols'][0][0] > 10000 else ''}"
                if s["vols"]
                else "not reached"
            )
            rows.append(
                [
                    hr,
                    size,
                    med_range(
                        recs,
                        "csharp",
                        "GiB",
                        [(row, "M2", v, "none", "rss", {"cache": "warm"}) for v in CS_LOAD for row in all_rw],
                    ),
                    rng([SH.group(round(x)) for x in per_ent]),
                    med_range(
                        recs, "csharp", "GiB", [(row, "M6", "sqlite-mem", "none", "rss_delta", {}) for row in r3]
                    ),
                    CS.gib(max(both)),
                    med_range(recs, "csharp", "s", [(row, "M1", "par", "none", "t1", {"cache": "cold"}) for row in r3])
                    + f" ({q_range(all_specs, 'csharp', 'T1', '(a)', 'par', hr, size, [3])})",
                    med_range(
                        recs,
                        "csharp",
                        "s",
                        [(row, "M1b", "par", "jsonschema-net", "t1", {"cache": "warm"}) for row in r3],
                    )
                    + f" ({q_range(all_specs, 'csharp', 'T1', M1B, 'par jsonschema-net', hr, size, [3])})",
                    rng([CS.lat(sweep[0]), CS.lat(sweep[-1])]),
                    git,
                    f"{max(s['worst_q']):.2f}",
                ]
            )
    out += table(
        [
            "Host run",
            "Size",
            "Objects (GiB)",
            "Bytes per entity",
            "SQL index (GiB, upper bound)",
            "Objects + index, highest (GiB)",
            "Start-up `cs par` (s; value / limit)",
            "Start-up with P-a (s; value / limit)",
            "Stat sweep w3 (ms)",
            "git: volume at a T7 limit",
            "git: worst case / limit",
        ],
        rows,
        2,
    ) + [""]
    return out


def gen_d5o(recs: Records, all_specs: list[Spec]) -> list[str]:
    out = [
        (
            "Full rebuild against the cache, C#: per host run and size, T1 (a) `cs par` and M6c-o `cs sqlite-file` "
            "(objects from the SQLite cache, cold, 10 changed shards) as value / limit (range over ratios and "
            "widths), and the factor M6c-o `t1` / M1 `cs par` `t1` per cell (range); above 1 the full rebuild is "
            "faster. M6c (SQLite models) is not an option for objects; it is listed for completeness."
        ),
        "",
    ]
    rows = []
    for hr in HOST_RUNS:
        for size in JUDGED:
            fo, fc = [], []
            for r in RATIOS:
                for w in WIDTHS:
                    row = (hr, size, r, w)
                    a = recs.med("csharp", row, "M1", "par", "none", "t1", cache="cold")
                    b = recs.med("csharp", row, "M6c-o", "sqlite-file", "none", "t1", cache="cold", changes=10)
                    c = recs.med("csharp", row, "M6c", "sqlite-file", "none", "t1", cache="cold", changes=10)
                    assert a and b and c
                    fo.append(b / a)
                    fc.append(c / a)
            rows.append(
                [
                    hr,
                    size,
                    q_range(all_specs, "csharp", "T1", "(a)", "par", hr, size, WIDTHS),
                    q_range(all_specs, "csharp", "T1", "cache options", "M6c-o sqlite-file", hr, size, WIDTHS),
                    f"{min(fo):.2f} to {max(fo):.2f}",
                    q_range(all_specs, "csharp", "T1", "cache options", "M6c sqlite-file", hr, size, WIDTHS),
                    f"{min(fc):.2f} to {max(fc):.2f}",
                ]
            )
    out += table(
        [
            "Host run",
            "Size",
            "T1 (a) `cs par`",
            "T1 M6c-o `cs`",
            "M6c-o / `cs par`",
            "T1 M6c `cs`",
            "M6c / `cs par`",
        ],
        rows,
        2,
    ) + [""]
    return out


# -- section 7: generated caveat tables --------------------------------------------------------------------------


def gen_caveat_sqlite(recs: Records) -> list[str]:
    rows = [[lang, ", ".join(sorted(recs.sqlite[lang]))] for lang in ["csharp", "python"]]
    return table(["Language", "`params.sqlite_version` (all SQLite records)"], rows, 2) + [""]


def gen_caveat_memory(recs: Records) -> list[str]:
    out = [
        (
            "M2 `rss` per entity (bytes; cell median / M1 `entities`) at ratio 5, width 3, and the highest tree PSS "
            "peak (`params.peak_pss_bytes`) of any s12m job per language and host run against the T2 limit of 16 GiB "
            "at s12m (the per-job memory limit `params.limit_bytes` is far higher: C# RESULTS 6.6, Python RESULTS "
            "6.1)."
        ),
        "",
    ]
    rows = []
    for lang, vs in [("csharp", CS_LOAD), ("python", PY_LOAD)]:
        for v in vs:
            cells = [vname(lang, v)]
            for hr in HOST_RUNS:
                for s in JUDGED:
                    rss = recs.med(lang, (hr, s, 5, 3), "M2", v, "none", "rss", cache="warm")
                    ent = recs.med("csharp", (hr, s, 5, 3), "M1", "st", "none", "entities", cache="warm")
                    cells.append(SH.group(round(rss / ent)) if rss and ent else "-")
            rows.append(cells)
    out += table(["Variant"] + [f"`{hr}` {s}" for hr in HOST_RUNS for s in JUDGED], rows) + [""]
    peaks: dict[tuple[str, str], tuple[float, str]] = {}
    for key, rs in recs.vals.items():
        lang, hr, meas, var, lib, size = key[:6]
        if size != "s12m" or lang == "shared":
            continue
        for r in rs:
            p = r["params"]["peak_pss_bytes"]
            if p is not None and ((lang, hr) not in peaks or p > peaks[(lang, hr)][0]):
                peaks[(lang, hr)] = (
                    float(p),
                    f"{meas} `{var}`" + (f" `{lib}`" if lib != "none" else "") + f" r{key[6]} c{key[7]}",
                )
    rows = []
    for lang in ["csharp", "python"]:
        for hr in HOST_RUNS:
            p, where = peaks[(lang, hr)]
            rows.append([lang, hr, f"{p / GIB:.2f}", f"{p / GIB / 16:.2f}", where])
    out += table(["Language", "Host run", "Highest s12m PSS peak GiB", "Peak / 16 GiB", "In"], rows, 2) + [""]
    return out


# -- section 9: sources ------------------------------------------------------------------------------------------


def gen_sources_list(recs: Records) -> list[str]:
    rows = []
    for lang in LANGS:
        for hr in HOST_RUNS:
            files = recs.files[(lang, hr)]
            rows.append(
                [
                    lang,
                    hr,
                    str(len(files)),
                    ", ".join(sorted(recs.commits[(lang, hr)])),
                    f"`{files[0]}` to `{files[-1]}`",
                ]
            )
    out = [
        (
            f"Record files under `spike/perf/results/<lang>/<host-run>/` (counted records: {SH.group(recs.count)}; M0 "
            "excluded):"
        ),
        "",
    ]
    out += table(["Language", "Host run", "Files", "`bench_commit`", "First and last batch"], rows, 2) + [""]
    checks = []
    for p in [
        "csharp/hash-check-final.json",
        "csharp/hash-check-final-dgx2.json",
        "python/hash-check-final.json",
        "python/hash-check-final-dgx2.json",
        "shared/hash-check-final.json",
    ]:
        d = json.loads((RESULTS / p).read_text(encoding="utf-8"))
        checks.append(
            [f"`results/{p}`", d["verdict"], d["time"], ", ".join(d["hosts"]), SH.group(d["files"]), str(d["problems"])]
        )
    out += ["Hash-check records (cross-host dataset identity, RM 2):", ""]
    out += table(["Record", "Verdict", "Time (UTC)", "Hosts", "Files", "Problems"], checks, 4) + [""]
    out += [
        (
            "Environment files: `spike/perf/results/env/{nxt,jsys0,jsys1,dgx2}.json`. Datasets: "
            "`spike/perf/results/shared/datasets.json`. Report notes: `spike/perf/results/shared/report-notes.json`."
        ),
        "",
    ]
    return out


# -- assembly ----------------------------------------------------------------------------------------------------


def render() -> tuple[str, SelfCheck]:
    recs = Records()
    all_specs = specs(recs)
    chk = SelfCheck()
    check_generators(all_specs, chk)
    check_reports(all_specs, chk)
    check_t7(recs, chk)
    check_invariants(recs, chk)
    models = git_models(recs)
    check_d6_model(models, chk)
    missing: list[str] = []
    gen: dict[str, list[str]] = {
        "sources": gen_sources(recs, chk),
        "verdict_overview": gen_overview(all_specs),
        "verdict_detail": gen_detail(all_specs),
        "t7": gen_t7(recs),
        "measurements": gen_measurements(recs, missing),
        "scaling": gen_scaling(recs),
        "workers": gen_workers(recs),
        "d4": gen_d4(recs),
        "d6": gen_d6(models),
        "d2b": gen_d2b(recs, all_specs),
        "u5": gen_u5(recs),
        "d5o": gen_d5o(recs, all_specs),
        "sizing": gen_sizing(recs, all_specs, models),
        "caveat_sqlite": gen_caveat_sqlite(recs),
        "caveat_memory": gen_caveat_memory(recs),
        "caveat_load": gen_load(recs),
        "sources_list": gen_sources_list(recs),
        **gen_evidence(all_specs),
    }
    for m in missing:
        chk.fail(f"RM 13 cell without a value: {m}")
    text = PROSE.read_text(encoding="utf-8")
    used = set()

    def sub(m: re.Match[str]) -> str:
        key = m.group(1)
        if key not in gen:
            chk.fail(f"unknown placeholder {{{{gen:{key}}}}} in {PROSE.name}")
            return ""
        used.add(key)
        return "\n".join(gen[key]).rstrip("\n")

    text = re.sub(r"^\{\{gen:([a-z0-9_]+)\}\}$", sub, text, flags=re.MULTILINE)
    for key in sorted(set(gen) - used):
        chk.fail(f"generated block {key} not placed in {PROSE.name}")
    text = re.sub(r"\n{3,}", "\n\n", text).rstrip("\n") + "\n"
    return text, chk


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    ap.add_argument("--check", action="store_true", help="exit 1 if comparison.md is not up to date")
    args = ap.parse_args()
    text, chk = render()
    if chk.errors:
        print(f"SELF-CHECK FAILED ({len(chk.errors)} problems):", file=sys.stderr)
        for e in chk.errors[:50]:
            print(f"  {e}", file=sys.stderr)
        return 1
    print(
        f"self-check: {chk.cells} verdict cells, {chk.rows} summary rows equal; {len(text.encode())} bytes",
        file=sys.stderr,
    )
    if args.check:
        old = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if old != text:
            print(f"{OUT.name} is not up to date", file=sys.stderr)
            return 1
        return 0
    OUT.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
