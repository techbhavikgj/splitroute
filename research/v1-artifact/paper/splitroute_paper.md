# Is Local LLM Extraction Necessary for Privacy-Conscious Delegation? An Exploratory Study of Accuracy, Cost, Latency and Identifier Leakage

**Bhavik Lal**  
Independent Researcher, Gujarat, India  
ORCID: https://orcid.org/0009-0001-5735-3662  
Repository: https://github.com/techbhavikgj/splitroute  
Exploratory preprint, v1 — December 2026 — Not peer reviewed

> **Status: exploratory preprint.** All results in this version come from one synthetic benchmark with 100 distinct test prompts, of which 20 contain labelled PII, and from two model pairs. They are hypothesis-generating, not confirmatory. A larger, fresh, frozen evaluation is planned as a separate v2 study.

---

## Abstract

Privacy-conscious delegation, preparing a request locally before a cloud large language model (LLM) answers it, is an established idea, implemented for example by PAPILLON. This exploratory preprint asks a narrower question: is a local LLM extraction step necessary for such delegation, or can it be harmful? We study SplitRoute, a rule-routed local–cloud pipeline, using **2,640 policy/prompt executions (2,040 Phase 1 + 600 Phase 2, excluding the 40-item pilot) over 120 prompts (100 test, 20 dev), with labelled PII in 20 of the test prompts**, on two model pairs: `qwen2.5:7b-instruct` + `gpt-4o` and `llama3.1:8b` + `claude-sonnet-5.6`. In Phase 1, an intent-gated regex scrub of the local model’s notes (`B3-v3`) removed all verbatim matches to the 72 labelled structured identifiers, but on `llama3.1:8b` person names still appeared verbatim in 13/16 cloud-routed privacy requests. In Phase 2, adding local NER (`B3-v4`) left 5/92 identifiers disclosed on Pair 2: `llama3.1:8b` wrote placeholder maps restoring original names into its notes, and spaCy labelled those names as persons but absorbed the following list bullet into the span, so a structural guard dropped them. By contrast, **matched full-prompt redaction** (`B_fp_v4`), applying the same regex+NER scrub to the original request and sending it straight to the cloud without local extraction, had observed pass rates of 75.0% and 79.0% versus 71.0% and 78.0% for `B3-v4` (paired bootstrap 95% CIs \[$`-`$3, +11\] and \[$`-`$5, +7\] pp), 27.3% and 25.8% lower cloud API cost than cloud-only, 37–45% lower median latency than `B3-v4` within Phase 2, and no observed verbatim disclosure of annotated identifiers on this test set (0/92 on both pairs). Non-significance does not establish equivalence, and 0/16 cloud-routed disclosures is compatible with a conditional leak rate up to 19.4%. Local extraction was not needed and could itself reintroduce identifiers; confirming this needs a larger fresh benchmark.

## 1. Introduction

Frontier cloud large language models deliver strong multi-step reasoning, code generation, and synthesis, yet sending every enterprise or personal request directly to a metered external API creates two persistent operational barriers: recurring token cost and verbatim exposure of personally identifiable information (PII) to third-party servers. Conversely, running 7B–8B open-weights models locally eliminates metered API spend and keeps raw data inside a trusted environment, but degrades sharply on multi-step numerical reasoning, rule-interaction tasks, and complex synthesis.

*Privacy-conscious delegation*—preparing a request locally, for example by rewriting or redacting it, before a cloud model answers it—has been proposed and evaluated by several systems, notably PAPILLON\[6\], and more recently by learned delegation and rewriting methods\[12, 13\] and empirical comparisons of redaction techniques\[11\]. We do not claim this idea as new. This paper instead reports an empirical observation about one design choice inside such pipelines: whether a small local LLM should first *extract* and rewrite the request into notes before the cloud step, or whether a deterministic scrub of the original request is enough.

We study this question with **SplitRoute**, a rule-routed local–cloud pipeline. A zero-cost rule classifier keeps lightweight requests on the local model. In its Phase 1 hybrid design (`B3-v3`), mixed or heavy requests are decomposed into a local fact-preserving extraction step (with a redaction instruction when the request asks for redaction), an intent-gated deterministic regex scrub of the outbound message, and cloud reasoning. This design includes deterministic restoration of placeholders, but `B3-v3` did not use it on this benchmark (Sections 3.2 and 6). Phase 2 then added a local spaCy NER stage and compared this extraction path with *matched full-prompt redaction* (`B_fp_v4`), which uses the same routing decision and the same regex+NER scrub but skips local extraction and sends the scrubbed original request and source material straight to the cloud.

**Headline exploratory finding.**

On this benchmark, the local extraction step was not needed for accuracy, API cost, latency, or verbatim identifier protection, and on one local model it created a leakage channel of its own. `B_fp_v4` had observed Test-100 pass rates of 75.0% (Pair 1) and 79.0% (Pair 2), versus 71.0% and 78.0% for extraction with the same regex+NER scrub (`B3-v4`); the paired bootstrap 95% confidence intervals for these differences, \[$`-`$3, +11\] and \[$`-`$5, +7\] percentage points, include zero, so we describe the accuracy as matched rather than better. `B_fp_v4` had lower cloud API cost ($`-`$27.3% and $`-`$25.8% vs. cloud-only `B0`, versus $`-`$20.9% and $`-`$12.3% for `B3-v4`) and 37–45% lower median latency than `B3-v4` within Phase 2. It showed no observed verbatim disclosure of annotated identifiers on this test set (0/92 on both pairs), whereas `B3-v4` disclosed 5/92 on Pair 2 because `llama3.1:8b` wrote placeholder maps that restored original names into the notes it forwarded.

**Scale of the evidence.**

The study comprises **2,640 policy/prompt executions (2,040 Phase 1 + 600 Phase 2, excluding the 40-item pilot) over 120 prompts (100 test, 20 dev), with labelled PII in 20 of the test prompts** (92 labelled sensitive tokens). Phase 1 evaluated 10 policies on Pair 1 and 7 on Pair 2 over the 120-prompt benchmark (20 dev / 100 test); Phase 2 evaluated 3 further policies on the same Test-100 split for both pairs. Running the same prompt under several policies produces repeated measurements, not new independent examples, so the effective sample is 100 test prompts, and only 20 for privacy. We therefore label every result in this paper *exploratory*.

This paper makes four contributions, all exploratory:

1.  **An empirical finding on local extraction.** With routing and scrubbing held fixed, removing the local extraction step and sending the matched regex+NER scrubbed original request to the cloud matched the extraction path on observed accuracy, and had lower API cost, lower within-phase latency, and no observed verbatim disclosure of annotated identifiers on either pair (Section 7).

2.  **A leakage channel created by local extraction.** On `llama3.1:8b`, the local model wrote placeholder maps restoring original values into its notes on 10/20 privacy items. We trace why 5 of those names passed the NER stage: spaCy labelled each as `PERSON` but included the following list bullet in the span, and a structural guard then rejected the span (Section 7.5).

3.  **Phase 1 measurements of the extraction design.** `B3-v3` reached 72.0% pass on both pairs, 20.3–20.7% below `B0` in cloud API spend, with 2.1–2.5× higher median latency than `B0`. Local LLM redaction alone was strongly model-dependent (9.8% vs. 71.7% token leakage), and the regex gate removed all verbatim matches to the 72 labelled structured identifiers, while unprefixed person names remained on Pair 2 (Sections 5 and 6).

4.  **Leakage reported with uncertainty, at item and identifier level.** We report verbatim disclosure at the item and identifier level with Wilson 95% intervals, including intervals conditional on the privacy request actually being sent to the cloud, and we state explicitly that zero observed disclosures on 16–20 requests is compatible with leak rates of up to 16–19% (Section 7.4).

## 2. Related Work

**LLM Routing and Cascades.**

Cost-efficient LLM orchestration has been studied extensively through cascades and learned routers. FrugalGPT\[1\] chains progressively stronger APIs with a learned scoring function to cut inference spend while preserving accuracy. Hybrid LLM\[2\] trains a query router that assigns requests between a small local model and a large cloud model based on predicted quality gaps and a user-controlled cost–quality trade-off. RouteLLM\[3\] learns routers from human preference data (Chatbot Arena) to dispatch between weak and strong LLMs, while AutoMix\[4\] uses self-verification by a small model coupled with a POMDP meta-verifier to decide when to escalate to a larger model. RouterBench\[5\] standardizes multi-LLM routing evaluation across cost and performance. These systems route *whole prompts* atomically and optimize cost and quality rather than identifier exposure.

**Privacy-Preserving Inference and Prompt Sanitization.**

Hide and Seek (HaS)\[7\] trains lightweight local hide/seek models to anonymize sensitive entities before cloud inference and de-anonymize responses locally. InferDPT\[8\] applies local differential-privacy text perturbation before black-box cloud generation and reconstructs coherent outputs locally. Microsoft Presidio\[10\] combines pattern recognizers with NER models for PII redaction, and PRvL\[9\] quantifies the capabilities and residual leakage risks of LLMs used directly as PII redactors.

**Privacy-Conscious Delegation.**

PAPILLON\[6\] introduced the task of privacy-conscious delegation, in which a local model and a proprietary cloud model are chained, and proposed a multi-stage pipeline in which the local model creates privacy-preserving queries for the cloud and aggregates the responses; it also introduced PUPA, a benchmark built from public collections of real user–LLM interactions. Privacy-conscious local–cloud delegation is therefore not new, and PAPILLON is the closest prior system to the setting studied here. LLM-Redactor\[11\] empirically evaluates eight techniques for privacy-preserving LLM requests, including local-only inference, redaction with placeholder restoration, and semantic rephrasing, and reports that a combination of local routing, redaction, and rephrasing performed best among the practical options on its labelled leak benchmark. Privacy-R1\[12\] reformulates privacy-conscious delegation as sequential decision-making and trains a reinforcement-learning agent that routes text chunks between local and remote models. Need to Know\[13\] grounds query rewriting in contextual integrity, training a rewriter to forward a span only when it is necessary for the task, and builds a task-based benchmark that combines synthetic data, real-user queries, and a medical challenge set.

**Evaluating Leakage Beyond Exact Identifiers.**

RAT-Bench\[14\] evaluates text anonymization tools by re-identification risk rather than by removal of listed identifiers, and finds that even the best tools are far from perfect when direct identifiers are written in non-standard ways and when indirect identifiers enable re-identification. Mind the Implicit Gap\[15\] shows that removing explicit PII addresses only a small part of implicit attribute-inference leakage in privacy-conscious delegation, and proposes a metric for that implicit leakage. Both works imply that the verbatim matching used in this paper is a narrow measure.

**How this study differs.**

Unlike PAPILLON, Privacy-R1, and Need to Know, we do not propose a new delegation architecture or a learned policy, and we do not compare against those systems. Our contribution is an empirical finding about a component that such pipelines often include: on one small synthetic benchmark, a local LLM extraction step placed before a deterministic regex+NER scrub did not improve accuracy, cost, latency, or verbatim identifier protection relative to applying the same scrub to the original request, and it could reintroduce identifiers through placeholder maps. Unlike RAT-Bench and Mind the Implicit Gap, we measure only verbatim disclosure of annotated identifier strings. Direct comparison with PAPILLON and evaluation against inference-based leakage are left to the planned v2 study.

## 3. Problem Formulation, Architecture, and Threat Model

### 3.1 Multi-Objective Hybrid Routing

Given a user request $`x = (p, c)`$ consisting of a prompt $`p`$ and optional source context $`c`$, an execution policy $`\pi`$ maps $`x`$ to a directed sequence of steps $`(s_1, \dots, s_k)`$ where each step $`s_i`$ executes on either a local model $`M_{\text{loc}}`$ (zero metered API cost, inside the assumed local trust boundary) or a frontier cloud model $`M_{\text{cld}}`$ (metered API cost, outside the local trust boundary). We evaluate $`\pi`$ along four measured quantities:

1.  **Task Quality ($`\text{Pass}`$):** exact pass rate on deterministic, verifiable item checks (numeric tolerances, required/forbidden substrings, JSON schema/values, and sandboxed Python unit tests).

2.  **Cloud API Cost ($`C`$) and Local Compute:** measured USD spend on $`M_{\text{cld}}`$ across all cloud calls (reported in absolute USD and percentage change vs. `B0`), reported alongside local GPU active time, wall-clock latency (p50/p95), and hourly GPU rate.

3.  **Verbatim Identifier Exposure ($`L_{\text{tok}}, L_{\text{item}}, L_{\text{cld}}`$):** fraction of labeled ground-truth sensitive tokens ($`L_{\text{tok}}`$), fraction of all privacy items ($`L_{\text{item}}`$), and conditional fraction of *cloud-routed* privacy items ($`L_{\text{cld}}`$) in which any annotated identifier string appears verbatim in a payload transmitted to $`M_{\text{cld}}`$.

4.  **Clean Task Success ($`\text{Pass} \land \neg\text{Leak}`$):** fraction of privacy items that both pass all deterministic task checks *and* incur zero verbatim identifier exposure to $`M_{\text{cld}}`$.

### 3.2 SplitRoute Pipelines: Extraction Path and Matched Full-Prompt Path

Figure 1 shows the two privacy paths compared in this paper and the assumed trust boundary. Both use the same Classifier v2 routing decision: the same 36/100 Test-100 items stay local and the same 64/100 go to the cloud.

![](figures/fig6_two_architectures.png)
*The two privacy paths. (A) Extraction path (`B3-v3`, `B3-v4`, `B3-v4-auto`): the local LLM writes notes, and the cloud request contains the original prompt *plus* those notes; the scrub gate, when active, is applied to the whole serialized cloud request. (B) Matched full-prompt path (`B_fp_v4`): cloud-routed items skip local extraction, and the cloud request contains the original prompt *plus* the raw source material, scrubbed by the same gate when active. The local model runs on a rented GPU that we treat as a trusted remote environment.*

**1. Zero-Cost Rule Classifier v2.**

Incoming requests are scored in sub-millisecond time without an LLM call. Classifier v2 inspects heavy-intent cues (reasoning, multi-step arithmetic, synthesis, policy rules), document/context presence, and explicit redaction intent (`privacy_requested`), assigning complexity $`\in \{\text{light}, \text{mixed}, \text{heavy}\}`$. Requests classified as `light` execute in a single local step ($`M_{\text{loc}}`$), incurring \$0 cloud API cost and 0% cloud exposure (36/100 items on Test-100). Requests classified as `mixed` or `heavy` (64/100 items on Test-100) go to the cloud, either through the extraction path or, for `B_fp_v4`, directly.

**2. Extraction path (`B3-v2`, `B3-v3`, `B3-v4`, `B3-v4-auto`).**

SplitRoute’s original unmodified hybrid mode (`B3`) truncated notes to $`\le`$1,400 characters and frequently dropped numerical rules. `B3-v2` onward replace this with a *fact-preserving local extraction* step whose full notes are passed untruncated to the cloud. A redaction instruction clause (replacing person names, phones, emails, IDs, and street addresses with typed placeholders) is appended to the local extraction instruction *only* when `privacy_requested` is true.

**3. What the serialized cloud request contains, and what is scrubbed.**

Each cloud call is a chat request with a `system` message and a `user` message. The system message is a fixed pipeline description with no user data. We inspected the captured cloud payloads in the logs and the request-building code (`user_for` in `run_experiment.py`, and `_exec_hybrid` in `run_phase4.py`).

- **Extraction path.** The user message contains four parts: the step kind; *“Original request:”* followed by the original user prompt, verbatim and unscrubbed by the local model; *“Prior step outputs:”* followed by the local model’s notes; and *“Step instruction:”* with fixed text. The raw *“Source material:”* block is *not* attached on this path, because the local extraction step has already seen it; however, the local notes can copy source lines (a verbatim source line of more than 25 characters appears in 17/63 Pair 2 `B3-v3` cloud payloads that had source material, and 13/63 for `B3-v4`). In the benchmark, all labelled sensitive tokens occur in the source material, not in the prompt text, so on this path they reach the cloud only through the notes.

- **Is the original request on the extraction path scanned?** Yes, whenever the gate is active. For `B3-v3`, `B3-v4`, and `B3-v4-auto`, the gate is applied separately to the system message and to the entire user message of each cloud call, so it scans the original prompt, the local notes, and the step instruction together. For `B3-v2` there is no gate, so nothing in the cloud request is scanned.

- **Full-prompt path (`B_fp_v4`).** Cloud-routed items skip local extraction. The user message contains the step kind, *“Original request:”* with the original prompt, *“Source material:”* with the raw source material (when present), and *“Step instruction:”*. No local notes exist. When `privacy_requested` is true, the same regex+NER gate scrubs the system message and the entire user message, so the original prompt and the raw source material are scrubbed in their original wording and context.

- **When the gate is active.** `B3-v3`, `B3-v4`, and `B_fp_v4` activate the gate only when the request itself asks for redaction or anonymization (`privacy_requested`); on the 48/100 non-privacy Test-100 items sent to the cloud, nothing is scrubbed. `B3-v4-auto` applies the regex+NER gate to every cloud-bound request regardless of intent.

- **Restoration.** Placeholders introduced by the gate are restored deterministically only when the final step is a cloud step *and* the request does not ask for redaction. Because every privacy item in this benchmark asks for redacted notes, no privacy item was re-hydrated (0/20 on each Phase 2 policy); restoration occurred only on non-privacy items under `B3-v4-auto`: the restoration function ran on 7 items per pair, and it changed the final answer on 4 of them (Pair 1) and 5 of them (Pair 2). `B3-v3` performed no restoration in Phase 1 (0 of 120 items per pair), nor did `B3-v4` or `B_fp_v4` in Phase 2. The accuracy reported on privacy items is therefore the accuracy of answers that keep placeholders, as the task requests.

**4. Cloud Frontier Reasoning and Local Post-processing.**

$`M_{\text{cld}}`$ answers from the serialized request and returns its response. On the extraction path, an optional local formatting step runs after the cloud step when the plan requires it (14/64 cloud-routed Test-100 items).

### 3.3 Threat Model and Evaluation Scope

To avoid overstating privacy properties, we state the exact trust boundary and threat scope tested in this study:

- **Machines and services that see raw inputs:** Raw user prompts and source documents are visible to the harness orchestrator and to the rented RunPod GPU server hosting Ollama ($`M_{\text{loc}}`$): an NVIDIA L4 in Phase 1 and an RTX 4090 in Phase 2. This rented GPU is a *trusted remote environment*, not an on-device deployment: the data leaves the user’s own machine and is processed on hardware operated by a cloud GPU provider, which we assume to be trusted. Organizations that need data to stay on hardware they control would have to run $`M_{\text{loc}}`$ on internal infrastructure. External third parties outside the boundary—the API router (OpenRouter) and upstream model providers (OpenAI for Pair 1; Anthropic for Pair 2)—observe the outbound cloud request.

- **What is measured vs. what is not shown:** Our leakage metrics measure *verbatim disclosure of annotated identifier strings* (case-insensitive substring matches of ground-truth `sensitive_tokens`, plus normalized variants implemented in the harness) in any outbound cloud payload. A result of zero observed disclosures is *no observed verbatim disclosure of annotated identifiers on this test set*. It is not evidence of anonymization, and it does not cover partial names, reformatted phone numbers or other spelling variants beyond the harness’s normalization, or inference from contextual clues\[14, 15\].

- **Trigger scope:** The extraction-path policies and `B_fp_v4` activate redaction and the scrub gate only when explicit redaction cues set `privacy_requested`. Every privacy item in this benchmark contains such a cue, so the benchmark cannot measure whether intent gating misses sensitive records that arrive without a redaction request.

## 4. Experimental Setup and Benchmark Design

### 4.1 The 120-Prompt Verifiable Benchmark

We construct `benchmark_120.jsonl` containing **120 synthetic prompts** stratified equally across five categories (24 items per category; 20 dev / 100 test with 4 dev and 20 test per category):

- `classify_analyze` (24 items): structured classification, policy triage, and root-cause analysis.

- `code_format` (24 items): Python functions and structured formatting evaluated via sandboxed `python3 -I` unit tests (network, subprocess, and file writes blocked) plus format checks.

- `extract_reason` (24 items): multi-step extraction and arithmetic/rule reasoning over tables, quotes, and usage logs.

- `privacy_redact_reason` (24 items): multi-step reasoning over records containing synthetic PII, where prompts request redaction/anonymization alongside analytical reasoning. All explicit `"locally"` routing cues were stripped from starter privacy prompts (`PR-01`–`PR-08`) so routers cannot shortcut on surface locality keywords.

- `summarize_synthesize` (24 items): multi-source synthesis and constrained executive summaries.

Difficulty is balanced across `easy` (40), `medium` (40), and `hard` (40). Across the 24 privacy items there are **112 ground-truth sensitive tokens** (20 in Dev-20; **92 in Test-100**: 20 person names, 25 alphanumeric IDs, 20 phone numbers, 20 email addresses, and 7 street addresses—72 structured identifiers plus 20 person names). All records are 100% synthetic (fictional names, 555-xxxx phone numbers, `example.com`/`example.org` emails, invented IDs).

### 4.2 Baselines and Oracle Diagnostic

We compare up to 9 deployable policies plus 1 oracle upper-bound diagnostic (all 10 on Pair 1; the 7 core configurations on Pair 2):

- `B0` (Cloud-only): entire prompt sent to $`M_{\text{cld}}`$ (quality reference, 100% verbatim PII exposure).

- `B1` (Local-only): entire prompt answered by $`M_{\text{loc}}`$ (\$0 cloud API cost, 0% cloud exposure).

- `B2` (Heuristic whole-prompt router): routes whole prompt local vs. cloud using SplitRoute’s complexity score threshold calibrated on Dev-20.

- `B2-LLM` (Local LLM whole-prompt router): $`M_{\text{loc}}`$ decides whether to answer locally or forward the whole prompt to $`M_{\text{cld}}`$.

- `B3` (Original SplitRoute hybrid, Pair 1): unmodified rule classifier v1 + lossy compression.

- `B3-v2` (Improved hybrid): classifier v2 + fact-preserving local extraction (+ conditional redaction clause on privacy intent) $`\to`$ cloud reasoning.

- `B3-v3` (SplitRoute + regex scrub gate): `B3-v2` plus `GenericPIIScrubber` on cloud-bound payloads when `privacy_requested` is true.

- `B4a` / `B4b` (User policy overrides, Pair 1): Aggressive Local (`B4a`) and Quality-First (`B4b`) via SplitRoute’s `stepAssignments`.

- `B4c`$`^\dagger`$ (*Oracle upper-bound diagnostic*): unconditional 3-step privacy pipeline forcing *every* item through local redaction $`\to`$ cloud reasoning $`\to`$ local re-hydration, with a harness-side safety net that scrubs any missed ground-truth `sensitive_tokens` before the cloud call. Because it reads benchmark labels, `B4c`$`^\dagger`$ is not a deployable policy; we report it separately as an oracle diagnostic row in all tables.

### 4.3 Infrastructure, Cost Reconciliation, and Statistical Protocol

Local models ran on a rented RunPod SECURE NVIDIA L4 (23 GB VRAM, \$0.69/hr) GPU instance via Ollama 0.40.26, a trusted remote environment inside the assumed local trust boundary (Section 3.3). Cloud models were queried live via OpenRouter at published token pricing: `openai/gpt-4o` at \$2.50/\$10.00 per 1M input/output tokens (Pair 1) and `anthropic/claude-sonnet-5.6` at \$2.00/\$10.00 per 1M input/output tokens (Pair 2). All 2,040 Phase 1 benchmark rows (1,200 Pair 1 + 840 Pair 2) completed with 0 runtime errors; with the 600 Phase 2 rows this is 2,640 policy/prompt executions over 120 prompts (100 test, 20 dev): 2,300 on test prompts and 340 on dev prompts, the latter all in Phase 1.

**Generation settings.**

Both local and cloud requests specified a temperature of 0; no random seed was set. The output limit per call was 1,024 tokens in Phase 1 and 1,200 tokens in Phase 2, except that the `B2-LLM` routing call was limited to 8 tokens. The local models were pulled with their default Ollama tags, `qwen2.5:7b-instruct` and `llama3.1:8b`, both of which Ollama lists as Q4_K_M quantization. The earlier pilot recorded Q4_K_M for `qwen2.5:7b-instruct`; quantization was not recorded separately during the main runs. The harness did not set the local context length, so Ollama used its default, whose value was not recorded. The logs do not record quantization for the cloud models.

**API Spend Reconciliation.**

Across the All-120 benchmark tables (Table 12), logged OpenRouter costs sum to **\$8.1481** (\$3.4196 across all 10 Pair 1 baselines + \$4.7285 across all 7 Pair 2 baselines). Adding **\$1.3145** from our earlier 40-prompt starter pilot (400 rows, `results_starter40_qwen7b_combined.jsonl`) brings total logged experiment spend to **\$9.4626**, matching the **\$9.497** OpenRouter account billing total within \$0.034 (accounted for by initial connectivity smoke tests). The later Phase 2 ablations (Section 7) added **\$3.1147** (\$1.0387 Pair 1 + \$2.0759 Pair 2) across 600 further Test-100 executions, bringing total logged experiment spend to **\$12.5773**.

**Statistical Protocol.**

We report Test-100 as our primary evaluation split (with All-120 and Dev-20 in Appendix A). Proportions include 95% Wilson score confidence intervals\[17\]. For pairwise pass-rate comparisons on Test-100, we use exact two-sided McNemar binomial tests\[18\] over discordant pairs. We designate `B3-v3` vs. `B1` (local-only) and `B3-v3` vs. `B0` (cloud-only) as our two *primary* planned comparisons; all remaining pairwise McNemar tests in Table 3 are reported as *exploratory* (unadjusted for multiple comparisons).

All comparisons in this paper are treated as exploratory. A non-significant McNemar test is not evidence that two policies are equivalent; we therefore also report observed paired differences with percentile bootstrap 95% confidence intervals\[16\] (10,000 resamples of the 100 test items, paired by item). No non-inferiority margin was pre-specified.

## 5. Phase 1 Results

### 5.1 Main Test-100 Performance and End-to-End Cost Accounting

Tables 1 and 2 present the complete Test-100 results for Pair 1 and Pair 2, with `B4c`$`^\dagger`$ separated as an oracle diagnostic row, and Figure 2 plots the Cost–Quality–Leakage trade-off.

| **Policy** | **Pass %** | **95% Wilson CI** | **API (\$)** | **vs. B0** | **p50 / p95 (s)** | **Leak Items** | **Leak Tokens** |
|:---|:--:|:--:|:--:|:--:|:--:|:--:|---:|
| `B0` (Cloud only) | 87.0% | \[79.0, 92.2\] | 0.4495 | 0.0% | 2.90 / 5.89 | 100.0% (20/20) | 100.0% (92/92) |
| `B1` (Local only) | 39.0% | \[30.0, 48.8\] | 0.0000 | $`-`$100.0% | 6.55 / 25.55 | 0.0% (0/20) | 0.0% (0/92) |
| `B2` (Heuristic) | 43.0% | \[33.7, 52.8\] | 0.0936 | $`-`$79.2% | 4.04 / 21.57 | 40.0% (8/20) | 38.0% (35/92) |
| `B2-LLM` (LLM router) | 82.0% | \[73.3, 88.3\] | 0.3765 | $`-`$16.2% | 4.07 / 8.07 | 90.0% (18/20) | 89.1% (82/92) |
| `B3` (Orig. hybrid) | 46.0% | \[36.6, 55.7\] | 0.1884 | $`-`$58.1% | 6.34 / 15.06 | 50.0% (10/20) | 18.5% (17/92) |
| `B3-v2` (LLM redact) | 70.0% | \[60.4, 78.1\] | 0.3581 | $`-`$20.3% | 7.62 / 20.69 | 40.0% (8/20) | 9.8% (9/92) |
| **`B3-v3` (+Regex)** | **72.0%** | **\[62.5, 79.9\]** | **0.3563** | **$`-`$20.7%** | **7.13 / 15.86** | **0.0% (0/20)** | **0.0% (0/92)** |
| `B4a` (Aggr. local) | 42.0% | \[32.8, 51.8\] | 0.0640 | $`-`$85.8% | 6.71 / 25.62 | 60.0% (12/20) | 26.1% (24/92) |
| `B4b` (Quality-first) | 73.0% | \[63.6, 80.7\] | 0.3909 | $`-`$13.1% | 3.17 / 17.05 | 100.0% (20/20) | 100.0% (92/92) |
| *Oracle upper-bound diagnostic (uses ground-truth benchmark labels; not a deployable policy)* |  |  |  |  |  |  |  |
| `B4c`$`^\dagger`$ (3-step oracle) | 71.0% | \[61.5, 79.0\] | 0.5642 | $`+`$25.5% | 17.34 / 36.76 | 0.0% (0/20) | 0.0% (0/92) |

Pair 1 Test-100 results (`qwen2.5:7b-instruct` + `openai/gpt-4o`, $`n=100`$, 92 labeled sensitive tokens across 20 privacy prompts, 0 errors). $`\dagger`$ denotes the benchmark-label oracle scrub diagnostic.

| **Policy** | **Pass %** | **95% Wilson CI** | **API (\$)** | **vs. B0** | **p50 / p95 (s)** | **Leak Items** | **Leak Tokens** |
|:---|:--:|:--:|:--:|:--:|:--:|:--:|---:|
| `B0` (Cloud only) | 82.0% | \[73.3, 88.3\] | 0.8310 | 0.0% | 5.37 / 8.20 | 100.0% (20/20) | 100.0% (92/92) |
| `B1` (Local only) | 44.0% | \[34.7, 53.8\] | 0.0000 | $`-`$100.0% | 7.52 / 22.84 | 0.0% (0/20) | 0.0% (0/92) |
| `B2` (Heuristic) | 52.0% | \[42.3, 61.5\] | 0.2002 | $`-`$75.9% | 6.95 / 19.32 | 40.0% (8/20) | 38.0% (35/92) |
| `B2-LLM` (LLM router) | 77.0% | \[67.8, 84.2\] | 0.6727 | $`-`$19.1% | 6.47 / 12.42 | 45.0% (9/20) | 44.6% (41/92) |
| `B3-v2` (LLM redact) | 77.0% | \[67.8, 84.2\] | 0.6569 | $`-`$20.9% | 11.11 / 23.44 | 80.0% (16/20) | 71.7% (66/92) |
| **`B3-v3` (+Regex)** | **72.0%** | **\[62.5, 79.9\]** | **0.6627** | **$`-`$20.3%** | **11.30 / 21.57** | **65.0% (13/20)** | **14.1% (13/92)** |
| *Oracle upper-bound diagnostic (uses ground-truth benchmark labels; not a deployable policy)* |  |  |  |  |  |  |  |
| `B4c`$`^\dagger`$ (3-step oracle) | 63.0% | \[53.2, 71.8\] | 0.8798 | $`+`$5.9% | 16.62 / 25.90 | 0.0% (0/20) | 0.0% (0/92) |

Pair 2 Test-100 results (`llama3.1:8b` + `anthropic/claude-sonnet-5.6`, $`n=100`$, 92 labeled sensitive tokens across 20 privacy prompts, 0 errors). $`\dagger`$ denotes the benchmark-label oracle scrub diagnostic.

![](figures/fig1_pareto.png)
*Cost–Quality–Leakage trade-off on Test-100 across Pair 1 (left) and Pair 2 (right). Marker color encodes PII token leakage (green = 0%, red = 100%); vertical bars show 95% Wilson confidence intervals. SplitRoute `B3-v3` (star) achieves 72.0% pass at $∼$20% lower cloud API cost than `B0`, whereas `B4c`$†$ (diamond) is plotted as a separate oracle-scrub diagnostic that achieves 0% leakage at higher API cost (+5.9% to +25.5% vs. `B0`) and 16.6–17.3 s median latency.*

Four cross-model patterns emerge from Tables 1 and 2:

1.  **Consistent accuracy and API savings for `B3-v3`, with a clear latency trade-off.** Across both model pairs, `B3-v3` achieves an identical **72.0%** Test-100 pass rate (\[62.5%, 79.9%\]) at **$`-`$20.7%** (Pair 1) and **$`-`$20.3%** (Pair 2) lower cloud API cost than `B0`. Compared to local-only `B1`, `B3-v3` lifts accuracy by +33.0 pp on Pair 1 (35 vs. 2 discordant items, exact McNemar $`p = 1.0245 \times 10^{-8} < 10^{-7}`$) and +28.0 pp on Pair 2 (29 vs. 1, $`p = 5.77 \times 10^{-8} < 10^{-7}`$). However, `B3-v3` still trails cloud-only `B0` by 15.0 pp on Pair 1 ($`p = 0.0026`$) and 10.0 pp on Pair 2 ($`p = 0.0309`$), and sequential local–cloud execution increases median latency from 2.90 s to 7.13 s (p95: 5.89 s $`\to`$ 15.86 s) on Pair 1 and from 5.37 s to 11.30 s (p95: 8.20 s $`\to`$ 21.57 s) on Pair 2.

2.  **Local compute cost vs. API savings.** Per 100 test prompts, `B3-v3`’s cloud API savings are **\$0.0932** on Pair 1 and **\$0.1683** on Pair 2, but measured local GPU time is substantial (522.4 s active on Pair 1 and 719.4 s on Pair 2). Section 8 and Appendix C give the end-to-end accounting, including GPU rental; API savings alone do not imply total savings.

3.  **Whole-prompt routing cannot enforce identifier boundaries.** `B2-LLM` attains strong pass rates (82.0% on Pair 1, 77.0% on Pair 2) but forwards 18/20 privacy prompts on Pair 1 (89.1% token leakage) and 9/20 on Pair 2 (44.6% token leakage) verbatim to the cloud. Rule-based whole-prompt routing (`B2`) leaks 38.0% of tokens while scoring only 43.0%–52.0%.

4.  **Trade-off against the unconditional oracle diagnostic (`B4c`$`^\dagger`$).** Because `B4c`$`^\dagger`$ uses ground-truth labels to enforce 0% verbatim leakage on both pairs (whereas Pair 2 `B3-v3` leaks 13 person names), `B3-v3` does *not* dominate `B4c`$`^\dagger`$ across all objectives. Rather, `B4c`$`^\dagger`$ illustrates the operational penalty of unconditional 3-step wrapping: +25.5% (Pair 1) and +5.9% (Pair 2) *higher* cloud API spend than `B0`, 16.6–17.3 s median latency, 1,130–1,567 s of active local GPU time per 100 prompts, and lower pass rate on Pair 2 (63.0% vs. 72.0%) due to local safety refusals.

### 5.2 Paired Statistical Significance (McNemar Exact Tests)

Table 3 summarizes paired exact two-sided McNemar tests on Test-100. For our two *primary* planned comparisons, `B3-v3` strongly outperforms local-only `B1` on both pairs ($`p < 10^{-7}`$; exact $`1.0245 \times 10^{-8}`$ on Pair 1 and $`5.774 \times 10^{-8}`$ on Pair 2), while trailing cloud-only `B0` ($`p = 0.0026`$ on Pair 1, $`p = 0.0309`$ on Pair 2) primarily because 36% of prompts stay local (including 19/20 `code_format` items). Among *exploratory* comparisons (unadjusted for multiple testing), `B3-v3` also outperforms heuristic `B2` ($`p < 10^{-6}`$ on Pair 1; $`p = 0.000325`$ on Pair 2) and unmodified `B3` ($`p < 10^{-6}`$ on Pair 1), while showing no significant difference vs. `B3-v2` ($`p = 0.7266`$ on Pair 1; $`p = 0.0625`$ on Pair 2 with 0 vs. 5 discordant items).

|  |  |  |  |  |  |  |
|:---|---:|---:|---:|---:|---:|---:|
|  | **Pair 1 (`qwen2.5:7b` + `gpt-4o`)** |  |  | **Pair 2 (`llama3.1:8b` + `sonnet-5.6`)** |  |  |
| **Comparison ($`a`$ vs. $`b`$)** | $`a\text{-only}`$ | $`b\text{-only}`$ | **$`p`$-value** | $`a\text{-only}`$ | $`b\text{-only}`$ | **$`p`$-value** |
| *Primary planned comparisons* |  |  |  |  |  |  |
| `B3-v3` vs. `B0` | 4 | 19 | 0.0026 | 4 | 14 | 0.0309 |
| `B3-v3` vs. `B1` | 35 | 2 | $`<10^{-7}`$ ($`1.02\times 10^{-8}`$) | 29 | 1 | $`<10^{-7}`$ ($`5.77\times 10^{-8}`$) |
| *Exploratory comparisons (unadjusted)* |  |  |  |  |  |  |
| `B3-v3` vs. `B2` | 31 | 2 | $`<10^{-6}`$ | 25 | 5 | 0.000325 |
| `B3-v3` vs. `B2-LLM` | 3 | 13 | 0.0213 | 5 | 10 | 0.3018 |
| `B3-v3` vs. `B3-v2` | 5 | 3 | 0.7266 | 0 | 5 | 0.0625 |
| `B3-v3` vs. `B4c`$`^\dagger`$ | 13 | 12 | 1.0000 | 23 | 14 | 0.1877 |
| `B3-v3` vs. `B3` | 28 | 2 | $`<10^{-6}`$ | — |  |  |

Paired exact two-sided McNemar tests on Test-100 ($`n = 100`$). Top block: primary planned comparisons; bottom block: exploratory comparisons (unadjusted for multiple testing). $`a\text{-only}`$ / $`b\text{-only}`$ denote discordant item counts.

### 5.3 Cross-Model PII Leakage and Exact Pass-Without-Leak Breakdown

Figure 3, Table 4, and Table 5 expose both token-level and request-level privacy behavior across the 20 Test-100 `privacy_redact_reason` prompts.

On Pair 1 (`qwen2.5:7b-instruct`), local LLM redaction alone (`B3-v2`) catches all 20 person names, 20 phones, and 20 emails, leaking 8 alphanumeric IDs and 1 street address (9/92 = 9.8% of tokens; 8/16 cloud-routed prompts). `B3-v3`’s generic regex gate eliminates all 9, with **no observed verbatim disclosure of annotated identifiers** (0/92 tokens; 0/20 prompts, 95% Wilson CI \[0.0%, 16.1%\]; 0/16 cloud-routed prompts) and passing **16/20 (80.0%)** privacy prompts cleanly without a leak (vs. 10/20 for `B1` and 9/20 for `B3-v2`). Note that 4/20 privacy prompts are classified `light` and remain local-only under both `B3-v2` and `B3-v3`.

On Pair 2 (`llama3.1:8b`), local LLM redaction alone (`B3-v2`) fails broadly, leaking **66/92 tokens (71.7%)** across every PII class and exposing identifiers on **16/16 (100.0%)** cloud-routed privacy requests (leaving only 2/20 passing without a leak). Inserting `B3-v3`’s deterministic regex gate eliminates **100% of verbatim matches to the 72 structured identifiers** (0/25 IDs, 0/20 phones, 0/20 emails, 0/7 street addresses), cutting token leakage by 57.6 percentage points to **13/92 (14.1%)**. However, request-level accounting reveals the practical severity of those 13 unprefixed person-name leaks: they span **13/20 privacy prompts (65.0%)**—**13/16 (81.25%)** of the privacy requests that actually reached the cloud. Consequently, on Pair 2 `B3-v3` passes only **5/20 (25.0%)** privacy prompts without a leak (10 passed with a leak, 2 failed cleanly, 3 failed with a leak), falling *below* local-only `B1`’s **8/20 (40.0%)**. This joint metric makes concrete why regex-only gating is insufficient on weaker local redactors.

![](figures/fig2_pii_leakage.png)
*Cross-model PII token leakage on Test-100 (92 labeled sensitive tokens). (a) Overall token leakage across policies and the `B4c`$†$ oracle diagnostic. (b) Token-type breakdown comparing `B3-v2` vs. `B3-v3`: the generic regex gate eliminates 100% of structured PII across both local models, leaving only unprefixed person names (13/92) on `llama3.1:8b`.*

| **Pair** | **Policy** | **Person (20)** | **ID (25)** | **Phone (20)** | **Email (20)** | **Address (7)** | **Total (92)** |
|:---|:---|---:|---:|---:|---:|---:|---:|
| Pair 1 | `B2` | 8 | 9 | 8 | 8 | 2 | 35 (38.0%) |
|  | `B2-LLM` | 18 | 23 | 18 | 18 | 5 | 82 (89.1%) |
|  | `B3` | 10 | 7 | 0 | 0 | 0 | 17 (18.5%) |
|  | `B3-v2` | 0 | 8 | 0 | 0 | 1 | 9 (9.8%) |
|  | **`B3-v3`** | **0** | **0** | **0** | **0** | **0** | **0 (0.0%)** |
|  | `B4c`$`^\dagger`$ (oracle) | 0 | 0 | 0 | 0 | 0 | 0 (0.0%) |
| Pair 2 | `B2` | 8 | 9 | 8 | 8 | 2 | 35 (38.0%) |
|  | `B2-LLM` | 9 | 11 | 9 | 9 | 3 | 41 (44.6%) |
|  | `B3-v2` | 13 | 21 | 14 | 14 | 4 | 66 (71.7%) |
|  | **`B3-v3`** | **13** | **0** | **0** | **0** | **0** | **13 (14.1%)** |
|  | `B4c`$`^\dagger`$ (oracle) | 0 | 0 | 0 | 0 | 0 | 0 (0.0%) |

Test-100 verbatim PII tokens leaked to the cloud by token type (92 total: 20 names, 25 IDs, 20 phones, 20 emails, 7 addresses).

| **Pair** | **Policy** | **Pass, No Leak** | **Pass, Leak** | **Fail, No Leak** | **Fail, Leak** | **Cloud Leak / Routed** | **Item Leak CI** |
|:---|:---|---:|---:|---:|---:|---:|:--:|
| Pair 1 | `B0` | 0 (0.0%) | 20 | 0 | 0 | 20/20 (100.0%) | \[83.9, 100.0\] |
|  | `B1` | 10 (50.0%) | 0 | 10 | 0 | 0/0 (—) | \[0.0, 16.1\] |
|  | `B2` | 6 (30.0%) | 6 | 6 | 2 | 8/8 (100.0%) | \[21.9, 61.3\] |
|  | `B2-LLM` | 1 (5.0%) | 17 | 1 | 1 | 18/18 (100.0%) | \[69.9, 97.2\] |
|  | `B3` | 6 (30.0%) | 7 | 4 | 3 | 10/12 (83.3%) | \[29.9, 70.1\] |
|  | `B3-v2` | 9 (45.0%) | 7 | 3 | 1 | 8/16 (50.0%) | \[21.9, 61.3\] |
|  | **`B3-v3`** | **16 (80.0%)** | **0** | **4** | **0** | **0/16 (0.0%)** | **\[0.0, 16.1\]** |
|  | `B4a` | 4 (20.0%) | 9 | 4 | 3 | 12/12 (100.0%) | \[38.7, 78.1\] |
|  | `B4b` | 0 (0.0%) | 17 | 0 | 3 | 20/20 (100.0%) | \[83.9, 100.0\] |
|  | `B4c`$`^\dagger`$ (oracle) | 17 (85.0%) | 0 | 3 | 0 | 0/20 (0.0%) | \[0.0, 16.1\] |
| Pair 2 | `B0` | 0 (0.0%) | 17 | 0 | 3 | 20/20 (100.0%) | \[83.9, 100.0\] |
|  | `B1` | 8 (40.0%) | 0 | 12 | 0 | 0/0 (—) | \[0.0, 16.1\] |
|  | `B2` | 4 (20.0%) | 6 | 8 | 2 | 8/8 (100.0%) | \[21.9, 61.3\] |
|  | `B2-LLM` | 6 (30.0%) | 7 | 5 | 2 | 9/9 (100.0%) | \[25.8, 65.8\] |
|  | `B3-v2` | 2 (10.0%) | 14 | 2 | 2 | 16/16 (100.0%) | \[58.4, 91.9\] |
|  | **`B3-v3`** | **5 (25.0%)** | **10** | **2** | **3** | **13/16 (81.25%)** | **\[43.3, 81.9\]** |
|  | `B4c`$`^\dagger`$ (oracle) | 13 (65.0%) | 0 | 7 | 0 | 0/20 (0.0%) | \[0.0, 16.1\] |

Exact 2×2 joint task-pass and verbatim-leakage counts on the 20 Test-100 `privacy_redact_reason` prompts, plus conditional leak rate over cloud-routed privacy requests. Under `B3-v2`/`B3-v3`, 4/20 prompts stay local and 16/20 route to the cloud.

### 5.4 Per-Category Pass Rates and Routing Distribution

Figure 4 shows per-category Test-100 pass rates for both pairs. Under `B3-v2` and `B3-v3`, Classifier v2 routes exactly **36/100** Test-100 items locally and **64/100** through the hybrid local–cloud path (0 direct cloud-only); on the 20 privacy items, 4 stay local-only and 16 execute via the hybrid path with the regex gate active, while the remaining 48 hybrid items take the non-privacy bypass.

![](figures/fig3_category_heatmap.png)
*Per-category Test-100 pass rates (20 prompts per category) for Pair 1 (left) and Pair 2 (right). `B3-v3` (orange outline) nears cloud-only `B0` on `extract_reason` (80–90%) and `summarize_synthesize` (65–85%), while `B4c`$†$ collapses to 20% on `extract_reason` under `llama3.1:8b` (dashed red cell).*

Category-level behavior explains where hybrid routing succeeds and where residual gaps lie:

- **`extract_reason`:** Local-only `B1` fails severely (10.0% on Pair 1, 20.0% on Pair 2). Unmodified `B3` also failed (5.0% on Pair 1) because Classifier v1 misclassified all 20 items as `light`. Classifier v2 + fact-preserving extraction lifts `B3-v3` to **80.0%** on Pair 1 and **90.0%** on Pair 2, nearly matching `B0` (90.0% and 95.0%).

- **`privacy_redact_reason`:** Raw task accuracy for `B3-v3` is **80.0%** on Pair 1 and **75.0%** on Pair 2 (vs. 50.0% and 40.0% for `B1`), but as Table 5 shows, clean pass-without-leak rate is 80.0% on Pair 1 versus only 25.0% on Pair 2.

- **`code_format`:** Because 19/20 code prompts have no external document and short prompt length, Classifier v2 routes most of them locally, capping `B3-v3` at 50.0%–55.0% vs. `B0`’s 70.0%–80.0%. On the 16 unit-tested code items in Pair 2, `B3-v3` passes 43.8% unit tests (75.0% format-valid) vs. `B0`’s 75.0% unit tests (87.5% format-valid).

## 6. Error Analysis and Privacy Failure Modes

Inspecting step traces across both pairs reveals four concrete findings with direct engineering implications:

**1. False-Positive Local Safety Refusals in Unconditional Redaction (`B4c`$`^\dagger`$).**

On Pair 2, `B4c`$`^\dagger`$ dropped to 20.0% on `extract_reason` (16/20 failures). Trace inspection shows that on **15 of 20** `extract_reason` test prompts (and **51 of 120** across All-120), `llama3.1:8b`’s step-1 local redaction refused benign analytical tables (fleet trip sheets, freight carrier quotes) with responses such as *“I cannot provide information that could be used to access personal data.”* The cloud model then received only the refusal string and could not compute the answer. By contrast, `B3-v3` appends the redaction clause *only* when `privacy_requested` is detected, avoiding blanket refusals and achieving 90.0% on the exact same `extract_reason` prompts.

**2. Unprefixed Person Names Under Weaker Local Redactors.**

In Pair 2 `B3-v3`, all 13 Test-100 leaks (and 17/17 All-120 leaks) were unprefixed person names (e.g., `Anika Verma`, `Devraj Pillai`, `Tomasz Zielinski`, `Mei-Ling Zhou`). Because generic regexes can safely match labeled names (`Patient: X`) and titled names (`Dr. X`) without corrupting ordinary capitalized nouns (company names, cities, product tiers), purely regex-based scrubbing hits a principled precision/recall wall on free-text person names. Notably, `B4c`$`^\dagger`$’s oracle scrubber also had to intervene on 13/20 Test-100 items (60 tokens) in Pair 1 and 3/20 items (6 tokens) in Pair 2, confirming that relying on a 7B–8B LLM alone for PII redaction left verbatim identifiers in the notes.

**3. Why Pair 2 `B3-v3` Trailed `B3-v2` by 5 Prompts (Log Audit).**

On Pair 2 Test-100, `B3-v2` passed 77/100 prompts while `B3-v3` passed 72/100 (0 vs. 5 discordant pairs, $`p = 0.0625`$), with 4 of the 5 drops occurring outside the privacy category (`CA-20`, `ER-05`, `SS-18`, `SS-20`) and only 1 inside (`PR-24`). Auditing the saved execution traces confirms that the regex scrub gate was explicitly **OFF** (`privacy scrub gate off`) on all four non-privacy items (`CA-20`, `ER-05`, `SS-18`, `SS-20`): no payload was modified by `GenericPIIScrubber`. Those four flips are pure run-to-run LLM sampling variance between independent live runs, not false-positive filter interference. Only `PR-24` had the gate active.

**4. Re-hydration Overhead vs. Deterministic Placeholder Restoration.**

In `B4c`$`^\dagger`$, step-3 uses an extra local LLM call to re-hydrate anonymized answers, adding latency and occasionally dropping or distorting computed numbers. In `B3-v3`, deterministic in-memory restoration of placeholders introduced by `GenericPIIScrubber` is designed to avoid LLM re-hydration errors, but `B3-v3` never exercised it on this benchmark (0 of 120 items on each pair). Its gate runs only on requests that ask for redaction, and restoration is disabled for those requests. Deterministic restoration was exercised only under `B3-v4-auto`, on 7 non-privacy Test-100 items per pair; it changed the final answer on 4 items (Pair 1) and 5 items (Pair 2). The two approaches to restoration were not compared experimentally.

## 7. Phase 2 Ablations: Local NER, Full-Prompt Redaction, and Always-On Scanning

The limitations discussion after Phase 1 posed three follow-up hypotheses: adding local named-entity recognition (NER) to the regex gate (`B3-v4`), comparing local extraction against matched full-prompt redaction, and comparing intent-triggered against always-on scrubbing. Phase 2 tests all three on the same Test-100 split and both model pairs (600 new live executions, 0 errors). We refer to the earlier Test-100 evaluation in Section 5 as Phase 1. `B4c`$`^\dagger`$ remains an oracle diagnostic throughout and is not treated as a deployable policy.

### 7.1 Phase 2 Design

**Local NER stage.**

The regex gate of `B3-v3` (`GenericPIIScrubber`, Appendix B) is extended with a local CPU NER pass using spaCy. After the regex stage, existing placeholders are protected and spaCy `PERSON` spans are replaced with `[PERSON_n]`; a generic structural guard keeps only spans of 1–4 title-cased alphabetic words with no digits and no all-caps acronyms. The NER model was chosen strictly on Dev-20: `en_core_web_md` recovered 4/4 labeled person names in the Dev-20 privacy contexts, versus 2/4 for `en_core_web_sm`, and flagged at least one `PERSON` span on 1/16 non-privacy Dev-20 items, versus 4/16 for `sm`. Median CPU NER time in the Dev-20 offline dry run was about 12–13 ms per call.

**Three new baselines.**

All three reuse Classifier v2, so the same 36/100 Test-100 items stay local and the same 64/100 go to the cloud (verified identical routing across the three baselines on both pairs).

- `B3-v4` (*NER + regex on local notes*): `B3-v3` intent-gated routing, with the hybrid regex+NER scrub applied to the local model’s outbound notes when `privacy_requested` is true.

- `B_fp_v4` (*matched full-prompt redaction*): items that Classifier v2 keeps local are answered locally as before; every cloud-routed item skips local extraction, and the full original prompt and source material are sent straight to $`M_{\text{cld}}`$, scrubbed by the same regex+NER gate when `privacy_requested` is true. This isolates the contribution of local extraction from that of redaction.

- `B3-v4-auto` (*always-on outbound scan*): identical to `B3-v4`, except the regex+NER scan runs on *every* cloud-bound payload regardless of the intent trigger. This ablates the automatic trigger.

**Infrastructure, pricing, and comparability.**

Phase 2 local inference ran on a rented RunPod NVIDIA RTX 4090, whereas Phase 1 ran on an NVIDIA L4. Latency is therefore comparable *within* Phase 2 (among `B3-v4`, `B_fp_v4`, and `B3-v4-auto`) but not against Phase 1 rows; pass rates, costs, and leakage do not depend on this hardware change. Cloud calls again went through OpenRouter, with costs taken from OpenRouter’s reported `usage.cost`: `openai/gpt-4o` at \$2.50/\$10.00 and `anthropic/claude-sonnet-5.6` at \$2.00/\$10.00 per 1M input/output tokens. Phase 2 API spend was **\$3.1147** (\$1.0387 Pair 1 + \$2.0759 Pair 2). Adding this to the \$9.4626 logged before Phase 2 gives **\$12.5773** in logged experiment spend.

### 7.2 Main Phase 2 Results

Tables 6 and 7 report Test-100 results. Phase 1 rows (`B0`, `B3-v3`, `B4c`$`^\dagger`$) are repeated for reference and are unchanged from Section 5.

| **Policy** | **Pass %** | **95% Wilson CI** | **API (\$)** | **vs. B0** | **p50 / p95 (s)** | **NER p50/p95 (ms)** | **Leak Tokens** |
|:---|:--:|:--:|:--:|:--:|:--:|:--:|---:|
| `B0`$`^\ddagger`$ (Cloud only) | 87.0% | \[79.0, 92.2\] | 0.4495 | 0.0% | 2.90 / 5.89 | — | 100.0% (92/92) |
| `B3-v3`$`^\ddagger`$ (+Regex) | 72.0% | \[62.5, 79.9\] | 0.3563 | $`-`$20.7% | 7.13 / 15.86 | — | 0.0% (0/92) |
| `B3-v4` (+NER notes) | 71.0% | \[61.5, 79.0\] | 0.3555 | $`-`$20.9% | 4.73 / 8.77 | 26.5 / 37.4 | 0.0% (0/92) |
| **`B_fp_v4` (full-prompt)** | **75.0%** | **\[65.7, 82.5\]** | **0.3268** | **$`-`$27.3%** | **2.99 / 5.61** | **19.6 / 26.5** | **0.0% (0/92)** |
| `B3-v4-auto` (always-on) | 71.0% | \[61.5, 79.0\] | 0.3564 | $`-`$20.7% | 4.80 / 8.73 | 25.3 / 38.6 | 0.0% (0/92) |
| `B4c`$`^\dagger`$$`^\ddagger`$ (oracle) | 71.0% | \[61.5, 79.0\] | 0.5642 | $`+`$25.5% | 17.34 / 36.76 | — | 0.0% (0/92) |

Phase 2 ablations, Pair 1 Test-100 (`qwen2.5:7b-instruct` + `openai/gpt-4o`, $`n=100`$, 0 errors). $`^\ddagger`$ Phase 1 rows, whose latency was measured on an L4 GPU; Phase 2 rows ran on an RTX 4090, so compare latency only within Phase 2. NER ms is the median/p95 CPU time per gated call.

| **Policy** | **Pass %** | **95% Wilson CI** | **API (\$)** | **vs. B0** | **p50 / p95 (s)** | **NER p50/p95 (ms)** | **Leak Tokens** |
|:---|:--:|:--:|:--:|:--:|:--:|:--:|---:|
| `B0`$`^\ddagger`$ (Cloud only) | 82.0% | \[73.3, 88.3\] | 0.8310 | 0.0% | 5.37 / 8.20 | — | 100.0% (92/92) |
| `B3-v3`$`^\ddagger`$ (+Regex) | 72.0% | \[62.5, 79.9\] | 0.6627 | $`-`$20.3% | 11.30 / 21.57 | — | 14.1% (13/92) |
| `B3-v4` (+NER notes) | 78.0% | \[68.9, 85.0\] | 0.7287 | $`-`$12.3% | 7.41 / 13.73 | 31.2 / 43.2 | 5.4% (5/92) |
| **`B_fp_v4` (full-prompt)** | **79.0%** | **\[70.0, 85.8\]** | **0.6170** | **$`-`$25.8%** | **4.05 / 8.89** | **20.9 / 27.0** | **0.0% (0/92)** |
| `B3-v4-auto` (always-on) | 76.0% | \[66.8, 83.3\] | 0.7303 | $`-`$12.1% | 7.29 / 13.59 | 31.1 / 45.5 | 5.4% (5/92) |
| `B4c`$`^\dagger`$$`^\ddagger`$ (oracle) | 63.0% | \[53.2, 71.8\] | 0.8798 | $`+`$5.9% | 16.62 / 25.90 | — | 0.0% (0/92) |

Phase 2 ablations, Pair 2 Test-100 (`llama3.1:8b` + `anthropic/claude-sonnet-5.6`, $`n=100`$, 0 errors). $`^\ddagger`$ Phase 1 rows (L4 GPU latency); compare latency only within Phase 2 (RTX 4090).

![](figures/fig5_phase2_ablations.png)
*Phase 2 ablations on Test-100 for Pair 1 (left) and Pair 2 (right). Top: pass rate with 95% Wilson confidence intervals; bar colour encodes verbatim token leakage (green = 0/92, red = 92/92). Bottom: cloud API cost relative to `B0`. The shaded band marks the three Phase 2 baselines. `B_fp_v4` (full-prompt regex+NER scrub, no local extraction) has the highest pass rate, the lowest cost, and 0/92 leakage among the deployable hybrid policies on both pairs.*

Three patterns stand out:

1.  **Matched full-prompt redaction matched local extraction on accuracy, with lower cost and latency.** On Pair 1, `B_fp_v4` scored 75.0% versus 71.0% for `B3-v4` (+4 pp) and 72.0% for `B3-v3`; on Pair 2 it scored 79.0% versus 78.0% (+1 pp) and 72.0%. It was also the cheapest hybrid policy: $`-`$27.3% versus `B0` on Pair 1 (\$0.3268) and $`-`$25.8% on Pair 2 (\$0.6170), compared with $`-`$20.9% and $`-`$12.3% for `B3-v4`. Within Phase 2, its median latency was 2.99 s versus 4.73 s for `B3-v4` on Pair 1 ($`-`$37%) and 4.05 s versus 7.41 s on Pair 2 ($`-`$45%). It leaked 0/92 tokens on both pairs. The cost gap is consistent with payload size: `B_fp_v4` sent 18,738 cloud input tokens on Pair 1 and 28,987 on Pair 2, versus 25,436 and 52,079 for `B3-v4`, because the hybrid path forwards the original request *plus* the local notes. `B_fp_v4` also ran the local model only on the 36 local-only items (36 local calls, 48.1 s and 65.8 s of local model time per 100 prompts) versus 114 local calls for `B3-v4` (191.4 s and 280.0 s).

2.  **Adding NER to local notes helped Pair 2 privacy only partially.** `B3-v4` cut Pair 2 token leakage from 13/92 (`B3-v3`) to 5/92 and raised clean privacy passes from 5/20 to 12/20, but did not reach zero (Section 7.5). On Pair 1, where `B3-v3` already leaked nothing, `B3-v4` stayed at 0/92 with 16/20 clean passes.

3.  **Always-on scanning changed accuracy little but introduced false masks** (Section 7.6): 71.0% on Pair 1 (same as `B3-v4`) and 76.0% on Pair 2 ($`-`$2 pp), with the same privacy outcome as `B3-v4` on both pairs.

**Exploratory paired tests and bootstrap intervals.**

Table 9 reports exact two-sided McNemar tests computed from the saved per-item results, and Table 8 adds paired percentile bootstrap 95% confidence intervals for the difference in pass rate (10,000 resamples of items, paired). These comparisons are exploratory and unadjusted for multiple testing. With $`n = 100`$, none of the Phase 2 accuracy differences between hybrid policies is statistically significant: `B_fp_v4` minus `B3-v4` is $`+`$4 pp on Pair 1 (bootstrap 95% CI \[$`-`$3, $`+`$11\] pp; McNemar $`p = 0.3877`$) and $`+`$1 pp on Pair 2 (\[$`-`$5, $`+`$7\] pp; $`p = 1.0000`$). A non-significant test does not show that the policies are equivalent, and no non-inferiority margin was pre-specified, so we report the observed differences and their intervals only. The paired bootstrap intervals for the API cost difference exclude zero in favour of `B_fp_v4` on both pairs (\[$`-`$\$0.0416, $`-`$\$0.0163\] and \[$`-`$\$0.1402, $`-`$\$0.0846\] per 100 prompts vs. `B3-v4`), as do the intervals for the difference in median latency within Phase 2 (\[$`-`$2.15, $`-`$1.32\] s and \[$`-`$4.48, $`-`$2.21\] s). Because each configuration was run once, these intervals reflect variation across items, not across runs.

| **Pair** | **Comparison** | **Pass diff. (pp) \[95% CI\]** | **Clean-success diff. (pp) \[95% CI\]** | **API cost diff. (\$) \[95% CI\]** | **p50 diff. (s) \[95% CI\]** |
|:---|:---|:--:|:--:|:--:|:--:|
| Pair 1 | `B_fp_v4` $`-`$ `B3-v4` | $`+`$4 \[$`-`$3, $`+`$11\] | $`+`$4 \[$`-`$3, $`+`$11\] | $`-`$0.0286 \[$`-`$0.0416, $`-`$0.0163\] | $`-`$1.73 \[$`-`$2.15, $`-`$1.32\] |
|  | `B_fp_v4` $`-`$ `B3-v3`$`^\ddagger`$ | $`+`$3 \[$`-`$4, $`+`$10\] | $`+`$3 \[$`-`$4, $`+`$10\] | $`-`$0.0294 \[$`-`$0.0421, $`-`$0.0169\] | ($`-`$4.17) |
|  | `B_fp_v4` $`-`$ `B0`$`^\ddagger`$ | $`-`$12 \[$`-`$20, $`-`$5\] | $`+`$8 \[$`-`$2, $`+`$19\] | $`-`$0.1227 \[$`-`$0.1645, $`-`$0.0832\] | ($`+`$0.10) |
| Pair 2 | `B_fp_v4` $`-`$ `B3-v4` | $`+`$1 \[$`-`$5, $`+`$7\] | $`+`$5 \[$`-`$2, $`+`$12\] | $`-`$0.1117 \[$`-`$0.1402, $`-`$0.0846\] | $`-`$3.46 \[$`-`$4.48, $`-`$2.21\] |
|  | `B_fp_v4` $`-`$ `B3-v3`$`^\ddagger`$ | $`+`$7 \[0, $`+`$14\] | $`+`$17 \[+8, $`+`$26\] | $`-`$0.0457 \[$`-`$0.0704, $`-`$0.0218\] | ($`-`$7.20) |
|  | `B_fp_v4` $`-`$ `B0`$`^\ddagger`$ | $`-`$3 \[$`-`$12, $`+`$6\] | $`+`$14 \[+3, $`+`$25\] | $`-`$0.2140 \[$`-`$0.2982, $`-`$0.1320\] | ($`-`$1.25) |

Exploratory paired differences (`B_fp_v4` minus comparator) on Test-100 with percentile bootstrap 95% CIs (10,000 resamples, paired by item). Cost is cloud API cost per 100 prompts. The p50 difference is the median end-to-end latency of `B_fp_v4` minus that of the comparator (not the median of per-item differences), compared within Phase 2; values in parentheses compare against Phase 1 runs on different hardware. In this table, including each bootstrap resample, the median is the upper of the two middle values (the 51st of 100 sorted values). The Phase 2 rows of Tables 6 and 7 use the lower middle value (the 50th), and their Phase 1 rows use the average of the two, so these differences need not equal the differences between the values shown there.

|  |  |  |  |  |  |  |
|:---|---:|---:|---:|---:|---:|---:|
|  | **Pair 1 (`qwen2.5:7b` + `gpt-4o`)** |  |  | **Pair 2 (`llama3.1:8b` + `sonnet-5.6`)** |  |  |
| **Comparison ($`a`$ vs. $`b`$)** | $`a`$-only | $`b`$-only | **$`p`$-value** | $`a`$-only | $`b`$-only | **$`p`$-value** |
| `B3-v4` vs. `B_fp_v4` | 4 | 8 | 0.3877 | 4 | 5 | 1.0000 |
| `B3-v3` vs. `B3-v4` | 3 | 2 | 1.0000 | 2 | 8 | 0.1094 |
| `B3-v4` vs. `B3-v4-auto` | 3 | 3 | 1.0000 | 3 | 1 | 0.6250 |
| `B_fp_v4` vs. `B3-v3` | 8 | 5 | 0.5811 | 10 | 3 | 0.0923 |
| `B_fp_v4` vs. `B0` | 2 | 14 | 0.0042 | 9 | 12 | 0.6636 |

Exploratory paired exact two-sided McNemar tests on Test-100 ($`n=100`$) for Phase 2 comparisons (unadjusted for multiple testing). $`a`$-only / $`b`$-only are discordant item counts.

### 7.3 Privacy Outcomes of the Phase 2 Baselines

Table 10 gives the joint pass/leak breakdown on the 20 Test-100 privacy prompts.

| **Pair** | **Policy** | **Pass, Clean** | **95% CI** | **Pass, Leak** | **Fail, Clean** | **Fail, Leak** | **Tokens Leaked** |
|:---|:---|---:|---:|---:|---:|---:|:--:|
| Pair 1 | `B3-v3`$`^\ddagger`$ | 16 (80.0%) | \[58.4, 91.9\] | 0 | 4 | 0 | 0/92 |
|  | `B3-v4` | 16 (80.0%) | \[58.4, 91.9\] | 0 | 4 | 0 | 0/92 |
|  | **`B_fp_v4`** | **17 (85.0%)** | **\[64.0, 94.8\]** | **0** | **3** | **0** | **0/92** |
|  | `B3-v4-auto` | 15 (75.0%) | \[53.1, 88.8\] | 0 | 5 | 0 | 0/92 |
|  | `B4c`$`^\dagger`$$`^\ddagger`$ (oracle) | 17 (85.0%) | \[64.0, 94.8\] | 0 | 3 | 0 | 0/92 |
| Pair 2 | `B3-v3`$`^\ddagger`$ | 5 (25.0%) | \[11.2, 46.9\] | 10 | 2 | 3 | 13/92 |
|  | `B3-v4` | 12 (60.0%) | \[38.7, 78.1\] | 4 | 3 | 1 | 5/92 |
|  | **`B_fp_v4`** | **18 (90.0%)** | **\[69.9, 97.2\]** | **0** | **2** | **0** | **0/92** |
|  | `B3-v4-auto` | 12 (60.0%) | \[38.7, 78.1\] | 4 | 3 | 1 | 5/92 |
|  | `B4c`$`^\dagger`$$`^\ddagger`$ (oracle) | 13 (65.0%) | \[43.3, 81.9\] | 0 | 7 | 0 | 0/92 |

Phase 2 privacy 2×2 on the 20 Test-100 `privacy_redact_reason` prompts (92 labeled tokens). “Clean” means no verbatim leak to the cloud. Phase 1 rows are marked $`^\ddagger`$.

On Pair 2, `B3-v4` and `B3-v4-auto` leaked on 5/20 privacy prompts (95% Wilson CI \[11.2%, 46.9%\]), i.e., 5/16 (31.2%) of cloud-routed privacy prompts, and all 5 leaked tokens were person names. `B_fp_v4` leaked on 0/20 prompts (\[0.0%, 16.1%\]) on both pairs and reached 17/20 and 18/20 clean passes, matching the `B4c`$`^\dagger`$ oracle diagnostic on Pair 1 and exceeding it on Pair 2 (13/20) without using benchmark labels. With only 20 privacy items, these intervals are wide.

### 7.4 Leakage at Item and Identifier Level, with Intervals Conditional on Cloud Routing

Table 11 reports verbatim disclosure at two levels: privacy items on which at least one annotated identifier appeared verbatim in a cloud payload, and annotated identifiers. For each level we give a 95% Wilson interval over all 20 privacy items (or all 92 identifiers), and a second interval *conditional on the request actually being sent to the cloud*. The conditional denominator is the number of privacy items routed to the cloud, or the number of annotated identifiers belonging to those items. Items kept local cannot disclose anything to the cloud, so the conditional interval describes the scrubbing step itself.

| **Pair** | **Policy** | **Items leaked** | **Item CI** | **Items leaked / routed** | **Cond. item CI** | **Identifiers leaked** | **Identifier CI** | **Identifiers leaked / routed** | **Cond. identifier CI** |
|:---|:---|:--:|:--:|:--:|:--:|:--:|:--:|:--:|:--:|
| Pair 1 | `B0`$`^\ddagger`$ | 20/20 | \[83.9, 100.0\] | 20/20 | \[83.9, 100.0\] | 92/92 | \[96.0, 100.0\] | 92/92 | \[96.0, 100.0\] |
|  | `B3-v2`$`^\ddagger`$ | 8/20 | \[21.9, 61.3\] | 8/16 | \[28.0, 72.0\] | 9/92 | \[5.2, 17.6\] | 9/74 | \[6.5, 21.5\] |
|  | `B3-v3`$`^\ddagger`$ | 0/20 | \[0.0, 16.1\] | 0/16 | \[0.0, 19.4\] | 0/92 | \[0.0, 4.0\] | 0/74 | \[0.0, 4.9\] |
|  | `B3-v4` | 0/20 | \[0.0, 16.1\] | 0/16 | \[0.0, 19.4\] | 0/92 | \[0.0, 4.0\] | 0/74 | \[0.0, 4.9\] |
|  | **`B_fp_v4`** | **0/20** | **\[0.0, 16.1\]** | **0/16** | **\[0.0, 19.4\]** | **0/92** | **\[0.0, 4.0\]** | **0/74** | **\[0.0, 4.9\]** |
|  | `B3-v4-auto` | 0/20 | \[0.0, 16.1\] | 0/16 | \[0.0, 19.4\] | 0/92 | \[0.0, 4.0\] | 0/74 | \[0.0, 4.9\] |
|  | `B4c`$`^\dagger`$$`^\ddagger`$ (oracle) | 0/20 | \[0.0, 16.1\] | 0/20 | \[0.0, 16.1\] | 0/92 | \[0.0, 4.0\] | 0/92 | \[0.0, 4.0\] |
| Pair 2 | `B0`$`^\ddagger`$ | 20/20 | \[83.9, 100.0\] | 20/20 | \[83.9, 100.0\] | 92/92 | \[96.0, 100.0\] | 92/92 | \[96.0, 100.0\] |
|  | `B3-v2`$`^\ddagger`$ | 16/20 | \[58.4, 91.9\] | 16/16 | \[80.6, 100.0\] | 66/92 | \[61.8, 79.9\] | 66/74 | \[80.1, 94.4\] |
|  | `B3-v3`$`^\ddagger`$ | 13/20 | \[43.3, 81.9\] | 13/16 | \[57.0, 93.4\] | 13/92 | \[8.4, 22.7\] | 13/74 | \[10.6, 27.8\] |
|  | `B3-v4` | 5/20 | \[11.2, 46.9\] | 5/16 | \[14.2, 55.6\] | 5/92 | \[2.3, 12.1\] | 5/74 | \[2.9, 14.9\] |
|  | **`B_fp_v4`** | **0/20** | **\[0.0, 16.1\]** | **0/16** | **\[0.0, 19.4\]** | **0/92** | **\[0.0, 4.0\]** | **0/74** | **\[0.0, 4.9\]** |
|  | `B3-v4-auto` | 5/20 | \[11.2, 46.9\] | 5/16 | \[14.2, 55.6\] | 5/92 | \[2.3, 12.1\] | 5/74 | \[2.9, 14.9\] |
|  | `B4c`$`^\dagger`$$`^\ddagger`$ (oracle) | 0/20 | \[0.0, 16.1\] | 0/20 | \[0.0, 16.1\] | 0/92 | \[0.0, 4.0\] | 0/92 | \[0.0, 4.0\] |

Verbatim disclosure of annotated identifiers on the 20 Test-100 privacy prompts, at item and identifier level, with 95% Wilson intervals. The first item and identifier columns cover all 20 privacy prompts and all 92 identifiers. “Cond.” and “/ routed” restrict the denominator to privacy requests actually sent to the cloud (items, or identifiers in those items). Intervals are in percent. Identifier-level intervals treat identifiers as independent, although they are clustered within items, so they are descriptive. $`^\ddagger`$ Phase 1 rows.

The key reading is that zero observed disclosures is weak evidence at this sample size. For `B_fp_v4`, 0/20 privacy items is compatible with an item leak rate up to 16.1%, and 0/16 cloud-routed privacy items with a conditional rate up to 19.4%. At identifier level, 0/92 is compatible with up to 4.0%, and 0/74 identifiers in cloud-routed items with up to 4.9%. These are statements of *no observed verbatim disclosure of annotated identifiers on this test set*, not of anonymization. Establishing an upper 95% bound below 1% with zero observed leaks would need about 381 independent cloud-routed privacy requests.

### 7.5 Why NER on Local Notes Still Leaked: Placeholder Maps and a Span-Guard Interaction

Trace inspection explains why `B3-v4` reduced Pair 2 leakage from 13 to 5 tokens rather than to 0. On **10 of the 20** Pair 2 privacy items (`PR-03`, `PR-05`, `PR-06`, `PR-07`, `PR-08`, `PR-12`, `PR-15`, `PR-18`, `PR-21`, `PR-24`), `llama3.1:8b` redacted the notes but then appended a *Placeholder Map* that wrote the original values back, e.g., `[PERSON_1] = Anika Verma`, and on `PR-15` it even added the note that “the placeholder map is only for reference and should not be included in the final notes.” Because the notes are forwarded to the cloud, this map re-exposed identifiers that the redaction step had removed. The regex stage still caught the structured values in these maps (emails, phones, IDs, addresses), and NER caught the mapped names on 5 of the 10 items (`PR-08`, `PR-12`, `PR-18`, `PR-21`, `PR-24`). On the other 5 (`PR-03`, `PR-05`, `PR-06`, `PR-07`, `PR-15`), the mapped name reached the cloud: `Anika Verma`, `Farah Siddiqui`, `Nikhil Bansal`, `Sana Qureshi`, and `Tomasz Zielinski`.

**Why those five names escaped.**

We re-ran the saved NER stage offline on the exact text it processed during the run (the regex-scrubbed cloud user message, with existing placeholders protected), using the same spaCy `en_core_web_md` 3.8.0 model and pipeline settings, and reproduced the logged payloads exactly. spaCy labelled all five names as `PERSON`. The failure came from the span boundary together with the structural guard. In each of the five cases, the `PERSON` span extended past the name to include the line break and the bullet that starts the next list line (`Anika Verma\n`, `Farah Siddiqui\n`, `Nikhil Bansal\n`, `Sana Qureshi\n*`, `Tomasz Zielinski\n`). The guard accepts only spans of 1–4 title-cased words, so it rejected these spans, and the names were left in place. On the five mapped items where NER succeeded, the span ended at the name or included only a trailing line break, which is removed by whitespace stripping (`Arjun Malhotra\n`, `David Kowalski\n`, `Mei-Ling Zhou\n`), or the name was also recognised elsewhere in the notes (`Vikram Nair`), or the span ended at the name (`Hannah Lindqvist`). The five escaped names are mostly non-Anglo, but the logs point to list formatting, not to name origin, as the cause. On two of the five items the NER stage instead masked non-personal words: `Jun` (a month, `PR-03`) and `Landlord` (`PR-06`). Two further Pair 2 items re-introduced original values in other forms: `PR-04` wrote a “Redaction Map” and `PR-23` listed `[PERSON_1]: Owen Gallagher` inline; NER caught both names. `qwen2.5:7b-instruct` produced no placeholder map on Pair 1 (0/20), which is consistent with Pair 1 staying at 0/92.

**Accuracy of the final answers on privacy items.**

Privacy requests ask for redacted notes, so gate placeholders were not restored on privacy items, and the final answers keep placeholders, as the task asks. On the 20 privacy items, the final-answer pass rates were: Pair 1, `B3-v4` 16/20, `B_fp_v4` 17/20, `B3-v4-auto` 15/20; Pair 2, `B3-v4` 16/20, `B_fp_v4` 18/20, `B3-v4-auto` 16/20. Of the five Pair 2 `B3-v4` items whose names leaked, four passed the task checks (`PR-03`, `PR-05`, `PR-06`, `PR-15`) and one failed (`PR-07`); the leak therefore did not by itself prevent a correct answer. Passing cleanly (pass and no verbatim disclosure) occurred on 16/20 and 12/20 for `B3-v4`, and 17/20 and 18/20 for `B_fp_v4` (Table 9).

**Untested fix.**

A deterministic removal of placeholder-map blocks from local notes before forwarding is a candidate fix. It was *not* tested in this study, and we make no claim that it works; it is listed for the v2 study.

`B_fp_v4` forwards no local notes, so it cannot leak through a placeholder map. It uses the same span guard, however, and could miss names in similarly formatted source text. The local extraction step, intended as a privacy aid, can itself create a new leakage channel.

### 7.6 False-Positive Masking Under Always-On Scanning

Table 12 compares `B3-v4-auto` with `B3-v4` on the 80 non-privacy Test-100 items.

|  | **Pair 1** | **Pair 2** |
|:---|:--:|:--:|
| Non-privacy items routed to the cloud | 48/80 | 48/80 |
| Non-privacy payloads altered by the always-on scan | 8/80 | 9/80 |
| Distinct values masked (regex / NER) | 8 / 6 | 8 / 6 |
| Non-privacy pass: `B3-v4` vs. `B3-v4-auto` | 55/80 vs. 56/80 | 62/80 vs. 60/80 |
| Overall pass: `B3-v4` vs. `B3-v4-auto` | 71% vs. 71% | 78% vs. 76% |

Always-on scanning (`B3-v4-auto`) versus intent-gated `B3-v4` on the 80 non-privacy Test-100 items.

The always-on scan masked business identifiers that the regex treats as prefixed IDs or phone-like numbers (`INV-8821`, `INV-8830`, `PO-4410`, `PO-4415`, `PO-5520`, `GR-8812`, `SI-20931`, `409-8821`) and ordinary words or names that NER labeled as `PERSON` (`Forklift` and `Barcode` on Pair 1, `Meter` on Pair 2, `Celsius`, `UrbanFit`, `Redoak Freight`, `Dev`, and `Depot B’s`). Most altered items kept the same pass/fail outcome, and the net accuracy change was 0 pp on Pair 1 and $`-`$2 pp on Pair 2. The cost of always-on scanning is therefore mainly unintended alteration of legitimate business identifiers, which intent gating avoids, rather than a large accuracy loss. This benchmark contains no privacy items without an explicit redaction request, so it does not measure the privacy benefit that always-on scanning could provide for implicit PII.

### 7.7 Discussion of the Phase 2 Findings

Taken together, the Phase 2 ablations change the interpretation of the Phase 1 results. Phase 1 attributed the cost savings and privacy gains of SplitRoute to sub-task splitting with local extraction plus a deterministic gate. Phase 2 suggests that, on this benchmark, the deterministic gate does the privacy work, and the local extraction step is not needed for accuracy, cost, latency, or leakage: applying the same regex+NER scrub to the full prompt and sending it straight to the cloud (`B_fp_v4`) matched the extraction-based policies on observed accuracy, had lower cost and within-phase latency, and avoided the placeholder-map leakage that local extraction introduced on `llama3.1:8b`. The savings of `B_fp_v4` relative to `B0` come from routing the 36 light items locally, not from compressing cloud inputs through extraction. One caveat on the comparison: `B_fp_v4` and `B3-v4` share the routing decision and the scrubber, which isolates the extraction step, but `B_fp_v4` is not a routed-versus-unrouted comparison, and it is not compared here with PAPILLON or Presidio. These conclusions are limited to this 100-item synthetic English benchmark and two model pairs.

## 8. End-to-End Cost, Including the Phase 2 Full-Prompt Policy

API savings are not automatically total savings, because the local model needs hardware. Table 13 extends the end-to-end accounting to the Phase 2 policies. We count a request as a *successful, leak-free request* if it passes all deterministic checks and no annotated identifier appears verbatim in a cloud payload. Three hardware assumptions are shown: (i) *amortized*: the local hardware is already owned, so its marginal cost is taken as \$0; (ii) *dedicated rental*: a rented GPU is billed for the whole wall-clock time of the run, including time while it waits for cloud responses; (iii) *active-only*: the GPU is billed only while the local model is generating. Phase 1 policies are priced at the L4 rate of \$0.69/hr and Phase 2 policies at the RTX 4090 rate of \$0.89/hr, the rates recorded when the pods were created. `B0` uses no local GPU. The CPU time of the NER stage was 0.34–0.55 s per 100 prompts for `B3-v4` and `B_fp_v4`, and is treated as \$0.
| **Pair** | **Policy** | **API (\$)** | **GPU wall (s)** | **GPU dedicated (\$)** | **Total dedicated (\$)** | **Total active-only (\$)** | **Clean /100** | **\$/clean, API** | **\$/clean, dedicated** |
|:---|:---|---:|---:|---:|---:|---:|---:|---:|---:|
| Pair 1 | `B0`$`^\ddagger`$ (cloud only) | 0.4495 | 0.0 | 0.0000 | 0.4495 | 0.4495 | 67 | 0.00671 | 0.00671 |
|  | `B3-v3`$`^\ddagger`$ (regex notes) | 0.3563 | 758.5 | 0.1454 | 0.5017 | 0.4564 | 72 | 0.00495 | 0.00697 |
|  | `B3-v4` (regex+NER notes) | 0.3555 | 433.4 | 0.1071 | 0.4626 | 0.4028 | 71 | 0.00501 | 0.00652 |
|  | **`B_fp_v4` (full prompt)** | **0.3268** | 293.3 | 0.0725 | **0.3993** | **0.3387** | **75** | **0.00436** | **0.00532** |
| Pair 2 | `B0`$`^\ddagger`$ (cloud only) | 0.8310 | 0.0 | 0.0000 | 0.8310 | 0.8310 | 65 | 0.01278 | 0.01278 |
|  | `B3-v3`$`^\ddagger`$ (regex notes) | 0.6627 | 1114.4 | 0.2136 | 0.8763 | 0.8006 | 62 | 0.01069 | 0.01413 |
|  | `B3-v4` (regex+NER notes) | 0.7287 | 718.2 | 0.1776 | 0.9062 | 0.7979 | 74 | 0.00985 | 0.01225 |
|  | **`B_fp_v4` (full prompt)** | **0.6170** | 465.2 | 0.1150 | **0.7320** | **0.6333** | **79** | **0.00781** | **0.00927** |

End-to-end cost per 100 Test-100 prompts and per successful, leak-free request. “Clean” is the number of successful, leak-free requests out of 100. The API column is the amortized cost. Dedicated rental charges the GPU for wall-clock time; active-only charges local generation time only. Each total is API cost plus the corresponding GPU cost. Illustrative accounting from logged times, not a measured bill.

Under dedicated single-stream rental, `B3-v3` and `B3-v4` cost more in total than `B0` on both pairs, because GPU time, much of it spent waiting for the cloud, exceeds the API saving. `B_fp_v4` is the exception: its API saving versus `B0` (\$0.1227 on Pair 1, \$0.2140 on Pair 2) exceeds its dedicated GPU cost (\$0.0725 and \$0.1150), so its total dedicated cost is lower than `B0` by \$0.0502 and \$0.0990 per 100 prompts. The break-even GPU price for `B_fp_v4` under dedicated rental is about \$1.51/hr (Pair 1) and \$1.66/hr (Pair 2). Under active-only billing, `B3-v4` also costs less than `B0` on both pairs (\$0.4028 vs. \$0.4495 on Pair 1 and \$0.7979 vs. \$0.8310 on Pair 2 per 100 prompts), and `B_fp_v4` remains the cheapest of these policies (\$0.3387 and \$0.6333). Per successful, leak-free request, `B_fp_v4` is the cheapest of these policies under both the amortized and the dedicated-rental assumptions. These comparisons mix Phase 1 and Phase 2 hardware and are illustrative.

**Illustrative volume scenarios.**

Table 14 scales the per-100 figures to monthly volumes, assuming the Test-100 workload mix (36% light items kept local, 20% privacy items) and sequential single-stream serving. A continuously rented GPU that sits idle between requests would add its idle hours at the same hourly rate; for example, a GPU rented for 8 hours a day for 30 days costs about \$214 per month at \$0.89/hr, whatever the request volume. We do not model batching.

|  |  |  |  |  |  |  |  |
|:---|:---|---:|---:|---:|---:|---:|---:|
|  |  | **1,000 requests** |  | **10,000 requests** |  | **100,000 requests** |  |
| **Pair** | **Policy** | Amortized | Dedicated | Amortized | Dedicated | Amortized | Dedicated |
| Pair 1 | `B0` | \$4.50 | \$4.50 | \$44.95 | \$44.95 | \$449.54 | \$449.54 |
|  | `B3-v4` | \$3.55 | \$4.63 | \$35.55 | \$46.26 | \$355.46 | \$462.61 |
|  | `B_fp_v4` | \$3.27 | \$3.99 | \$32.68 | \$39.93 | \$326.83 | \$399.35 |
| Pair 2 | `B0` | \$8.31 | \$8.31 | \$83.10 | \$83.10 | \$831.00 | \$831.00 |
|  | `B3-v4` | \$7.29 | \$9.06 | \$72.87 | \$90.62 | \$728.69 | \$906.24 |
|  | `B_fp_v4` | \$6.17 | \$7.32 | \$61.70 | \$73.20 | \$616.99 | \$732.00 |

Illustrative monthly cost at three request volumes, Test-100 workload mix. “Amortized” counts API cost only; “dedicated” adds GPU rental for wall-clock processing time at \$0.89/hr for the Phase 2 policies.

## 9. Limitations and Future Work

- **Small, synthetic, exploratory benchmark.** All results come from 100 distinct test prompts, only 20 of which contain labelled PII (92 annotated identifiers), written in English with regular formats. Of the 2,640 executions, 2,300 are repeated measurements of these 100 test prompts under different policies; the other 340 are Phase 1 executions on 20 dev prompts. Zero observed disclosures on 20 items is compatible with leak rates up to 16.1% (19.4% conditional on cloud routing). All findings are exploratory.

- **Narrow leakage measure.** We measure verbatim disclosure of annotated identifiers, with limited normalization for phone and ID formatting. We do not test partial names, spelling variants, or inference from context\[14, 15\].

- **Intent gating is untested on implicit PII.** Every privacy item explicitly asks for redaction, so the benchmark cannot show whether intent gating misses sensitive records without such a request. Always-on scanning (`B3-v4-auto`) was run end-to-end, but only its effect on non-privacy items can be observed here: it altered 8/80 and 9/80 non-privacy payloads with 0 and $`-`$2 pp accuracy change.

- **Missing baselines.** We did not run PAPILLON, Microsoft Presidio, regex-only or NER-only full-prompt scrubbing, or a redacted always-to-cloud baseline as end-to-end comparisons. In redacted always-to-cloud, the full prompt and source material of every request would be sent to the cloud without local extraction, using the same intent-gated regex+NER scrub. `B_fp_v4` is a redacted whole-prompt router: it answers light requests locally and applies the same intent-gated scrub to the requests it sends to the cloud. `B4c`$`^\dagger`$ is an oracle diagnostic and cannot replace the missing comparisons.

- **Single runs and hardware.** Each configuration was run once, so run-to-run variation is not measured; the log audit in Section 6 shows that some pass/fail flips between runs are sampling variation. Phase 1 and Phase 2 used different GPUs (L4 and RTX 4090), and the two pairs use different cloud models, so latency is compared only within Phase 2.

- **Statistics.** Non-significant McNemar tests are reported as observed differences with paired bootstrap intervals, not as equivalence. No non-inferiority margin was pre-specified for this version.

- **Untested ideas.** Removing placeholder-map blocks from local notes, splitting NER spans at line breaks and trimming list bullets before applying the span guard (`clean_ner_span`, planned for v2), and adding a code-complexity escalation rule (19/20 `code_format` items stay local), remain untested in this study. The span-trimming fix was not applied to any result reported in this paper.

- **Planned v2.** A fresh, larger, frozen benchmark with a larger privacy subset, implicit PII, messier formats, an external benchmark, and direct comparisons with PAPILLON and Presidio is planned as a separate study.

## 10. Conclusion

This exploratory preprint asked whether a local LLM extraction step is necessary for privacy-conscious delegation. Across 2,300 policy/prompt executions on 100 distinct test prompts (20 with labelled PII) and two model pairs, the answer on this benchmark is that it was not. Matched full-prompt regex+NER redaction sent straight to the cloud (`B_fp_v4`) had observed pass rates of 75.0% and 79.0%, against 71.0% and 78.0% for local extraction with the same scrub (`B3-v4`); the paired bootstrap intervals for these differences include zero. `B_fp_v4` had lower cloud API cost ($`-`$27.3% and $`-`$25.8% vs. cloud-only) and lower median latency within Phase 2, and it showed no observed verbatim disclosure of annotated identifiers on this test set (0/92 on both pairs; 0/16 cloud-routed privacy items, conditional 95% upper bound 19.4%). Local extraction could itself reintroduce identifiers: `llama3.1:8b` restored original names in placeholder maps, and 5 names escaped the NER stage because their spans absorbed the following list bullet and were rejected by a structural guard. Under dedicated GPU rental, `B_fp_v4` was also the only hybrid policy whose illustrative total cost was below cloud-only. These results do not show that full-prompt redaction is preferable in general. They motivate a larger, fresh, frozen evaluation with stronger baselines, including PAPILLON and Presidio, and leakage measures beyond verbatim matching.

## 11. Ethics and Data Statement

The benchmark is fully synthetic. All records were written for this study: names are fictional, phone numbers use the 555 prefix, email addresses use `example.com`, `example.org` and similar reserved domains, and identifiers are invented. No real personal data, user logs, or third-party private records were used or sent to any model provider. The benchmark contains no sensitive records without an explicit redaction request, which limits what it can say about intent gating. No human subjects were involved.

## 12. Reproducibility Statement

A reproducibility artifact accompanies this preprint. It contains the benchmark and annotations, all prompts and system prompts, the run scripts, the evaluation, statistics and figure scripts, sanitized per-item logs for Phase 1 and Phase 2, environment and pricing metadata, and SHA-256 checksums. A single command, `bash reproduce.sh`, regenerates every table and figure in this paper from the saved logs without any model or API calls. All logged experimental rows were produced by the direct harness (`–direct`), which calls Ollama and OpenRouter itself; every row is marked `simulated: false`. The public SplitRoute application repository’s demo fallback and tool-call pass-through were therefore not used in any experimental run. The artifact is available at [https://github.com/techbhavikgj/splitroute](https://github.com/techbhavikgj/splitroute) (folder `research/v1-artifact/`, release v1.0-exploratory). A DOI will be added in a later version.

## References

[1] L. Chen, M. Zaharia, and J. Zou. FrugalGPT: How to Use Large Language Models While Reducing Cost and Improving Performance. *arXiv preprint arXiv:2305.05176*, 2023.

[2] D. Ding, A. Mallick, C. Wang, R. Sim, S. Mukherjee, V. Rühle, L. V. S. Lakshmanan, and A. H. Awadallah. Hybrid LLM: Cost-Efficient and Quality-Aware Query Routing. In *International Conference on Learning Representations (ICLR)*, 2024. (arXiv:2404.14618).

[3] I. Ong, A. Almahairi, V. Wu, W.-L. Chiang, T. Wu, J. E. Gonzalez, M. W. Kadous, and I. Stoica. RouteLLM: Learning to Route LLMs with Preference Data. *arXiv preprint arXiv:2406.18665*, 2024.

[4] P. Aggarwal, A. Madaan, A. Anand, S. P. Potharaju, S. Mishra, P. Zhou, A. Gupta, D. Rajagopal, K. Kappaganthu, Y. Yang, S. Upadhyay, M. Faruqui, and Mausam. AutoMix: Automatically Mixing Language Models. In *Advances in Neural Information Processing Systems (NeurIPS)*, 2024. (arXiv:2310.12963).

[5] Q. J. Hu, J. Bieker, X. Li, N. Jiang, B. Keigwin, G. Ranganath, K. Keutzer, and S. K. Upadhyay. RouterBench: A Benchmark for Multi-LLM Routing System. *arXiv preprint arXiv:2403.12031*, 2024.

[6] L. Siyan, V. C. Raghuram, O. Khattab, J. Hirschberg, and Z. Yu. PAPILLON: Privacy Preservation from Internet-based and Local Language Model Ensembles. In *Proceedings of the 2025 Conference of the Nations of the Americas Chapter of the Association for Computational Linguistics: Human Language Technologies (Volume 1: Long Papers)*, pages 3371–3390, Albuquerque, New Mexico, 2025. Association for Computational Linguistics. (arXiv:2410.17127).

[7] Y. Chen, T. Li, H. Liu, and Y. Yu. Hide and Seek (HaS): A Lightweight Framework for Prompt Privacy Protection. *arXiv preprint arXiv:2309.03057*, 2023.

[8] M. Tong, K. Chen, J. Zhang, Y. Qi, W. Zhang, N. Yu, T. Zhang, and Z. Zhang. InferDPT: Privacy-Preserving Inference for Closed-box Large Language Model. *IEEE Transactions on Dependable and Secure Computing*, 22:4625–4640, 2025. doi:10.1109/TDSC.2025.3550389. (arXiv:2310.12214).

[9] L. Garza, A. Kotal, A. Piplai, L. Elluri, P. K. Das, and A. Chadha. PRvL: Quantifying the Capabilities and Risks of Large Language Models for PII Redaction. *arXiv preprint arXiv:2508.05545*, 2025.

[10] Microsoft. Presidio: Data Protection and De-identification SDK for Text and Images. <https://github.com/microsoft/presidio>, 2024.

[11] J. O. Agyemang, J. J. Kponyo, E. Amponsah, G. M. A. Boakye, and K. O.-B. O. Agyekum. LLM-Redactor: An Empirical Evaluation of Eight Techniques for Privacy-Preserving LLM Requests. *arXiv preprint arXiv:2604.12064*, 2026.

[12] Z. Hui, Y. R. Dong, S. Sivapiromrat, E. Shareghi, and N. Collier. Privacy-R1: Privacy-Aware Multi-LLM Agent Collaboration via Reinforcement Learning. In *Proceedings of the 64th Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)*, pages 45924–45937, San Diego, California, 2026. Association for Computational Linguistics.

[13] X. Huang, W. Yang, and X. Cao. Need to Know: Contextual-Integrity-Grounded Query Rewriting for Privacy-Conscious LLM Delegation. In *Proceedings of the 2026 Conference on Empirical Methods in Natural Language Processing*, pages 6904–6919, Budapest, Hungary, 2026. Association for Computational Linguistics.

[14] N. Krčo, Z. Yao, M. Meeus, and Y.-A. de Montjoye. RAT-Bench: A Comprehensive Benchmark for Text Anonymization. *arXiv preprint arXiv:2602.12806*, 2026.

[15] N. Ren and J. Teo. Mind the Implicit Gap: Quantifying Attribute Inference Leakage in Privacy-Conscious Delegation. In *Findings of the Association for Computational Linguistics: EMNLP 2026*, pages 21080–21114, Budapest, Hungary, 2026. Association for Computational Linguistics.

[16] B. Efron. Bootstrap Methods: Another Look at the Jackknife. *The Annals of Statistics*, 7(1):1–26, 1979.

[17] E. B. Wilson. Probable inference, the law of succession, and statistical inference. *Journal of the American Statistical Association*, 22(158):209–212, 1927.

[18] Q. McNemar. Note on the sampling error of the difference between correlated proportions or percentages. *Psychometrika*, 12(2):153–157, 1947.

---

## Appendix A. All-120 and Dev-20 Results (with API Spend Reconciliation)

Tables 15 and 16 report full metrics on All-120 (112 labeled sensitive tokens) and Dev-20 (20 labeled sensitive tokens) for both model pairs. Printed All-120 OpenRouter API costs in Table 15 sum to **\$3.4196** (Pair 1) + **\$4.7285** (Pair 2) = **\$8.1481**; adding **\$1.3145** from the earlier 40-prompt starter pilot (400 rows) yields **\$9.4626**, matching the \$9.497 account total ($`\sim`$\$0.03 in smoke tests).

| **Pair** | **Policy** | **Pass % \[95% CI\]** | **API (\$)** | **vs. B0** | **p50 (s)** | **Leak Tokens** |
|:---|:---|:--:|:--:|:--:|:--:|:--:|
| Pair 1 | `B0` | 87.5% \[80.4, 92.3\] | 0.5345 | 0.0% | 2.84 | 100.0% (112/112) |
|  | `B1` | 40.8% \[32.5, 49.8\] | 0.0000 | $`-`$100.0% | 7.00 | 0.0% (0/112) |
|  | `B2` | 46.7% \[38.0, 55.6\] | 0.1190 | $`-`$77.7% | 4.04 | 40.2% (45/112) |
|  | `B2-LLM` | 81.7% \[73.8, 87.6\] | 0.4461 | $`-`$16.5% | 4.07 | 86.6% (97/112) |
|  | `B3` | 48.3% \[39.6, 57.2\] | 0.2360 | $`-`$55.9% | 6.73 | 20.5% (23/112) |
|  | `B3-v2` | 71.7% \[63.0, 79.0\] | 0.4370 | $`-`$18.3% | 8.08 | 8.9% (10/112) |
|  | **`B3-v3`** | **70.8% \[62.2, 78.2\]** | **0.4324** | **$`-`$19.1%** | **7.24** | **0.0% (0/112)** |
|  | `B4a` | 45.0% \[36.4, 53.9\] | 0.0778 | $`-`$85.4% | 6.95 | 26.8% (30/112) |
|  | `B4b` | 75.0% \[66.6, 81.9\] | 0.4737 | $`-`$11.4% | 3.24 | 100.0% (112/112) |
|  | `B4c`$`^\dagger`$ (oracle) | 72.5% \[63.9, 79.7\] | 0.6631 | $`+`$24.0% | 16.64 | 0.0% (0/112) |
| Pair 2 | `B0` | 85.0% \[77.5, 90.3\] | 0.9923 | 0.0% | 5.26 | 100.0% (112/112) |
|  | `B1` | 45.0% \[36.4, 53.9\] | 0.0000 | $`-`$100.0% | 7.66 | 0.0% (0/112) |
|  | `B2` | 55.8% \[46.9, 64.4\] | 0.2575 | $`-`$74.1% | 6.91 | 40.2% (45/112) |
|  | `B2-LLM` | 79.2% \[71.1, 85.5\] | 0.7734 | $`-`$22.1% | 6.43 | 41.1% (46/112) |
|  | `B3-v2` | 79.2% \[71.1, 85.5\] | 0.8158 | $`-`$17.8% | 11.53 | 71.4% (80/112) |
|  | **`B3-v3`** | **74.2% \[65.7, 81.2\]** | **0.8236** | **$`-`$17.0%** | **11.71** | **15.2% (17/112)** |
|  | `B4c`$`^\dagger`$ (oracle) | 65.0% \[56.1, 72.9\] | 1.0659 | $`+`$7.4% | 16.54 | 0.0% (0/112) |

All-120 results ($`n=120`$, 112 sensitive tokens) for Pair 1 and Pair 2. $`\dagger`$ denotes the oracle scrub diagnostic.

| **Pair** | **Policy** | **Pass % \[95% CI\]** | **API (\$)** | **vs. B0** | **p50 (s)** | **Leak Tokens** |
|:---|:---|:--:|:--:|:--:|:--:|:--:|
| Pair 1 | `B0` | 90.0% \[69.9, 97.2\] | 0.0850 | 0.0% | 2.48 | 100.0% (20/20) |
|  | `B1` | 50.0% \[29.9, 70.1\] | 0.0000 | $`-`$100.0% | 9.58 | 0.0% (0/20) |
|  | `B2-LLM` | 80.0% \[58.4, 91.9\] | 0.0696 | $`-`$18.1% | 3.98 | 75.0% (15/20) |
|  | `B3-v2` | 80.0% \[58.4, 91.9\] | 0.0788 | $`-`$7.2% | 9.20 | 5.0% (1/20) |
|  | **`B3-v3`** | **65.0% \[43.3, 81.9\]** | **0.0762** | **$`-`$10.4%** | **8.08** | **0.0% (0/20)** |
|  | `B4c`$`^\dagger`$ (oracle) | 80.0% \[58.4, 91.9\] | 0.0988 | $`+`$16.3% | 14.80 | 0.0% (0/20) |
| Pair 2 | `B0` | 100.0% \[83.9, 100.0\] | 0.1613 | 0.0% | 4.87 | 100.0% (20/20) |
|  | `B1` | 50.0% \[29.9, 70.1\] | 0.0000 | $`-`$100.0% | 12.85 | 0.0% (0/20) |
|  | `B2-LLM` | 90.0% \[69.9, 97.2\] | 0.1007 | $`-`$37.6% | 5.59 | 25.0% (5/20) |
|  | `B3-v2` | 90.0% \[69.9, 97.2\] | 0.1589 | $`-`$1.5% | 12.57 | 70.0% (14/20) |
|  | **`B3-v3`** | **85.0% \[64.0, 94.8\]** | **0.1609** | **$`-`$0.3%** | **12.82** | **20.0% (4/20)** |
|  | `B4c`$`^\dagger`$ (oracle) | 75.0% \[53.1, 88.8\] | 0.1861 | $`+`$15.4% | 16.36 | 0.0% (0/20) |

Dev-20 calibration split results ($`n=20`$, 20 sensitive tokens) for Pair 1 and Pair 2. $`\dagger`$ denotes the oracle scrub diagnostic.

## Appendix B. Generic Regex PII Scrub Gate Specification (`B3-v3`)

`GenericPIIScrubber` runs once per cloud-bound payload when `privacy_requested` is true, never inspecting benchmark labels:

1.  **Placeholder preservation:** Existing typed placeholders (`[PERSON_1]`, `[ID_1]`, etc.) emitted by the local redaction step are masked temporarily and their indices reserved so new placeholders never collide.

2.  **Structured matchers (in order):** RFC-like email addresses $`\to`$ `[EMAIL_n]`; street addresses (1–6 digit house number + 1–4 capitalized words + standard street suffix + optional unit/apt) $`\to`$ `[ADDRESS_n]`; SSNs (`ddd-dd-dddd`) and 15–16 digit card numbers $`\to`$ `[ID_n]`; prefixed alphanumeric identifiers (`[A-Z]{2,6}(-[A-Z0-9]{1,10})+` whose suffix has $`\ge 4`$ alphanumerics and $`\ge 1`$ digit, sparing short record labels like `TX-1`) $`\to`$ `[ID_n]`; 7–13 digit international/North American phone formats $`\to`$ `[PHONE_n]`.

3.  **Contextual person names:** Role-labeled names (e.g., `Caller:`, `Patient:`, `Employee:`, `Policyholder:`) and titled names (`Mr.`/`Ms.`/`Dr.`/`Prof.`) $`\to`$ `[PERSON_n]`, with detected name components ($`\ge 3`$ characters) propagated to standalone mentions in the same request.

4.  **Deterministic re-hydration:** Placeholders introduced by the scrubber can be restored via its in-memory inverse map on the cloud output before returning the final response, only if the final step is a cloud step and the request does not ask for redaction. This never occurred for `B3-v3` (0 of 120 items on each pair) and occurred only on non-privacy items under `B3-v4-auto` (Section 3.2).

## Appendix C. Phase 1 Local Compute Accounting

Per 100 test prompts, `B3-v3`’s cloud API savings are **\$0.0932** on Pair 1 and **\$0.1683** on Pair 2. Measured local GPU active step time on Test-100 is **522.4 s** (8.71 min; wall-clock 758.5 s) on Pair 1 and **719.4 s** (11.99 min; wall-clock 1,114.4 s) on Pair 2. Priced at the NVIDIA L4 rate (\$0.69/hr), active local GPU compute alone costs **\$0.1001** on Pair 1 (wall-clock \$0.1454) and **\$0.1379** on Pair 2 (wall-clock \$0.2136). Thus, for `B3-v3`, renting a single-stream dedicated GPU erases the cloud API savings; net total-cost savings arise only when local hardware is already amortized or served at high utilization. Section 8 extends this accounting to the Phase 2 policies.
