import json, sys, collections, statistics
for p in sys.argv[1:]:
    st = collections.Counter(); loads = {}; jobs=set(); bad=[]; pc=collections.Counter(); gna=collections.Counter(); pss=0; ts=[]
    for line in open(p):
        r = json.loads(line); st[r["status"]] += 1
        pr = r["params"]; jid = pr["job_id"]; jobs.add(jid); ts.append(r["timestamp"])
        if pr.get("machine_load"): loads[jid] = pr["machine_load"]["load1"]
        rt = pr.get("runtime") or {}
        pc[rt.get("processor_count")] += 1; gna[str(rt.get("gc_no_affinitize"))] += 1
        if pr.get("peak_pss_bytes"): pss = max(pss, pr["peak_pss_bytes"])
        if r["status"] != "ok": bad.append((r["status"], r["measurement"], r["variant"], r["lib"], r["size"], r["ratio"], r["shard_chars"], r["run"], r["reason"]))
    l = list(loads.values())
    print(p); print(" status", dict(st), "jobs", len(jobs))
    print(" load1 mean %.2f max %.2f" % (statistics.mean(l), max(l)) if l else " no load")
    print(" processor_count", dict(pc), "gc_no_affinitize", dict(gna), "max peak_pss GiB %.2f" % (pss/2**30))
    print(" first/last ts", min(ts), max(ts))
    for b in bad[:50]: print(" ", b)
