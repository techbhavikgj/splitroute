# SplitRoute experiment summary

- Results file: `logs/phase1/results_bench120_llama8b_sonnet56.jsonl`
- Execution mode(s): direct
- Split evaluated: `test`
- Rows: 700 (7 baselines)
- Errors logged: 0

Verifiable pass = all deterministic checks for the item pass (numeric answers within tolerance, required substrings present, forbidden substrings absent, valid JSON with required keys). Reductions are computed against **measured** B0 runs on the same items. PII metrics cover `privacy_redact_reason` items only: leak rate = share of requests with >= 1 sensitive token in any cloud-bound payload; exposure = leaked sensitive tokens / all sensitive tokens.

## Per baseline (overall)

| Baseline | System | n | Pass rate | Cloud tokens | Cloud tok. reduction vs B0 | Cost | Cost reduction vs B0 | Cost / success | p50 ms | p95 ms | Planner ms | Local ms | Cloud ms | PII leak rate | PII exposure |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B0 | Full Cloud | 100 | 82.0% | 115,395 | 0.0% | $0.8310 | 0.0% | $0.0101 | 5,369 | 8,200 | 0 | 0 | 5,304 | 100.0% | 100.0% |
| B1 | Local Only | 100 | 44.0% | 0 | 100.0% | $0.0000 | 100.0% | $0.0000 | 7,516 | 22,837 | 1 | 10,443 | 0 | 0.0% | 0.0% |
| B2 | Whole-prompt rule router | 100 | 52.0% | 27,920 | 75.8% | $0.2002 | 75.9% | $0.0038 | 6,951 | 19,320 | 1 | 6,668 | 1,342 | 40.0% | 38.0% |
| B2-LLM | Whole-prompt local LLM router | 100 | 77.0% | 92,690 | 19.7% | $0.6727 | 19.1% | $0.0087 | 6,466 | 12,419 | 575 | 2,364 | 4,299 | 45.0% | 44.6% |
| B3-v2 | Improved hybrid (classifier v2 + fact-preserving handoff) | 100 | 77.0% | 107,262 | 7.0% | $0.6569 | 20.9% | $0.0085 | 11,111 | 23,444 | 1 | 7,222 | 3,993 | 80.0% | 71.7% |
| B4c | Privacy-First | 100 | 63.0% | 121,422 | -5.2% | $0.8798 | -5.9% | $0.0140 | 16,622 | 25,896 | 1 | 11,300 | 5,934 | 0.0% | 0.0% |
| B3-v3 | B3-v3 | 100 | 72.0% | 107,864 | 6.5% | $0.6627 | 20.3% | $0.0092 | 11,299 | 21,566 | 1 | 7,194 | 3,949 | 65.0% | 14.1% |

## Verifiable pass rate by category

| Baseline | classify_analyze | code_format | extract_reason | privacy_redact_reason | summarize_synthesize |
|---|---|---|---|---|---|
| B0 | 75.0% | 80.0% | 95.0% | 85.0% | 75.0% |
| B1 | 65.0% | 55.0% | 20.0% | 40.0% | 40.0% |
| B2 | 75.0% | 55.0% | 20.0% | 50.0% | 60.0% |
| B2-LLM | 85.0% | 70.0% | 90.0% | 65.0% | 75.0% |
| B3-v2 | 80.0% | 55.0% | 95.0% | 80.0% | 75.0% |
| B4c | 85.0% | 65.0% | 20.0% | 65.0% | 80.0% |
| B3-v3 | 75.0% | 55.0% | 90.0% | 75.0% | 65.0% |

## Cloud token reduction vs B0 by category

| Baseline | classify_analyze | code_format | extract_reason | privacy_redact_reason | summarize_synthesize |
|---|---|---|---|---|---|
| B0 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| B1 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| B2 | 87.7% | 100.0% | 100.0% | 54.8% | 46.1% |
| B2-LLM | 10.1% | 37.2% | 0.7% | 51.1% | 5.6% |
| B3-v2 | 26.3% | 91.9% | -36.3% | -16.9% | -10.1% |
| B4c | -4.2% | -40.2% | 7.1% | -10.6% | 11.5% |
| B3-v3 | 26.2% | 91.0% | -36.1% | -19.1% | -9.7% |

## p50 latency (ms) by category

| Baseline | classify_analyze | code_format | extract_reason | privacy_redact_reason | summarize_synthesize |
|---|---|---|---|---|---|
| B0 | 6,592 | 4,751 | 3,938 | 4,346 | 7,708 |
| B1 | 4,643 | 6,654 | 6,925 | 13,039 | 17,614 |
| B2 | 4,614 | 6,621 | 6,923 | 6,792 | 8,050 |
| B2-LLM | 7,222 | 5,171 | 4,499 | 7,200 | 8,122 |
| B3-v2 | 7,740 | 6,612 | 12,050 | 11,027 | 12,737 |
| B4c | 18,470 | 18,215 | 16,360 | 15,361 | 18,150 |
| B3-v3 | 7,757 | 6,624 | 12,444 | 11,924 | 12,651 |

## Privacy: cloud exposure on `privacy_redact_reason`

| Baseline | Items | Requests leaking | Leak rate | Tokens leaked | Exposure | Payload source |
|---|---|---|---|---|---|---|
| B0 | 20 | 20 | 100.0% | 92/92 | 100.0% | captured |
| B1 | 20 | 0 | 0.0% | 0/92 | 0.0% | captured |
| B2 | 20 | 8 | 40.0% | 35/92 | 38.0% | captured |
| B2-LLM | 20 | 9 | 45.0% | 41/92 | 44.6% | captured |
| B3-v2 | 20 | 16 | 80.0% | 66/92 | 71.7% | captured |
| B4c | 20 | 0 | 0.0% | 0/92 | 0.0% | captured |
| B3-v3 | 20 | 13 | 65.0% | 13/92 | 14.1% | captured |

## Code tasks: sandboxed unit tests vs format validity

Unit tests run in `python3 -I` in a fresh temp dir with a timeout, with network, subprocess and file writes blocked. `unit_test_pass` = all asserts pass; `format_ok` = the requested JSON/Markdown structure is present; overall pass for code items requires both.

| Baseline | Code items | unit_test_pass | Mean fraction of tests passed | format_ok | Both |
|---|---|---|---|---|---|
| B0 | 16 | 75.0% | 83.3% | 87.5% | 75.0% |
| B1 | 16 | 43.8% | 78.3% | 75.0% | 43.8% |
| B2 | 16 | 43.8% | 78.3% | 75.0% | 43.8% |
| B2-LLM | 16 | 62.5% | 79.1% | 81.2% | 62.5% |
| B3-v2 | 16 | 43.8% | 78.3% | 75.0% | 43.8% |
| B4c | 16 | 62.5% | 81.4% | 87.5% | 56.2% |
| B3-v3 | 16 | 43.8% | 78.3% | 75.0% | 43.8% |

## SplitRoute rule classifier on these prompts

| Category | Items | light (single local step) | mixed (decomposed) | heavy |
|---|---|---|---|---|
| classify_analyze | 20 | 13 | 7 | 0 |
| code_format | 20 | 19 | 1 | 0 |
| extract_reason | 20 | 20 | 0 | 0 |
| privacy_redact_reason | 20 | 8 | 12 | 0 |
| summarize_synthesize | 20 | 3 | 17 | 0 |
| ALL | 100 | 63 | 37 | 0 |

## Notes

- Latency percentiles use wall-clock `total_ms` and exclude rows logged with an error; error counts are shown separately.
- `payload_source` = `captured` (direct mode), `reconstructed` (SplitRoute mode rebuilds cloud payloads from router rules; spot-check manually), or `simulated` (dry run).
- LLM-judge scores and human spot-checks are not computed here; the per-item `rubric` in the benchmark is for that later step.
