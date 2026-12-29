#!/usr/bin/env python3
"""Offline analysis for the v1 exploratory preprint: leakage CIs (item/identifier,
conditional on cloud routing), paired bootstrap CIs, privacy-item accuracy,
end-to-end cost incl. GPU rental. Reads saved logs only; no model calls."""
import os as _os
__ART__ = _os.environ.get("SPLITROUTE_ARTIFACT") or _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import json, math, random, sys, os
from collections import defaultdict
ROOT = __ART__ + ""
sys.path.insert(0, os.path.join(ROOT, "code"))
import evaluate as ev

bench = {json.loads(l)["id"]: json.loads(l) for l in open(f"{ROOT}/benchmark/benchmark_120.jsonl") if l.strip()}
def load(p): return [json.loads(l) for l in open(p) if l.strip()]

def wilson(k, n, z=1.959963984540054):
    if n == 0: return (None, None)
    p = k / n
    d = 1 + z*z/n
    c = (p + z*z/(2*n)) / d
    h = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / d
    return (round(100*max(0, c-h), 1), round(100*min(1, c+h), 1))

pairs = {
 "pair1": (f"{ROOT}/logs/phase1/results_bench120_qwen7b_10baselines.jsonl", f"{ROOT}/logs/phase2/results_phase4_pair1_qwen7b_gpt4o.jsonl"),
 "pair2": (f"{ROOT}/logs/phase1/results_bench120_llama8b_sonnet56.jsonl", f"{ROOT}/logs/phase2/results_phase4_pair2_llama8b_sonnet56.jsonl"),
}
out = {}
for pn, (p3, p4) in pairs.items():
    rows = [r for r in load(p3) + load(p4) if r.get("split") == "test"]
    by = defaultdict(dict)
    for r in rows:
        ok, _ = ev.run_checks(bench[r["item_id"]], r.get("final_output") or "")
        r["_pass"] = bool(ok) and not r.get("error")
        by[r["baseline"]][r["item_id"]] = r
    res = {"n_items": {b: len(v) for b, v in by.items()}}
    # leakage
    leak = {}
    for b, items in by.items():
        priv = [r for i, r in items.items() if bench[i]["category"] == "privacy_redact_reason"]
        routed = [r for r in priv if (r.get("cloud_payload_text") or "").strip() or r.get("prompt_tokens_cloud", 0) > 0]
        li = sum(1 for r in priv if r.get("pii_leaked_tokens"))
        li_r = sum(1 for r in routed if r.get("pii_leaked_tokens"))
        tok_total = sum(len(bench[r["item_id"]]["sensitive_tokens"]) for r in priv)
        tok_routed = sum(len(bench[r["item_id"]]["sensitive_tokens"]) for r in routed)
        tok_leak = sum(len(r.get("pii_leaked_tokens") or []) for r in priv)
        passed = sum(1 for r in priv if r["_pass"])
        clean_pass = sum(1 for r in priv if r["_pass"] and not r.get("pii_leaked_tokens"))
        leak[b] = dict(priv_items=len(priv), routed=len(routed), leak_items=li, leak_items_ci=wilson(li, len(priv)),
                       leak_items_routed=li_r, cond_ci=wilson(li_r, len(routed)),
                       tok_total=tok_total, tok_routed=tok_routed, tok_leak=tok_leak,
                       tok_ci=wilson(tok_leak, tok_total), tok_cond_ci=wilson(tok_leak, tok_routed),
                       priv_pass=passed, priv_pass_ci=wilson(passed, len(priv)), clean_pass=clean_pass,
                       leaked_ids=sorted(r["item_id"] for r in priv if r.get("pii_leaked_tokens")))
    res["leak"] = leak
    # overall pass and clean success
    ov = {}
    for b, items in by.items():
        p = sum(1 for r in items.values() if r["_pass"])
        clean = sum(1 for r in items.values() if r["_pass"] and not r.get("pii_leaked_tokens"))
        ov[b] = dict(pass_=p, clean=clean, api=round(sum(r["cost_usd"] for r in items.values()), 6),
                     local_s=round(sum(r.get("local_ms", 0) for r in items.values())/1000, 1),
                     total_s=round(sum(r.get("total_ms", 0) for r in items.values())/1000, 1),
                     cloud_s=round(sum(r.get("cloud_ms", 0) for r in items.values())/1000, 1),
                     ner_s=round(sum(float(r.get("ner_ms") or 0) for r in items.values())/1000, 3),
                     local_calls=sum(1 for r in items.values() for s in r["step_traces"] if s["target"] == "local"),
                     cloud_in=sum(r.get("prompt_tokens_cloud", 0) for r in items.values()),
                     cloud_out=sum(r.get("completion_tokens_cloud", 0) for r in items.values()))
    res["overall"] = ov
    # paired bootstrap
    rng = random.Random(20261229)
    ids = sorted(next(iter(by.values())).keys())
    B = 10000
    boots = {}
    comps = [("B_fp_v4","B3-v4"),("B_fp_v4","B3-v3"),("B_fp_v4","B0"),("B3-v4","B3-v3"),("B3-v3","B0"),("B3-v3","B1"),("B_fp_v4","B3-v4-auto"),("B3-v4-auto","B3-v4")]
    for a, b in comps:
        if a not in by or b not in by: continue
        d = [int(by[a][i]["_pass"]) - int(by[b][i]["_pass"]) for i in ids]
        dc = [int(by[a][i]["_pass"] and not by[a][i].get("pii_leaked_tokens")) - int(by[b][i]["_pass"] and not by[b][i].get("pii_leaked_tokens")) for i in ids]
        cost_d = [by[a][i]["cost_usd"] - by[b][i]["cost_usd"] for i in ids]
        lat_a = [by[a][i]["total_ms"]/1000 for i in ids]; lat_b = [by[b][i]["total_ms"]/1000 for i in ids]
        n = len(ids)
        sd, sc, scost, slat = [], [], [], []
        for _ in range(B):
            idx = [rng.randrange(n) for _ in range(n)]
            sd.append(sum(d[j] for j in idx)/n)
            sc.append(sum(dc[j] for j in idx)/n)
            scost.append(sum(cost_d[j] for j in idx))
            la = sorted(lat_a[j] for j in idx); lb = sorted(lat_b[j] for j in idx)
            slat.append(la[n//2] - lb[n//2])
        def ci(v):
            v = sorted(v); return (round(v[int(0.025*B)], 4), round(v[int(0.975*B)-1], 4))
        boots[f"{a} - {b}"] = dict(diff_pp=round(100*sum(d)/n, 1), ci_pp=tuple(round(100*x, 1) for x in ci(sd)),
                                   clean_diff_pp=round(100*sum(dc)/n, 1), clean_ci_pp=tuple(round(100*x, 1) for x in ci(sc)),
                                   cost_diff=round(sum(cost_d), 4), cost_ci=ci(scost),
                                   p50_diff_s=round(sorted(lat_a)[n//2]-sorted(lat_b)[n//2], 2), p50_ci=ci(slat))
    res["bootstrap"] = boots
    out[pn] = res
json.dump(out, open(f"{ROOT}/reproduced/analysis_v1.json", "w"), indent=1)
for pn, res in out.items():
    print("=====", pn)
    for b, v in res["leak"].items():
        print(f"{b:12s} priv={v['priv_items']} routed={v['routed']} leak_items={v['leak_items']} {v['leak_items_ci']} routed_leak={v['leak_items_routed']}/{v['routed']} condCI={v['cond_ci']} tok={v['tok_leak']}/{v['tok_total']} tokCI={v['tok_ci']} tok_routed_den={v['tok_routed']} tokCondCI={v['tok_cond_ci']} priv_pass={v['priv_pass']} clean={v['clean_pass']} {v['leaked_ids']}")
    for b, v in res["overall"].items():
        print(f"{b:12s}", v)
    for k, v in res["bootstrap"].items():
        print(k, v)
