# Environment, models, providers and parameters

## Models

| Role | Model | Served by | Notes |
|---|---|---|---|
| Local, Pair 1 | `qwen2.5:7b-instruct` | Ollama 0.40.26 | Q4_K_M quantization (from the run hardware log) |
| Local, Pair 2 | `llama3.1:8b` | Ollama 0.40.26 | default Ollama tag |
| Cloud, Pair 1 | `openai/gpt-4o` | OpenRouter | |
| Cloud, Pair 2 | `anthropic/claude-sonnet-5.6` | OpenRouter | |
| Local NER (Phase 2) | spaCy `en_core_web_md` 3.8.0 | CPU, spaCy 3.8.21 | tagger, parser, attribute_ruler and lemmatizer disabled in the NER stage |

Exact provider-side model snapshots/versions are not recorded in the logs; the logs record the model names above (Phase 2 rows store `local_model`, `cloud_model`, `ner_model`).

## Hardware (trusted remote GPU environments, not on-device)

| Phase | GPU | Hourly rate used in accounting |
|---|---|---|
| 40-item pilot (excluded from the paper's totals) | RunPod RTX 3090 | not used in paper accounting |
| Phase 1 | RunPod NVIDIA L4 (23 GB) | $0.69/hr |
| Phase 2 | RunPod NVIDIA RTX 4090 | $0.89/hr |

The local model ran on rented RunPod GPUs reached from the harness over a local SSH tunnel (`http://127.0.0.1:11435`). These are trusted remote environments, not on-device deployments.

## Generation parameters

- Local (Ollama): `temperature: 0`, `num_predict` = max tokens, `keep_alive: 30m`.
- Cloud (OpenRouter): `temperature: 0`, `max_tokens` 1024 (Phase 1 / pilot) and 1200 (Phase 2), `usage.include: true` so the response reports the actual cost.
- No seed is set; temperature 0 does not guarantee identical outputs across runs or providers.

## Pricing used

| Model | Input $/1M tokens | Output $/1M tokens |
|---|---:|---:|
| `openai/gpt-4o` | 2.50 | 10.00 |
| `anthropic/claude-sonnet-5.6` | 2.00 | 10.00 |

Costs in the logs are the per-call costs reported by OpenRouter (`usage.cost`). Note: the Phase 2 Pair 2 command passed `--cloud-input-price 3.0 --cloud-output-price 15.0`, which only affects budget estimation; the logged `cost_usd` values come from OpenRouter's reported cost and match the $2/$10 rate.

## Execution mode: demo fallback and tool-call pass-through not used

- Every logged row in `logs/` has `mode: "direct"` and `simulated: false`. The direct engine (`DirectEngine` in `code/run_experiment.py`, extended by `code/run_phase4.py`) calls Ollama and OpenRouter itself.
- The harness also contains an optional server mode (`SplitRouteEngine`, `--splitroute-url`) that drives the SplitRoute application. That mode refuses to run if the app reports `demoMode`, and raises an error if any returned step is simulated. It was not used for any logged row.
- The public application repository's demo fallback (used by the app when a provider is missing unless `DEMO_FALLBACK=0`) and its demo tool-call responses are therefore not part of any experiment. The harness sends no `tools` field.
- Dry-run / simulated outputs (`--dry-run`) were used only for code checks and are not included.

## Excluded data

- `logs/pilot/results_starter40_qwen7b_combined.jsonl` (40-item pilot, 400 rows) is included for completeness but is excluded from all paper results.
- Not included: pod-management scripts, SSH keys, tunnel logs, RunPod/OpenRouter account snapshots, partial per-baseline files, dry runs, and earlier harness versions. None is needed to regenerate the tables and figures.
