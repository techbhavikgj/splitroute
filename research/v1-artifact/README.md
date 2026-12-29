# SplitRoute v1 exploratory preprint: reproducibility artifact

This artifact accompanies the exploratory preprint

> Bhavik Lal. *Is Local LLM Extraction Necessary for Privacy-Conscious Delegation? An Exploratory Study of Accuracy, Cost, Latency and Identifier Leakage.* Exploratory preprint, v1, December 2026.

It regenerates every table and figure of the paper from the saved per-item logs, offline. **Regeneration makes no model, GPU or API calls.**

This artifact is available at [https://github.com/techbhavikgj/splitroute](https://github.com/techbhavikgj/splitroute) (folder `research/v1-artifact/`, release `v1.0-exploratory`). A DOI will be added in a later version.

## Quick start

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
bash reproduce.sh        # or: make all
```

`reproduce.sh`:

1. re-runs the deterministic evaluation checks on the Phase 1 logs (all / dev / test splits, both pairs);
2. re-runs the Phase 2 evaluation;
3. recomputes Phase 1 statistics (`reproduced/stats_summary.json`);
4. recomputes Phase 2 statistics (`reproduced/phase2_stats.json`);
5. computes leakage intervals at item and identifier level (including intervals conditional on cloud routing), paired bootstrap intervals, privacy-item accuracy and end-to-end cost (`reproduced/analysis_v1.json`);
6. regenerates Figures 1-6 (`figures/`);
7. writes every numbered table as Markdown and LaTeX (`reproduced/tables/`) and checks the regenerated statistics against `reference_outputs/`.

Requirements: Python 3.10+ and the packages in `requirements.txt` (numpy, scipy, matplotlib). Tested in a clean virtual environment with Python 3.12, numpy 2.6.0, matplotlib 3.11.2 and scipy 1.18.1. `sha256sum -c SHA256SUMS` (or `make checksums`) checks the data files.

## Contents

| Path | Contents |
|---|---|
| `benchmark/benchmark_120.jsonl` | The 120-prompt synthetic benchmark with splits, categories, reference checks and labelled sensitive tokens (annotations) |
| `benchmark/benchmark_card.md` | Benchmark description |
| `benchmark/benchmark_starter_40.jsonl` | 40-item pilot benchmark (excluded from paper results) |
| `prompts/prompts.md` | All system prompts, extraction/redaction instructions, router prompt, planner step instructions and the serialized cloud message format |
| `code/run_experiment.py` | Phase 1 harness (live runs only; not needed for regeneration) |
| `code/run_phase4.py` | Phase 2 harness: B3-v4, B_fp_v4, B3-v4-auto (live runs only) |
| `code/evaluate.py`, `code/eval_phase4.py` | Deterministic evaluation |
| `runs/` | The shell scripts used for the live Phase 1 and Phase 2 runs (documentation) |
| `logs/phase1/` | Phase 1 logs: Pair 1 (1,200 rows), Pair 2 (840 rows) |
| `logs/phase2/` | Phase 2 logs: Pair 1 (300 rows), Pair 2 (300 rows) |
| `logs/pilot/` | Pilot log (400 rows), excluded |
| `analysis/` | Statistics, bootstrap/CI, figure and table scripts |
| `paper/` | Paper source (`.tex`), Markdown and PDF |
| `reference_outputs/` | Statistics produced when the paper was written, for comparison |
| `ENVIRONMENT.md` | Models, hardware, parameters, pricing, execution mode, exclusions |
| `SHA256SUMS` | SHA-256 checksums of all files |

The copies of the analysis scripts differ from the working copies only in file paths, which were changed from absolute paths to paths relative to this folder.

## Data and sanitization

The benchmark is fully synthetic: fictional names, 555 phone numbers, reserved example domains and invented identifiers. The logs contain the prompts, captured cloud payloads and model outputs for these synthetic items. They were scanned for API keys, SSH keys, host addresses and account details; none were found. IP addresses that appear (for example `10.0.4.19`, `198.51.100.77`, `203.0.113.77`) are synthetic benchmark content. Pod-management files, SSH keys and tunnel logs are not included.

## Scale of the evidence

2,640 policy/prompt executions (2,040 Phase 1 + 600 Phase 2, excluding the 40-item pilot) over 120 prompts (100 test, 20 dev): 2,300 executions on test prompts and 340 Phase 1 executions on dev prompts. Of the 100 test prompts, 20 contain labelled PII. Repeated executions of the same prompt under different policies are not independent examples. All results are exploratory.

## Execution mode

All logged rows were produced by the direct harness (`mode: "direct"`, `simulated: false`). The public SplitRoute application's demo fallback and tool-call pass-through were not used. See `ENVIRONMENT.md`.

## Re-running the live experiments (not needed, and not free)

The live runs need Ollama with the local models, an OpenRouter key in `OPENROUTER_API_KEY`, and incur API and GPU cost. Example Phase 2 command:

```bash
python code/run_phase4.py --direct --local-model qwen2.5:7b-instruct --openrouter-model openai/gpt-4o \
  --split test --baselines B3-v4,B_fp_v4,B3-v4-auto --output results_new.jsonl
```

## License

MIT, matching the public SplitRoute repository (see `LICENSE`).
