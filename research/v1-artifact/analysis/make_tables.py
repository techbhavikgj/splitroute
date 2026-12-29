#!/usr/bin/env python3
"""Write every numbered table of the SplitRoute v1 exploratory preprint as Markdown
and LaTeX, from the regenerated statistics in reproduced/. Offline; no model calls."""
import json, os

ART = os.environ.get("SPLITROUTE_ARTIFACT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(ART, "reproduced")
OUT = os.path.join(R, "tables")
os.makedirs(OUT, exist_ok=True)
S = json.load(open(os.path.join(R, "stats_summary.json")))
A = json.load(open(os.path.join(R, "analysis_v1.json")))
P2 = json.load(open(os.path.join(R, "phase2_stats.json")))
E4 = json.load(open(os.path.join(ART, "logs/phase2/eval_phase4_all.json")))

def ci(lo, hi):
    if lo is None: return "n/a"
    return f"[{lo:.1f}, {hi:.1f}]"

def md_table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "|".join(["---"] * len(header)) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)

def tex_table(header, rows):
    esc = lambda s: str(s).replace("_", "\\_").replace("%", "\\%").replace("^", "")
    out = ["\\begin{tabular}{" + "l" * len(header) + "}", "\\hline", " & ".join(esc(h) for h in header) + " \\\\", "\\hline"]
    out += [" & ".join(esc(c) for c in r) + " \\\\" for r in rows]
    out += ["\\hline", "\\end{tabular}"]
    return "\n".join(out)

tables = []  # (name, caption, header, rows)

def summary_rows(split, pair):
    rows = []
    for r in S[pair][split]["summary"]:
        rows.append([r["baseline"], f'{r["pass_pct"]:.1f}', ci(r["wilson_ci95_low_pct"], r["wilson_ci95_high_pct"]),
                     f'{r["cost_usd"]:.4f}', f'{r["cost_vs_b0_pct"]:+.1f}%', f'{r["p50_latency_s"]:.2f} / {r["p95_latency_s"]:.2f}',
                     f'{r["pii_leak_items"]}/{r["priv_items"]}', f'{r["pii_leak_tokens"]}/{r["pii_total_tokens"]}'])
    return rows
H_SUM = ["Policy", "Pass %", "95% Wilson CI", "API ($)", "vs B0", "p50 / p95 (s)", "Leak items", "Leak tokens"]
tables.append(("table01_pair1_test100", "Table 1: Pair 1 Test-100 results", H_SUM, summary_rows("test100", "pair1")))
tables.append(("table02_pair2_test100", "Table 2: Pair 2 Test-100 results", H_SUM, summary_rows("test100", "pair2")))

rows = []
for pair in ("pair1", "pair2"):
    for m in S[pair]["test100"]["mcnemar"]:
        rows.append([pair, m["pair"], m["a_pass"], m["b_pass"], m["a_only"], m["b_only"], f'{m["p_value_exact"]:.4g}'])
tables.append(("table03_mcnemar_phase1", "Table 3: Paired exact two-sided McNemar tests, Phase 1, Test-100", ["Pair", "Comparison", "A pass", "B pass", "A only", "B only", "p (exact)"], rows))

types = ["person_name", "alphanumeric_id", "phone", "email", "street_address"]
rows = []
for pair in ("pair1", "pair2"):
    for b, v in S[pair]["test100"]["pii_breakdown"].items():
        rows.append([pair, b] + [f'{v["leaked_by_type"].get(t, 0)}/{v["total_by_type"].get(t, 0)}' for t in types])
tables.append(("table04_leak_by_token_type", "Table 4: Test-100 verbatim tokens leaked by token type", ["Pair", "Policy"] + types, rows))

rows = []
for pair in ("pair1", "pair2"):
    for b, v in S[pair]["test100"]["privacy_joint"].items():
        rows.append([pair, b, v["pass_no_leak"], v["pass_leak"], v["fail_no_leak"], v["fail_leak"], f'{v["cloud_leaked"]}/{v["cloud_routed"]}'])
tables.append(("table05_privacy_joint_phase1", "Table 5: Exact 2x2 pass x leak counts on the 20 Test-100 privacy prompts, Phase 1", ["Pair", "Policy", "Pass, no leak", "Pass, leak", "Fail, no leak", "Fail, leak", "Cloud-routed leaked/routed"], rows))

# Phase 2 main tables (Tables 6 and 7): Phase 1 rows plus Phase 2 rows from analysis_v1 overall
def p2_rows(pair):
    rows = []
    ov = A[pair]["overall"]; lk = A[pair]["leak"]
    summ = {r["baseline"]: r for r in S[pair]["test100"]["summary"]}
    for b in ["B0", "B1", "B3-v2", "B3-v3", "B3-v4", "B_fp_v4", "B3-v4-auto", "B4c"]:
        if b not in ov: continue
        o = ov[b]; l = lk[b]
        s = summ.get(b)
        e = E4[pair]["overall"].get(b, {})
        if b in P2B:
            lat = f'{e["p50_s"]:.2f} / {e["p95_s"]:.2f}'
        else:
            lat = f'{s["p50_latency_s"]:.2f} / {s["p95_latency_s"]:.2f}' if s else ""
        rows.append([b, f'{o["pass_"]:.1f}', f'{o["api"]:.4f}', f'{o["clean"]}', f'{l["leak_items"]}/{l["priv_items"]}', f'{l["tok_leak"]}/{l["tok_total"]}', f'{o["local_calls"]}', lat + (" (Phase 2, RTX 4090)" if b in P2B else " (Phase 1, L4)")])
    return rows
P2B = {"B3-v4", "B_fp_v4", "B3-v4-auto"}
H_P2 = ["Policy", "Pass %", "API ($)", "Clean successes", "Leak items", "Leak tokens", "Local calls", "p50 / p95 (s)"]
tables.append(("table06_phase2_pair1", "Table 6: Phase 2 ablations, Pair 1 Test-100", H_P2, p2_rows("pair1")))
tables.append(("table07_phase2_pair2", "Table 7: Phase 2 ablations, Pair 2 Test-100", H_P2, p2_rows("pair2")))

rows = []
for pair in ("pair1", "pair2"):
    for k, v in A[pair]["bootstrap"].items():
        rows.append([pair, k, f'{v["diff_pp"]:+.1f}', ci(*v["ci_pp"]), f'{v["clean_diff_pp"]:+.1f}', ci(*v["clean_ci_pp"]),
                     f'{v["cost_diff"]:+.4f}', f'[{v["cost_ci"][0]:+.4f}, {v["cost_ci"][1]:+.4f}]', f'{v["p50_diff_s"]:+.2f}', f'[{v["p50_ci"][0]:+.2f}, {v["p50_ci"][1]:+.2f}]'])
tables.append(("table08_paired_bootstrap", "Table 8: Exploratory paired differences with percentile bootstrap 95% CIs (10,000 resamples). p50 diff is the difference between the upper middle values (51st of 100 sorted latencies), also used in each bootstrap resample; Tables 6 and 7 use different p50 definitions (Phase 2: 50th value; Phase 1: average of the two middle values).", ["Pair", "Comparison", "Pass diff (pp)", "95% CI", "Clean diff (pp)", "95% CI", "API cost diff ($)", "95% CI", "p50 diff (s)", "95% CI"], rows))

rows = []
comps = list(P2["pair1"]["mcnemar"].keys())
for c in comps:
    r = [c]
    for pair in ("pair1", "pair2"):
        m = P2[pair]["mcnemar"].get(c)
        r += [m["a_only"], m["b_only"], f'{m["p"]:.4f}'] if m else ["", "", ""]
    rows.append(r)
tables.append(("table09_mcnemar_phase2", "Table 9: Exploratory paired exact McNemar tests, Phase 2", ["Comparison (a vs b)", "P1 a-only", "P1 b-only", "P1 p", "P2 a-only", "P2 b-only", "P2 p"], rows))

rows = []
for pair in ("pair1", "pair2"):
    for b in ["B0", "B3-v3", "B3-v4", "B_fp_v4", "B3-v4-auto", "B4c"]:
        v = P2[pair]["privacy"].get(b)
        if not v: continue
        l = A[pair]["leak"][b]
        rows.append([pair, b, v["pass_clean"], ci(*v["pc_ci"]), v["leaked_items"], ci(*v["leak_ci"]), f'{l["tok_leak"]}/{l["tok_total"]}'])
tables.append(("table10_phase2_privacy", "Table 10: Phase 2 privacy 2x2 summary on the 20 Test-100 privacy prompts", ["Pair", "Policy", "Pass, clean", "95% CI", "Leaked items", "95% CI", "Tokens leaked"], rows))

rows = []
for pair in ("pair1", "pair2"):
    for b, l in A[pair]["leak"].items():
        rows.append([pair, b, f'{l["leak_items"]}/{l["priv_items"]}', ci(*l["leak_items_ci"]), f'{l["leak_items_routed"]}/{l["routed"]}', ci(*l["cond_ci"]),
                     f'{l["tok_leak"]}/{l["tok_total"]}', ci(*l["tok_ci"]), f'{l["tok_leak"]}/{l["tok_routed"]}', ci(*l["tok_cond_ci"])])
tables.append(("table11_leakage_item_identifier_ci", "Table 11: Verbatim disclosure at item and identifier level, with Wilson 95% CIs, including intervals conditional on cloud routing", ["Pair", "Policy", "Items leaked", "95% CI", "Items leaked / routed", "Cond. 95% CI", "Identifiers leaked", "95% CI", "Identifiers leaked / routed", "Cond. 95% CI"], rows))

# Table 12 always-on: from eval_phase4_all.json if present
labels = [("cloud_routed_nonpriv", "Non-privacy items routed to the cloud"), ("altered_nonpriv", "Non-privacy payloads altered by the always-on scan"),
          ("regex_hits", "Distinct values masked (regex)"), ("ner_hits", "Distinct values masked (NER)"),
          ("b3v4_nonpriv_pass", "Non-privacy pass: B3-v4"), ("auto_nonpriv_pass", "Non-privacy pass: B3-v4-auto")]
rows = [[lab, E4["pair1"]["auto_fp"].get(k), E4["pair2"]["auto_fp"].get(k)] for k, lab in labels]
tables.append(("table12_always_on", "Table 12: Always-on scanning (B3-v4-auto) versus intent-gated B3-v4 on the 80 non-privacy Test-100 items", ["Metric", "Pair 1", "Pair 2"], rows))

# Tables 13 and 14: end-to-end cost
RATE = {"pair1": {"p1": 0.69, "p2": 0.89}, "pair2": {"p1": 0.69, "p2": 0.89}}
P2B = {"B3-v4", "B_fp_v4", "B3-v4-auto"}
rows = []; scen = []
for pair in ("pair1", "pair2"):
    for b in ["B0", "B3-v3", "B3-v4", "B_fp_v4"]:
        o = A[pair]["overall"][b]
        rate = 0.89 if b in P2B else 0.69
        ded = o["total_s"] * rate / 3600 if b != "B0" else 0.0
        act = o["local_s"] * rate / 3600 if b != "B0" else 0.0
        clean = o["clean"]
        rows.append([pair, b, f'{o["api"]:.4f}', f'{o["total_s"]:.1f}', f'{rate:.2f}' if b != "B0" else "-", f'{ded:.4f}', f'{act:.4f}', f'{o["api"] + ded:.4f}', f'{o["api"] + act:.4f}', clean,
                     f'{o["api"] / clean:.5f}', f'{(o["api"] + ded) / clean:.5f}'])
        if b in ("B0", "B3-v4", "B_fp_v4"):
            scen.append([pair, b] + [x for v in (1000, 10000, 100000) for x in (f'{o["api"] * v / 100:.2f}', f'{(o["api"] + ded) * v / 100:.2f}')])
tables.append(("table13_end_to_end_cost", "Table 13: End-to-end cost per 100 Test-100 prompts and per successful, leak-free request (illustrative accounting from logged times)", ["Pair", "Policy", "API ($)", "Wall (s)", "GPU $/hr", "GPU dedicated ($)", "GPU active-only ($)", "Total dedicated ($)", "Total active-only ($)", "Clean", "API $/clean", "Dedicated $/clean"], rows))
tables.append(("table14_volume_scenarios", "Table 14: Illustrative monthly cost at three request volumes, Test-100 workload mix", ["Pair", "Policy", "1,000 amort.", "1,000 dedic.", "10,000 amort.", "10,000 dedic.", "100,000 amort.", "100,000 dedic."], scen))

tables.append(("table15_all120", "Table 15 (Appendix A): All-120 results", H_SUM, [["pair1"] + r for r in summary_rows("all120", "pair1")] + [["pair2"] + r for r in summary_rows("all120", "pair2")]))
tables[-1] = (tables[-1][0], tables[-1][1], ["Pair"] + H_SUM, tables[-1][3])
tables.append(("table16_dev20", "Table 16 (Appendix A): Dev-20 results", ["Pair"] + H_SUM, [["pair1"] + r for r in summary_rows("dev20", "pair1")] + [["pair2"] + r for r in summary_rows("dev20", "pair2")]))

index = ["# Regenerated tables", ""]
for name, cap, header, rows in tables:
    open(os.path.join(OUT, name + ".md"), "w").write(f"## {cap}\n\n" + md_table(header, rows) + "\n")
    open(os.path.join(OUT, name + ".tex"), "w").write(f"% {cap}\n" + tex_table(header, rows) + "\n")
    index.append(f"- {cap}: `{name}.md`, `{name}.tex`")
open(os.path.join(OUT, "INDEX.md"), "w").write("\n".join(index) + "\n")
print(f"Wrote {len(tables)} tables to {OUT}")
