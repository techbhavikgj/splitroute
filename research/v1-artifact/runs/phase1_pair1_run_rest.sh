#!/usr/bin/env bash
# Original machine path removed for publication. Run from the original working-directory root,
# or set SPLITROUTE_WORK to that root. This historical live-run script is documentation only.
set -u
cd "${SPLITROUTE_WORK:-.}" || exit 1
PARTS=phase3_results/bench120_parts
python3 - << 'PY'
import json
from pathlib import Path
parts = Path("phase3_results/bench120_parts")
order = [json.loads(l)["id"] for l in open("benchmark_120.jsonl") if l.strip()]
rows = []
for name in ["results_B0_ok.jsonl", "results_B0_retry.jsonl"]:
    rows += [json.loads(l) for l in (parts/name).read_text().splitlines() if l.strip()]
by = {r["item_id"]: r for r in rows}
assert len(by) == 120, len(by)
assert all(not by[i].get("error") for i in order)
out = parts/"results_B0.jsonl"
out.write_text("".join(json.dumps(by[i], ensure_ascii=False)+"\n" for i in order))
print("merged B0", len(order))
PY

for b in B1 B2 B2-LLM B3 B3-v2 B4a B4b B4c; do
  echo "=== START $b $(date +%H:%M:%S) ==="
  python3 run_experiment.py --direct --ollama-url http://127.0.0.1:11435 --openrouter-model openai/gpt-4o --local-model qwen2.5:7b-instruct --benchmark benchmark_120.jsonl --baselines "$b" --max-budget-usd 3 --output "$PARTS/results_$b.jsonl" > "$PARTS/run_$b.log" 2>&1
  echo "=== END $b exit=$? $(date +%H:%M:%S) ==="
  python3 - "$PARTS/results_$b.jsonl" << 'PY'
import json, sys
p = sys.argv[1]
rows = [json.loads(l) for l in open(p) if l.strip()]
errs = [r for r in rows if r.get("error")]
print(f"CHECK {p} rows={len(rows)} errors={len(errs)} cost={sum(r.get('cost_usd') or 0 for r in rows):.4f}")
if errs:
    print("ERRSAMPLE", str(errs[0].get("error"))[:300])
PY
done
echo ALL_DONE $(date +%H:%M:%S)
