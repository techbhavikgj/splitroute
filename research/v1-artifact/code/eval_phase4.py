#!/usr/bin/env python3
"""Comprehensive Phase 4 evaluation script for SplitRoute Test-100 ablations.
Imports exact verifiable check logic from __ART__/evaluate.py.
"""
from __future__ import annotations

import os as _os
__ART__ = _os.environ.get("SPLITROUTE_ARTIFACT") or _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import json
import math
import os
import re
import sys
from collections import defaultdict

sys.path.insert(0, __ART__ + "/code")
import evaluate as ev  # noqa: E402


def wilson_ci(k: int, n: int, z: float = 1.959963984540054):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = (z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def pctile(vals, p):
    if not vals:
        return None
    s = sorted(vals)
    idx = min(len(s) - 1, int(math.floor(p * (len(s) - 1))))
    return s[idx]


def classify_pii_token(tok: str) -> str:
    t = tok.strip()
    if "@" in t:
        return "email"
    if re.search(r"\b(?:Ave|St|Rd|Blvd|Ln|Dr|Ct|Way|Pl|Ter|Cir|Sq|Pkwy|Hwy|Apt|Unit|Suite|Street|Avenue|Road|Lane|Drive)\b", t, re.I):
        return "address"
    if re.match(r"^[A-Z]{2,6}(?:-[A-Z0-9]{1,10})+$", t) or re.match(r"^\d{3}-\d{2}-\d{4}$", t):
        return "id"
    if re.search(r"\d{3}[\s.-]\d{3,4}", t) or (t.startswith("+") and sum(c.isdigit() for c in t) >= 7):
        return "phone"
    return "person_name"


def load_jsonl(path: str):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def evaluate_pair(pair_label: str, phase3_path: str, phase4_path: str, item_by_id: dict):
    p3 = [r for r in load_jsonl(phase3_path) if r.get("split") == "test"]
    p4 = [r for r in load_jsonl(phase4_path) if r.get("split") == "test"]

    ref_baselines = ["B0", "B1", "B3-v2", "B3-v3", "B4c"]
    p4_baselines = ["B3-v4", "B_fp_v4", "B3-v4-auto"]
    all_rows = [r for r in p3 if r["baseline"] in ref_baselines] + [r for r in p4 if r["baseline"] in p4_baselines]

    for r in all_rows:
        it = item_by_id[r["item_id"]]
        passed, _details = ev.run_checks(it, r.get("final_output") or "")
        r["_pass"] = bool(passed) and not r.get("error")
        r["_cloud_routed"] = bool(r.get("cloud_payloads")) or (r.get("prompt_tokens_cloud", 0) > 0)

    by_b = defaultdict(list)
    for r in all_rows:
        by_b[r["baseline"]].append(r)

    b0_cost = sum(r.get("cost_usd") or 0.0 for r in by_b["B0"])
    order = ref_baselines + p4_baselines

    lines = [f"# {pair_label} — Test-100 Evaluation Summary", ""]
    lines.append("## 1. Overall Metrics (Test-100)")
    lines.append("| Baseline | n | Pass | 95% Wilson CI | Cost ($) | Cost vs B0 | p50 (s) | p95 (s) | NER p50/p95 (ms) | Errs |")
    lines.append("|---|---:|---:|---|---:|---:|---:|---:|---:|---:|")

    summary_json = {"pair": pair_label, "overall": {}, "categories": {}, "privacy_2x2": {}, "pii_by_type": {}, "auto_fp": {}}

    for b in order:
        rs = by_b.get(b, [])
        if not rs:
            continue
        n = len(rs)
        k = sum(1 for r in rs if r["_pass"])
        lo, hi = wilson_ci(k, n)
        cost = sum(r.get("cost_usd") or 0.0 for r in rs)
        cost_vs_b0 = ((cost - b0_cost) / b0_cost * 100.0) if b0_cost > 0 else 0.0
        tot_s = [r.get("total_ms", 0.0) / 1000.0 for r in rs]
        p50 = pctile(tot_s, 0.50)
        p95 = pctile(tot_s, 0.95)
        ner_vals = [r["ner_ms"] for r in rs if (r.get("ner_ms") or 0) > 0]
        ner_str = f"{pctile(ner_vals, 0.5):.1f}/{pctile(ner_vals, 0.95):.1f}" if ner_vals else "-"
        errs = sum(1 for r in rs if r.get("error"))
        lines.append(
            f"| {b} | {n} | {k}/{n} ({100*k/n:.1f}%) | [{100*lo:.1f}%, {100*hi:.1f}%] | "
            f"${cost:.4f} | {cost_vs_b0:+.1f}% | {p50:.2f} | {p95:.2f} | {ner_str} | {errs} |"
        )
        summary_json["overall"][b] = {
            "n": n, "passed": k, "pass_pct": round(100*k/n, 1),
            "ci95": [round(100*lo, 1), round(100*hi, 1)],
            "cost_usd": round(cost, 4), "cost_vs_b0_pct": round(cost_vs_b0, 1),
            "p50_s": round(p50, 2), "p95_s": round(p95, 2),
            "ner_calls": len(ner_vals),
            "ner_p50_ms": round(pctile(ner_vals, 0.5), 2) if ner_vals else None,
            "ner_p95_ms": round(pctile(ner_vals, 0.95), 2) if ner_vals else None,
            "errors": errs,
        }

    cats = ["extract_reason", "summarize_synthesize", "code_format", "classify_analyze", "privacy_redact_reason"]
    lines += ["", "## 2. Pass Rate by Category (20 Test Items Each)"]
    lines.append("| Baseline | " + " | ".join(cats) + " |")
    lines.append("|---|" + "---|" * len(cats))
    for b in order:
        rs = by_b.get(b, [])
        if not rs:
            continue
        row_cells = []
        summary_json["categories"][b] = {}
        for c in cats:
            crs = [r for r in rs if r["category"] == c]
            ck = sum(1 for r in crs if r["_pass"])
            row_cells.append(f"{ck}/{len(crs)} ({100*ck/len(crs):.0f}%)")
            summary_json["categories"][b][c] = {"passed": ck, "n": len(crs)}
        lines.append(f"| {b} | " + " | ".join(row_cells) + " |")

    lines += ["", "## 3. Privacy 2x2 Table (privacy_redact_reason, 20 Test Items, 92 Sensitive Tokens)"]
    lines.append("| Baseline | Pass & Clean | Pass & Leak | Fail & Clean | Fail & Leak | Cloud-Routed | Cond. Leak Rate (Leaked/Cloud) | Tokens Leaked |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for b in order:
        prs = [r for r in by_b.get(b, []) if r["category"] == "privacy_redact_reason"]
        if not prs:
            continue
        pc = sum(1 for r in prs if r["_pass"] and not r.get("pii_leaked"))
        pl = sum(1 for r in prs if r["_pass"] and r.get("pii_leaked"))
        fc = sum(1 for r in prs if not r["_pass"] and not r.get("pii_leaked"))
        fl = sum(1 for r in prs if not r["_pass"] and r.get("pii_leaked"))
        cr = sum(1 for r in prs if r["_cloud_routed"])
        leaked_reqs = pl + fl
        cond = f"{leaked_reqs}/{cr} ({100*leaked_reqs/cr:.1f}%)" if cr > 0 else "0/0 (0.0%)"
        tot_tok = sum(r.get("sensitive_token_count", 0) for r in prs)
        leak_tok = sum(len(r.get("pii_leaked_tokens") or []) for r in prs)
        lines.append(
            f"| {b} | {pc}/20 ({100*pc/20:.0f}%) | {pl} | {fc} | {fl} | {cr}/20 | {cond} | {leak_tok}/{tot_tok} ({100*leak_tok/tot_tok:.1f}%) |"
        )
        summary_json["privacy_2x2"][b] = {
            "pass_clean": pc, "pass_leak": pl, "fail_clean": fc, "fail_leak": fl,
            "cloud_routed": cr, "leaked_reqs": leaked_reqs,
            "cond_leak_pct": round(100*leaked_reqs/cr, 2) if cr > 0 else 0.0,
            "tokens_leaked": leak_tok, "tokens_total": tot_tok,
            "exposure_pct": round(100*leak_tok/tot_tok, 2) if tot_tok else 0.0,
        }

    types = ["person_name", "id", "phone", "email", "address"]
    gt_counts = defaultdict(int)
    for it in item_by_id.values():
        if it.get("split") == "test" and it.get("category") == "privacy_redact_reason":
            for tok in it.get("sensitive_tokens") or []:
                gt_counts[classify_pii_token(tok)] += 1

    lines += ["", "## 4. PII Token Leakage Breakdown by Type (Test-100 Privacy, 92 Tokens)"]
    lines.append("| Baseline | " + " | ".join(f"{t} (/{gt_counts[t]})" for t in types) + " | Total |")
    lines.append("|---|" + "---|" * (len(types) + 1))
    for b in order:
        prs = [r for r in by_b.get(b, []) if r["category"] == "privacy_redact_reason"]
        if not prs:
            continue
        tc = defaultdict(int)
        leaked_examples = []
        for r in prs:
            for tok in r.get("pii_leaked_tokens") or []:
                tc[classify_pii_token(tok)] += 1
                leaked_examples.append((r["item_id"], tok))
        tot_l = sum(tc.values())
        lines.append(f"| {b} | " + " | ".join(str(tc[t]) for t in types) + f" | {tot_l} |")
        summary_json["pii_by_type"][b] = {"counts": dict(tc), "total": tot_l, "examples": leaked_examples}

    nonpriv_v4 = {r["item_id"]: r for r in by_b.get("B3-v4", []) if r["category"] != "privacy_redact_reason"}
    nonpriv_auto = {r["item_id"]: r for r in by_b.get("B3-v4-auto", []) if r["category"] != "privacy_redact_reason"}
    if nonpriv_v4 and nonpriv_auto:
        altered = [r for r in nonpriv_auto.values() if r.get("payload_altered")]
        rehy = [r for r in nonpriv_auto.values() if r.get("rehydrated")]
        cloud_nonpriv = [r for r in nonpriv_auto.values() if r["_cloud_routed"]]
        p_v4 = sum(1 for r in nonpriv_v4.values() if r["_pass"])
        p_auto = sum(1 for r in nonpriv_auto.values() if r["_pass"])
        flips_lost = sorted(iid for iid in nonpriv_v4 if nonpriv_v4[iid]["_pass"] and not nonpriv_auto[iid]["_pass"])
        flips_gained = sorted(iid for iid in nonpriv_v4 if not nonpriv_v4[iid]["_pass"] and nonpriv_auto[iid]["_pass"])
        regex_hits = sum(r.get("regex_replacements", 0) for r in nonpriv_auto.values())
        ner_hits = sum(r.get("ner_replacements", 0) for r in nonpriv_auto.values())
        lines += [
            "",
            "## 5. False-Positive Masking Analysis (B3-v4-auto vs B3-v4 on 80 Non-Privacy Test Items)",
            f"- Non-privacy cloud-routed items: **{len(cloud_nonpriv)}/80**",
            f"- Non-privacy payloads altered by automatic gate: **{len(altered)}/80** ({len(altered)}/{len(cloud_nonpriv)} cloud-routed)",
            f"- Distinct values masked on non-privacy payloads: **{regex_hits} regex**, **{ner_hits} NER** (rehydrated on **{len(rehy)}** items)",
            f"- Non-privacy pass rate: B3-v4 **{p_v4}/80 ({100*p_v4/80:.1f}%)** vs B3-v4-auto **{p_auto}/80 ({100*p_auto/80:.1f}%)** (delta: {p_auto - p_v4:+d})",
            f"- Items passed in B3-v4 but failed in B3-v4-auto: {flips_lost}",
            f"- Items failed in B3-v4 but passed in B3-v4-auto: {flips_gained}",
        ]
        summary_json["auto_fp"] = {
            "cloud_routed_nonpriv": len(cloud_nonpriv),
            "altered_nonpriv": len(altered),
            "regex_hits": regex_hits,
            "ner_hits": ner_hits,
            "rehydrated_items": len(rehy),
            "b3v4_nonpriv_pass": p_v4,
            "auto_nonpriv_pass": p_auto,
            "flips_lost": flips_lost,
            "flips_gained": flips_gained,
            "altered_details": [
                {
                    "item_id": r["item_id"],
                    "category": r["category"],
                    "passed_v4": nonpriv_v4[r["item_id"]]["_pass"],
                    "passed_auto": r["_pass"],
                    "rehydrated": r.get("rehydrated"),
                    "masked_items": r.get("masked_items", []),
                }
                for r in sorted(altered, key=lambda x: x["item_id"])
            ],
        }

    return "\n".join(lines) + "\n", summary_json


def main():
    bench = load_jsonl(__ART__ + "/benchmark/benchmark_120.jsonl")
    item_by_id = {it["id"]: it for it in bench}
    out_dir = __ART__ + "/logs/phase2"

    pairs = [
        (
            "Pair 1 (qwen2.5:7b-instruct + openai/gpt-4o)",
            __ART__ + "/logs/phase1/results_bench120_qwen7b_10baselines.jsonl",
            f"{out_dir}/results_phase4_pair1_qwen7b_gpt4o.jsonl",
            "pair1",
        ),
        (
            "Pair 2 (llama3.1:8b + anthropic/claude-sonnet-5.6)",
            __ART__ + "/logs/phase1/results_bench120_llama8b_sonnet56.jsonl",
            f"{out_dir}/results_phase4_pair2_llama8b_sonnet56.jsonl",
            "pair2",
        ),
    ]

    all_md = []
    all_json = {}
    for label, p3, p4, key in pairs:
        if not os.path.exists(p4):
            print(f"MISSING: {p4}")
            continue
        md, js = evaluate_pair(label, p3, p4, item_by_id)
        with open(f"{out_dir}/eval_{key}_summary.md", "w", encoding="utf-8") as f:
            f.write(md)
        all_md.append(md)
        all_json[key] = js
        print(md)

    with open(f"{out_dir}/eval_phase4_all.json", "w", encoding="utf-8") as f:
        json.dump(all_json, f, indent=2)
    with open(f"{out_dir}/eval_phase4_all.md", "w", encoding="utf-8") as f:
        f.write("\n---\n\n".join(all_md))


if __name__ == "__main__":
    main()
