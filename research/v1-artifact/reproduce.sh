#!/usr/bin/env bash
# Regenerate every table and figure of the SplitRoute v1 exploratory preprint
# from the saved logs. Offline: no model, GPU or API calls are made.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export SPLITROUTE_ARTIFACT="$HERE"
PY="${PYTHON:-python3}"
cd "$HERE"
mkdir -p reproduced reproduced/eval logs/phase1 logs/phase2 figures

echo "[1/7] Re-evaluating Phase 1 logs (deterministic checks)"
for split in all dev test; do
  case $split in all) s1=eval_bench120_10b_all; s2=eval_bench120_pair2_all;; dev) s1=eval_bench120_10b_dev20; s2=eval_bench120_pair2_dev20;; test) s1=eval_bench120_10b_test100; s2=eval_bench120_pair2_test100;; esac
  "$PY" code/evaluate.py --benchmark benchmark/benchmark_120.jsonl --results logs/phase1/results_bench120_qwen7b_10baselines.jsonl --split $split --out-dir logs/phase1/$s1 > /dev/null
  "$PY" code/evaluate.py --benchmark benchmark/benchmark_120.jsonl --results logs/phase1/results_bench120_llama8b_sonnet56.jsonl --split $split --out-dir logs/phase1/$s2 > /dev/null
done

echo "[2/7] Re-evaluating Phase 2 ablation logs"
"$PY" code/eval_phase4.py > reproduced/eval_phase4_stdout.txt

echo "[3/7] Phase 1 statistics"
"$PY" analysis/compute_stats.py > reproduced/compute_stats_stdout.txt

echo "[4/7] Phase 2 statistics"
"$PY" analysis/phase2_stats.py > reproduced/phase2_stats_stdout.txt

echo "[5/7] Leakage intervals, paired bootstrap intervals, privacy accuracy, end-to-end cost"
"$PY" analysis/analysis_v1.py > reproduced/analysis_v1_stdout.txt

echo "[6/7] Figures"
"$PY" analysis/make_figures.py > reproduced/make_figures_stdout.txt
"$PY" analysis/fig6_architectures.py > reproduced/fig6_stdout.txt

echo "[7/7] Tables (Markdown + LaTeX) and verification against reference outputs"
"$PY" analysis/make_tables.py
"$PY" analysis/verify_outputs.py
echo "Done. Outputs are in reproduced/ and figures/."
