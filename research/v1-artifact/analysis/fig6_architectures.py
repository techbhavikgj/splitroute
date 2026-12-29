#!/usr/bin/env python3
"""Figure 4 (v1 preprint): extraction path (B3-v3 / B3-v4) vs matched full-prompt path (B_fp_v4),
with the exact contents of the serialized cloud request on each path."""
import os as _os
__ART__ = _os.environ.get("SPLITROUTE_ARTIFACT") or _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import os
import matplotlib as mpl
import matplotlib.pyplot as plt
import matplotlib.patches as patches

FIG_DIR = __ART__ + "/figures"
mpl.rcParams.update({"font.family": "DejaVu Sans", "savefig.bbox": "tight", "savefig.pad_inches": 0.12})

fig, ax = plt.subplots(figsize=(13.2, 8.6))
ax.set_xlim(0, 13.2)
ax.set_ylim(0, 8.6)
ax.axis("off")

def box(x, y, w, h, title, body="", fc="#eef5fc", ec="#2b6cb0", lw=1.4, tfs=8.4, bfs=7.0):
    ax.add_patch(patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.05,rounding_size=0.10",
                                        facecolor=fc, edgecolor=ec, linewidth=lw, zorder=3))
    if body:
        ax.text(x + w/2, y + h*0.70, title, ha="center", va="center", fontsize=tfs, fontweight="bold", zorder=4)
        ax.text(x + w/2, y + h*0.30, body, ha="center", va="center", fontsize=bfs, color="#2d3748", zorder=4)
    else:
        ax.text(x + w/2, y + h/2, title, ha="center", va="center", fontsize=tfs, fontweight="bold", zorder=4)

def arrow(x1, y1, x2, y2, color="#2d3748", ls="-", lw=1.3):
    ax.add_patch(patches.FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>,head_length=6,head_width=3.5",
                                         color=color, linewidth=lw, linestyle=ls, zorder=4))

def panel(y0, label, color):
    ax.text(0.2, y0, label, fontsize=10, fontweight="bold", color=color, va="center")

# ---------------- Panel A: extraction path ----------------
panel(8.35, "A.  Extraction path: B3-v3 (regex gate) and B3-v4 (regex + NER gate) on local notes", "#22543d")
box(0.2, 6.55, 1.55, 1.15, "User request", "prompt +\nsource material", fc="#edf2f7", ec="#4a5568")
box(2.05, 6.55, 1.55, 1.15, "Classifier v2", "light / mixed / heavy\n+ redaction intent", fc="#ebf8ff")
box(3.9, 6.55, 2.05, 1.15, "Local LLM extraction", "fact-preserving notes;\nredaction clause only if\nprivacy requested", fc="#c6f6d5", ec="#2f855a")
box(6.25, 6.55, 2.15, 1.15, "Scrub gate (if privacy\nrequested)", "B3-v3: regex\nB3-v4: regex + spaCy NER\napplied to system + user msg", fc="#fefcbf", ec="#b7791f", lw=1.8, tfs=8.0)
box(9.75, 6.55, 3.2, 1.15, "Cloud LLM reasoning", "sees the serialized request\nlisted below", fc="#fed7d7", ec="#c53030")
box(2.05, 5.45, 1.55, 0.8, "Local answer", "light items: 36/100\nno cloud call", fc="#c6f6d5", ec="#2f855a", tfs=8.0)
for a, b in [(1.75, 2.05), (3.6, 3.9), (5.95, 6.25), (8.4, 9.75)]:
    arrow(a, 7.12, b, 7.12)
arrow(2.82, 6.55, 2.82, 6.25, color="#2f855a")
ax.text(2.95, 6.38, "light", fontsize=6.8, color="#2f855a", va="center")
ax.text(3.75, 7.32, "mixed/\nheavy", fontsize=6.6, color="#2b6cb0", ha="center", va="center")

# boundary line
ax.plot([9.1, 9.1], [5.35, 7.95], color="#c53030", ls="--", lw=1.2, zorder=2)
ax.text(9.1, 8.02, "trust boundary", fontsize=6.8, color="#c53030", ha="center")

ax.add_patch(patches.FancyBboxPatch((0.2, 4.55), 12.75, 0.78, boxstyle="round,pad=0.04,rounding_size=0.08",
                                    facecolor="#fffaf0", edgecolor="#b7791f", lw=1.0, zorder=2))
ax.text(0.35, 5.12, "Serialized cloud request (extraction path):  [system message]  +  \"Original request:\" <original prompt, verbatim>"
        "  +  \"Prior step outputs:\" <local notes, untruncated>  +  \"Step instruction:\" <fixed text>",
        fontsize=7.4, va="center", zorder=3)
ax.text(0.35, 4.78, "The raw \"Source material:\" block is NOT attached (the local step already saw it), but the local notes may copy source lines."
        "  When the gate is on, it scrubs the whole system message and the whole user message, including the original request.",
        fontsize=7.2, va="center", color="#744210", zorder=3)

# ---------------- Panel B: full-prompt path ----------------
panel(4.15, "B.  Matched full-prompt path: B_fp_v4 (regex + NER gate on the original request, no local extraction)", "#2b6cb0")
box(0.2, 2.35, 1.55, 1.15, "User request", "prompt +\nsource material", fc="#edf2f7", ec="#4a5568")
box(2.05, 2.35, 1.55, 1.15, "Classifier v2", "same routing decision\nas panel A", fc="#ebf8ff")
box(3.9, 2.35, 2.05, 1.15, "No local extraction", "cloud-routed items skip\nthe local LLM entirely", fc="#edf2f7", ec="#718096", tfs=8.2)
box(6.25, 2.35, 2.15, 1.15, "Scrub gate (if privacy\nrequested)", "regex + spaCy NER\napplied to system + user msg\n(original prompt + source)", fc="#fefcbf", ec="#b7791f", lw=1.8, tfs=8.0)
box(9.75, 2.35, 3.2, 1.15, "Cloud LLM answer", "sees the serialized request\nlisted below", fc="#fed7d7", ec="#c53030")
box(2.05, 1.25, 1.55, 0.8, "Local answer", "light items: 36/100\nno cloud call", fc="#c6f6d5", ec="#2f855a", tfs=8.0)
for a, b in [(1.75, 2.05), (3.6, 3.9), (5.95, 6.25), (8.4, 9.75)]:
    arrow(a, 2.92, b, 2.92)
arrow(2.82, 2.35, 2.82, 2.05, color="#2f855a")
ax.text(2.95, 2.18, "light", fontsize=6.8, color="#2f855a", va="center")
ax.text(3.75, 3.12, "mixed/\nheavy", fontsize=6.6, color="#2b6cb0", ha="center", va="center")
ax.plot([9.1, 9.1], [1.15, 3.75], color="#c53030", ls="--", lw=1.2, zorder=2)
ax.text(9.1, 3.82, "trust boundary", fontsize=6.8, color="#c53030", ha="center")

ax.add_patch(patches.FancyBboxPatch((0.2, 0.25), 12.75, 0.78, boxstyle="round,pad=0.04,rounding_size=0.08",
                                    facecolor="#ebf8ff", edgecolor="#2b6cb0", lw=1.0, zorder=2))
ax.text(0.35, 0.82, "Serialized cloud request (full-prompt path):  [system message]  +  \"Original request:\" <original prompt, verbatim>"
        "  +  \"Source material:\" <raw source material>  +  \"Step instruction:\" <fixed text>",
        fontsize=7.4, va="center", zorder=3)
ax.text(0.35, 0.48, "No local notes are produced or forwarded.  When the gate is on, it scrubs the whole system message and the whole user message,"
        " so the original prompt and the raw source material are scrubbed in their original wording.",
        fontsize=7.2, va="center", color="#2a4365", zorder=3)

fig.suptitle("Two privacy paths compared: local extraction + scrub of notes (A) vs. matched full-prompt scrub (B)",
             fontsize=12, fontweight="bold", y=0.99)
for ext in ("png", "pdf"):
    fig.savefig(os.path.join(FIG_DIR, f"fig6_two_architectures.{ext}"), dpi=300)
print("saved fig6_two_architectures")
