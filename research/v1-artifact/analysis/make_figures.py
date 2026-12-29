#!/usr/bin/env python3
"""Generate publication-quality 300-DPI PNG and vector PDF figures for the SplitRoute paper."""
import os as _os
__ART__ = _os.environ.get("SPLITROUTE_ARTIFACT") or _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import json
import os
import numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.colors import LinearSegmentedColormap

ROOT = __ART__ + ""
STATS_PATH = os.path.join(ROOT, "reproduced", "stats_summary.json")
FIG_DIR = os.path.join(ROOT, "figures")
os.makedirs(FIG_DIR, exist_ok=True)

with open(STATS_PATH, "r", encoding="utf-8") as f:
    STATS = json.load(f)

# Global typography & style
mpl.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9.5,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "axes.labelsize": 10,
    "xtick.labelsize": 8.8,
    "ytick.labelsize": 8.8,
    "legend.fontsize": 8.5,
    "figure.titlesize": 12.5,
    "figure.titleweight": "bold",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.12,
})

# Green (0% leak) -> Amber (50% leak) -> Crimson (100% leak)
PRIV_CMAP = LinearSegmentedColormap.from_list(
    "priv_leak", ["#1b9e77", "#e6ab02", "#d95f02", "#c0392b"]
)


def save_fig(fig, stem):
    fig.savefig(os.path.join(FIG_DIR, f"{stem}.png"), dpi=300)
    fig.savefig(os.path.join(FIG_DIR, f"{stem}.pdf"))
    plt.close(fig)
    print(f"Saved {stem}.png and {stem}.pdf")


# =============================================================================
# Figure 1: Cost-Quality-Privacy Pareto Frontier (Two Panels)
# =============================================================================
def make_fig1():
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 5.1), sharey=True)
    fig.subplots_adjust(wspace=0.14, right=0.89)

    offsets_p1 = {
        "B0": (-10, 10, "right"),
        "B1": (8, -4, "left"),
        "B2": (8, -10, "left"),
        "B2-LLM": (-8, 10, "right"),
        "B3": (8, 4, "left"),
        "B3-v2": (-10, -14, "right"),
        "B3-v3": (-10, 10, "right"),
        "B4a": (-8, 13, "right"),
        "B4b": (8, -12, "left"),
        "B4c": (-6, -15, "right"),
    }
    offsets_p2 = {
        "B0": (-10, 9, "right"),
        "B1": (8, -4, "left"),
        "B2": (8, 4, "left"),
        "B2-LLM": (-10, 10, "right"),
        "B3-v2": (8, 10, "left"),
        "B3-v3": (-10, -13, "right"),
        "B4c": (-6, -14, "right"),
    }

    panels = [
        (axes[0], STATS["pair1"]["test100"]["summary"], "Pair 1: qwen2.5:7b-instruct + gpt-4o", offsets_p1, 134),
        (axes[1], STATS["pair2"]["test100"]["summary"], "Pair 2: llama3.1:8b + claude-sonnet-5.6", offsets_p2, 118),
    ]

    norm = mpl.colors.Normalize(vmin=0, vmax=100)
    sc = None

    for ax, rows, title, offsets, xmax in panels:
        ax.axvline(100.0, color="#888888", linestyle="--", linewidth=0.9, alpha=0.7, zorder=1)
        ax.grid(True, linestyle=":", linewidth=0.6, alpha=0.55, zorder=0)

        for r in rows:
            bl = r["baseline"]
            x = 100.0 + r["cost_vs_b0_pct"]
            y = r["pass_pct"]
            yerr_lo = y - r["wilson_ci95_low_pct"]
            yerr_hi = r["wilson_ci95_high_pct"] - y
            leak = r["pii_leak_tokens_pct"]
            color = PRIV_CMAP(norm(leak))

            ax.errorbar(
                x, y, yerr=[[yerr_lo], [yerr_hi]],
                fmt="none", ecolor="#999999", elinewidth=0.9, capsize=2.5, alpha=0.55, zorder=2
            )

            marker = "*" if bl == "B3-v3" else ("D" if bl == "B4c" else "o")
            size = 190 if bl == "B3-v3" else (72 if bl == "B4c" else 82)
            edge = "#111111" if bl in ("B3-v3", "B4c") else "#333333"
            lw = 1.3 if bl == "B3-v3" else 0.9
            sc = ax.scatter([x], [y], c=[leak], cmap=PRIV_CMAP, norm=norm,
                            s=size, marker=marker, edgecolors=edge, linewidths=lw, zorder=4)

            dx, dy, ha = offsets[bl]
            tag = f"{bl}\n({leak:.0f}% leak)" if bl in ("B3-v3", "B3-v2", "B2-LLM", "B4c", "B0") else bl
            if bl == "B4c":
                tag = "B4c\u2020\n(0% leak)"
            weight = "bold" if bl == "B3-v3" else "normal"
            ax.annotate(
                tag, (x, y), xytext=(dx, dy), textcoords="offset points",
                ha=ha, va="center", fontsize=8.0, fontweight=weight,
                color="#111111",
                bbox=dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="none", alpha=0.78),
                zorder=5
            )

        ax.set_title(title, pad=10)
        ax.set_xlabel("Cloud Cost Relative to B0 (%)")
        ax.set_xlim(-6, xmax)
        ax.set_ylim(25, 98)

    axes[0].set_ylabel("Test-100 Pass Rate (%) with 95% Wilson CI")

    cbar_ax = fig.add_axes([0.91, 0.14, 0.018, 0.72])
    sm = mpl.cm.ScalarMappable(cmap=PRIV_CMAP, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, cax=cbar_ax)
    cbar.set_label("PII Token Leakage (%)", fontsize=9.5)

    # Legend note
    fig.text(
        0.46, -0.02,
        "Star = SplitRoute B3-v3 (generic regex scrub gate).  Diamond (\u2020) = B4c (oracle ground-truth scrub upper bound).  Dashed line = B0 cloud-only cost (100%).",
        ha="center", fontsize=8.3, color="#444444"
    )
    fig.suptitle("Cost–Quality–Privacy Pareto Frontier on Test-100 (n = 100 prompts)", y=1.01)
    save_fig(fig, "fig1_pareto")


# =============================================================================
# Figure 2: Cross-Model PII Token Leakage & Type Breakdown
# =============================================================================
def make_fig2():
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.4, 4.8), gridspec_kw={"width_ratios": [1.18, 1.0]})
    fig.subplots_adjust(wspace=0.25)

    # Left panel: Grouped bars Pair 1 vs Pair 2
    bls = ["B0", "B2", "B2-LLM", "B3-v2", "B3-v3", "B4c"]
    labels = ["B0\n(Cloud)", "B2\n(Heur.)", "B2-LLM\n(Router)", "B3-v2\n(LLM Red.)", "B3-v3\n(+Regex)", "B4c\u2020\n(Oracle)"]
    p1_map = {r["baseline"]: r for r in STATS["pair1"]["test100"]["summary"]}
    p2_map = {r["baseline"]: r for r in STATS["pair2"]["test100"]["summary"]}
    y1 = [p1_map[b]["pii_leak_tokens_pct"] for b in bls]
    y2 = [p2_map[b]["pii_leak_tokens_pct"] for b in bls]

    x = np.arange(len(bls))
    w = 0.36
    bars1 = ax1.bar(x - w/2, y1, width=w, color="#2b6cb0", edgecolor="#1a365d", linewidth=0.7, label="Pair 1: qwen2.5:7b + gpt-4o")
    bars2 = ax1.bar(x + w/2, y2, width=w, color="#dd6b20", edgecolor="#7b341e", linewidth=0.7, label="Pair 2: llama3.1:8b + sonnet-5.6")

    for side, bars in ((-1, bars1), (1, bars2)):
        for bar in bars:
            h = bar.get_height()
            lbl = "100%" if h >= 99.9 else ("0%" if h == 0 else f"{h:.1f}%")
            ax1.annotate(
                lbl,
                xy=(bar.get_x() + bar.get_width() / 2, h),
                xytext=(side * 2.5, 3), textcoords="offset points",
                ha="center", va="bottom", fontsize=7.2, fontweight="bold" if h in (0.0, 14.1) else "normal"
            )

    ax1.set_xticks(x)
    ax1.set_xticklabels(labels)
    ax1.set_ylim(0, 114)
    ax1.set_ylabel("Sensitive Tokens Leaked to Cloud (%)")
    ax1.set_title("(a) Overall PII Token Leakage (92 Test Tokens)")
    ax1.grid(axis="y", linestyle=":", alpha=0.55)
    ax1.legend(loc="upper right", frameon=True, facecolor="white", framealpha=0.9)

    # Right panel: Stacked breakdown by PII type for B3-v2 vs B3-v3 across both pairs
    pii_types = ["person_name", "alphanumeric_id", "phone", "email", "street_address"]
    pii_labels = ["Person Name (20)", "Alphanum. ID (25)", "Phone (20)", "Email (20)", "Street Addr. (7)"]
    pii_colors = ["#e41a1c", "#377eb8", "#4daf4a", "#984ea3", "#ff7f00"]

    configs = [
        ("Pair 1\nB3-v2", STATS["pair1"]["test100"]["pii_breakdown"]["B3-v2"]["leaked_by_type"]),
        ("Pair 1\nB3-v3", STATS["pair1"]["test100"]["pii_breakdown"]["B3-v3"]["leaked_by_type"]),
        ("Pair 2\nB3-v2", STATS["pair2"]["test100"]["pii_breakdown"]["B3-v2"]["leaked_by_type"]),
        ("Pair 2\nB3-v3", STATS["pair2"]["test100"]["pii_breakdown"]["B3-v3"]["leaked_by_type"]),
    ]

    x2 = np.arange(len(configs))
    bottoms = np.zeros(len(configs))
    for pt, plab, pcol in zip(pii_types, pii_labels, pii_colors):
        vals = np.array([cfg[1][pt] for cfg in configs], dtype=float)
        ax2.bar(x2, vals, width=0.54, bottom=bottoms, color=pcol, edgecolor="white", linewidth=0.6, label=plab)
        for i, v in enumerate(vals):
            if v >= 4:
                ax2.text(x2[i], bottoms[i] + v / 2, f"{int(v)}", ha="center", va="center",
                         color="white", fontsize=8.0, fontweight="bold")
        bottoms += vals

    for i, tot in enumerate(bottoms):
        note = "0/92\n(0.0%)" if tot == 0 else (f"{int(tot)}/92\n(names only)" if i == 3 else f"{int(tot)}/92")
        ax2.text(x2[i], tot + 1.8, note, ha="center", va="bottom", fontsize=8.0,
                 fontweight="bold" if i in (1, 3) else "normal")

    ax2.set_xticks(x2)
    ax2.set_xticklabels([c[0] for c in configs])
    ax2.set_ylim(0, 78)
    ax2.set_ylabel("Leaked Token Count (out of 92)")
    ax2.set_title("(b) Regex Gate Effect by PII Token Type")
    ax2.grid(axis="y", linestyle=":", alpha=0.55)
    ax2.legend(loc="upper left", frameon=True, facecolor="white", framealpha=0.92, fontsize=7.8)

    fig.suptitle("Cross-Model PII Leakage and Structured-PII Elimination via Deterministic Scrub Gate", y=1.02)
    save_fig(fig, "fig2_pii_leakage")


# =============================================================================
# Figure 3: Side-by-Side Per-Category Pass Rate Heatmaps
# =============================================================================
def make_fig3():
    cats = ["classify_analyze", "code_format", "extract_reason", "privacy_redact_reason", "summarize_synthesize"]
    cat_labels = ["Classify &\nAnalyze", "Code &\nFormat", "Extract &\nReason", "Privacy\nRedact", "Summarize &\nSynthesize", "Overall\n(Test-100)"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.0, 5.2), gridspec_kw={"width_ratios": [1.0, 1.0]})
    fig.subplots_adjust(wspace=0.22, right=0.91)

    cmap = LinearSegmentedColormap.from_list("pass_hm", ["#f7fbff", "#c6dbef", "#6baed6", "#2171b5", "#08306b"])

    def draw_hm(ax, split_data, title):
        bls = [r["baseline"] for r in split_data["summary"]]
        ov_map = {r["baseline"]: r["pass_pct"] for r in split_data["summary"]}
        mat = np.zeros((len(bls), len(cats) + 1))
        for i, b in enumerate(bls):
            for j, c in enumerate(cats):
                mat[i, j] = split_data["per_category"][b][c]["pass_pct"]
            mat[i, len(cats)] = ov_map[b]

        im = ax.imshow(mat, cmap=cmap, vmin=0, vmax=100, aspect="auto")
        ax.set_xticks(np.arange(len(cat_labels)))
        ax.set_xticklabels(cat_labels, fontsize=8.3)
        ax.set_yticks(np.arange(len(bls)))
        ax.set_yticklabels(bls, fontsize=9.0, fontweight="bold")
        ax.set_title(title, pad=10)

        # Separator before Overall column
        ax.axvline(len(cats) - 0.5, color="#111111", linewidth=1.6)

        for i in range(len(bls)):
            for j in range(len(cats) + 1):
                val = mat[i, j]
                txt_color = "white" if val >= 58 else "#111111"
                fw = "bold" if (j == len(cats) or bls[i] == "B3-v3") else "normal"
                ax.text(j, i, f"{val:.0f}%", ha="center", va="center", color=txt_color, fontsize=8.6, fontweight=fw)

        # Highlight B3-v3 row
        idx_v3 = bls.index("B3-v3")
        rect = patches.Rectangle((-0.5, idx_v3 - 0.5), len(cats) + 1, 1.0,
                                 linewidth=2.0, edgecolor="#e67e22", facecolor="none", zorder=5)
        ax.add_patch(rect)
        return im

    im1 = draw_hm(ax1, STATS["pair1"]["test100"], "Pair 1: qwen2.5:7b-instruct + gpt-4o")
    im2 = draw_hm(ax2, STATS["pair2"]["test100"], "Pair 2: llama3.1:8b + claude-sonnet-5.6")

    # Highlight B4c extract_reason collapse in Pair 2
    p2_bls = [r["baseline"] for r in STATS["pair2"]["test100"]["summary"]]
    idx_b4c = p2_bls.index("B4c")
    rect_col = patches.Rectangle((2 - 0.5, idx_b4c - 0.5), 1.0, 1.0,
                                 linewidth=2.2, edgecolor="#e74c3c", facecolor="none", linestyle="--", zorder=6)
    ax2.add_patch(rect_col)

    cbar_ax = fig.add_axes([0.93, 0.14, 0.016, 0.72])
    cbar = fig.colorbar(im1, cax=cbar_ax)
    cbar.set_label("Pass Rate (%)", fontsize=9.5)

    fig.text(
        0.47, -0.02,
        "Orange outline = SplitRoute B3-v3.  Dashed red cell (Pair 2) = B4c collapse on Extract & Reason (20%) caused by local redaction false-positive refusals.",
        ha="center", fontsize=8.3, color="#444444"
    )
    fig.suptitle("Per-Category Pass Rates on Test-100 (20 Prompts per Category)", y=1.01)
    save_fig(fig, "fig3_category_heatmap")


# =============================================================================
# Figure 4: SplitRoute B3-v3 Architectural Schematic
# =============================================================================
def make_fig4():
    fig, ax = plt.subplots(figsize=(13.0, 5.9))
    ax.set_xlim(0, 13.0)
    ax.set_ylim(0, 5.9)
    ax.axis("off")

    def box(x, y, w, h, title, body="", fc="#eef5fc", ec="#2b6cb0", lw=1.4, title_fs=8.6, body_fs=7.3):
        p = patches.FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.06,rounding_size=0.12",
            facecolor=fc, edgecolor=ec, linewidth=lw, zorder=3
        )
        ax.add_patch(p)
        if body:
            ax.text(x + w/2, y + h*0.69, title, ha="center", va="center", fontsize=title_fs, fontweight="bold", color="#1a202c", zorder=4)
            ax.text(x + w/2, y + h*0.28, body, ha="center", va="center", fontsize=body_fs, color="#2d3748", zorder=4)
        else:
            ax.text(x + w/2, y + h/2, title, ha="center", va="center", fontsize=title_fs, fontweight="bold", color="#1a202c", zorder=4)

    def arrow(x1, y1, x2, y2, label="", color="#2d3748", rad=0.0, dy=0.14, dx=0.0, ls="-", lw=1.35, fs=7.1):
        arr = patches.FancyArrowPatch(
            (x1, y1), (x2, y2),
            connectionstyle=f"arc3,rad={rad}",
            arrowstyle="-|>,head_length=6,head_width=3.5",
            color=color, linewidth=lw, linestyle=ls, zorder=4
        )
        ax.add_patch(arr)
        if label:
            mx, my = (x1 + x2)/2 + dx, (y1 + y2)/2 + dy
            ax.text(mx, my, label, ha="center", va="center", fontsize=fs, color=color, fontweight="bold",
                    bbox=dict(boxstyle="round,pad=0.12", facecolor="white", edgecolor="none", alpha=0.92), zorder=5)

    # Background trust-boundary zones
    local_zone = patches.FancyBboxPatch(
        (0.15, 1.82), 8.68, 3.76, boxstyle="round,pad=0.05,rounding_size=0.15",
        facecolor="#f0fff4", edgecolor="#2f855a", linewidth=1.4, linestyle="--", zorder=1
    )
    ax.add_patch(local_zone)
    ax.text(0.35, 5.40, "ASSUMED LOCAL TRUST BOUNDARY (Orchestrator + Rented RunPod L4 / Self-Hosted Ollama)",
            fontsize=8.2, fontweight="bold", color="#22543d", va="center", zorder=2)

    cloud_zone = patches.FancyBboxPatch(
        (9.55, 1.82), 3.30, 3.76, boxstyle="round,pad=0.05,rounding_size=0.15",
        facecolor="#fff5f5", edgecolor="#c53030", linewidth=1.4, linestyle="--", zorder=1
    )
    ax.add_patch(cloud_zone)
    ax.text(9.72, 5.40, "EXTERNAL CLOUD (OpenRouter + LLM)",
            fontsize=8.1, fontweight="bold", color="#822727", va="center", zorder=2)

    # Main SplitRoute B3-v3 flow (well-spaced horizontally)
    box(0.30, 3.32, 1.35, 1.12, "User Request", "Prompt + Context\n(raw input)", fc="#edf2f7", ec="#4a5568")
    box(1.98, 3.32, 1.65, 1.12, "Classifier v2", "Zero-cost rule scorer\nlight / mixed / heavy\n+ redaction intent", fc="#ebf8ff", ec="#2b6cb0")

    # Light path (bottom-left of local zone)
    box(1.75, 1.98, 2.20, 0.84, "Local Direct Answer", "1 local step (36% of Test-100)\n$0 API cost, 0% cloud exposure", fc="#c6f6d5", ec="#2f855a", title_fs=8.3, body_fs=7.1)

    # Mixed / Heavy path
    box(4.48, 3.32, 1.72, 1.12, "Local Extract", "Fact-preserving notes\n(+ redact clause only if\nredaction requested)", fc="#c6f6d5", ec="#2f855a")
    box(6.78, 3.32, 1.88, 1.12, "Regex Gate (B3-v3)", "Label-free scrub (16%)\nIDs, phones, emails,\naddrs, labeled names", fc="#fefcbf", ec="#b7791f", lw=1.8, title_fs=8.4, body_fs=7.2)

    # Cloud reasoning (inside cloud zone)
    box(9.92, 3.32, 2.68, 1.12, "Cloud Reason", "Frontier LLM\n(gpt-4o / sonnet-5.6)\nreasons on outbound notes", fc="#fed7d7", ec="#c53030")

    # Local Re-hydration & optional formatting (bottom-right of local zone)
    box(5.12, 1.98, 3.48, 0.84, "Local Re-hydrate & Final Output", "Deterministic restore of gate placeholders\n+ optional local formatting", fc="#e9d8fd", ec="#6b46c1", title_fs=8.3, body_fs=7.1)

    # Arrows
    arrow(1.65, 3.88, 1.98, 3.88)
    arrow(2.81, 3.32, 2.81, 2.82, label="light (36%)", color="#2f855a", dy=0.0, dx=0.0)
    arrow(3.63, 3.88, 4.48, 3.88, label="mixed / heavy\n(64%)", color="#2b6cb0", dy=0.28, fs=6.9)
    arrow(6.20, 3.88, 6.78, 3.88, label="privacy", color="#b7791f", dy=0.22, fs=6.9)
    # Outgoing conditional redaction arrow cleanly in the gap between local_zone (8.83) and cloud_zone (9.55)
    arrow(8.66, 3.88, 9.92, 3.88, label="Notes after\nconditional\nredaction", color="#b7791f", dy=-0.46, dx=-0.05, fs=7.0)
    # Explicit non-privacy bypass arc above Regex Gate
    arrow(5.34, 4.44, 11.20, 4.44, label="Non-privacy bypass: no redaction requested (48% of Test-100)", color="#2b6cb0", rad=-0.16, dy=0.52, ls="--", lw=1.35, fs=7.2)
    # Return arrow from Cloud Reason back across boundary into Local Re-hydrate
    arrow(11.26, 3.32, 8.60, 2.40, label="cloud response", color="#6b46c1", rad=-0.18, dy=-0.30, fs=7.1)

    # Comparison strip at bottom
    comp_bg = patches.FancyBboxPatch(
        (0.15, 0.14), 12.70, 1.44, boxstyle="round,pad=0.05,rounding_size=0.12",
        facecolor="#f7fafc", edgecolor="#cbd5e0", linewidth=1.1, zorder=1
    )
    ax.add_patch(comp_bg)
    ax.text(0.35, 1.40, "Baseline Comparison Summary", fontsize=8.8, fontweight="bold", color="#2d3748")

    b_specs = [
        (0.35, "B0 / B1 (Endpoints)", "B0: All cloud (82–87% pass, 100% leak)\nB1: All local (39–44% pass, 0% leak)", "#edf2f7", "#718096"),
        (3.52, "B2 / B2-LLM (Whole-Prompt)", "Routes whole prompt local or cloud.\nCannot sanitize: 38–89% PII leaked.", "#feebc8", "#c05621"),
        (6.69, "B3-v3 (SplitRoute + Gate)", "Sub-task split + gated regex scrub.\n72% pass, ~20% API savings, 0–14% tok leak.", "#c6f6d5", "#2f855a"),
        (9.86, "B4c\u2020 (3-Step Oracle Scrub)", "Unconditional redact->cloud->rehydrate.\n+6–26% cost, 17s p50, refusal risk.", "#fed7d7", "#c53030"),
    ]
    for bx, bt, bb, bfc, bec in b_specs:
        box(bx, 0.26, 2.86, 0.94, bt, bb, fc=bfc, ec=bec, lw=1.1, title_fs=7.9, body_fs=7.0)

    fig.suptitle("SplitRoute (B3-v3) Hybrid Sub-Task Architecture and Trust Boundary", y=0.985)
    save_fig(fig, "fig4_architecture")




# =============================================================================
# Figure 5: Phase 2 ablations - accuracy vs. cost vs. leakage (Test-100)
# =============================================================================
def make_fig5():
    p4 = json.load(open(__ART__ + "/logs/phase2/eval_phase4_all.json"))
    order = ["B0", "B3-v2", "B3-v3", "B3-v4", "B_fp_v4", "B3-v4-auto", "B4c"]
    labels = {"B0": "B0\ncloud only", "B3-v2": "B3-v2\nLLM redact", "B3-v3": "B3-v3\n+ regex",
              "B3-v4": "B3-v4\n+ regex+NER", "B_fp_v4": "B_fp_v4\nfull-prompt scrub",
              "B3-v4-auto": "B3-v4-auto\nalways-on scan", "B4c": "B4c\u2020\noracle"}
    new = ("B3-v4", "B_fp_v4", "B3-v4-auto")
    norm = mpl.colors.Normalize(vmin=0, vmax=100)
    fig, axes = plt.subplots(2, 2, figsize=(12.2, 7.0), sharex=True,
                             gridspec_kw={"height_ratios": [1.25, 1.0], "hspace": 0.12, "wspace": 0.16})
    titles = {"pair1": "Pair 1: qwen2.5:7b-instruct + gpt-4o", "pair2": "Pair 2: llama3.1:8b + claude-sonnet-5.6"}
    xs = np.arange(len(order))
    for col, pn in enumerate(["pair1", "pair2"]):
        ov = p4[pn]["overall"]
        pv = p4[pn]["privacy_2x2"]
        top, bot = axes[0][col], axes[1][col]
        for k, bl in enumerate(order):
            r = ov[bl]
            leak_tok = pv[bl]["tokens_leaked"]
            color = PRIV_CMAP(norm(100.0 * leak_tok / 92))
            edge = "#6a1b9a" if bl in new else "#333333"
            lw = 2.0 if bl in new else 0.8
            hatch = "//" if bl == "B4c" else None
            y = r["pass_pct"]
            top.bar(k, y, width=0.66, color=color, edgecolor=edge, linewidth=lw, hatch=hatch, zorder=3)
            top.errorbar(k, y, yerr=[[y - r["ci95"][0]], [r["ci95"][1] - y]], fmt="none",
                         ecolor="#444444", elinewidth=0.9, capsize=3, zorder=4)
            top.text(k, r["ci95"][1] + 1.2, f"{y:.0f}%", ha="center", va="bottom", fontsize=8.4,
                     fontweight="bold" if bl in new else "normal")
            top.text(k, 3.0, f"{leak_tok}/92\nleaked", ha="center", va="bottom", fontsize=7.4,
                     color="white" if leak_tok >= 40 else "#111111", fontweight="bold")
            c = r["cost_vs_b0_pct"]
            bot.bar(k, c, width=0.66, color="#cfd8e3" if bl not in new else "#b39ddb",
                    edgecolor=edge, linewidth=lw, hatch=hatch, zorder=3)
            txt = f"{c:+.1f}%\n${r['cost_usd']:.4f}" if bl != "B0" else f"0.0%\n${r['cost_usd']:.4f}"
            if c < 0:
                bot.text(k, c - 1.5, txt, ha="center", va="top", fontsize=7.6)
            else:
                bot.text(k, c + 1.5, txt, ha="center", va="bottom", fontsize=7.6)
        top.axvspan(2.5, 5.5, color="#ede7f6", alpha=0.55, zorder=0)
        bot.axvspan(2.5, 5.5, color="#ede7f6", alpha=0.55, zorder=0)
        top.set_title(titles[pn])
        top.set_ylim(0, 100)
        top.grid(axis="y", linestyle=":", linewidth=0.6, alpha=0.6, zorder=0)
        bot.axhline(0, color="#555555", linewidth=0.8)
        bot.set_ylim(-45, 40)
        bot.grid(axis="y", linestyle=":", linewidth=0.6, alpha=0.6, zorder=0)
        bot.set_xticks(xs)
        bot.set_xticklabels([labels[b] for b in order], fontsize=7.8, rotation=28, ha="right", rotation_mode="anchor")
        for t, b in zip(bot.get_xticklabels(), order):
            if b in new:
                t.set_color("#4a148c")
                t.set_fontweight("bold")
    axes[0][0].set_ylabel("Test-100 pass rate (%)\n(bars: 95% Wilson CI)")
    axes[1][0].set_ylabel("Cloud API cost vs. B0 (%)")
    handles = [
        patches.Patch(facecolor="#eeeeee", edgecolor="#6a1b9a", linewidth=2.0, label="Phase 2 baselines (purple outline, shaded band)"),
        patches.Patch(facecolor="#eeeeee", edgecolor="#333333", hatch="//", label="B4c\u2020 oracle diagnostic (not deployable)"),
        patches.Patch(facecolor=PRIV_CMAP(0.0), label="0% token leakage"),
        patches.Patch(facecolor=PRIV_CMAP(0.15), label="partial leakage"),
        patches.Patch(facecolor=PRIV_CMAP(1.0), label="100% token leakage"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, -0.06), fontsize=8.4)
    fig.suptitle("Phase 2 ablations on Test-100: pass rate (top) and cloud API cost vs. B0 (bottom), bar colour = identifier leakage", y=0.98, fontsize=11.5)
    save_fig(fig, "fig5_phase2_ablations")


if __name__ == "__main__":
    make_fig1()
    make_fig2()
    make_fig3()
    make_fig4()
    make_fig5()
