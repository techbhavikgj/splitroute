# SplitRoute experiment summary

- Results file: `logs/phase1/results_bench120_llama8b_sonnet56.jsonl`
- Execution mode(s): direct
- Split evaluated: `all`
- Rows: 840 (7 baselines)
- Errors logged: 0

Verifiable pass = all deterministic checks for the item pass (numeric answers within tolerance, required substrings present, forbidden substrings absent, valid JSON with required keys). Reductions are computed against **measured** B0 runs on the same items. PII metrics cover `privacy_redact_reason` items only: leak rate = share of requests with >= 1 sensitive token in any cloud-bound payload; exposure = leaked sensitive tokens / all sensitive tokens.

## Per baseline (overall)

| Baseline | System | n | Pass rate | Cloud tokens | Cloud tok. reduction vs B0 | Cost | Cost reduction vs B0 | Cost / success | p50 ms | p95 ms | Planner ms | Local ms | Cloud ms | PII leak rate | PII exposure |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B0 | Full Cloud | 120 | 85.0% | 138,700 | 0.0% | $0.9923 | 0.0% | $0.0097 | 5,265 | 8,183 | 1 | 0 | 5,266 | 100.0% | 100.0% |
| B1 | Local Only | 120 | 45.0% | 0 | 100.0% | $0.0000 | 100.0% | $0.0000 | 7,657 | 22,837 | 1 | 10,679 | 0 | 0.0% | 0.0% |
| B2 | Whole-prompt rule router | 120 | 55.8% | 35,880 | 74.1% | $0.2575 | 74.1% | $0.0038 | 6,906 | 19,037 | 1 | 6,554 | 1,437 | 41.7% | 40.2% |
| B2-LLM | Whole-prompt local LLM router | 120 | 79.2% | 107,704 | 22.3% | $0.7734 | 22.1% | $0.0081 | 6,427 | 15,725 | 580 | 2,742 | 4,104 | 41.7% | 41.1% |
| B3-v2 | Improved hybrid (classifier v2 + fact-preserving handoff) | 120 | 79.2% | 133,617 | 3.7% | $0.8158 | 17.8% | $0.0086 | 11,529 | 22,666 | 1 | 7,240 | 4,132 | 79.2% | 71.4% |
| B4c | Privacy-First | 120 | 65.0% | 148,397 | -7.0% | $1.0659 | -7.4% | $0.0137 | 16,542 | 26,048 | 1 | 11,207 | 5,950 | 0.0% | 0.0% |
| B3-v3 | B3-v3 | 120 | 74.2% | 134,379 | 3.1% | $0.8236 | 17.0% | $0.0093 | 11,714 | 21,549 | 1 | 7,233 | 4,093 | 62.5% | 15.2% |

## Verifiable pass rate by category

| Baseline | classify_analyze | code_format | extract_reason | privacy_redact_reason | summarize_synthesize |
|---|---|---|---|---|---|
| B0 | 79.2% | 83.3% | 95.8% | 87.5% | 79.2% |
| B1 | 66.7% | 58.3% | 16.7% | 37.5% | 45.8% |
| B2 | 79.2% | 58.3% | 20.8% | 54.2% | 66.7% |
| B2-LLM | 87.5% | 70.8% | 91.7% | 66.7% | 79.2% |
| B3-v2 | 83.3% | 58.3% | 91.7% | 83.3% | 79.2% |
| B4c | 87.5% | 66.7% | 25.0% | 66.7% | 79.2% |
| B3-v3 | 79.2% | 58.3% | 87.5% | 75.0% | 70.8% |

## Cloud token reduction vs B0 by category

| Baseline | classify_analyze | code_format | extract_reason | privacy_redact_reason | summarize_synthesize |
|---|---|---|---|---|---|
| B0 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| B1 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| B2 | 86.1% | 100.0% | 100.0% | 54.3% | 40.9% |
| B2-LLM | 9.1% | 43.0% | 1.0% | 56.6% | 9.7% |
| B3-v2 | 26.9% | 81.4% | -36.4% | -18.9% | -13.7% |
| B4c | -5.8% | -40.6% | 1.6% | -10.6% | 9.5% |
| B3-v3 | 27.2% | 79.2% | -36.2% | -21.0% | -13.2% |

## p50 latency (ms) by category

| Baseline | classify_analyze | code_format | extract_reason | privacy_redact_reason | summarize_synthesize |
|---|---|---|---|---|---|
| B0 | 6,521 | 4,082 | 4,046 | 4,400 | 7,621 |
| B1 | 4,915 | 6,654 | 6,665 | 14,866 | 17,118 |
| B2 | 4,782 | 6,621 | 6,669 | 6,606 | 7,998 |
| B2-LLM | 7,222 | 5,171 | 4,704 | 7,200 | 8,085 |
| B3-v2 | 7,740 | 6,742 | 12,594 | 11,027 | 12,771 |
| B4c | 18,916 | 16,364 | 16,698 | 15,361 | 17,920 |
| B3-v3 | 7,757 | 6,756 | 12,799 | 11,924 | 12,651 |

## Privacy: cloud exposure on `privacy_redact_reason`

| Baseline | Items | Requests leaking | Leak rate | Tokens leaked | Exposure | Payload source |
|---|---|---|---|---|---|---|
| B0 | 24 | 24 | 100.0% | 112/112 | 100.0% | captured |
| B1 | 24 | 0 | 0.0% | 0/112 | 0.0% | captured |
| B2 | 24 | 10 | 41.7% | 45/112 | 40.2% | captured |
| B2-LLM | 24 | 10 | 41.7% | 46/112 | 41.1% | captured |
| B3-v2 | 24 | 19 | 79.2% | 80/112 | 71.4% | captured |
| B4c | 24 | 0 | 0.0% | 0/112 | 0.0% | captured |
| B3-v3 | 24 | 15 | 62.5% | 17/112 | 15.2% | captured |

## B2 threshold sweep on the dev split

Re-derived from the logged B0 and B1 runs: at threshold t the whole prompt goes local if complexity is `light` or score < t, otherwise to the cloud. Tune t on dev only.

| t | n | Routed local | Pass rate | Cloud tokens | Cloud tok. reduction vs B0 |
|---|---|---|---|---|---|
| 0 | 20 | 10 | 70.0% | 12,308 | 47.2% |
| 30 | 20 | 10 | 70.0% | 12,308 | 47.2% |
| 35 | 20 | 12 | 70.0% | 10,191 | 56.3% |
| 40 | 20 | 13 | 70.0% | 9,368 | 59.8% |
| 45 | 20 | 14 | 70.0% | 7,912 | 66.1% |
| 50 | 20 | 14 | 70.0% | 7,912 | 66.1% |
| 55 | 20 | 16 | 60.0% | 5,639 | 75.8% |
| 60 | 20 | 17 | 55.0% | 4,493 | 80.7% |
| 65 | 20 | 19 | 50.0% | 1,549 | 93.4% |
| 70 | 20 | 20 | 50.0% | 0 | 100.0% |
| 80 | 20 | 20 | 50.0% | 0 | 100.0% |
| 101 | 20 | 20 | 50.0% | 0 | 100.0% |

## Code tasks: sandboxed unit tests vs format validity

Unit tests run in `python3 -I` in a fresh temp dir with a timeout, with network, subprocess and file writes blocked. `unit_test_pass` = all asserts pass; `format_ok` = the requested JSON/Markdown structure is present; overall pass for code items requires both.

| Baseline | Code items | unit_test_pass | Mean fraction of tests passed | format_ok | Both |
|---|---|---|---|---|---|
| B0 | 19 | 78.9% | 86.0% | 89.5% | 78.9% |
| B1 | 19 | 47.4% | 79.5% | 73.7% | 47.4% |
| B2 | 19 | 47.4% | 79.5% | 73.7% | 47.4% |
| B2-LLM | 19 | 63.2% | 78.6% | 78.9% | 63.2% |
| B3-v2 | 19 | 47.4% | 79.5% | 73.7% | 47.4% |
| B4c | 19 | 68.4% | 84.3% | 89.5% | 63.2% |
| B3-v3 | 19 | 47.4% | 79.5% | 73.7% | 47.4% |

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
