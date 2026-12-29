#!/usr/bin/env python3
"""Reproducible statistical analysis for the SplitRoute benchmark paper.

Reads benchmark_120.jsonl and the verified Pair 1 / Pair 2 results + per-item
evaluation files, and writes __ART__/reproduced/stats_summary.json.
"""
import os as _os
__ART__ = _os.environ.get("SPLITROUTE_ARTIFACT") or _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import json
import math
import os
import re
from collections import Counter, defaultdict
from scipy.stats import binomtest

ROOT = __ART__ + ""
OUT_PATH = os.path.join(ROOT, "reproduced", "stats_summary.json")

PAIR1_ORDER = ["B0", "B1", "B2", "B2-LLM", "B3", "B3-v2", "B3-v3", "B4a", "B4b", "B4c"]
PAIR2_ORDER = ["B0", "B1", "B2", "B2-LLM", "B3-v2", "B3-v3", "B4c"]
CATEGORIES = [
    "classify_analyze",
    "code_format",
    "extract_reason",
    "privacy_redact_reason",
    "summarize_synthesize",
]
PII_TYPES = ["person_name", "alphanumeric_id", "phone", "email", "street_address"]


def load_jsonl(path):
    with open(path, "r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def wilson_ci(k, n, z=1.959963984540054):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def percentile(vals, q):
    if not vals:
        return 0.0
    s = sorted(vals)
    idx = (len(s) - 1) * q
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
    if lo == hi:
        return s[lo]
    return s[lo] + (s[hi] - s[lo]) * (idx - lo)


def classify_pii_token(tok: str) -> str:
    t = tok.strip()
    if "@" in t and "." in t:
        return "email"
    # Phone numbers: 555-xxxx, +1-..., (xxx) xxx-xxxx, digits with dashes/spaces
    if re.fullmatch(r"[+\d()\s.-]{7,22}", t) and sum(c.isdigit() for c in t) >= 7:
        if re.fullmatch(r"\d{3}-\d{2}-\d{4}", t):
            return "alphanumeric_id"
        return "phone"
    # Street address: starts with house number + street name
    if re.match(r"^\d{1,6}[A-Za-z]?\s+[A-Za-z]", t):
        return "street_address"
    # Alphanumeric ID: contains digits (e.g. CUST-1042, PAT-8831, EMP-2041)
    if re.search(r"\d", t):
        return "alphanumeric_id"
    return "person_name"


def route_kind(row):
    traces = row.get("step_traces") or []
    targets = {s.get("target") for s in traces if s.get("target")}
    if targets == {"local"}:
        return "local_only"
    if targets == {"cloud"}:
        return "cloud_only"
    if "local" in targets and "cloud" in targets:
        return "hybrid"
    if (row.get("cloud_calls") or 0) == 0:
        return "local_only"
    return "cloud_only"


def mcnemar_exact(checks_by_bl, bl_a, bl_b):
    map_a = {r["item_id"]: bool(r["pass"]) for r in checks_by_bl[bl_a]}
    map_b = {r["item_id"]: bool(r["pass"]) for r in checks_by_bl[bl_b]}
    ids = sorted(set(map_a) & set(map_b))
    a_only = sum(1 for i in ids if map_a[i] and not map_b[i])
    b_only = sum(1 for i in ids if map_b[i] and not map_a[i])
    both_pass = sum(1 for i in ids if map_a[i] and map_b[i])
    both_fail = sum(1 for i in ids if (not map_a[i]) and (not map_b[i]))
    n_disc = a_only + b_only
    p_val = 1.0 if n_disc == 0 else float(binomtest(min(a_only, b_only), n_disc, 0.5, alternative="two-sided").pvalue)
    return {
        "pair": f"{bl_a} vs {bl_b}",
        "n": len(ids),
        "a_pass": sum(map_a[i] for i in ids),
        "b_pass": sum(map_b[i] for i in ids),
        "a_only": a_only,
        "b_only": b_only,
        "both_pass": both_pass,
        "both_fail": both_fail,
        "p_value": round(p_val, 6),
        "p_value_exact": p_val,
    }


def analyze_split(bench_by_id, results_rows, checks_rows, baseline_order):
    res_map = {(r["baseline"], r["item_id"]): r for r in results_rows}
    chk_by_bl = defaultdict(list)
    for c in checks_rows:
        chk_by_bl[c["baseline"]].append(c)

    b0_cost = sum((c.get("cost_usd") or 0.0) for c in chk_by_bl["B0"])

    summary_rows = []
    pii_breakdown = {}
    routing_dist = {}
    per_category = {}
    code_breakdown = {}
    privacy_joint = {}
    local_compute = {}

    for bl in baseline_order:
        rows = chk_by_bl[bl]
        n = len(rows)
        n_pass = sum(1 for r in rows if r["pass"])
        lo, hi = wilson_ci(n_pass, n)
        cost = sum((r.get("cost_usd") or 0.0) for r in rows)
        cost_vs_b0 = ((cost - b0_cost) / b0_cost * 100.0) if b0_cost > 0 else 0.0
        lat_s = [r["total_ms"] / 1000.0 for r in rows if not r.get("error")]
        errors = sum(1 for r in rows if r.get("error"))
        cloud_toks = [r.get("cloud_tokens") or 0 for r in rows]

        priv_rows = [r for r in rows if r["category"] == "privacy_redact_reason"]
        priv_items = len(priv_rows)
        leaked_items = sum(1 for r in priv_rows if (r.get("pii_leaked_tokens") or []))
        total_sens_toks = sum(len(bench_by_id[r["item_id"]].get("sensitive_tokens") or []) for r in priv_rows)
        leaked_toks_list = []
        type_totals = Counter()
        type_leaked = Counter()
        for r in priv_rows:
            sens = bench_by_id[r["item_id"]].get("sensitive_tokens") or []
            for t in sens:
                type_totals[classify_pii_token(t)] += 1
            for t in (r.get("pii_leaked_tokens") or []):
                tp = classify_pii_token(t)
                leaked_toks_list.append((r["item_id"], t, tp))
                type_leaked[tp] += 1

        summary_rows.append({
            "baseline": bl,
            "n": n,
            "pass_count": n_pass,
            "pass_pct": round(100.0 * n_pass / n, 1) if n else 0.0,
            "wilson_ci95_low_pct": round(100.0 * lo, 1),
            "wilson_ci95_high_pct": round(100.0 * hi, 1),
            "cost_usd": round(cost, 4),
            "cost_vs_b0_pct": round(cost_vs_b0, 1),
            "mean_cloud_tokens": round(sum(cloud_toks) / n, 1) if n else 0.0,
            "p50_latency_s": round(percentile(lat_s, 0.50), 2),
            "p95_latency_s": round(percentile(lat_s, 0.95), 2),
            "errors": errors,
            "priv_items": priv_items,
            "pii_leak_items": leaked_items,
            "pii_leak_items_pct": round(100.0 * leaked_items / priv_items, 1) if priv_items else 0.0,
            "pii_leak_tokens": len(leaked_toks_list),
            "pii_total_tokens": total_sens_toks,
            "pii_leak_tokens_pct": round(100.0 * len(leaked_toks_list) / total_sens_toks, 1) if total_sens_toks else 0.0,
        })

        pii_breakdown[bl] = {
            "total_by_type": {k: type_totals.get(k, 0) for k in PII_TYPES},
            "leaked_by_type": {k: type_leaked.get(k, 0) for k in PII_TYPES},
            "leaked_tokens": [{"item_id": iid, "token": tok, "type": tp} for iid, tok, tp in leaked_toks_list],
        }

        rc = Counter()
        rc_priv = Counter()
        for r in rows:
            raw = res_map.get((bl, r["item_id"]), {})
            rk = route_kind(raw)
            rc[rk] += 1
            if r["category"] == "privacy_redact_reason":
                rc_priv[rk] += 1
        routing_dist[bl] = {
            "all": {k: rc.get(k, 0) for k in ["local_only", "hybrid", "cloud_only"]},
            "privacy_redact_reason": {k: rc_priv.get(k, 0) for k in ["local_only", "hybrid", "cloud_only"]},
        }

        per_category[bl] = {}
        for cat in CATEGORIES:
            crows = [r for r in rows if r["category"] == cat]
            cp = sum(1 for r in crows if r["pass"])
            per_category[bl][cat] = {
                "pass_count": cp,
                "n": len(crows),
                "pass_pct": round(100.0 * cp / len(crows), 1) if crows else 0.0,
            }

        code_rows = [r for r in rows if r["category"] == "code_format" and r.get("unit_tests") is not None]
        if code_rows:
            ut_pass = sum(1 for r in code_rows if r["unit_tests"].get("all_passed"))
            fmt_ok = sum(1 for r in code_rows if r.get("format_ok"))
            both = sum(1 for r in code_rows if r["pass"])
            code_breakdown[bl] = {
                "n": len(code_rows),
                "unit_test_pass_pct": round(100.0 * ut_pass / len(code_rows), 1),
                "format_ok_pct": round(100.0 * fmt_ok / len(code_rows), 1),
                "both_pct": round(100.0 * both / len(code_rows), 1),
            }


        # Exact 2x2 pass x leak on privacy_redact_reason + conditional cloud-routed leak rate
        p_no_leak = 0
        p_leak = 0
        f_no_leak = 0
        f_leak = 0
        cloud_routed = 0
        cloud_leaked = 0
        for r in priv_rows:
            raw = res_map.get((bl, r["item_id"]), {})
            rk = route_kind(raw)
            has_leak = bool(r.get("pii_leaked_tokens") or [])
            passed = bool(r["pass"])
            if passed and not has_leak:
                p_no_leak += 1
            elif passed and has_leak:
                p_leak += 1
            elif (not passed) and not has_leak:
                f_no_leak += 1
            else:
                f_leak += 1
            if rk != "local_only":
                cloud_routed += 1
                if has_leak:
                    cloud_leaked += 1
        l_lo, l_hi = wilson_ci(leaked_items, priv_items)
        privacy_joint[bl] = {
            "n_priv": priv_items,
            "pass_no_leak": p_no_leak,
            "pass_no_leak_pct": round(100.0 * p_no_leak / priv_items, 1) if priv_items else 0.0,
            "pass_leak": p_leak,
            "fail_no_leak": f_no_leak,
            "fail_leak": f_leak,
            "cloud_routed": cloud_routed,
            "cloud_leaked": cloud_leaked,
            "cloud_leaked_pct": round(100.0 * cloud_leaked / cloud_routed, 2) if cloud_routed else 0.0,
            "leak_item_wilson_ci95_low_pct": round(100.0 * l_lo, 1),
            "leak_item_wilson_ci95_high_pct": round(100.0 * l_hi, 1),
        }

        # Local GPU active step time & wall-clock time
        local_ms = 0.0
        wall_ms = 0.0
        for r in rows:
            raw = res_map.get((bl, r["item_id"]), {})
            wall_ms += float(r.get("total_ms") or 0.0)
            for st in (raw.get("step_traces") or []):
                if st.get("target") == "local":
                    local_ms += float(st.get("latency_ms") or 0.0)
        local_s = local_ms / 1000.0
        wall_s = wall_ms / 1000.0
        local_compute[bl] = {
            "local_gpu_s": round(local_s, 1),
            "total_wall_s": round(wall_s, 1),
            "active_gpu_cost_usd_at_069_hr": round(local_s / 3600.0 * 0.69, 4),
            "wall_gpu_cost_usd_at_069_hr": round(wall_s / 3600.0 * 0.69, 4),
        }

    comparisons = [
        ("B3-v3", "B0"),
        ("B3-v3", "B1"),
        ("B3-v3", "B2"),
        ("B3-v3", "B2-LLM"),
        ("B3-v3", "B3-v2"),
        ("B3-v3", "B4c"),
        ("B2-LLM", "B0"),
        ("B4c", "B0"),
    ]
    if "B3" in baseline_order:
        comparisons.append(("B3-v3", "B3"))
        comparisons.append(("B3-v2", "B3"))
    mcnemar = [mcnemar_exact(chk_by_bl, a, b) for a, b in comparisons]

    return {
        "summary": summary_rows,
        "mcnemar": mcnemar,
        "pii_breakdown": pii_breakdown,
        "routing_distribution": routing_dist,
        "per_category": per_category,
        "code_breakdown": code_breakdown,
        "privacy_joint": privacy_joint,
        "local_compute": local_compute,
    }


def main():
    bench = load_jsonl(os.path.join(ROOT, "benchmark/benchmark_120.jsonl"))
    bench_by_id = {it["id"]: it for it in bench}

    tok_inv = {"all": Counter(), "test": Counter(), "dev": Counter()}
    tok_samples = defaultdict(list)
    for it in bench:
        sp = it["split"]
        for tok in (it.get("sensitive_tokens") or []):
            tp = classify_pii_token(tok)
            tok_inv["all"][tp] += 1
            tok_inv[sp][tp] += 1
            if len(tok_samples[tp]) < 5:
                tok_samples[tp].append(tok)

    p1_res = load_jsonl(os.path.join(ROOT, "logs/phase1/results_bench120_qwen7b_10baselines.jsonl"))
    p2_res = load_jsonl(os.path.join(ROOT, "logs/phase1/results_bench120_llama8b_sonnet56.jsonl"))

    p1 = {
        "name": "Pair 1: qwen2.5:7b-instruct + openai/gpt-4o",
        "local_model": "qwen2.5:7b-instruct",
        "cloud_model": "openai/gpt-4o",
        "cloud_pricing_per_1m": {"input_usd": 2.50, "output_usd": 10.00},
        "total_rows": len(p1_res),
        "test100": analyze_split(
            bench_by_id, p1_res,
            load_jsonl(os.path.join(ROOT, "logs/phase1/eval_bench120_10b_test100/per_item_checks.jsonl")),
            PAIR1_ORDER,
        ),
        "all120": analyze_split(
            bench_by_id, p1_res,
            load_jsonl(os.path.join(ROOT, "logs/phase1/eval_bench120_10b_all/per_item_checks.jsonl")),
            PAIR1_ORDER,
        ),
        "dev20": analyze_split(
            bench_by_id, p1_res,
            load_jsonl(os.path.join(ROOT, "logs/phase1/eval_bench120_10b_dev20/per_item_checks.jsonl")),
            PAIR1_ORDER,
        ),
    }

    p2 = {
        "name": "Pair 2: llama3.1:8b + anthropic/claude-sonnet-5.6",
        "local_model": "llama3.1:8b",
        "cloud_model": "anthropic/claude-sonnet-5.6",
        "cloud_pricing_per_1m": {"input_usd": 2.00, "output_usd": 10.00},
        "total_rows": len(p2_res),
        "test100": analyze_split(
            bench_by_id, p2_res,
            load_jsonl(os.path.join(ROOT, "logs/phase1/eval_bench120_pair2_test100/per_item_checks.jsonl")),
            PAIR2_ORDER,
        ),
        "all120": analyze_split(
            bench_by_id, p2_res,
            load_jsonl(os.path.join(ROOT, "logs/phase1/eval_bench120_pair2_all/per_item_checks.jsonl")),
            PAIR2_ORDER,
        ),
        "dev20": analyze_split(
            bench_by_id, p2_res,
            load_jsonl(os.path.join(ROOT, "logs/phase1/eval_bench120_pair2_dev20/per_item_checks.jsonl")),
            PAIR2_ORDER,
        ),
    }

    b4c_scrub_stats = {}
    for label, rows in [("pair1", p1_res), ("pair2", p2_res)]:
        priv_test = [r for r in rows if r["baseline"] == "B4c" and r["category"] == "privacy_redact_reason" and r["split"] == "test"]
        priv_all = [r for r in rows if r["baseline"] == "B4c" and r["category"] == "privacy_redact_reason"]
        def _cnt(sub):
            n_items = 0
            n_toks = 0
            for r in sub:
                for note in (r.get("notes") or []):
                    m = re.search(r"deterministic scrub removed (\d+) missed token", note)
                    if m:
                        n_items += 1
                        n_toks += int(m.group(1))
            return {"items_needing_oracle_scrub": n_items, "total_items": len(sub), "tokens_caught_by_oracle_scrub": n_toks}
        b4c_scrub_stats[label] = {"test100": _cnt(priv_test), "all120": _cnt(priv_all)}

    out = {
        "benchmark": {
            "total_items": len(bench),
            "dev_items": sum(1 for it in bench if it["split"] == "dev"),
            "test_items": sum(1 for it in bench if it["split"] == "test"),
            "categories": {c: sum(1 for it in bench if it["category"] == c) for c in CATEGORIES},
            "difficulty": dict(Counter(it["difficulty"] for it in bench)),
            "sensitive_tokens_by_type": {k: {t: v.get(t, 0) for t in PII_TYPES} for k, v in tok_inv.items()},
            "sensitive_tokens_totals": {k: sum(v.values()) for k, v in tok_inv.items()},
            "sensitive_token_samples": dict(tok_samples),
        },
        "b4c_oracle_scrub_stats": b4c_scrub_stats,
        "pair1": p1,
        "pair2": p2,
    }

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"Wrote {OUT_PATH}")
    print("SENSITIVE TOKENS BY TYPE:", json.dumps(out["benchmark"]["sensitive_tokens_by_type"]))
    print("SAMPLES:", json.dumps(out["benchmark"]["sensitive_token_samples"]))

    print("\n=== PII LEAKAGE BY TYPE (TEST-100) ===")
    for plabel, pdata in [("PAIR 1", p1["test100"]), ("PAIR 2", p2["test100"])]:
        print(f"--- {plabel} ---")
        for bl, pb in pdata["pii_breakdown"].items():
            tot = sum(pb["leaked_by_type"].values())
            print(f"  {bl:8s}: total={tot:2d} | {pb['leaked_by_type']}")

    print("\n=== PER-CATEGORY PASS % (TEST-100) ===")
    for plabel, pdata in [("PAIR 1", p1["test100"]), ("PAIR 2", p2["test100"])]:
        print(f"--- {plabel} ---")
        for bl, pc in pdata["per_category"].items():
            vals = " | ".join(f"{c[:5]}={pc[c]['pass_pct']:5.1f}%" for c in CATEGORIES)
            print(f"  {bl:8s}: {vals}")

    print("\n=== ROUTING DISTRIBUTION (TEST-100) ===")
    for plabel, pdata in [("PAIR 1", p1["test100"]), ("PAIR 2", p2["test100"])]:
        print(f"--- {plabel} ---")
        for bl, rd in pdata["routing_distribution"].items():
            print(f"  {bl:8s}: all={rd['all']} | priv={rd['privacy_redact_reason']}")

    print("\n=== PAIR 2 B3-v3 LEAKED TOKENS (TEST-100) ===")
    for item in p2["test100"]["pii_breakdown"]["B3-v3"]["leaked_tokens"]:
        print(" ", item)

if __name__ == "__main__":
    main()
