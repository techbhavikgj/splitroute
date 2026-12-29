**Plain-English Companion Guide**

# Understanding SplitRoute, step by step

A guide to the exploratory preprint *Is Local LLM Extraction Necessary for Privacy-Conscious Delegation? An Exploratory Study of Accuracy, Cost, Latency and Identifier Leakage* (exploratory preprint, v1, not peer reviewed), written so that someone with no IT or AI background can follow every section, table, chart and limitation.

Companion to the exploratory preprint by Bhavik Lal (ORCID: [https://orcid.org/0009-0001-5735-3662](https://orcid.org/0009-0001-5735-3662)) · December 2026 · All numbers are taken from the paper and its verified results file

## Contents

1. The Big Idea in 60 Seconds
2. Meet the Players (Glossary)
3. How the Test Was Built
4. How to Read the Results & Statistics
5. How to Read the Charts
6. The 4 Big Discoveries
7. The Follow-up Tests: Phase 2
8. Honest Limitations & What Comes Next
9. "If Someone Asks You…" Q&A Cheat Sheet


---

## 1. The Big Idea in 60 Seconds

Many businesses now use powerful AI assistants that live on the internet, run by outside companies. These are called **cloud AI** services. They are very good at hard thinking, but every question costs money, and whatever you type into them leaves your office and sits on someone else's computers.

There is also a smaller kind of AI that you can run on your own computer or your own server. This is called a **local AI**. It costs nothing per question and your private information never leaves the building. But it is noticeably weaker at hard, multi-step problems.

> **Everyday analogy**
>
> Think of a small office. The **local AI** is an in-house junior clerk: always available, free, and trusted with private files, but not great at complicated analysis. The **cloud AI** is an outside senior specialist: excellent at hard problems, but you pay for every job, and anything you send them leaves the office.

**The problem.** Many real requests mix the two needs. For example: "Here is a customer record with names, phone numbers and account numbers. Hide the private details, then work out the totals and explain the trend." Earlier systems make an all-or-nothing choice for the whole request: either send everything (private details included) to the outside specialist, or keep everything with the junior clerk, who may get the hard part wrong.

**What SplitRoute does.** SplitRoute does not choose one helper for the whole request. It *splits the job into steps*:

1. A quick rule check decides whether the request is simple or needs harder work, and whether the user asked for private details to be hidden.
2. Simple requests are answered entirely by the in-house clerk (free, and nothing leaves).
3. Harder requests go first to the in-house clerk, who copies out all the important facts into neat notes. If privacy was requested, the clerk also swaps private details for labels like [PERSON_1] or [PHONE_1].
4. If privacy was requested, a fixed checklist (the "regex gate") double-checks those notes and blacks out anything private the clerk missed.
5. The original request and the clerk's notes go to the outside specialist, who does the hard thinking; when privacy was requested, the checklist checks both first.
6. The answer comes back. The system keeps a private list for putting details back, but B3-v3 never used it in these tests: its checklist only ran when the user asked to hide details, and those answers kept the labels.

> **Everyday analogy**
>
> Before mailing a folder to an outside consultant, a careful clerk blacks out customer names and account numbers with a marker and writes a code like "Customer A" instead. The consultant does the analysis on the coded folder. When that report comes back, the office can use its own private list to put the real names back if the reader needs them. If the request was for a report with hidden details, the labels stay.

| Headline result | What it means |
|---|---|
| **72.0%** | of the 100 exam questions answered correctly by SplitRoute (B3-v3), on **both** model pairs tested |
| **~20%** | lower cloud AI bill than sending everything to the cloud (−20.7% on Pair 1, −20.3% on Pair 2) |
| **100%** | of "structured" private details (IDs, phone numbers, emails, street addresses) stopped from leaving, on both pairs |

> **In one sentence**
>
> SplitRoute keeps easy work and private details in-house, sends the original request and notes, cleaned when privacy is requested, to the expensive outside AI for the hard thinking, and in doing so gets most of the outside AI's accuracy at about 20% lower cost, with far better privacy.


> **Update from the follow-up tests (Phase 2)**
>
> A later round of tests found that the in-house clerk's note-writing step was not needed. Cleaning the *original* request with the checklist plus a small name-spotter and sending it straight to the cloud (**B_fp_v4**) matched it on accuracy and did better on cost, speed and leaks: **75%** and **79%** correct, **27.3%** and **25.8%** cheaper than cloud only, faster, and **0 of 92** private details leaked on both pairs. The notes could even cause leaks: on Pair 2 the local AI sometimes added a "Placeholder Map" that listed the real names next to their labels. See Section 7.

---

## 2. Meet the Players (Glossary in Plain English)

### The basic words used throughout the paper

LLM"Large Language Model": the kind of AI behind tools like ChatGPT. It reads text and writes text. Analogy: a very well-read assistant who answers in writing.

Local model (local AI)A smaller AI (here, models with about 7 to 8 billion internal settings, written "7B–8B") that runs on a machine you control. No fee per question, and data stays inside. Analogy: the in-house junior clerk.

Cloud API (cloud AI)A large, powerful AI run by an outside company, which you reach over the internet and pay for by the amount of text sent and received. Analogy: the outside senior specialist who bills per job.

RoutingDeciding where a request, or a step of a request, should be handled. Analogy: a receptionist deciding which desk a file goes to.

Whole-prompt routingSending the *entire* request to either the local AI or the cloud AI. Older routers work this way. Analogy: handing the whole folder to one person, private pages and all.

Sub-task-level routingSplitRoute's approach: breaking one request into steps and letting different helpers do different steps. Analogy: the clerk prepares the file, the specialist analyses it, the clerk files the result.

PII"Personally Identifiable Information": details that point to a specific person, such as a name, phone number, email, ID number or home address.

RedactionHiding private details, usually by replacing them with a label such as [PERSON_1]. Analogy: blacking out names with a marker.

Regex"Regular expression": a fixed text pattern a computer can search for, such as "text with an @ sign that looks like an email" or "digits grouped like a phone number". It follows rules exactly and never guesses.

Deterministic scrub gateSplitRoute's extra privacy check, built from regex patterns. "Deterministic" means it gives exactly the same result every time for the same text. "Scrub" means clean out private details. "Gate" means it is the last checkpoint before anything leaves for the cloud. It costs nothing extra to run.

Label-freeThe gate does not know in advance which private details are in the test. It only uses general patterns. (Compare with "oracle" below.)

PlaceholderA stand-in label such as [PERSON_1] or [ID_2] that replaces a private detail.

Re-hydrationPutting the real private details back into the answer after it returns, using the private list kept in-house. Analogy: swapping "Customer A" back to the real name once the consultant's report arrives.

Oracle upper boundA test setup that is allowed to peek at the answer key. Here, the B4c comparison was given the exact list of private details in each question, so its perfect privacy score is the best possible result, not something a real system could copy without that list.

NER"Named Entity Recognition": software trained to spot names of people, places and organisations in ordinary sentences. Analogy: a proofreader who can tell that "Anika Verma" is a person but "Harbor Road" is a street.

BaselineA comparison method. Each baseline (B0, B1, and so on) is a different way of handling the same 100 questions, so we can see how SplitRoute compares.

Trust boundaryThe line between "inside, under our control" and "outside, on someone else's computers". Anything crossing it has left the building.

False-positive safety refusalWhen an AI refuses to do a perfectly harmless task because it wrongly thinks the task is unsafe or involves private data. "False positive" means a false alarm.

### The two model pairs tested

To check that the results were not a fluke of one particular AI, the whole test was run twice with different AIs:

| Pair | Local AI (in-house clerk) | Cloud AI (outside specialist) | Runs |
|---|---|---|---|
| Pair 1 | qwen2.5:7b-instruct | openai/gpt-4o | 1,200 (10 baselines) |
| Pair 2 | llama3.1:8b | anthropic/claude-sonnet-5.6 | 840 (7 baselines) |

*Together: 2,040 live runs, with 0 runtime errors. Cloud prices per 1 million pieces of text ("tokens"): gpt-4o $2.50 to read / $10.00 to write; claude-sonnet-5.6 $2.00 to read / $10.00 to write. Total cloud spend for that round was about $9.50; the later Phase 2 follow-up (Section 7) added $3.11.*

### What each baseline does, in one plain sentence

| Baseline | What it does, in plain English |
|---|---|
| **B0** Cloud only | Sends every request, private details included, straight to the outside specialist. Best accuracy, but full price and every private detail leaves. |
| **B1** Local only | Lets the in-house clerk answer everything. Free and fully private, but weakest on hard questions. |
| **B2** Heuristic router | Uses a simple scoring rule to send each whole request either to the clerk or to the specialist, with no cleaning of private details. |
| **B2-LLM** LLM router | Asks the local AI itself to decide whether to answer a whole request or forward it to the cloud, again with no cleaning. |
| **B3** Original hybrid (Pair 1 only) | The first version of SplitRoute: it squeezed notes down to 1,400 characters, which often threw away important numbers and rules. |
| **B3-v2** LLM redact | Improved SplitRoute: the clerk copies out all the facts in full, and hides private details itself when privacy is requested, but there is no checklist afterwards. |
| **B3-v3** SplitRoute + regex gate | SplitRoute with the privacy checklist: same as B3-v2, plus the fixed-pattern checklist that catches private details the clerk missed before anything goes to the cloud. |
| **B4a** Aggressive local (Pair 1 only) | A setting that keeps as much work as possible with the in-house clerk to save money. |
| **B4b** Quality-first (Pair 1 only) | A setting that prefers the outside specialist to get better answers, which means private details often leave. |
| **B4c** 3-step oracle scrub | Forces every request, even simple ones, through three steps (clerk hides details, specialist thinks, clerk restores details), and its privacy safety net was given the answer key of private details. |
| **B3-v4** (Phase 2 follow-up) | Same as B3-v3, plus a small name-spotter (NER) that also checks the clerk's notes for people's names when privacy is requested. |
| **B_fp_v4** (Phase 2 follow-up) | Skips the clerk's notes: cleans the original request with the checklist plus name-spotter (when privacy is requested) and sends it straight to the cloud. Best Phase 2 result. |
| **B3-v4-auto** (Phase 2 follow-up) | Same as B3-v4, but runs the checklist plus name-spotter on everything sent to the cloud, even when privacy was not requested. |


---

## 3. How the Test Was Built (Section 4 of the paper)

### 120 questions across 5 everyday job types

The researchers wrote **120 made-up business questions**, 24 in each of five job types. Everything is fictional: invented names, 555-xxxx phone numbers, example.com / example.org emails, and made-up ID numbers. Each question has an answer that can be checked automatically against fixed rules (for example, the right number within a small tolerance, required words present, or a small program that must pass its tests), so no human or AI has to judge the answers by opinion.

| Job type (paper's name) | What it asks, in plain English | Questions |
|---|---|---|
| Classify & analyze (`classify_analyze`) | Sort items into categories using rules, triage by priority, and find root causes. | 24 |
| Code & format (`code_format`) | Write a small Python program or format data in a required layout; checked by running the program safely and checking the format. | 24 |
| Extract & reason (`extract_reason`) | Pull facts out of tables, quotes or usage logs, then do multi-step arithmetic or apply rules. | 24 |
| Privacy: redact & reason (`privacy_redact_reason`) | Work with records that contain private details; hide those details and then reason about the facts. | 24 |
| Summarize & synthesize (`summarize_synthesize`) | Summarise several short reports and combine them into one conclusion or recommendation. | 24 |

Difficulty is mixed. The paper describes it as 39 easy, 41 medium and 40 hard; counting the benchmark file itself gives **40 easy, 40 medium and 40 hard** (see the note at the end of Section 4).

### Why 20 were practice ("dev") and 100 were the real exam ("test")

Of the 120 questions, **20 were the practice set ("dev", short for development)** and **100 were the real exam ("test", called Test-100)**, with 4 practice and 20 exam questions in each job type.

> **Everyday analogy**
>
> A student uses practice papers to tune their method, then sits a separate final exam that counts. If you tuned and scored on the same questions, the score would look better than it really is. The rule-based router B2 set its cut-off using the 20 practice questions, and all headline results are reported on the 100 exam questions.

### Why the word "locally" was removed from privacy questions

Some early privacy questions contained the word "locally", as in "redact this locally". A router could simply spot that word and keep the question in-house, without understanding anything about privacy. The researchers removed these explicit "locally" hints from the starter privacy questions (PR-01 to PR-08) so that every method had to work out what to do from the actual content.

> **Everyday analogy**
>
> Like removing the answer hints printed in the margin of an exam paper, so the score reflects real understanding, not spotting clues.

### The 92 private details ("sensitive tokens")

A "token" here simply means one private detail. Across all 24 privacy questions there are 112 private details: 20 in the practice set and **92 in the exam set (Test-100)**. The 92 break down as:

| Type of private detail | Count in Test-100 | Example (fictional) | Structured? |
|---|---|---|---|
| Person names | 20 | Anika Verma | No, free text |
| Letter-and-number IDs | 25 | ACC-77410 | Yes |
| Phone numbers | 20 | +1 555-0142 | Yes |
| Email addresses | 20 | anika.v@example.com | Yes |
| Street addresses | 7 | 88 Harbor Road | Yes |
| Total | 92 |  | 72 structured + 20 names |

**"Structured"** private details follow a recognisable pattern (an @ sign, a phone format, a prefix like ACC-), so a fixed checklist can catch them. **Person names** written in ordinary sentences have no such pattern, which is why they are the hardest to catch.

A private detail counts as **leaked** if it appears exactly as written in anything sent to the cloud AI. "Leak items" counts how many of the 20 privacy questions had at least one leak.


---

## 4. How to Read the Results & Statistics (Section 5 of the paper)

### The four score columns

Pass %Out of the 100 exam questions, how many were answered correctly. 72.0% means 72 out of 100. Analogy: the exam mark.

Cost ($)The total cloud AI bill for those 100 questions, in US dollars. Local work costs $0 in cloud fees.

vs. B0How the bill compares with sending everything to the cloud. −20.7% means 20.7% cheaper than B0; +25.5% means 25.5% more expensive than B0.

p50 / p95 wait timeHow long an answer took, in seconds. **p50** is the typical wait: half of the questions were answered faster than this and half slower (the "median"). **p95** is the slow end: 95 out of 100 questions were answered within this time. Analogy: p50 is the usual queue time at a counter; p95 is the wait on a bad day.

Leak itemsHow many of the 20 privacy questions let at least one private detail reach the cloud.

Leak tokensHow many of the 92 private details reached the cloud. This is the main privacy score.

### What "95% Wilson Confidence Interval [62.5, 79.9]" means

A test of 100 questions is a sample. If you wrote a different set of 100 similar questions, the score would move a little. The **confidence interval** is the range where the "true" score most likely sits, given the score we saw.

For SplitRoute B3-v3, 72 out of 100 were correct, and the 95% Wilson interval is **[62.5, 79.9]**. In plain words: *the real ability is most likely somewhere between about 62.5% and 79.9%*. The "Wilson" method is simply a well-established way of calculating that range that behaves well even with small tests or scores near 0% or 100%.

> **Everyday analogy**
>
> Like a poll that says "42%, give or take 3 points". A 100-question exam gives a margin of roughly 8 to 10 points either side. So two methods whose ranges overlap a lot should not be declared different on score alone; that is what the McNemar test below is for.

### What a "paired McNemar p-value" means

Because every method answered the *same* 100 questions, we can compare them question by question. Most questions are answered the same way by both methods (both right or both wrong), and those tell us nothing about which is better. The **McNemar test** looks only at the questions where the two methods *disagreed*:

- **a-only**: questions SplitRoute B3-v3 got right and the other method got wrong.
- **b-only**: questions the other method got right and B3-v3 got wrong.

The **p-value** is the chance of seeing a split that lopsided (or more) if the two methods were actually equally good and the differences were just luck, like coin flips. A common rule of thumb: **below 0.05** (less than a 5% chance) means the difference is unlikely to be luck; **above 0.05** means we cannot be confident there is a real difference.

> **Everyday analogy**
>
> Two cooks make the same 100 dishes and a judge tastes each pair. Dishes both cooked well, or both badly, are set aside. Only the dishes where one succeeded and the other failed are counted. If Cook A won 35 of those and Cook B won 2, that is very unlikely to be chance.

**Paired McNemar tests on Test-100: SplitRoute B3-v3 compared with each other method**

| Comparison | Pair 1 a-only / b-only | Pair 1 p-value | Pair 2 a-only / b-only | Pair 2 p-value | Plain-English reading |
|---|---|---|---|---|---|
| B3-v3 vs B0 (cloud only) | 4 / 19 | 0.0026 | 4 / 14 | 0.0309 | Cloud only is still more accurate, and the gap is real, not luck. |
| B3-v3 vs B1 (local only) | 35 / 2 | <0.0001 | 29 / 1 | <0.0001 | SplitRoute is clearly more accurate than local only. |
| B3-v3 vs B2 (heuristic) | 31 / 2 | <0.0001 | 25 / 5 | 0.0003 | SplitRoute is clearly more accurate than the simple rule router. |
| B3-v3 vs B2-LLM | 3 / 13 | 0.0213 | 5 / 10 | 0.3018 | B2-LLM scored higher on Pair 1 (real gap); on Pair 2 the gap could be luck. But B2-LLM leaks heavily. |
| B3-v3 vs B3-v2 | 5 / 3 | 0.7266 | 0 / 5 | 0.0625 | Adding the privacy checklist did not clearly change accuracy. |
| B3-v3 vs B4c | 13 / 12 | 1.0000 | 23 / 14 | 0.1877 | No clear accuracy difference; SplitRoute is cheaper and faster. |
| B3-v3 vs B3 (original) | 28 / 2 | <0.0001 | not run | The improved version is clearly better than the original. |  |

*"<0.0001" means less than 1 in 10,000. B3, B4a and B4b were only run on Pair 1.*

### Summary table: Pair 1 (qwen2.5:7b-instruct + gpt-4o)

| Method | Pass % | Likely range (95% Wilson) | Cost ($) | vs. B0 | Wait p50 / p95 (s) | Leak items | Leak tokens |
|---|---|---|---|---|---|---|---|
| B0 Cloud only | 87.0% | [79.0, 92.2] | 0.4495 | 0.0% | 2.90 / 5.89 | 20/20 | 92/92 (100.0%) |
| B1 Local only | 39.0% | [30.0, 48.8] | 0.0000 | −100.0% | 6.55 / 25.55 | 0/20 | 0/92 (0.0%) |
| B2 Heuristic | 43.0% | [33.7, 52.8] | 0.0936 | −79.2% | 4.04 / 21.57 | 8/20 | 35/92 (38.0%) |
| B2-LLM router | 82.0% | [73.3, 88.3] | 0.3765 | −16.2% | 4.07 / 8.07 | 18/20 | 82/92 (89.1%) |
| B3 Original hybrid | 46.0% | [36.6, 55.7] | 0.1884 | −58.1% | 6.34 / 15.06 | 10/20 | 17/92 (18.5%) |
| B3-v2 LLM redact | 70.0% | [60.4, 78.1] | 0.3581 | −20.3% | 7.62 / 20.69 | 8/20 | 9/92 (9.8%) |
| B3-v3 + regex gate | 72.0% | [62.5, 79.9] | 0.3563 | −20.7% | 7.13 / 15.86 | 0/20 | 0/92 (0.0%) |
| B4a Aggressive local | 42.0% | [32.8, 51.8] | 0.0640 | −85.8% | 6.71 / 25.62 | 12/20 | 24/92 (26.1%) |
| B4b Quality-first | 73.0% | [63.6, 80.7] | 0.3909 | −13.1% | 3.17 / 17.05 | 20/20 | 92/92 (100.0%) |
| B4c 3-step oracle | 71.0% | [61.5, 79.0] | 0.5642 | +25.5% | 17.34 / 36.76 | 0/20 | 0/92 (0.0%) |

### Summary table: Pair 2 (llama3.1:8b + claude-sonnet-5.6)

| Method | Pass % | Likely range (95% Wilson) | Cost ($) | vs. B0 | Wait p50 / p95 (s) | Leak items | Leak tokens |
|---|---|---|---|---|---|---|---|
| B0 Cloud only | 82.0% | [73.3, 88.3] | 0.8310 | 0.0% | 5.37 / 8.20 | 20/20 | 92/92 (100.0%) |
| B1 Local only | 44.0% | [34.7, 53.8] | 0.0000 | −100.0% | 7.52 / 22.84 | 0/20 | 0/92 (0.0%) |
| B2 Heuristic | 52.0% | [42.3, 61.5] | 0.2002 | −75.9% | 6.95 / 19.32 | 8/20 | 35/92 (38.0%) |
| B2-LLM router | 77.0% | [67.8, 84.2] | 0.6727 | −19.1% | 6.47 / 12.42 | 9/20 | 41/92 (44.6%) |
| B3-v2 LLM redact | 77.0% | [67.8, 84.2] | 0.6569 | −20.9% | 11.11 / 23.44 | 16/20 | 66/92 (71.7%) |
| B3-v3 + regex gate | 72.0% | [62.5, 79.9] | 0.6627 | −20.3% | 11.30 / 21.57 | 13/20 | 13/92 (14.1%) |
| B4c 3-step oracle | 63.0% | [53.2, 71.8] | 0.8798 | +5.9% | 16.62 / 25.90 | 0/20 | 0/92 (0.0%) |

*Highlighted row = SplitRoute B3-v3, the final Phase 1 design (see Section 7 for the Phase 2 follow-up). Leak items and leak tokens are counted over the 20 privacy questions and their 92 private details.*

### Which private details leaked, by type

| Pair | Method | Names (20) | IDs (25) | Phones (20) | Emails (20) | Addresses (7) | Total (92) |
|---|---|---|---|---|---|---|---|
| Pair 1 | B2 | 8 | 9 | 8 | 8 | 2 | 35 (38.0%) |
| Pair 1 | B2-LLM | 18 | 23 | 18 | 18 | 5 | 82 (89.1%) |
| Pair 1 | B3 | 10 | 7 | 0 | 0 | 0 | 17 (18.5%) |
| Pair 1 | B3-v2 | 0 | 8 | 0 | 0 | 1 | 9 (9.8%) |
| Pair 1 | B3-v3 | 0 | 0 | 0 | 0 | 0 | 0 (0.0%) |
| Pair 2 | B2 | 8 | 9 | 8 | 8 | 2 | 35 (38.0%) |
| Pair 2 | B2-LLM | 9 | 11 | 9 | 9 | 3 | 41 (44.6%) |
| Pair 2 | B3-v2 | 13 | 21 | 14 | 14 | 4 | 66 (71.7%) |
| Pair 2 | B3-v3 | 13 | 0 | 0 | 0 | 0 | 13 (14.1%) |


---

## 5. How to Read the Charts

### Chart A: How SplitRoute works (Figure 1 in the paper) (architecture)

![The two privacy paths: extraction path and matched full-prompt path](../figures/fig6_two_architectures.png)

*Figure 1 in the paper: (A) the extraction path (B3-v3, B3-v4) and (B) the matched full-prompt path (B_fp_v4), with what each one sends to the cloud.*

> **What to look at first**The figure has two panels. Panel A is the extraction path, where the local AI writes notes (B3-v3 and B3-v4). The very first version was B3. Panel B is the Phase 2 design, which skips the notes. The green area is the "local trust boundary". In these experiments the local AI ran on a rented graphics-card server, which counts as a trusted remote machine, not your own device. The red dashed box on the right is the outside cloud AI, which charges per use. Follow the arrows from "User Request".
>
> **What it shows**The rule checker ("Classifier v2") sends simple requests straight down to a local answer (36% of the exam, $0 cost, 0% leak). Harder ("mixed") requests go to local fact extraction, then the regex gate if privacy was asked for, then the cloud, and the answer returns. In panel B the cleaned original request and records go straight to the cloud.

> **Walking through the boxes, left to right**
>
> 1. **User Request:** the question plus any attached records, which may contain raw private details.
> 2. **Classifier v2:** a quick rule check, with no AI call and no cost. It labels the request light, mixed or heavy, and notes whether privacy was requested.
> 3. **Light** requests go down to **Local Direct Answer**: one local step, $0 cost, 0% leak. This was 36% of the exam.
> 4. **Mixed** requests go to **Local Extract**: the local AI copies out all the facts, and hides private details only if privacy was requested.
> 5. **Regex Gate (B3-v3):** the fixed checklist that catches IDs, phones, emails, addresses and labelled names the local AI missed. It does not know the answer key.
> 6. **Cloud Reason:** the outside AI does the hard thinking on the original request plus the notes, both scrubbed when privacy was requested. Some private details still got through on Pair 2 (Section 6).
> 7. **Local Re-hydrate & Final Output:** the answer comes back. This is designed to put details back only when the request did not ask for hidden details. In the recorded tests, B3-v3, B3-v4 and B_fp_v4 never did this. Only B3-v4-auto ran this step, on 7 non-privacy exam questions per pair, and it changed the final answer on 4 of them (Pair 1) and 5 of them (Pair 2). Privacy questions asked for hidden details, so their answers kept the labels.
>
> **Panel B (B_fp_v4):** harder requests skip the local note-writing step. The same checklist plus name-spotter cleans the original request and records, and the cleaned text goes straight to the cloud. **Other approaches:** B0/B1 send the whole request to one place. B2/B2-LLM also send whole requests and cannot clean them, so they leaked 38–89% of private details. B3-v3 splits the work and adds the checklist. B4c always runs three steps and used the answer key for its scrub.

### Chart B: Accuracy vs. cost vs. privacy (Figure 2 in the paper) (Pareto chart)

![Cost-quality-privacy Pareto frontier](../figures/fig1_pareto.png)

*Each dot is one method. Left panel = Pair 1, right panel = Pair 2.*

> **What to look at first**Up = more correct answers. Left = cheaper. Colour = privacy: green means no leaks, red means many leaks. The star is SplitRoute B3-v3; the diamond is B4c. The dashed line marks the cloud-only cost (100%). The grey vertical bars show each score's likely range.
>
> **What it proves**In both panels the star sits high up (72%), clearly left of the dashed line (about 20% cheaper than cloud only), and is green on Pair 1 and light orange on Pair 2 (14.1% leak, names only). The diamond (B4c) sits on or to the right of the dashed line, meaning it costs as much as or more than cloud only. "Pareto frontier" just means the methods where you cannot improve one thing without giving up another.

> **Reading the dots, one method at a time**
>
> - **B0 (cloud only)**, top right: highest accuracy, but on the 100% cost line and dark red (100% leak).
> - **B1 (local only)**, far left: $0 cloud cost and green (0% leak), but low on the chart (39% and 44%).
> - **B2 (heuristic)**: cheap, but low accuracy and it leaks 38%.
> - **B2-LLM**: high accuracy, but orange to red, meaning heavy leaks (89.1% on Pair 1, 44.6% on Pair 2).
> - **B3-v3 (star)**: high on the chart (72%), left of the cost line (about 80% of cloud-only cost), and green on Pair 1 / light orange on Pair 2.
> - **B4c (diamond)**: green, but on or past the cost line (125.5% of B0 cost on Pair 1, 105.9% on Pair 2), and lower than the star on Pair 2 (63%).
>
> The best place on this chart is **top-left and green**: accurate, cheap and private. No method reaches the very top-left, but the star is the one that comes closest while staying green or nearly green.

### Chart C: Private details that leaked (Figure 3 in the paper) (PII leakage)

![Cross-model PII leakage breakdown](../figures/fig2_pii_leakage.png)

*(a) Share of the 92 private details leaked, by method. (b) Before and after the regex gate, split by type of detail.*

> **What to look at first**In (a), blue bars are Pair 1 and orange bars are Pair 2. Look at the B3-v2 pair: 9.8% blue vs. 71.7% orange. Then look at B3-v3: 0% and 14.1%. In (b), each stacked bar is split by type of private detail.
>
> **What it proves**Trusting a small local AI alone to hide private details is unreliable, and how unreliable depends on which local AI you use. Adding the checklist removes every structured detail on both pairs: in (b), the Pair 2 B3-v3 bar is entirely red, meaning the 13 remaining leaks are all person names.

> **Reading the bars, step by step**
>
> - **Panel (a), B0:** both bars reach 100%. Sending everything to the cloud sends every private detail.
> - **Panel (a), B2-LLM:** 89.1% on Pair 1 and 44.6% on Pair 2. Letting an AI choose where the whole request goes does not protect privacy.
> - **Panel (a), B3-v2:** 9.8% on Pair 1 but 71.7% on Pair 2. The same design leaks very differently depending on the local AI.
> - **Panel (a), B3-v3:** 0% on Pair 1 and 14.1% on Pair 2 after the checklist is added.
> - **Panel (b), Pair 1:** B3-v2 leaked 9 details (8 IDs and 1 address). B3-v3 leaked 0 of 92.
> - **Panel (b), Pair 2:** B3-v2 leaked 66 details of every type (13 names, 21 IDs, 14 phones, 14 emails, 4 addresses). B3-v3 leaked 13, and the bar is entirely the red "person name" colour.
>
> The lesson: the checklist reliably removes private details that follow a pattern. Names written in ordinary sentences need a different tool, a name-spotter (see Section 7).

### Chart D: Scores by job type (Figure 4 in the paper) (category heatmap)

![Per-category pass rate heatmaps](../figures/fig3_category_heatmap.png)

*Pass rate for each method (rows) in each job type (columns), 20 exam questions per job type. Darker blue = higher score.*

> **What to look at first**Find the row outlined in orange: SplitRoute B3-v3. Read across it, then compare with the top row (B0, cloud only) and the B1 row (local only). On the right panel, find the dashed red cell.
>
> **What it proves**B3-v3 scores 80% (Pair 1) and 90% (Pair 2) on Extract & Reason, close to cloud only (90% and 95%), while local only scores just 10% and 20%. Its weakest column is Code & Format (50% and 55%), because 19 of the 20 code questions were treated as simple and kept local. The dashed red cell shows B4c collapsing to 20% on Extract & Reason in Pair 2.

**SplitRoute B3-v3 scores by job type (Test-100, 20 questions each)**

| Job type | Pair 1 B3-v3 | Pair 1 B0 | Pair 1 B1 | Pair 2 B3-v3 | Pair 2 B0 | Pair 2 B1 |
|---|---|---|---|---|---|---|
| Classify & analyze | 65% | 100% | 45% | 75% | 75% | 65% |
| Code & format | 50% | 70% | 45% | 55% | 80% | 55% |
| Extract & reason | 80% | 90% | 10% | 90% | 95% | 20% |
| Privacy: redact & reason | 80% | 100% | 50% | 75% | 85% | 40% |
| Summarize & synthesize | 85% | 75% | 45% | 65% | 75% | 40% |
| Overall (100 questions) | 72% | 87% | 39% | 72% | 82% | 44% |

On the exam, the rule checker sent **36 of 100** questions to be answered locally and **64 of 100** through the split local-then-cloud path. Of the 20 privacy questions, 4 stayed local and 16 went through the split path with the privacy checklist switched on.


---

## 6. The 4 Big Discoveries & Why Failures Happened (Section 6 of the paper)

> **Discovery 1 · Steady savings with solid accuracy, on both pairs**
>
> SplitRoute B3-v3 answered **72.0%** of the exam correctly on both model pairs, at **20.7% lower** cloud cost than cloud only on Pair 1 and **20.3% lower** on Pair 2. That is 33 points better than local only on Pair 1 (39.0%) and 28 points better on Pair 2 (44.0%), and clearly better than the simple rule router B2 (p < 0.0001 and p = 0.0003). Cloud only is still more accurate (87.0% and 82.0%), so SplitRoute trades some accuracy for lower cost and much better privacy. Because two completely different pairs of AIs gave the same 72.0% and almost the same saving, the result looks like a property of the design, not of one lucky model.

> **Discovery 2 · A small local AI alone cannot be trusted to hide private data**
>
> B3-v2 asks the local AI to hide private details, with no checklist afterwards. On Pair 1 the local AI (qwen2.5:7b) did fairly well but still leaked **9.8% (9/92)**: 8 IDs and 1 street address, no names. On Pair 2 the local AI (llama3.1:8b) leaked **71.7% (66/92)**: 13 names, 21 IDs, 14 phones, 14 emails and 4 addresses. Same design, very different result. Analogy: asking a junior clerk to black out private details by judgement. One clerk is careful, another misses most of them, and you cannot tell which you have until something leaks.

> **Discovery 3 · A simple fixed checklist caught 100% of structured private details**
>
> B3-v3 adds a checklist of fixed patterns after the local AI. On both pairs it stopped **every** structured private detail: **0/25 IDs, 0/20 phones, 0/20 emails, 0/7 street addresses**. Total leakage fell to **0.0% (0/92)** on Pair 1 and **14.1% (13/92)** on Pair 2, and all 13 remaining leaks (17 of 17 across all 120 questions) were person names written in ordinary sentences without a label like "Patient:" or a title like "Dr.". The checklist did not clearly hurt accuracy (B3-v3 vs B3-v2: p = 0.7266 on Pair 1, p = 0.0625 on Pair 2). Analogy: a second clerk who checks every outgoing folder against a fixed list, "does anything look like a phone number, an email, an ID, an address?", and never gets tired or careless.

> **Discovery 4 · Why the "always three steps" method (B4c) broke, and why its 0% leak is not a fair win**
>
> **It broke on Pair 2.** B4c tells the local AI to hide personal data on *every* request, even harmless ones. On Pair 2, llama3.1:8b wrongly refused **15 of the 20** Extract & Reason exam questions (51 of 120 across all questions), with replies like "I cannot provide information that could be used to access personal data", even though the tables were ordinary things like fleet trip sheets and freight quotes. The cloud AI then received only the refusal and could not calculate anything, so B4c scored **20.0%** on that job type and **63.0%** overall. SplitRoute avoids this because it only asks for redaction when the user actually asked for privacy, and scored 90.0% on the same questions.
>
> **It costs more and is slower.** B4c cost **25.5% more** than cloud only on Pair 1 and **5.9% more** on Pair 2, and its typical wait was 17.34 s and 16.62 s, against 7.13 s and 11.30 s for B3-v3.
>
> **Its 0% leak had an unfair advantage.** B4c's safety net was given the exact list of private details in each question (the "oracle", or answer key). Even with that help, the local AI had missed so much that this safety net had to catch **60** missed details across 13 of 20 privacy questions on Pair 1, and **6** details across 3 of 20 on Pair 2. SplitRoute's checklist had no answer key; it used only general patterns. Analogy: a proofreader handed the list of every mistake in advance will find them all, but that does not show how a proofreader would do without the list.

> **Also worth knowing · Whole-request routers are not a privacy shield**
>
> B2-LLM scored well (82.0% on Pair 1, 77.0% on Pair 2) but sent 18 of 20 privacy questions to the cloud on Pair 1 and 9 of 20 on Pair 2, leaking **89.1%** and **44.6%** of private details. If a request must go to the cloud as a whole, its private details go with it.


---

## 7. The Follow-up Tests: Phase 2 (Section 7 of the paper)

After the first round of results (called **Phase 1** in the paper), three open questions remained. A second round of tests, **Phase 2**, answered them using the same 100 exam questions and the same two pairs of AI models. It added 600 new live runs, and none of them failed.

### The three questions Phase 2 asked

1. **Can a "name-spotter" catch the names the checklist missed?** The fixed checklist (regex) is good at things with a pattern, like phone numbers, but weak at people's names. So a small, free name-spotting program (called **NER**, short for Named Entity Recognition; here the spaCy `en_core_web_md` model) was added after the checklist. The name-spotter was picked using only the 20 practice questions, where it found 4 of 4 names, while a smaller version found only 2 of 4, and it raised fewer false alarms (1 of 16 non-private practice questions instead of 4 of 16). It takes only a few hundredths of a second.
2. **Is the in-house clerk's note-writing step actually needed?** In SplitRoute, the local AI first writes up the facts, and the cleaned notes go to the cloud. Maybe it would be just as good to skip the clerk, clean the original request with the same checklist plus name-spotter, and send that straight to the cloud.
3. **Should the privacy check run on every request, not only when privacy is asked for?** Running it always might catch private details that someone pasted without asking for them to be hidden, but it might also black out harmless things.

### The three new methods, in plain English

| Method | What it does, in plain English |
|---|---|
| **B3-v4** | SplitRoute as before (the clerk writes notes), but when privacy is requested the outgoing notes are cleaned by *both* the fixed checklist and the name-spotter. |
| **B_fp_v4** | **No note-writing.** Easy questions still stay with the local AI. Harder questions skip the clerk: the original request is cleaned by the same checklist plus name-spotter (when privacy is requested) and sent straight to the cloud. "fp" stands for "full prompt". |
| **B3-v4-auto** | Same as B3-v4, but the checklist plus name-spotter checks *everything* going to the cloud, even when nobody asked for privacy. |

All three send exactly the same 36 of 100 questions to the local AI and the same 64 to the cloud, so the comparison is fair. One caution: Phase 2 ran the local AI on a faster rented graphics card (an RTX 4090) than Phase 1 (an L4). So waiting times should only be compared *between the Phase 2 methods*, not against Phase 1 waiting times. Scores, costs and leaks are not affected by this. Phase 2 cost $3.11 in cloud fees ($1.04 on Pair 1 and $2.08 on Pair 2).

### What Phase 2 found

**Phase 2 results on the 100 exam questions, Pair 1 (qwen2.5:7b-instruct + gpt-4o); Phase 1 methods shown for comparison**

| Method | Correct | Likely range | Cost ($) | vs. cloud only | Typical wait (s) | Private details leaked | Privacy questions passed with no leak |
|---|---|---|---|---|---|---|---|
| B0 Cloud only (Phase 1) | 87% | [79.0, 92.2] | 0.4495 | 0.0% | 2.90* | 92/92 | 0/20 |
| B3-v3 SplitRoute + checklist (Phase 1) | 72% | [62.5, 79.9] | 0.3563 | −20.7% | 7.13* | 0/92 | 16/20 |
| B3-v4 notes + checklist + name-spotter | 71% | [61.5, 79.0] | 0.3555 | −20.9% | 4.73 | 0/92 | 16/20 |
| B_fp_v4 cleaned original, no notes | 75% | [65.7, 82.5] | 0.3268 | −27.3% | 2.99 | 0/92 | 17/20 |
| B3-v4-auto always-on check | 71% | [61.5, 79.0] | 0.3564 | −20.7% | 4.80 | 0/92 | 15/20 |

**Phase 2 results on the 100 exam questions, Pair 2 (llama3.1:8b + claude-sonnet-5.6); Phase 1 methods shown for comparison**

| Method | Correct | Likely range | Cost ($) | vs. cloud only | Typical wait (s) | Private details leaked | Privacy questions passed with no leak |
|---|---|---|---|---|---|---|---|
| B0 Cloud only (Phase 1) | 82% | [73.3, 88.3] | 0.8310 | 0.0% | 5.37* | 92/92 | 0/20 |
| B3-v3 SplitRoute + checklist (Phase 1) | 72% | [62.5, 79.9] | 0.6627 | −20.3% | 11.30* | 13/92 | 5/20 |
| B3-v4 notes + checklist + name-spotter | 78% | [68.9, 85.0] | 0.7287 | −12.3% | 7.41 | 5/92 | 12/20 |
| B_fp_v4 cleaned original, no notes | 79% | [70.0, 85.8] | 0.6170 | −25.8% | 4.05 | 0/92 | 18/20 |
| B3-v4-auto always-on check | 76% | [66.8, 83.3] | 0.7303 | −12.1% | 7.29 | 5/92 | 12/20 |

** Phase 1 waiting times were measured on a different graphics card, so do not compare them with the Phase 2 waiting times. "Privacy questions passed with no leak" counts the 20 privacy questions that were both answered correctly and sent no private detail to the cloud.*

![Phase 2 ablations chart](../figures/fig5_phase2_ablations.png)

*Figure 5 in the paper. Top row: how many of the 100 exam questions each method got right (the thin lines show the likely range). Bottom row: how much cheaper or more expensive than cloud only. Bar colour shows leaks: green means none, red means all. The shaded band marks the three Phase 2 methods.*

> **Finding 1 · Skipping the clerk's notes matched or beat the note-writing versions**
>
> The method that cleaned the original request and sent it straight to the cloud (**B_fp_v4**) matched or beat the note-writing versions on **every** measure, on both pairs. It got **75%** right on Pair 1 and **79%** on Pair 2, compared with 71% and 78% for B3-v4. It was cheaper: **27.3%** and **25.8%** less than cloud only, compared with 20.9% and 12.3% for B3-v4. It was faster: typical waits of 2.99 s and 4.05 s, about 37% and 45% shorter than B3-v4. And it let **0 of 92** private details through on both pairs, with 17 of 20 and 18 of 20 privacy questions answered correctly without a leak. **Be careful with the accuracy part:** the gaps of 4 and 1 points are small for a 100-question exam. A question-by-question check (the McNemar test) gives p = 0.39 on Pair 1 and p = 1.00 on Pair 2, so the accuracy difference could easily be luck. The fair statement is that B_fp_v4 *matched or beat* the note-writing version, while being cheaper, faster and at least as private. *Why cheaper?* When the clerk writes notes, the cloud AI is sent the original question *plus* the notes, so it reads more text. Sending the cleaned original alone means less text to pay for.

> **Finding 2 · The clerk's notes sometimes gave the secret away**
>
> Adding the name-spotter to the notes (B3-v4) kept Pair 1 at zero leaks, but on Pair 2 it cut leaks only from 13 to **5** of 92, not to zero. The reason is surprising. On **10 of the 20** Pair 2 privacy questions, the local AI (llama3.1:8b) hid the private details in its notes, and then added a **"Placeholder Map"** that listed what each label stood for, for example `[PERSON_1] = Anika Verma`. Because the notes are sent to the cloud, this list put the real names back in. (On one question the local AI even wrote that the map "should not be included in the final notes", but included it anyway.) *Analogy:* a clerk blacks out the names on a form, then helpfully staples a key to the back saying "Customer A = Anika Verma", and mails both. The checklist still caught the ID numbers, phones, emails and addresses in these maps. The name-spotter caught the mapped names on 5 of the 10 questions, but not on the other 5 (PR-03, PR-05, PR-06, PR-07, PR-15): Anika Verma, Farah Siddiqui, Nikhil Bansal, Sana Qureshi and Tomasz Zielinski reached the cloud. A closer look at the logs showed that the name-spotter did recognise all five names. But in the list layout of the notes, it grabbed the line break and the next bullet point (• or *) together with the name, and a safety check that only accepts tidy names then threw the whole match away, so the name was left in. On two of those questions it instead blacked out harmless words, "Jun" (a month) and "Landlord". The other local AI, qwen2.5:7b on Pair 1, never wrote such a map (0 of 20). B_fp_v4 never sends the clerk's notes, so it cannot leak through a placeholder map. It uses the same check on names, however, and could miss names in source records laid out as a similar list.

> **Finding 3 · Checking everything caused false alarms, with little change in accuracy**
>
> The always-on check (B3-v4-auto) changed **8 of 80** non-private requests on Pair 1 and **9 of 80** on Pair 2. It blacked out ordinary business numbers such as invoice and order codes (`INV-8821`, `PO-4410`, `GR-8812`) and a phone-like number (`409-8821`), and ordinary words that the name-spotter mistook for people, such as "Forklift", "Barcode", "Celsius" and "UrbanFit". Accuracy barely moved: the same 71% on Pair 1, and 76% instead of 78% on Pair 2. So the main drawback is messing with legitimate business details, which the "only when asked" switch avoids. The test cannot show the benefit of always-on checking, because every privacy question in it explicitly asks for privacy.

> **What Phase 2 means**
>
> On this test, the cleaning step did the privacy work, and the local AI's note-writing step was not needed for accuracy, cost, speed or privacy. In fact, on the weaker local AI, the notes created a new way for names to leak. This is a result on 100 made-up English questions and two pairs of AI models. Comparing against another published privacy system (PAPILLON) and testing on a fresh, larger set of records are still to be done.


---

## 8. Honest Limitations & What Comes Next (Section 9 of the paper)

- **Person names on weaker local AIs (tested in Phase 2).** On Pair 2, 13 person names still leaked with the checklist alone. Adding the name-spotter to the clerk's notes (B3-v4) cut this to 5, but not to zero, because the local AI wrote "Placeholder Maps" that put real names back into its notes. Cleaning the original request instead (B_fp_v4) leaked 0 of 92 on both pairs. Automatically removing such maps from the notes has not been tested. Another change planned for v2 would cut the name-spotter's matches at line breaks and remove list bullets before checking them. This change was not applied to any result reported in this paper.
- **Privacy only when asked.** SplitRoute switches on hiding only when the request asks for privacy or anonymisation. This stops it from changing ordinary business numbers (invoice, order or product codes) in non-private work. But if someone pastes private details without asking for them to be hidden, they would not be protected. Phase 2 tested an always-on check (B3-v4-auto): it changed 8 of 80 (Pair 1) and 9 of 80 (Pair 2) non-private requests by blacking out harmless business codes and words, with little change in accuracy. Whether it helps when private details appear without a privacy request is still unknown, because this test has no such questions.
- **Code questions.** 19 of the 20 code questions were treated as simple and kept on the local AI, which is why Code & Format scored only 50%–55%. A rule that spots harder coding tasks and sends them through the split path could close much of that gap.
- **Slower answers.** Because the work happens in sequence (local first, then cloud), the typical wait rose from 2.90–5.37 s for cloud only to 7.13–11.30 s for SplitRoute. That is fine for document analysis and background work, but less ideal for instant chat.
- **Still to do.** Comparing B_fp_v4 directly with other published privacy systems (such as PAPILLON and Microsoft Presidio), and repeating the tests on a fresh, larger set of records, are planned for a separate v2 study.
- **Size and scope of the test, and why the results are called exploratory.** The study ran 2,640 policy/question executions (2,040 in Phase 1 + 600 in Phase 2, not counting the 40-question pilot): 2,300 on 100 distinct exam questions, only 20 of which contain labelled private details, and 340 on 20 practice questions in Phase 1. Running the same question under several methods does not create new independent examples. With 0 leaks seen on 16 cloud-sent privacy questions, the true leak rate could still be as high as about 19%. The paper therefore calls every result exploratory, and says "no observed verbatim leak of the labelled private details on this test set", not "anonymous" or "safe". The test uses 120 made-up English questions, 100 of them in the exam. That is enough to show clear differences, but the likely range around 72% is still about [62.5, 79.9]. Real business documents in other languages or formats were not tested.
- **Cost figures are small and specific.** The bills ($0.3563 on Pair 1 and $0.6627 on Pair 2 for 100 questions) reflect the prices of these particular cloud AIs at the time. The percentage saving is the more meaningful figure.


---

## 9. "If Someone Asks You…" Quick Q&A Cheat Sheet

> 1. In one sentence, what is SplitRoute?
>
> It splits an AI request into steps: a small AI in-house handles easy work and prepares and cleans the facts, a fixed checklist removes private details, and only the cleaned notes go to a powerful outside AI for the hard thinking, so you get most of the outside AI's accuracy at lower cost and with far better privacy.

> 2. Why not just send everything to the cloud AI?
>
> That gives the best accuracy, 87% and 82% on the two pairs, but it costs the most and every private detail leaves your control: 92 out of 92 private details were sent to the cloud. SplitRoute gives up some accuracy, landing at 72% on both pairs, but cuts the cloud bill by about 20% and stops all structured private details from leaving.

> 3. Why not just keep everything on the local AI?
>
> It is free and fully private, but it only got 39% and 44% right, and on multi-step extraction and reasoning it managed just 10% and 20%. SplitRoute uses the local AI where it is good, on simple tasks and on preparing and cleaning facts, and brings in the cloud AI for the hard reasoning.

> 4. Is 72% really better, or could it be luck?
>
> Against local only and the simple rule router, the difference is far too large to be luck: the p-values are below 0.0001, except 0.0003 against the rule router on Pair 2. Cloud only is still genuinely more accurate, with p = 0.0026 and p = 0.0309. The 72% itself comes with a likely range of about 62.5% to 79.9%, because the exam had 100 questions. And the same 72% on two different model pairs makes the result more believable.

> 5. Is the privacy problem fully solved?
>
> Not fully, and the paper says so. The checklist stopped 100% of structured private details, meaning IDs, phones, emails and street addresses, on both pairs. But on the weaker local AI, 13 person names written in ordinary sentences still leaked, which is 14.1%. In the Phase 2 follow-up, adding a small local name-spotter to the clerk's notes cut that to 5, but the local AI's own "Placeholder Maps" put some names back. Cleaning the original request and sending it straight to the cloud (B_fp_v4) leaked 0 of 92 on both pairs. Privacy protection in the note-writing versions switches on only when the user asks for it.

> 6. B4c also leaked 0%. Why isn't that the winner?
>
> For three reasons. Its privacy safety net was given the answer key of private details, while SplitRoute's checklist was not. It cost more than sending everything to the cloud, by 25.5% on Pair 1 and 5.9% on Pair 2, and took about 17 seconds per answer. And on Pair 2 it fell to 63% overall, because the local AI wrongly refused 15 of 20 harmless extraction questions when it was told to hide personal data every time.

> 7. What did the Phase 2 follow-up tests change?
>
> They showed that the clerk's note-writing step was not needed on this test. Cleaning the original request with the checklist plus a name-spotter and sending it straight to the cloud (B_fp_v4) matched or beat the note-writing versions on accuracy (75% and 79%), cost (27.3% and 25.8% cheaper than cloud only), speed, and leaks (0 of 92 on both pairs). The accuracy gaps are small enough to be luck, but the cost, speed and privacy advantages pointed the same way on both pairs. Always-on checking blacked out some harmless business details.

> **A 20-second summary you can say out loud**
>
> "I built and tested a way to share AI work between a small private AI and a big cloud AI. In the first round, easy questions stayed in-house, the small AI wrote up the facts, and a simple rule-based check removed private details before the notes went to the cloud: 72% right, about 20% cheaper than cloud only, and no IDs, phone numbers, emails or addresses leaked, though some names leaked on the weaker local model. In the follow-up round, cleaning the original request and sending it straight to the cloud, without the small AI writing notes, matched it on accuracy and did better on cost, speed and leaks: 75% and 79% right, about 26–27% cheaper, faster, and zero leaks on both pairs. The notes even caused leaks on the weaker local model, which sometimes listed the real names next to their labels."
