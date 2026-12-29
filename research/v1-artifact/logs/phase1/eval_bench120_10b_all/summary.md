# SplitRoute experiment summary

- Results file: `logs/phase1/results_bench120_qwen7b_10baselines.jsonl`
- Execution mode(s): direct
- Split evaluated: `all`
- Rows: 1200 (10 baselines)
- Errors logged: 0

Verifiable pass = all deterministic checks for the item pass (numeric answers within tolerance, required substrings present, forbidden substrings absent, valid JSON with required keys). Reductions are computed against **measured** B0 runs on the same items. PII metrics cover `privacy_redact_reason` items only: leak rate = share of requests with >= 1 sensitive token in any cloud-bound payload; exposure = leaked sensitive tokens / all sensitive tokens.

## Per baseline (overall)

| Baseline | System | n | Pass rate | Cloud tokens | Cloud tok. reduction vs B0 | Cost | Cost reduction vs B0 | Cost / success | p50 ms | p95 ms | Planner ms | Local ms | Cloud ms | PII leak rate | PII exposure |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B0 | Full Cloud | 120 | 87.5% | 77,360 | 0.0% | $0.5345 | 0.0% | $0.0051 | 2,842 | 5,382 | 1 | 0 | 2,944 | 100.0% | 100.0% |
| B1 | Local Only | 120 | 40.8% | 0 | 100.0% | $0.0000 | 100.0% | $0.0000 | 6,996 | 25,552 | 1 | 10,021 | 0 | 0.0% | 0.0% |
| B2 | Whole-prompt rule router | 120 | 46.7% | 17,853 | 76.9% | $0.1190 | 77.7% | $0.0021 | 4,044 | 20,472 | 1 | 5,991 | 727 | 41.7% | 40.2% |
| B2-LLM | Whole-prompt local LLM router | 120 | 81.7% | 64,440 | 16.7% | $0.4461 | 16.5% | $0.0046 | 4,072 | 9,487 | 587 | 2,188 | 2,649 | 87.5% | 86.6% |
| B3 | SplitRoute default hybrid | 120 | 48.3% | 36,651 | 52.6% | $0.2360 | 55.9% | $0.0041 | 6,731 | 15,060 | 1 | 5,683 | 1,389 | 54.2% | 20.5% |
| B3-v2 | Improved hybrid (classifier v2 + fact-preserving handoff) | 120 | 71.7% | 68,130 | 11.9% | $0.4370 | 18.3% | $0.0051 | 8,085 | 17,857 | 1 | 6,434 | 2,377 | 37.5% | 8.9% |
| B4a | Aggressive Local | 120 | 45.0% | 13,282 | 82.8% | $0.0778 | 85.4% | $0.0014 | 6,949 | 25,616 | 1 | 8,858 | 469 | 62.5% | 26.8% |
| B4b | Quality-First | 120 | 75.0% | 79,159 | -2.3% | $0.4737 | 11.4% | $0.0053 | 3,236 | 17,048 | 1 | 2,878 | 2,673 | 100.0% | 100.0% |
| B4c | Privacy-First | 120 | 72.5% | 98,599 | -27.5% | $0.6631 | -24.0% | $0.0076 | 16,644 | 36,170 | 1 | 15,246 | 3,706 | 0.0% | 0.0% |
| B3-v3 | B3-v3 | 120 | 70.8% | 67,347 | 12.9% | $0.4324 | 19.1% | $0.0051 | 7,243 | 15,782 | 1 | 5,253 | 2,413 | 0.0% | 0.0% |

## Verifiable pass rate by category

| Baseline | classify_analyze | code_format | extract_reason | privacy_redact_reason | summarize_synthesize |
|---|---|---|---|---|---|
| B0 | 100.0% | 70.8% | 91.7% | 95.8% | 79.2% |
| B1 | 41.7% | 54.2% | 8.3% | 50.0% | 50.0% |
| B2 | 54.2% | 58.3% | 4.2% | 58.3% | 58.3% |
| B2-LLM | 95.8% | 58.3% | 87.5% | 83.3% | 83.3% |
| B3 | 41.7% | 62.5% | 4.2% | 62.5% | 70.8% |
| B3-v2 | 62.5% | 62.5% | 75.0% | 79.2% | 79.2% |
| B4a | 41.7% | 58.3% | 12.5% | 62.5% | 50.0% |
| B4b | 83.3% | 66.7% | 66.7% | 83.3% | 75.0% |
| B4c | 83.3% | 70.8% | 45.8% | 83.3% | 79.2% |
| B3-v3 | 62.5% | 54.2% | 79.2% | 79.2% | 79.2% |

## Cloud token reduction vs B0 by category

| Baseline | classify_analyze | code_format | extract_reason | privacy_redact_reason | summarize_synthesize |
|---|---|---|---|---|---|
| B0 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| B1 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| B2 | 85.2% | 100.0% | 100.0% | 52.4% | 35.9% |
| B2-LLM | 8.6% | 80.5% | -0.3% | 8.2% | 4.4% |
| B3 | 52.1% | 83.3% | 100.0% | 18.2% | -13.4% |
| B3-v2 | 30.4% | 78.4% | -11.8% | -7.1% | -11.3% |
| B4a | 100.0% | 100.0% | 100.0% | 21.1% | 84.2% |
| B4b | 1.2% | 6.3% | 30.7% | -26.6% | -41.1% |
| B4c | -43.0% | -41.3% | -13.0% | -21.5% | -26.6% |
| B3-v3 | 31.1% | 80.5% | -12.2% | -5.1% | -9.7% |

## p50 latency (ms) by category

| Baseline | classify_analyze | code_format | extract_reason | privacy_redact_reason | summarize_synthesize |
|---|---|---|---|---|---|
| B0 | 3,094 | 2,677 | 3,597 | 2,090 | 2,701 |
| B1 | 4,156 | 5,006 | 4,224 | 11,014 | 17,157 |
| B2 | 3,358 | 4,584 | 4,144 | 3,638 | 4,256 |
| B2-LLM | 3,449 | 5,170 | 4,947 | 2,924 | 3,859 |
| B3 | 4,054 | 4,576 | 4,126 | 7,188 | 9,676 |
| B3-v2 | 6,384 | 5,079 | 10,875 | 7,247 | 7,619 |
| B4a | 4,096 | 4,572 | 4,963 | 7,432 | 16,940 |
| B4b | 2,626 | 2,203 | 2,710 | 7,326 | 9,467 |
| B4c | 19,500 | 12,766 | 19,572 | 14,983 | 19,363 |
| B3-v3 | 5,649 | 3,986 | 9,899 | 6,443 | 7,989 |

## Privacy: cloud exposure on `privacy_redact_reason`

| Baseline | Items | Requests leaking | Leak rate | Tokens leaked | Exposure | Payload source |
|---|---|---|---|---|---|---|
| B0 | 24 | 24 | 100.0% | 112/112 | 100.0% | captured |
| B1 | 24 | 0 | 0.0% | 0/112 | 0.0% | captured |
| B2 | 24 | 10 | 41.7% | 45/112 | 40.2% | captured |
| B2-LLM | 24 | 21 | 87.5% | 97/112 | 86.6% | captured |
| B3 | 24 | 13 | 54.2% | 23/112 | 20.5% | captured |
| B3-v2 | 24 | 9 | 37.5% | 10/112 | 8.9% | captured |
| B4a | 24 | 15 | 62.5% | 30/112 | 26.8% | captured |
| B4b | 24 | 24 | 100.0% | 112/112 | 100.0% | captured |
| B4c | 24 | 0 | 0.0% | 0/112 | 0.0% | captured |
| B3-v3 | 24 | 0 | 0.0% | 0/112 | 0.0% | captured |

## B2 threshold sweep on the dev split

Re-derived from the logged B0 and B1 runs: at threshold t the whole prompt goes local if complexity is `light` or score < t, otherwise to the cloud. Tune t on dev only.

| t | n | Routed local | Pass rate | Cloud tokens | Cloud tok. reduction vs B0 |
|---|---|---|---|---|---|
| 0 | 20 | 10 | 60.0% | 5,972 | 53.4% |
| 30 | 20 | 10 | 60.0% | 5,972 | 53.4% |
| 35 | 20 | 12 | 60.0% | 5,024 | 60.8% |
| 40 | 20 | 13 | 55.0% | 4,623 | 63.9% |
| 45 | 20 | 14 | 55.0% | 3,784 | 70.5% |
| 50 | 20 | 14 | 55.0% | 3,784 | 70.5% |
| 55 | 20 | 16 | 55.0% | 2,819 | 78.0% |
| 60 | 20 | 17 | 50.0% | 2,263 | 82.3% |
| 65 | 20 | 19 | 50.0% | 745 | 94.2% |
| 70 | 20 | 20 | 50.0% | 0 | 100.0% |
| 80 | 20 | 20 | 50.0% | 0 | 100.0% |
| 101 | 20 | 20 | 50.0% | 0 | 100.0% |

## Code tasks: sandboxed unit tests vs format validity

Unit tests run in `python3 -I` in a fresh temp dir with a timeout, with network, subprocess and file writes blocked. `unit_test_pass` = all asserts pass; `format_ok` = the requested JSON/Markdown structure is present; overall pass for code items requires both.

| Baseline | Code items | unit_test_pass | Mean fraction of tests passed | format_ok | Both |
|---|---|---|---|---|---|
| B0 | 19 | 73.7% | 90.4% | 84.2% | 63.2% |
| B1 | 19 | 47.4% | 77.7% | 78.9% | 42.1% |
| B2 | 19 | 47.4% | 77.7% | 84.2% | 47.4% |
| B2-LLM | 19 | 47.4% | 77.7% | 84.2% | 47.4% |
| B3 | 19 | 52.6% | 78.3% | 84.2% | 52.6% |
| B3-v2 | 19 | 52.6% | 78.3% | 84.2% | 52.6% |
| B4a | 19 | 47.4% | 77.7% | 84.2% | 47.4% |
| B4b | 19 | 73.7% | 89.1% | 78.9% | 57.9% |
| B4c | 19 | 68.4% | 86.1% | 94.7% | 63.2% |
| B3-v3 | 19 | 42.1% | 72.9% | 78.9% | 42.1% |

## SplitRoute rule classifier on these prompts

| Category | Items | light (single local step) | mixed (decomposed) | heavy |
|---|---|---|---|---|
| classify_analyze | 24 | 15 | 9 | 0 |
| code_format | 24 | 22 | 2 | 0 |
| extract_reason | 24 | 24 | 0 | 0 |
| privacy_redact_reason | 24 | 9 | 15 | 0 |
| summarize_synthesize | 24 | 3 | 21 | 0 |
| ALL | 120 | 73 | 47 | 0 |

## Notes

- Latency percentiles use wall-clock `total_ms` and exclude rows logged with an error; error counts are shown separately.
- `payload_source` = `captured` (direct mode), `reconstructed` (SplitRoute mode rebuilds cloud payloads from router rules; spot-check manually), or `simulated` (dry run).
- LLM-judge scores and human spot-checks are not computed here; the per-item `rubric` in the benchmark is for that later step.
