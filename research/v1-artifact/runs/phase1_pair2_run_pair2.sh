#!/usr/bin/env bash
# Original machine path removed for publication. Run from the original working-directory root,
# or set SPLITROUTE_WORK to that root. This historical live-run script is documentation only.
# Second model pair: local llama3.1:8b (Ollama via tunnel 127.0.0.1:11435) + cloud anthropic/claude-sonnet-5.6
# Checkpointed: a baseline whose output already has 120 rows / 0 errors is skipped on restart;
# an incomplete/errored baseline is moved aside (.partial_<ts>) and rerun.
set -u
cd "${SPLITROUTE_WORK:-.}" || exit 1
PARTS=phase3_results/bench120_pair2_parts

check_file() {  # prints "rows errors cost"; exit 0 if complete
  python3 - "$1" << 'PY'
import json, sys
p = sys.argv[1]
try:
    rows = [json.loads(l) for l in open(p) if l.strip()]
except FileNotFoundError:
    print("rows=0 errors=0 cost=0.0000"); sys.exit(1)
errs = [r for r in rows if r.get("error")]
ids = {r.get("item_id") for r in rows}
print(f"rows={len(rows)} unique_ids={len(ids)} errors={len(errs)} cost={sum(r.get('cost_usd') or 0 for r in rows):.4f}")
if errs:
    print("ERRSAMPLE", str(errs[0].get("error"))[:300])
sys.exit(0 if (len(rows) == 120 and len(ids) == 120 and not errs) else 1)
PY
}

echo "PAIR2 RUNNER START $(date '+%F %H:%M:%S') pid=$$"
for b in B0 B1 B2 B2-LLM B3-v2 B3-v3 B4c; do
  out="$PARTS/results_$b.jsonl"
  if [ -f "$out" ] && check_file "$out" > /dev/null 2>&1; then
    echo "=== SKIP $b (already complete) $(check_file "$out" | head -1) ==="
    continue
  fi
  if [ -f "$out" ]; then
    mv "$out" "$PARTS/results_$b.partial_$(date +%H%M%S).jsonl"
  fi
  attempt=0
  while :; do
    attempt=$((attempt+1))
    echo "=== START $b attempt=$attempt $(date +%H:%M:%S) ==="
    python3 run_experiment.py --direct --ollama-url http://127.0.0.1:11435 \
      --openrouter-model anthropic/claude-sonnet-5.6 --local-model llama3.1:8b \
      --benchmark benchmark_120.jsonl --baselines "$b" \
      --output "$out" --max-budget-usd 3 \
      --cloud-input-price 2.0 --cloud-output-price 10.0 \
      > "$PARTS/run_$b.log" 2>&1
    rc=$?
    echo "=== END $b attempt=$attempt exit=$rc $(date +%H:%M:%S) ==="
    if check_file "$out"; then
      break
    fi
    if [ $attempt -ge 2 ]; then
      echo "GIVE_UP $b after $attempt attempts"
      break
    fi
    echo "RETRY $b (incomplete or errors)"
    [ -f "$out" ] && mv "$out" "$PARTS/results_$b.partial_$(date +%H%M%S).jsonl"
  done
done
echo ALL_DONE $(date +%H:%M:%S)
