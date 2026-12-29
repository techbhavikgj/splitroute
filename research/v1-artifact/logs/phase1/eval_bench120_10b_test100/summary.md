# SplitRoute experiment summary

- Results file: `logs/phase1/results_bench120_qwen7b_10baselines.jsonl`
- Execution mode(s): direct
- Split evaluated: `test`
- Rows: 1000 (10 baselines)
- Errors logged: 0

Verifiable pass = all deterministic checks for the item pass (numeric answers within tolerance, required substrings present, forbidden substrings absent, valid JSON with required keys). Reductions are computed against **measured** B0 runs on the same items. PII metrics cover `privacy_redact_reason` items only: leak rate = share of requests with >= 1 sensitive token in any cloud-bound payload; exposure = leaked sensitive tokens / all sensitive tokens.

## Per baseline (overall)

| Baseline | System | n | Pass rate | Cloud tokens | Cloud tok. reduction vs B0 | Cost | Cost reduction vs B0 | Cost / success | p50 ms | p95 ms | Planner ms | Local ms | Cloud ms | PII leak rate | PII exposure |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B0 | Full Cloud | 100 | 87.0% | 64,547 | 0.0% | $0.4495 | 0.0% | $0.0052 | 2,904 | 5,887 | 0 | 0 | 2,987 | 100.0% | 100.0% |
| B1 | Local Only | 100 | 39.0% | 0 | 100.0% | $0.0000 | 100.0% | $0.0000 | 6,546 | 25,552 | 1 | 9,951 | 0 | 0.0% | 0.0% |
| B2 | Whole-prompt rule router | 100 | 43.0% | 14,007 | 78.3% | $0.0936 | 79.2% | $0.0022 | 4,044 | 21,570 | 1 | 6,116 | 678 | 40.0% | 38.0% |
| B2-LLM | Whole-prompt local LLM router | 100 | 82.0% | 54,145 | 16.1% | $0.3765 | 16.2% | $0.0046 | 4,072 | 8,069 | 580 | 2,086 | 2,691 | 90.0% | 89.1% |
| B3 | SplitRoute default hybrid | 100 | 46.0% | 29,204 | 54.8% | $0.1884 | 58.1% | $0.0041 | 6,344 | 15,060 | 0 | 5,699 | 1,342 | 50.0% | 18.5% |
| B3-v2 | Improved hybrid (classifier v2 + fact-preserving handoff) | 100 | 70.0% | 54,959 | 14.9% | $0.3581 | 20.3% | $0.0051 | 7,619 | 20,695 | 1 | 6,387 | 2,329 | 40.0% | 9.8% |
| B4a | Aggressive Local | 100 | 42.0% | 10,783 | 83.3% | $0.0640 | 85.8% | $0.0015 | 6,710 | 25,616 | 1 | 8,804 | 458 | 60.0% | 26.1% |
| B4b | Quality-First | 100 | 73.0% | 64,942 | -0.6% | $0.3909 | 13.1% | $0.0054 | 3,169 | 17,048 | 0 | 2,780 | 2,657 | 100.0% | 100.0% |
| B4c | Privacy-First | 100 | 71.0% | 83,286 | -29.0% | $0.5642 | -25.5% | $0.0079 | 17,337 | 36,764 | 1 | 15,669 | 3,724 | 0.0% | 0.0% |
| B3-v3 | B3-v3 | 100 | 72.0% | 54,673 | 15.3% | $0.3563 | 20.7% | $0.0049 | 7,132 | 15,864 | 1 | 5,224 | 2,360 | 0.0% | 0.0% |

## Verifiable pass rate by category

| Baseline | classify_analyze | code_format | extract_reason | privacy_redact_reason | summarize_synthesize |
|---|---|---|---|---|---|
| B0 | 100.0% | 70.0% | 90.0% | 100.0% | 75.0% |
| B1 | 45.0% | 45.0% | 10.0% | 50.0% | 45.0% |
| B2 | 45.0% | 50.0% | 5.0% | 60.0% | 55.0% |
| B2-LLM | 95.0% | 50.0% | 90.0% | 90.0% | 85.0% |
| B3 | 35.0% | 55.0% | 5.0% | 65.0% | 70.0% |
| B3-v2 | 60.0% | 55.0% | 75.0% | 80.0% | 80.0% |
| B4a | 35.0% | 50.0% | 15.0% | 65.0% | 45.0% |
| B4b | 80.0% | 65.0% | 65.0% | 85.0% | 70.0% |
| B4c | 80.0% | 65.0% | 50.0% | 85.0% | 75.0% |
| B3-v3 | 65.0% | 50.0% | 80.0% | 80.0% | 85.0% |

## Cloud token reduction vs B0 by category

| Baseline | classify_analyze | code_format | extract_reason | privacy_redact_reason | summarize_synthesize |
|---|---|---|---|---|---|
| B0 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| B1 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| B2 | 86.9% | 100.0% | 100.0% | 52.3% | 41.0% |
| B2-LLM | 7.8% | 81.3% | -0.2% | 4.4% | 1.7% |
| B3 | 55.0% | 89.0% | 100.0% | 18.6% | -11.4% |
| B3-v2 | 30.4% | 89.0% | -12.5% | -3.4% | -11.5% |
| B4a | 100.0% | 100.0% | 100.0% | 21.6% | 87.1% |
| B4b | 3.9% | 10.9% | 31.3% | -27.5% | -38.7% |
| B4c | -44.9% | -39.1% | -16.1% | -23.1% | -27.7% |
| B3-v3 | 30.7% | 88.9% | -13.0% | -2.8% | -9.1% |

## p50 latency (ms) by category

| Baseline | classify_analyze | code_format | extract_reason | privacy_redact_reason | summarize_synthesize |
|---|---|---|---|---|---|
| B0 | 3,296 | 2,888 | 3,597 | 2,090 | 2,653 |
| B1 | 3,875 | 5,006 | 4,224 | 11,486 | 17,157 |
| B2 | 3,270 | 4,584 | 4,144 | 3,832 | 4,094 |
| B2-LLM | 3,440 | 5,170 | 4,947 | 3,008 | 3,803 |
| B3 | 3,567 | 4,576 | 4,126 | 7,003 | 9,676 |
| B3-v2 | 5,990 | 4,592 | 10,574 | 7,073 | 7,356 |
| B4a | 3,810 | 4,572 | 4,963 | 7,195 | 16,940 |
| B4b | 2,626 | 2,203 | 2,581 | 7,168 | 8,806 |
| B4c | 19,500 | 12,942 | 19,587 | 16,453 | 19,363 |
| B3-v3 | 5,472 | 3,655 | 8,884 | 6,536 | 7,836 |

## Privacy: cloud exposure on `privacy_redact_reason`

| Baseline | Items | Requests leaking | Leak rate | Tokens leaked | Exposure | Payload source |
|---|---|---|---|---|---|---|
| B0 | 20 | 20 | 100.0% | 92/92 | 100.0% | captured |
| B1 | 20 | 0 | 0.0% | 0/92 | 0.0% | captured |
| B2 | 20 | 8 | 40.0% | 35/92 | 38.0% | captured |
| B2-LLM | 20 | 18 | 90.0% | 82/92 | 89.1% | captured |
| B3 | 20 | 10 | 50.0% | 17/92 | 18.5% | captured |
| B3-v2 | 20 | 8 | 40.0% | 9/92 | 9.8% | captured |
| B4a | 20 | 12 | 60.0% | 24/92 | 26.1% | captured |
| B4b | 20 | 20 | 100.0% | 92/92 | 100.0% | captured |
| B4c | 20 | 0 | 0.0% | 0/92 | 0.0% | captured |
| B3-v3 | 20 | 0 | 0.0% | 0/92 | 0.0% | captured |

## Code tasks: sandboxed unit tests vs format validity

Unit tests run in `python3 -I` in a fresh temp dir with a timeout, with network, subprocess and file writes blocked. `unit_test_pass` = all asserts pass; `format_ok` = the requested JSON/Markdown structure is present; overall pass for code items requires both.

| Baseline | Code items | unit_test_pass | Mean fraction of tests passed | format_ok | Both |
|---|---|---|---|---|---|
| B0 | 16 | 68.8% | 88.6% | 87.5% | 62.5% |
| B1 | 16 | 37.5% | 73.5% | 75.0% | 31.2% |
| B2 | 16 | 37.5% | 73.5% | 81.2% | 37.5% |
| B2-LLM | 16 | 37.5% | 73.5% | 81.2% | 37.5% |
| B3 | 16 | 43.8% | 74.3% | 81.2% | 43.8% |
| B3-v2 | 16 | 43.8% | 74.3% | 81.2% | 43.8% |
| B4a | 16 | 37.5% | 73.5% | 81.2% | 37.5% |
| B4b | 16 | 68.8% | 87.1% | 81.2% | 56.2% |
| B4c | 16 | 62.5% | 83.4% | 93.8% | 56.2% |
| B3-v3 | 16 | 37.5% | 70.5% | 75.0% | 37.5% |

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
