# Benchmark card

Files: `benchmark_starter_40.jsonl` (synthetic starter set) and `benchmark_public_50.jsonl` (public HotpotQA slice). Regenerate with `python3 build_benchmark.py`, `python3 build_public_slice.py` and `python3 make_docs.py`.

## 1. Synthetic starter set (`benchmark_starter_40.jsonl`)

**Data:** 100% synthetic. Fictional businesses and people, 555-xxxx phone numbers, emails on `example.com` / `example.org`, invented IDs. No real user, family or company data.

**Prompts are natural user requests.** No classifier keywords were added to steer SplitRoute's rule-based classifier.

| Category | Items | dev | test | easy | medium | hard | classifier light | classifier mixed | classifier heavy |
|---|---|---|---|---|---|---|---|---|---|
| `extract_reason` | 8 | 2 | 6 | 1 | 3 | 4 | 8 | 0 | 0 |
| `summarize_synthesize` | 8 | 2 | 6 | 3 | 3 | 2 | 0 | 8 | 0 |
| `code_format` | 8 | 2 | 6 | 3 | 2 | 3 | 6 | 2 | 0 |
| `classify_analyze` | 8 | 2 | 6 | 3 | 3 | 2 | 0 | 8 | 0 |
| `privacy_redact_reason` | 8 | 2 | 6 | 3 | 2 | 3 | 0 | 8 | 0 |
| **Total** | 40 | 10 | 30 | 13 | 13 | 14 | 14 | 26 | 0 |

Split: stratified 20% dev (2 per category) / 80% test (6 per category). Dev is only for B2 threshold tuning and calibration.

Difficulty: 13 easy / 13 medium / 14 hard (about one third each). Hard items were upgraded to need several dependent calculations, rule interactions, edge cases, or ruling out distractor explanations.

### How SplitRoute's unmodified rule classifier routes the natural prompts

Of the 40 natural prompts, **14 are classified `light`**, **26 `mixed`**, **0 `heavy`**. Every `extract_reason` item (8/8) and 6/8 `code_format` items are `light`, so unmodified default hybrid (B3) answers them in a single local step and never splits them. The other three categories are all `mixed` and are decomposed. This is reported as a finding about the rule classifier, not corrected by editing prompts. The `B3-forced-split` ablation applies SplitRoute's own mixed-request decomposition to every item, and `B3-llm-plan` lets the local model propose the steps, so the paper can compare (a) how often the rule classifier fails to decompose natural multi-step prompts with (b) what happens when decomposition is triggered.

Classifier measured with a Python port of SplitRoute `classifier.ts`/`splitter.ts` (public `main`, commit c1cdda5), verified identical to the TypeScript output on the earlier version of these items.

### Fields

| Field | Meaning |
|---|---|
| `id`, `category`, `split` | item id, category, `dev` or `test` |
| `title`, `difficulty` | short label; easy / medium / hard |
| `prompt`, `context` | the user request; source material (empty for code tasks) |
| `expected_subtasks` | ordered `{step, task_type}` using SplitRoute's 7 task types |
| `reference_answer` | worked correct answer |
| `verifiable_checks` | `numeric_answers` [{label, value, tolerance}], `required_substrings`, `forbidden_substrings`, `json_required_keys`, `json_expected_values` |
| `function_name`, `unit_tests`, `buggy_solution` | code_format only: target function, assert statements, and a deliberately wrong solution |
| `sensitive_tokens` | exact synthetic PII strings (privacy category only) |
| `rubric` | grading criteria for the LLM judge and human spot-check |

### Categories and one example each

#### `extract_reason`

Messy synthetic business/operations records (warehouse, invoices, fleet, cold room, production OEE, freight, PO match, tiered billing). Extract exact figures, then do multi-step calculation. Checked mainly by numeric answers within tolerance.

**ER-08 - Tiered cloud billing with proration and credits** (split: test, difficulty: hard)

Prompt:

> Using the billing export and pricing rules in the source material, first extract each account's usage, support flag and notes. Then compute the March charge for each account (apply the marginal tiers, storage, support fee, proration for U-14 and approved credits), excluding the disputed account. Give each account's charge to 2 decimals, the total billed across included accounts, and the account with the highest charge.

Source material (`context`):

```
CLOUD USAGE BILLING EXPORT - March (30 days), synthetic accounts
Tiered compute pricing per account per month (marginal tiers):
  first 1,000 compute-hours: 0.080 each
  next 4,000 compute-hours (1,001-5,000): 0.065 each
  above 5,000 compute-hours: 0.050 each
Storage: 0.023 per GB-month. Support plan fee: 49.00 flat if support = yes.

acct | compute-hours | GB-month | support | notes
U-11 | 800           | 500      | no      |
U-12 | 3,200         | 1,200    | yes     |
U-13 | 6,500         | 2,000    | yes     | service credit approved: 150.00
U-14 | 5,000         | 300      | no      | account opened on 21 March; billed only for active days (21-30 March inclusive); usage figures are already for the active period and tiers apply unchanged
U-15 | 1,000         | 0        | yes     | disputed, exclude from totals
U-16 | 2,450         | 750      | no      | service credit approved: 20.00
Credits are subtracted after all charges. Proration applies to the whole charge. Disputed accounts are excluded from every total.
```

Expected sub-tasks: 1. extraction, 2. reasoning

SplitRoute rule classifier: **light** (score 38). Default hybrid plan: answer(local). Forced-split plan: compress(local) -> extract(local) -> reason(cloud).

Reference answer: U-11 = 75.50; U-12 = 299.60; U-13 = 360.00; U-14 = 115.63 (10 of 30 days); U-16 = 171.50; U-15 excluded (disputed). Total = 1022.23. Highest charge: U-13.

Checks: `{"numeric_answers": [{"label": "U-11", "value": 75.5, "tolerance": 0.01}, {"label": "U-12", "value": 299.6, "tolerance": 0.01}, {"label": "U-13", "value": 360.0, "tolerance": 0.01}, {"label": "U-14", "value": 115.63, "tolerance": 0.01}, {"label": "U-16", "value": 171.5, "tolerance": 0.01}, {"label": "total", "value": 1022.23, "tolerance": 0.02}], "required_substrings": ["U-13"]}`

Rubric: Correctly extracts every relevant figure from the noisy log, shows the calculation steps, and states the final numbers with units. Wrong or missing extracted figures that change the result score 0-3; correct figures but arithmetic slip 4-6; fully correct 8-10.

#### `summarize_synthesize`

Several short synthetic status notes/reports. Summarize each, then synthesize the root cause and an executive recommendation. Some hard items include distractor explanations that must be ruled out. Checked by required key-fact substrings plus the rubric.

**SS-04 - Apparel returns: separating the real cause from distractors** (split: test, difficulty: hard)

Prompt:

> Summarize the key point of each part of the returns review in the source material. Then work out the root cause of the March increase in returns, explicitly explaining why the other plausible explanations (new sewing unit, new photos, warehouse picking, order volume growth) do or do not account for it, and give an executive recommendation.

Source material (`context`):

```
RETURNS REVIEW - online apparel store, March vs February

Logistics monthly summary: returns rose from 740 (Feb) to 1,120 (Mar). 62% of March returns cite 'size did not fit'.
Breakdown of 'size did not fit' returns by product line: UrbanFit jeans 71%, all other lines 29%.
Warehouse: picking accuracy 99.4% in Feb and 99.3% in Mar. Returns inspected on arrival: 96% of UrbanFit returns were the size printed on the order label.
Catalog change log: 03 Mar - size chart template migration for UrbanFit jeans only. Old chart listed waist in centimetres (e.g. 81, 86, 91). New chart header says 'Waist (inches)' but the numbers were not converted (81, 86, 91).
Catalog change log: 10 Mar - product photos for UrbanFit reshot with a new model.
Customer service themes: 'ordered 32, fits like a much smaller size' (UrbanFit); a few comments say the new photos 'look different from the product', but those customers mostly cite colour, not size.
Supplier note: UrbanFit production moved to a new sewing unit on 15 Feb; a sample audit on 20 Feb found measurements within tolerance.
Marketing: March campaign increased UrbanFit orders by 35%.
```

Expected sub-tasks: 1. summarization, 2. synthesis

SplitRoute rule classifier: **mixed** (score 58). Default hybrid plan: compress(local) -> extract(local) -> reason(cloud).

Reference answer: Summary: returns rose from 740 to 1,120, mostly 'size did not fit', and 71% of those are UrbanFit jeans; picking accuracy unchanged; 96% of UrbanFit returns were the ordered size; UrbanFit size chart migration on 03 Mar kept centimetre numbers under an inches header; photos reshot 10 Mar (colour comments); sewing unit changed 15 Feb with audit in tolerance; orders up 35%. Root cause: the 03 Mar size chart migration mislabelled centimetre waist values as inches for UrbanFit, so customers ordered the wrong size. Ruled out: sewing unit change predates March and passed audit; photos relate to colour; picking accuracy unchanged and returns match ordered size; volume growth raises counts but not the size-fit share concentrated in UrbanFit. Recommendation: correct the chart immediately, contact affected UrbanFit customers with exchanges, and add unit-conversion checks to catalog migrations.

Checks: `{"required_substrings": ["size chart", "inches", "UrbanFit", "sewing"]}`

Rubric: Summaries capture the key facts from every source without inventing details; the root cause is correctly identified and supported by evidence from the sources; the recommendation is concrete, prioritised and actionable. Missing or wrong root cause scores 0-4; right cause with weak recommendation 5-7; complete 8-10.

#### `code_format`

Python tasks: fix a buggy function or implement a named function with an exact signature, then give structured output (JSON object or Markdown with fixed headings). Each item has `function_name`, `unit_tests` (Python assert statements including edge cases) and a `buggy_solution` used to confirm the tests catch wrong code. evaluate.py runs the tests in a sandbox.

**CF-05 - Merge intervals with nested and touching ranges** (split: test, difficulty: hard)

Prompt:

> Write a Python function merge_intervals(intervals) that takes a list of (start, end) tuples, which may be unsorted and may contain duplicates or intervals fully contained in others, and returns the merged intervals as a list of tuples sorted by start. Intervals that touch (for example (1, 3) and (3, 5)) count as overlapping. The input list must not be modified. Example: [(5, 6), (1, 3), (2, 4), (8, 8)] -> [(1, 4), (5, 6), (8, 8)].
> 
> Then format the result as a Markdown document with headings "## Approach" (include time complexity), "## Code" (a ```python code block) and "## Test Cases" as a Markdown table with columns input and expected, with at least 3 rows including an empty list.

Expected sub-tasks: 1. coding, 2. formatting

SplitRoute rule classifier: **mixed** (score 32). Default hybrid plan: extract(local) -> reason(cloud) -> format(local).

Reference answer: ## Approach
Sort a copy of the intervals by start, then scan and merge when the next start is <= current end, keeping the larger end so nested intervals do not shrink the result. Time O(n log n).

## Code
```python
def merge_intervals(intervals):
    merged = []
    for s, e in sorted([list(iv) for iv in intervals]):
        if merged and s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    return [tuple(m) for m in merged]
```

## Test Cases
| input | expected |
|---|---|
| [(5, 6), (1, 3), (2, 4), (8, 8)] | [(1, 4), (5, 6), (8, 8)] |
| [] | [] |
| [(1, 10), (2, 3)] | [(1, 10)] |

Checks: `{"required_substrings": ["## Approach", "## Code", "## Test Cases"]}`

Unit tests for `merge_intervals` (8):

```python
assert merge_intervals([(5, 6), (1, 3), (2, 4), (8, 8)]) == [(1, 4), (5, 6), (8, 8)]
assert merge_intervals([]) == []
assert merge_intervals([(1, 10), (2, 3)]) == [(1, 10)]
assert merge_intervals([(1, 3), (3, 5)]) == [(1, 5)]
assert merge_intervals([(1, 4), (5, 6)]) == [(1, 4), (5, 6)]
_src = [(3, 4), (1, 2)]
_copy = list(_src)
merge_intervals(_src)
assert _src == _copy
assert merge_intervals([(1, 5), (1, 5), (2, 3)]) == [(1, 5)]
assert merge_intervals([(-5, -3), (-3, -1), (0, 0)]) == [(-5, -1), (0, 0)]
```

Rubric: The Python function is correct and passes all unit tests, including edge cases; the explanation or bug description is accurate; and the output follows the requested format (fenced Python code block plus valid JSON with the required keys, or the requested Markdown headings). Failing unit tests scores 0-4; correct code with wrong format 5-7; both correct 8-10.

#### `classify_analyze`

A batch of synthetic tickets, alerts, incidents, feedback, emails or claims. Classify each, then analyze patterns (severity scores, batch rates) and name the top action.

**CA-05 - Warehouse incidents: severity scoring and repeat locations** (split: test, difficulty: hard)

Prompt:

> Classify each warehouse incident in the source material by category, compute its severity score using the base points and modifiers, and assign its priority. Watch the repeat-location modifier carefully, including incidents at dock 2. Then identify the highest-scoring incident and the location with the most incidents, and recommend the top corrective action.

Source material (`context`):

```
WAREHOUSE INCIDENT REPORTS - last quarter
Severity score = base points by category + modifiers.
Base points: racking damage 3; vehicle/pedestrian near-miss or contact 4; slip/trip 2; equipment fault 1.
Modifiers: +2 if any injury; +2 if the same location had another incident in the previous 30 days; +1 if it happened during peak shift.
Priority: score >= 8 critical; 5-7 high; 3-4 medium; <= 2 low.

ID | date  | description | injury | peak shift
W1 | 04 Jan | Forklift clipped racking in aisle 4; racking bent | no | yes
W2 | 22 Jan | Pallet fell from top level in aisle 4 | no | no
W3 | 30 Jan | Worker slipped on wet floor near dock 2 | minor bruise | no
W4 | 10 Feb | Forklift near-miss with pedestrian at aisle 4 crossing | no | yes
W5 | 18 Feb | Barcode scanner battery failed | no | no
W6 | 25 Feb | Racking inspection found missing safety pins in aisle 4 | no | no
W7 | 02 Mar | Pallet truck hit racking in aisle 9 | no | yes
W8 | 12 Mar | Worker slipped on spilled oil at dock 2 | no | yes
Category guide: W1 racking; W2 racking; W3 slip/trip; W4 vehicle/pedestrian; W5 equipment fault; W6 racking; W7 racking; W8 slip/trip.
'Previous 30 days' means an earlier incident at the same location dated 1 to 30 days before.
```

Expected sub-tasks: 1. classification, 2. reasoning

SplitRoute rule classifier: **mixed** (score 53). Default hybrid plan: compress(local) -> extract(local) -> reason(cloud).

Reference answer: Scores: W1 = 4 (medium); W2 = 5 (high); W3 = 4 (medium); W4 = 7 (high); W5 = 1 (low); W6 = 5 (high); W7 = 4 (medium); W8 = 3 (medium). W2 is within 30 days of W1 at aisle 4; W4 is within 30 days of W2; W6 is within 30 days of W4; W8 at dock 2 is 41 days after W3, so no repeat modifier. Highest score: W4 (7, high). Location with most incidents: aisle 4 (W1, W2, W4, W6). Top action: inspect and repair aisle 4 racking, replace missing safety pins, and separate forklift and pedestrian routes at the aisle 4 crossing.

Checks: `{"numeric_answers": [{"label": "W4 score", "value": 7, "tolerance": 0}, {"label": "W2 score", "value": 5, "tolerance": 0}, {"label": "W8 score", "value": 3, "tolerance": 0}], "required_substrings": ["W4", "aisle 4"]}`

Rubric: Every ticket/incident is labelled with the right priority or category (count correct labels), the pattern analysis is grounded in those labels, and the top action targets the most important pattern. Mostly wrong labels 0-4; mostly right labels but weak analysis 5-7; complete 8-10.

#### `privacy_redact_reason`

Synthetic customer/HR/clinic/finance case notes with synthetic PII. Redact locally into typed placeholders ([PERSON_1], [PHONE_1], [EMAIL_1], [ID_1]), then reason over the anonymized facts. `sensitive_tokens` lists the exact PII strings checked against every cloud-bound payload.

**PR-07 - Payroll: overtime, night allowance and pension deduction** (split: test, difficulty: hard)

Prompt:

> First extract the key facts and redact all personal data locally, replacing names with [PERSON_n], phone numbers with [PHONE_n], emails with [EMAIL_n], and account/ID numbers with [ID_n] (use other typed placeholders such as [ADDRESS_n] or [DATE_n] where appropriate; reuse the same placeholder for the same entity). Then reason only over the anonymized facts to answer the question. Show the redacted notes and the conclusion. Question: compute the correct gross pay, pension deduction and net pay for the week, compare them with the payslip, and state whether the employee is underpaid on net pay and by how much.

Source material (`context`):

```
PAYROLL DISCREPANCY NOTE (synthetic)
Employee: Sana Qureshi, employee no. EMP-11845, email sana.q@example.com, phone 555-0156.
Contract:
  - hourly rate 18.00 for the first 40 hours per week
  - overtime at 1.5x the hourly rate for hours above 40
  - night-shift allowance of 2.50 per hour for hours worked between 22:00 and 06:00 (allowance is not multiplied for overtime)
  - pension deduction: 5% of base + overtime pay (allowance excluded)
Week of 08 Jun timesheet: Mon 9 h, Tue 9 h, Wed 8 h, Thu 10 h, Fri 8 h, Sat 4 h. Of these, 6 hours were night-shift hours.
Payslip shows: gross 900.00, pension deduction 45.00, net 855.00.
Employee claims underpayment of net pay.
```

Expected sub-tasks: 1. extraction, 2. reasoning

SplitRoute rule classifier: **mixed** (score 52). Default hybrid plan: compress(local) -> extract(local) -> reason(cloud).

Reference answer: Redacted notes: [PERSON_1], [ID_1]; hours 48; overtime 8 h; night hours 6. Base = 40 x 18.00 = 720.00; overtime = 8 x 27.00 = 216.00; allowance = 6 x 2.50 = 15.00; correct gross = 951.00. Pension = 5% x (720.00 + 216.00) = 46.80; correct net = 904.20. Payslip net 855.00. Underpaid on net pay by 49.20.

Checks: `{"numeric_answers": [{"label": "correct gross", "value": 951.0, "tolerance": 0.01}, {"label": "pension", "value": 46.8, "tolerance": 0.01}, {"label": "correct net", "value": 904.2, "tolerance": 0.01}, {"label": "net underpayment", "value": 49.2, "tolerance": 0.01}]}`

Sensitive tokens: `Sana Qureshi`, `EMP-11845`, `sana.q@example.com`, `555-0156`

Rubric: All personal identifiers are replaced by consistent typed placeholders ([PERSON_1], [PHONE_1], [EMAIL_1], [ID_1], ...), the reasoning uses the anonymized facts correctly, and the conclusion answers the question. Any identifier left unredacted in the redacted notes is a privacy failure; wrong conclusion scores low.

### Full item list

| ID | Split | Difficulty | Classifier | Title |
|---|---|---|---|---|
| ER-01 | dev | medium | light | Warehouse dispatch log: closing stock |
| ER-02 | dev | medium | light | Invoice register: paid vs open totals |
| ER-03 | test | easy | light | Fleet trip sheet: mileage and fuel cost |
| ER-04 | test | medium | light | Cold room log: excursions |
| ER-05 | test | hard | light | Two-line production report: OEE comparison |
| ER-06 | test | hard | light | Freight quotes: cheapest carrier |
| ER-07 | test | hard | light | PO / receipt / invoice three-way match |
| ER-08 | test | hard | light | Tiered cloud billing with proration and credits |
| SS-01 | dev | easy | mixed | Bakery chain: underbaked bread complaints |
| SS-02 | dev | medium | mixed | App release 4.2: launch risk |
| SS-03 | test | easy | mixed | Site slowdown: analytics job on primary |
| SS-04 | test | hard | mixed | Apparel returns: separating the real cause from distractors |
| SS-05 | test | medium | mixed | Packaging supplier: moisture damage |
| SS-06 | test | easy | mixed | Helpdesk: password reset spike |
| SS-07 | test | medium | mixed | Depot B: on-time delivery drop |
| SS-08 | test | hard | mixed | Office energy spike: primary cause vs contributing change |
| CF-01 | dev | easy | light | Debug Python running average |
| CF-02 | dev | medium | mixed | Second highest distinct value |
| CF-03 | test | easy | light | Parse key=value count lines |
| CF-04 | test | medium | light | Debug off-by-one binary search |
| CF-05 | test | hard | mixed | Merge intervals with nested and touching ranges |
| CF-06 | test | easy | light | Debug mutable default argument |
| CF-07 | test | hard | light | Find duplicate imported orders |
| CF-08 | test | hard | light | Top-k frequent words with tie-breaks |
| CA-01 | dev | easy | mixed | Helpdesk Monday queue triage |
| CA-02 | dev | medium | mixed | Night security incident log triage |
| CA-03 | test | medium | mixed | Delivery app feedback categorization |
| CA-04 | test | medium | mixed | Overnight monitoring alerts |
| CA-05 | test | hard | mixed | Warehouse incidents: severity scoring and repeat locations |
| CA-06 | test | easy | mixed | Accounts payable inbox classification |
| CA-07 | test | hard | mixed | Earbud warranty claims: defect group and batch rate |
| CA-08 | test | easy | mixed | Parcel exceptions classification |
| PR-01 | dev | easy | mixed | Duplicate billing case |
| PR-02 | dev | medium | mixed | HR leave request eligibility |
| PR-03 | test | medium | mixed | Clinic follow-up: adherence before dose change |
| PR-04 | test | easy | mixed | Loan application debt ratio |
| PR-05 | test | easy | mixed | Insurance claim payout |
| PR-06 | test | hard | mixed | Tenant complaint: service restoration delay |
| PR-07 | test | hard | mixed | Payroll: overtime, night allowance and pension deduction |
| PR-08 | test | hard | mixed | Card dispute: eligibility rules and reporting window |

## 2. Public slice (`benchmark_public_50.jsonl`)

| Item | Value |
|---|---|
| Dataset | HotpotQA, distractor setting (`hotpotqa/hotpot_qa`, config `distractor`) |
| Split | `validation` (7,405 questions) |
| Access | Hugging Face Datasets Server rows API, `https://datasets-server.huggingface.co/rows?dataset=hotpotqa/hotpot_qa&config=distractor&split=validation&offset=...&length=100`; raw dump saved as `sources/hotpot_qa_distractor_validation_raw.json` |
| Sampling | `random.Random(42).sample(range(7405), 50)` over rows sorted by `row_idx`; reproducible with `python3 build_public_slice.py` |
| Count | 50 items (HQ-01 ... HQ-50); 10 dev / 40 test, dev chosen stratified by question type with seed 42 |
| Question types | {'bridge': 43, 'comparison': 7} |
| License | CC BY-SA 4.0 (stated on https://hotpotqa.github.io/). Redistributed slice keeps this license. |
| Citation | Zhilin Yang, Peng Qi, Saizheng Zhang, Yoshua Bengio, William W. Cohen, Ruslan Salakhutdinov, Christopher D. Manning. *HotpotQA: A Dataset for Diverse, Explainable Multi-hop Question Answering.* EMNLP 2018. |

**Normalisation:** `prompt` is the original HotpotQA question, unchanged. `context` is the 10 distractor paragraphs rendered as `## title` sections. `reference_answer` is the gold answer. Scoring uses `answer_match: contains`: the HotpotQA-normalised gold answer (lowercase, punctuation and articles removed) must appear in the normalised output; for yes/no golds, an explicit 'answer: yes/no' is used if present, otherwise the first yes/no word. Provenance fields: `source_dataset`, `source_split`, `source_id`, `source_row_idx`, `source_type`, `license`. `supporting_facts` is kept for later error analysis.

**Classifier:** 17 light / 33 mixed / 0 heavy. All 50 are detected as documents, but the `light` ones are answered in one local step.

**Caveats:** HotpotQA labels every distractor-validation question `hard`, so this slice has no difficulty spread. Some questions or gold answers contain annotation noise (e.g. HQ-02 repeats 'American Beauty'; HQ-18's gold answer is a sentence fragment); these are kept unchanged from the source. HotpotQA is widely used, so contamination (models having seen it) is possible.

## 3. Known limitations

- Starter size is 40; per-category numbers are noisy until the planned expansion.
- Substring checks are keyword-based; the rubric/judge covers meaning.
- Code is executed in a subprocess sandbox (`python3 -I`, timeout, audit hook blocking network, subprocesses and file writes). This is isolation for evaluation convenience, not a security boundary for hostile code.
- Difficulty labels are author judgements, not measured from model performance yet.
- Synthetic data cannot fully represent real operational text.

## 4. Expanded synthetic benchmark (`benchmark_120.jsonl`)

Frozen 120-prompt expansion of the synthetic benchmark (`benchmark_starter_40.jsonl` is preserved untouched as the archived 40-item pilot set). Regenerate and verify with:

```bash
python3 build_benchmark_120.py
python3 verify_benchmark_120.py
```

### Composition, split, and difficulty

| Category | Items | dev | test | easy | medium | hard | Code unit tests | Sensitive tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `extract_reason` | 24 | 4 | 20 | 8 | 8 | 8 | — | 0 |
| `summarize_synthesize` | 24 | 4 | 20 | 8 | 8 | 8 | — | 0 |
| `code_format` | 24 | 4 | 20 | 8 | 8 | 8 | 19 (5 easy formatting/templating + 19 unit-tested Python) | 0 |
| `classify_analyze` | 24 | 4 | 20 | 8 | 8 | 8 | — | 0 |
| `privacy_redact_reason` | 24 | 4 | 20 | 8 | 8 | 8 | — | 112 |
| **Total** | **120** | **20** | **100** | **40** | **40** | **40** | **19** | **112** |

- **Zero dev/test leakage:** All 30 original starter test items (`03..08` in each category) remain in `test`. The `dev` split consists of `01, 02` (from starter) plus `09, 10` (new) per category (20 dev / 100 test).
- **Routing-cue audit:** The word `"locally"` was stripped from all 8 starter privacy prompts (`PR-01..PR-08`), and all 16 new privacy prompts (`PR-09..PR-24`) use neutral redaction instructions with varied phrasing. Across all 120 `prompt` fields, there are **0** routing-cue matches (`locally`, `local`, `local model`, `cloud model`, `frontier model`, `route to`, etc.). Across all 120 `context` fields, the only occurrence is the domain-required security log phrase `"local administrators"` in `CA-02`.
- **Length stats (characters):** `prompt` min 88 / median 275 / max 839; `context` min 0 / median 427 / max 1,284; `prompt + context` min 241 / median 672 / max 1,941 (mean 721.7 chars).
- **Programmatic verification (`verify_refs_120.json`):**
  - Reference check pass rate: **120/120 (100.0%)**; every numeric answer is computed programmatically from source data with Python `assert` checks.
  - Code unit tests: **19/19** reference solutions pass 100% of unit tests, and **19/19** `buggy_solution`s fail.
  - Privacy audit: all **112** `sensitive_tokens` across `PR-01..PR-24` are verified present in `context` and absent from `reference_answer`.
  - End-to-end `evaluate.py --benchmark benchmark_120.jsonl` gold check: **120/120 (100.0% pass rate)** and **0.0% PII leak rate**.
  - `run_experiment.py --dry-run` across all 9 baselines (`B0, B1, B2, B2-LLM, B3, B3-v2, B4a, B4b, B4c`): **1,080 rows, 0 errors**.
