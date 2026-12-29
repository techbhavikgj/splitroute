#!/usr/bin/env bash
# Original machine path removed for publication. Run from the original working-directory root,
# or set SPLITROUTE_WORK to that root. This historical live-run script is documentation only.
set -uo pipefail
DIR="${SPLITROUTE_WORK:-$PWD}/phase4_ablations"
PY="$DIR/ner_venv/bin/python"

cleanup() {
  echo "=== CLEANUP: TERMINATING RUNPOD POD & KILLING SSH TUNNEL $(date '+%F %H:%M:%S') ==="
  python3 "$DIR/pod_mgr.py" terminate || true
  pkill -f "127.0.0.1:11435:127.0.0.1:11434" || true
  echo "=== CLEANUP COMPLETE $(date '+%F %H:%M:%S') ==="
}
trap cleanup EXIT

echo "=== START PAIR 1 (qwen2.5:7b-instruct + openai/gpt-4o) $(date '+%F %H:%M:%S') ==="
"$PY" "$DIR/run_phase4.py" --direct --resume \
  --ollama-url http://127.0.0.1:11435 \
  --local-model qwen2.5:7b-instruct \
  --openrouter-model openai/gpt-4o \
  --split test \
  --baselines B3-v4,B_fp_v4,B3-v4-auto \
  --max-budget-usd 3.0 \
  --cloud-input-price 2.5 --cloud-output-price 10.0 \
  --output "$DIR/results_phase4_pair1_qwen7b_gpt4o.jsonl"
RC1=$?
echo "=== END PAIR 1 exit=$RC1 $(date '+%F %H:%M:%S') ==="

echo "=== START PAIR 2 (llama3.1:8b + anthropic/claude-sonnet-5.6) $(date '+%F %H:%M:%S') ==="
"$PY" "$DIR/run_phase4.py" --direct --resume \
  --ollama-url http://127.0.0.1:11435 \
  --local-model llama3.1:8b \
  --openrouter-model anthropic/claude-sonnet-5.6 \
  --split test \
  --baselines B3-v4,B_fp_v4,B3-v4-auto \
  --max-budget-usd 4.0 \
  --cloud-input-price 3.0 --cloud-output-price 15.0 \
  --output "$DIR/results_phase4_pair2_llama8b_sonnet56.jsonl"
RC2=$?
echo "=== END PAIR 2 exit=$RC2 $(date '+%F %H:%M:%S') ==="

exit $((RC1 != 0 ? RC1 : RC2))
