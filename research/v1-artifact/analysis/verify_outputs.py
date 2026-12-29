#!/usr/bin/env python3
"""Check regenerated statistics against the reference outputs shipped with the artifact."""
import json, os, sys
ART = os.environ.get("SPLITROUTE_ARTIFACT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
pairs = [
    ("reproduced/stats_summary.json", "reference_outputs/stats_summary.json"),
    ("reproduced/phase2_stats.json", "reference_outputs/phase2_stats.json"),
    ("reproduced/analysis_v1.json", "reference_outputs/analysis_v1.json"),
    ("logs/phase2/eval_phase4_all.json", "reference_outputs/eval_phase4_all.json"),
]
bad = 0
for a, b in pairs:
    same = json.load(open(os.path.join(ART, a))) == json.load(open(os.path.join(ART, b)))
    print(("MATCH    " if same else "MISMATCH ") + a)
    bad += not same
figs = ["fig1_pareto", "fig2_pii_leakage", "fig3_category_heatmap", "fig4_architecture", "fig5_phase2_ablations", "fig6_two_architectures"]
for f in figs:
    for ext in ("pdf", "png"):
        p = os.path.join(ART, "figures", f + "." + ext)
        ok = os.path.exists(p) and os.path.getsize(p) > 1000
        bad += not ok
        if not ok: print("MISSING  " + p)
print("figures present:" , all(os.path.exists(os.path.join(ART, "figures", f + ".pdf")) for f in figs))
tables = [t for t in os.listdir(os.path.join(ART, "reproduced/tables")) if t.endswith(".md")]
print("table files:", len(tables))
sys.exit(1 if bad else 0)
