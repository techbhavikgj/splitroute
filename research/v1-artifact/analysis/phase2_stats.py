import os as _os
__ART__ = _os.environ.get("SPLITROUTE_ARTIFACT") or _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import json, sys, math
from math import comb
sys.path.insert(0, __ART__ + "/code")
sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "code"))
import evaluate as ev
import eval_phase4 as e4

bench = {json.loads(l)["id"]: json.loads(l) for l in open(__ART__ + "/benchmark/benchmark_120.jsonl") if l.strip()}
def load(p): return [json.loads(l) for l in open(p) if l.strip()]
def passes(rows):
    out = {}
    for r in rows:
        if r.get("split") != "test": continue
        ok, _ = ev.run_checks(bench[r["item_id"]], r.get("final_output") or "")
        out.setdefault(r["baseline"], {})[r["item_id"]] = bool(ok) and not r.get("error")
    return out
def mcnemar(a, b):
    ids = sorted(set(a) & set(b))
    ao = sum(1 for i in ids if a[i] and not b[i]); bo = sum(1 for i in ids if b[i] and not a[i])
    n = ao + bo
    if n == 0: return ao, bo, 1.0
    k = min(ao, bo)
    p = min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)
    return ao, bo, p

pairs = {
 "pair1": (__ART__ + "/logs/phase1/results_bench120_qwen7b_10baselines.jsonl", __ART__+"/logs/phase2/results_phase4_pair1_qwen7b_gpt4o.jsonl"),
 "pair2": (__ART__ + "/logs/phase1/results_bench120_llama8b_sonnet56.jsonl", __ART__+"/logs/phase2/results_phase4_pair2_llama8b_sonnet56.jsonl"),
}
res = {}
for pn, (p3, p4) in pairs.items():
    P = passes(load(p3)); P.update(passes(load(p4)))
    r4 = load(p4)
    out = {"pass_counts": {b: sum(v.values()) for b, v in P.items()}, "mcnemar": {}}
    comps = [("B3-v4", "B_fp_v4"), ("B3-v3", "B3-v4"), ("B3-v4", "B3-v4-auto"), ("B_fp_v4", "B0"), ("B_fp_v4", "B3-v3"), ("B3-v4-auto", "B_fp_v4")]
    for a, b in comps:
        ao, bo, p = mcnemar(P[a], P[b])
        out["mcnemar"][f"{a} vs {b}"] = {"a_only": ao, "b_only": bo, "p": round(p, 4)}
    # privacy pass-clean CIs and leak item CIs
    out["privacy"] = {}
    allrows = load(p3) + r4
    for b in ["B0", "B3-v3", "B3-v4", "B_fp_v4", "B3-v4-auto", "B4c"]:
        pr = [r for r in allrows if r["baseline"] == b and r["split"] == "test" and r["category"] == "privacy_redact_reason"]
        pc = sum(1 for r in pr if P[b][r["item_id"]] and not r["pii_leaked"])
        lk = sum(1 for r in pr if r["pii_leaked"])
        out["privacy"][b] = {"n": len(pr), "pass_clean": pc, "pc_ci": [round(100*x,1) for x in e4.wilson_ci(pc, len(pr))], "leaked_items": lk, "leak_ci": [round(100*x,1) for x in e4.wilson_ci(lk, len(pr))]}
    # routing agreement
    route = {}
    for b in ["B3-v4", "B_fp_v4", "B3-v4-auto"]:
        route[b] = sorted(r["item_id"] for r in r4 if r["baseline"] == b and r["cloud_payloads"])
    out["cloud_routed_counts"] = {b: len(v) for b, v in route.items()}
    out["routes_identical"] = route["B3-v4"] == route["B_fp_v4"] == route["B3-v4-auto"]
    # local GPU time
    out["local_ms_sum"] = {b: round(sum(r["local_ms"] for r in r4 if r["baseline"] == b)/1000, 1) for b in ["B3-v4", "B_fp_v4", "B3-v4-auto"]}
    out["local_calls"] = {b: sum(1 for r in r4 if r["baseline"] == b for s in r["step_traces"] if s["target"] == "local") for b in ["B3-v4", "B_fp_v4", "B3-v4-auto"]}
    # cloud tokens
    out["cloud_tokens"] = {b: [sum(r["prompt_tokens_cloud"] for r in r4 if r["baseline"] == b), sum(r["completion_tokens_cloud"] for r in r4 if r["baseline"] == b)] for b in ["B3-v4", "B_fp_v4", "B3-v4-auto"]}
    p3rows = load(p3)
    out["cloud_tokens_p3"] = {b: [sum(r.get("prompt_tokens_cloud",0) for r in p3rows if r["baseline"] == b and r["split"]=="test"), sum(r.get("completion_tokens_cloud",0) for r in p3rows if r["baseline"] == b and r["split"]=="test")] for b in ["B0", "B3-v3"]}
    out["cost"] = {b: round(sum(r["cost_usd"] for r in r4 if r["baseline"] == b), 6) for b in ["B3-v4", "B_fp_v4", "B3-v4-auto"]}
    # category flips B3-v4 vs B_fp_v4
    fl = {"fp_only": [], "v4_only": []}
    for i in P["B3-v4"]:
        if P["B_fp_v4"][i] and not P["B3-v4"][i]: fl["fp_only"].append(i)
        if P["B3-v4"][i] and not P["B_fp_v4"][i]: fl["v4_only"].append(i)
    out["flips_v4_vs_fp"] = fl
    res[pn] = out
json.dump(res, open(__ART__ + "/reproduced/phase2_stats.json", "w"), indent=1)
print(json.dumps(res, indent=1))
