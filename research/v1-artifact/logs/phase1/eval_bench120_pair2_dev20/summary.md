# SplitRoute experiment summary

- Results file: `logs/phase1/results_bench120_llama8b_sonnet56.jsonl`
- Execution mode(s): direct
- Split evaluated: `dev`
- Rows: 140 (7 baselines)
- Errors logged: 0

Verifiable pass = all deterministic checks for the item pass (numeric answers within tolerance, required substrings present, forbidden substrings absent, valid JSON with required keys). Reductions are computed against **measured** B0 runs on the same items. PII metrics cover `privacy_redact_reason` items only: leak rate = share of requests with >= 1 sensitive token in any cloud-bound payload; exposure = leaked sensitive tokens / all sensitive tokens.

## Per baseline (overall)

| Baseline | System | n | Pass rate | Cloud tokens | Cloud tok. reduction vs B0 | Cost | Cost reduction vs B0 | Cost / success | p50 ms | p95 ms | Planner ms | Local ms | Cloud ms | PII leak rate | PII exposure |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B0 | Full Cloud | 20 | 100.0% | 23,305 | 0.0% | $0.1613 | 0.0% | $0.0081 | 4,871 | 7,490 | 1 | 0 | 5,074 | 100.0% | 100.0% |
| B1 | Local Only | 20 | 50.0% | 0 | 100.0% | $0.0000 | 100.0% | $0.0000 | 12,847 | 21,626 | 1 | 11,858 | 0 | 0.0% | 0.0% |
| B2 | Whole-prompt rule router | 20 | 75.0% | 7,960 | 65.8% | $0.0573 | 64.5% | $0.0038 | 6,270 | 16,840 | 1 | 5,989 | 1,910 | 50.0% | 50.0% |
| B2-LLM | Whole-prompt local LLM router | 20 | 90.0% | 15,014 | 35.6% | $0.1007 | 37.6% | $0.0056 | 5,588 | 16,919 | 602 | 4,637 | 3,127 | 25.0% | 25.0% |
| B3-v2 | Improved hybrid (classifier v2 + fact-preserving handoff) | 20 | 90.0% | 26,355 | -13.1% | $0.1589 | 1.5% | $0.0088 | 12,569 | 19,398 | 1 | 7,334 | 4,830 | 75.0% | 70.0% |
| B4c | Privacy-First | 20 | 75.0% | 26,975 | -15.7% | $0.1861 | -15.4% | $0.0124 | 16,356 | 26,571 | 1 | 10,744 | 6,028 | 0.0% | 0.0% |
| B3-v3 | B3-v3 | 20 | 85.0% | 26,515 | -13.8% | $0.1609 | 0.3% | $0.0095 | 12,821 | 18,652 | 1 | 7,431 | 4,812 | 50.0% | 20.0% |

## Verifiable pass rate by category

| Baseline | classify_analyze | code_format | extract_reason | privacy_redact_reason | summarize_synthesize |
|---|---|---|---|---|---|
| B0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| B1 | 75.0% | 75.0% | 0.0% | 25.0% | 75.0% |
| B2 | 100.0% | 75.0% | 25.0% | 75.0% | 100.0% |
| B2-LLM | 100.0% | 75.0% | 100.0% | 75.0% | 100.0% |
| B3-v2 | 100.0% | 75.0% | 75.0% | 100.0% | 100.0% |
| B4c | 100.0% | 75.0% | 50.0% | 75.0% | 75.0% |
| B3-v3 | 100.0% | 75.0% | 75.0% | 75.0% | 100.0% |

## Cloud token reduction vs B0 by category

| Baseline | classify_analyze | code_format | extract_reason | privacy_redact_reason | summarize_synthesize |
|---|---|---|---|---|---|
| B0 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| B1 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| B2 | 78.1% | 100.0% | 100.0% | 52.0% | 15.5% |
| B2-LLM | 3.8% | 79.0% | 2.3% | 82.1% | 30.2% |
| B3-v2 | 29.5% | 16.8% | -36.7% | -28.1% | -31.6% |
| B4c | -14.1% | -43.4% | -22.2% | -10.9% | -0.4% |
| B3-v3 | 32.5% | 6.8% | -36.5% | -29.4% | -30.8% |

## p50 latency (ms) by category

| Baseline | classify_analyze | code_format | extract_reason | privacy_redact_reason | summarize_synthesize |
|---|---|---|---|---|---|
| B0 | 5,922 | 3,101 | 4,565 | 5,547 | 7,357 |
| B1 | 12,027 | 7,861 | 5,320 | 16,873 | 16,577 |
| B2 | 4,989 | 7,874 | 5,688 | 5,157 | 7,719 |
| B2-LLM | 6,211 | 7,477 | 4,856 | 10,317 | 7,812 |
| B3-v2 | 10,920 | 12,735 | 14,536 | 10,929 | 13,150 |
| B4c | 20,305 | 12,479 | 17,303 | 15,016 | 16,855 |
| B3-v3 | 11,161 | 13,161 | 14,263 | 11,445 | 12,959 |

## Privacy: cloud exposure on `privacy_redact_reason`

| Baseline | Items | Requests leaking | Leak rate | Tokens leaked | Exposure | Payload source |
|---|---|---|---|---|---|---|
| B0 | 4 | 4 | 100.0% | 20/20 | 100.0% | captured |
| B1 | 4 | 0 | 0.0% | 0/20 | 0.0% | captured |
| B2 | 4 | 2 | 50.0% | 10/20 | 50.0% | captured |
| B2-LLM | 4 | 1 | 25.0% | 5/20 | 25.0% | captured |
| B3-v2 | 4 | 3 | 75.0% | 14/20 | 70.0% | captured |
| B4c | 4 | 0 | 0.0% | 0/20 | 0.0% | captured |
| B3-v3 | 4 | 2 | 50.0% | 4/20 | 20.0% | captured |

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
| B0 | 3 | 100.0% | 100.0% | 100.0% | 100.0% |
| B1 | 3 | 66.7% | 85.7% | 66.7% | 66.7% |
| B2 | 3 | 66.7% | 85.7% | 66.7% | 66.7% |
| B2-LLM | 3 | 66.7% | 76.2% | 66.7% | 66.7% |
| B3-v2 | 3 | 66.7% | 85.7% | 66.7% | 66.7% |
| B4c | 3 | 100.0% | 100.0% | 100.0% | 100.0% |
| B3-v3 | 3 | 66.7% | 85.7% | 66.7% | 66.7% |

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
