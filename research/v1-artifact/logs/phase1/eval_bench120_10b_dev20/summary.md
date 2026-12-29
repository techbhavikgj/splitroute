# SplitRoute experiment summary

- Results file: `logs/phase1/results_bench120_qwen7b_10baselines.jsonl`
- Execution mode(s): direct
- Split evaluated: `dev`
- Rows: 200 (10 baselines)
- Errors logged: 0

Verifiable pass = all deterministic checks for the item pass (numeric answers within tolerance, required substrings present, forbidden substrings absent, valid JSON with required keys). Reductions are computed against **measured** B0 runs on the same items. PII metrics cover `privacy_redact_reason` items only: leak rate = share of requests with >= 1 sensitive token in any cloud-bound payload; exposure = leaked sensitive tokens / all sensitive tokens.

## Per baseline (overall)

| Baseline | System | n | Pass rate | Cloud tokens | Cloud tok. reduction vs B0 | Cost | Cost reduction vs B0 | Cost / success | p50 ms | p95 ms | Planner ms | Local ms | Cloud ms | PII leak rate | PII exposure |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B0 | Full Cloud | 20 | 90.0% | 12,813 | 0.0% | $0.0850 | 0.0% | $0.0047 | 2,481 | 4,532 | 1 | 0 | 2,730 | 100.0% | 100.0% |
| B1 | Local Only | 20 | 50.0% | 0 | 100.0% | $0.0000 | 100.0% | $0.0000 | 9,581 | 23,207 | 1 | 10,366 | 0 | 0.0% | 0.0% |
| B2 | Whole-prompt rule router | 20 | 65.0% | 3,846 | 70.0% | $0.0253 | 70.2% | $0.0019 | 4,073 | 17,431 | 1 | 5,364 | 972 | 50.0% | 50.0% |
| B2-LLM | Whole-prompt local LLM router | 20 | 80.0% | 10,295 | 19.7% | $0.0696 | 18.1% | $0.0043 | 3,978 | 12,190 | 621 | 2,697 | 2,441 | 75.0% | 75.0% |
| B3 | SplitRoute default hybrid | 20 | 60.0% | 7,447 | 41.9% | $0.0476 | 44.0% | $0.0040 | 8,051 | 12,257 | 1 | 5,602 | 1,624 | 75.0% | 30.0% |
| B3-v2 | Improved hybrid (classifier v2 + fact-preserving handoff) | 20 | 80.0% | 13,171 | -2.8% | $0.0788 | 7.2% | $0.0049 | 9,197 | 17,207 | 1 | 6,672 | 2,619 | 25.0% | 5.0% |
| B4a | Aggressive Local | 20 | 60.0% | 2,499 | 80.5% | $0.0139 | 83.7% | $0.0012 | 8,116 | 22,997 | 1 | 9,130 | 525 | 75.0% | 30.0% |
| B4b | Quality-First | 20 | 85.0% | 14,217 | -11.0% | $0.0828 | 2.5% | $0.0049 | 5,378 | 13,076 | 1 | 3,366 | 2,753 | 100.0% | 100.0% |
| B4c | Privacy-First | 20 | 80.0% | 15,313 | -19.5% | $0.0988 | -16.3% | $0.0062 | 14,799 | 27,281 | 1 | 13,131 | 3,616 | 0.0% | 0.0% |
| B3-v3 | B3-v3 | 20 | 65.0% | 12,674 | 1.1% | $0.0762 | 10.4% | $0.0059 | 8,081 | 15,768 | 1 | 5,396 | 2,681 | 0.0% | 0.0% |

## Verifiable pass rate by category

| Baseline | classify_analyze | code_format | extract_reason | privacy_redact_reason | summarize_synthesize |
|---|---|---|---|---|---|
| B0 | 100.0% | 75.0% | 100.0% | 75.0% | 100.0% |
| B1 | 25.0% | 100.0% | 0.0% | 50.0% | 75.0% |
| B2 | 100.0% | 100.0% | 0.0% | 50.0% | 75.0% |
| B2-LLM | 100.0% | 100.0% | 75.0% | 50.0% | 75.0% |
| B3 | 75.0% | 100.0% | 0.0% | 50.0% | 75.0% |
| B3-v2 | 75.0% | 100.0% | 75.0% | 75.0% | 75.0% |
| B4a | 75.0% | 100.0% | 0.0% | 50.0% | 75.0% |
| B4b | 100.0% | 75.0% | 75.0% | 75.0% | 100.0% |
| B4c | 100.0% | 100.0% | 25.0% | 75.0% | 100.0% |
| B3-v3 | 50.0% | 75.0% | 75.0% | 75.0% | 50.0% |

## Cloud token reduction vs B0 by category

| Baseline | classify_analyze | code_format | extract_reason | privacy_redact_reason | summarize_synthesize |
|---|---|---|---|---|---|
| B0 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| B1 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| B2 | 76.1% | 100.0% | 100.0% | 53.4% | 14.5% |
| B2-LLM | 12.9% | 75.1% | -1.0% | 29.0% | 15.8% |
| B3 | 36.5% | 45.4% | 100.0% | 15.8% | -21.8% |
| B3-v2 | 30.5% | 8.0% | -8.9% | -27.3% | -10.5% |
| B4a | 100.0% | 100.0% | 100.0% | 18.1% | 71.7% |
| B4b | -13.0% | -24.3% | 28.2% | -21.8% | -51.2% |
| B4c | -32.5% | -55.3% | 0.5% | -12.4% | -21.9% |
| B3-v3 | 33.2% | 24.4% | -8.6% | -17.5% | -12.4% |

## p50 latency (ms) by category

| Baseline | classify_analyze | code_format | extract_reason | privacy_redact_reason | summarize_synthesize |
|---|---|---|---|---|---|
| B0 | 2,676 | 1,927 | 3,800 | 2,066 | 3,510 |
| B1 | 11,606 | 5,283 | 5,488 | 9,764 | 16,877 |
| B2 | 4,044 | 5,250 | 5,409 | 1,766 | 4,391 |
| B2-LLM | 3,611 | 4,987 | 5,291 | 2,275 | 5,907 |
| B3 | 6,472 | 5,136 | 5,388 | 7,606 | 10,241 |
| B3-v2 | 7,506 | 9,494 | 12,502 | 8,121 | 8,896 |
| B4a | 11,714 | 5,274 | 5,398 | 7,855 | 16,903 |
| B4b | 4,819 | 2,596 | 2,764 | 7,558 | 10,691 |
| B4c | 20,549 | 10,880 | 17,439 | 13,242 | 20,497 |
| B3-v3 | 6,083 | 7,595 | 10,973 | 5,905 | 8,569 |

## Privacy: cloud exposure on `privacy_redact_reason`

| Baseline | Items | Requests leaking | Leak rate | Tokens leaked | Exposure | Payload source |
|---|---|---|---|---|---|---|
| B0 | 4 | 4 | 100.0% | 20/20 | 100.0% | captured |
| B1 | 4 | 0 | 0.0% | 0/20 | 0.0% | captured |
| B2 | 4 | 2 | 50.0% | 10/20 | 50.0% | captured |
| B2-LLM | 4 | 3 | 75.0% | 15/20 | 75.0% | captured |
| B3 | 4 | 3 | 75.0% | 6/20 | 30.0% | captured |
| B3-v2 | 4 | 1 | 25.0% | 1/20 | 5.0% | captured |
| B4a | 4 | 3 | 75.0% | 6/20 | 30.0% | captured |
| B4b | 4 | 4 | 100.0% | 20/20 | 100.0% | captured |
| B4c | 4 | 0 | 0.0% | 0/20 | 0.0% | captured |
| B3-v3 | 4 | 0 | 0.0% | 0/20 | 0.0% | captured |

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
| B0 | 3 | 100.0% | 100.0% | 66.7% | 66.7% |
| B1 | 3 | 100.0% | 100.0% | 100.0% | 100.0% |
| B2 | 3 | 100.0% | 100.0% | 100.0% | 100.0% |
| B2-LLM | 3 | 100.0% | 100.0% | 100.0% | 100.0% |
| B3 | 3 | 100.0% | 100.0% | 100.0% | 100.0% |
| B3-v2 | 3 | 100.0% | 100.0% | 100.0% | 100.0% |
| B4a | 3 | 100.0% | 100.0% | 100.0% | 100.0% |
| B4b | 3 | 100.0% | 100.0% | 66.7% | 66.7% |
| B4c | 3 | 100.0% | 100.0% | 100.0% | 100.0% |
| B3-v3 | 3 | 66.7% | 85.7% | 100.0% | 66.7% |

## SplitRoute rule classifier on these prompts

| Category | Items | light (single local step) | mixed (decomposed) | heavy |
|---|---|---|---|---|
| classify_analyze | 4 | 2 | 2 | 0 |
| code_format | 4 | 3 | 1 | 0 |
| extract_reason | 4 | 4 | 0 | 0 |
| privacy_redact_reason | 4 | 1 | 3 | 0 |
| summarize_synthesize | 4 | 0 | 4 | 0 |
| ALL | 20 | 10 | 10 | 0 |

## Notes

- Latency percentiles use wall-clock `total_ms` and exclude rows logged with an error; error counts are shown separately.
- `payload_source` = `captured` (direct mode), `reconstructed` (SplitRoute mode rebuilds cloud payloads from router rules; spot-check manually), or `simulated` (dry run).
- LLM-judge scores and human spot-checks are not computed here; the per-item `rubric` in the benchmark is for that later step.
