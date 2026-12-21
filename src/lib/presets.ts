export interface PresetWorkload {
  id: string;
  title: string;
  blurb: string;
  prompt: string;
  context: string;
}

const CONTRACT = `MASTER SERVICES AGREEMENT (excerpt)

This Master Services Agreement ("Agreement") is entered into as of 3 March 2026 (the "Effective Date") by and between Northline Analytics LLC, a Delaware limited liability company ("Provider"), and Harbor & Pine Retail Group, Inc., a Washington corporation ("Customer").

1. Services. Provider will supply the hosted demand-forecasting service described in each Order Form. Provider may use subprocessors listed at northline.example/subprocessors and will give Customer 30 days' notice before adding a subprocessor that processes Customer Personal Data.

2. Fees. Customer will pay the fees in each Order Form within 30 days of invoice. Late amounts accrue interest at 1.0% per month or the maximum rate permitted by law, whichever is lower. Fees are exclusive of taxes. Provider may increase renewal fees by up to 7% with 60 days' written notice.

3. Customer Data. Customer retains all rights in Customer Data. Provider may process Customer Data only to provide the Services, prevent abuse, and comply with law. Provider will not sell Customer Data or use it to train foundation models made available to other customers.

4. Security. Provider will maintain an information security program aligned to SOC 2 Type II and will notify Customer of a confirmed Security Incident affecting Customer Data without undue delay and in any event within 72 hours of confirmation.

5. Confidentiality. Each party will protect the other's Confidential Information using at least reasonable care and will use it only to perform this Agreement. Confidentiality obligations survive for three years after termination, and indefinitely for trade secrets.

6. Intellectual Property. Provider retains all rights in the Services, software, and documentation. Customer receives a non-exclusive, non-transferable right to use the Services during the Term. Customer owns feedback and grants Provider a perpetual license to use feedback without restriction.

7. Warranties. Provider warrants that the Services will perform materially in accordance with the documentation. EXCEPT FOR THIS WARRANTY, THE SERVICES ARE PROVIDED "AS IS." Customer warrants that it has the rights needed to supply Customer Data.

8. Indemnity. Provider will defend Customer against third-party claims that the Services infringe a U.S. patent, copyright, or trademark, and will pay damages finally awarded, provided Customer gives prompt notice and reasonable cooperation. Provider has no obligation for claims arising from Customer Data, Customer modifications, or combination with items not supplied by Provider.

9. Limitation of Liability. EXCEPT FOR A PARTY'S INDEMNITY OBLIGATIONS, BREACH OF CONFIDENTIALITY, OR CUSTOMER'S PAYMENT OBLIGATIONS, NEITHER PARTY'S AGGREGATE LIABILITY WILL EXCEED THE FEES PAID OR PAYABLE BY CUSTOMER IN THE 12 MONTHS BEFORE THE CLAIM. NEITHER PARTY IS LIABLE FOR INDIRECT, INCIDENTAL, SPECIAL, OR CONSEQUENTIAL DAMAGES, OR LOST PROFITS, EVEN IF ADVISED OF THE POSSIBILITY.

10. Term and Termination. This Agreement starts on the Effective Date and continues until all Order Forms expire. Either party may terminate for material breach if the breach remains uncured 30 days after written notice. Customer may terminate an Order Form for convenience with 30 days' notice and payment of fees accrued through the termination date. Upon termination, Provider will make Customer Data available for export for 30 days and then delete it, except for backup copies retained up to 90 days.

11. Data Protection. The parties will execute Provider's Data Processing Addendum. Provider will process Personal Data only on documented instructions and will assist with data-subject requests at Customer's reasonable expense.

12. Governing Law. This Agreement is governed by the laws of the State of Washington, excluding conflict-of-law rules. The state and federal courts in King County, Washington have exclusive jurisdiction.

13. Order of Precedence. An Order Form controls over this Agreement only for the commercial terms of that order. A signed amendment controls over both.

Schedule A — Service Levels. Monthly uptime target is 99.5%, excluding scheduled maintenance announced 48 hours in advance. If monthly uptime falls below 99.5%, Customer may request a service credit of 10% of that month's fees; below 99.0%, 25%. Credits are Customer's sole remedy for downtime and must be requested within 30 days.

Schedule B — Support. Standard support is available 8am–6pm Pacific, Monday through Friday, with a next-business-day response for Severity 2 issues. Severity 1 production outages receive a 1-hour response during support hours. After-hours Severity 1 coverage requires the Premium Support Order Form.

Schedule C — Implementation. Provider will assign an implementation lead for the first Order Form. Customer will provide a project contact, sample catalog data, and access to the staging storefront within ten business days of kickoff. Acceptance occurs when the forecast export matches the agreed sample within the tolerance in the Order Form, or five business days after delivery if Customer does not give a written rejection that lists material defects.

Schedule D — Audit. Customer may audit Provider's relevant controls once per year on 30 days' notice, during business hours, and subject to confidentiality. Customer will use an independent auditor that is not a Provider competitor. Provider may satisfy a security questionnaire with its current SOC 2 report.

14. Publicity. Neither party will use the other's name or logo in marketing without prior written consent, except that Provider may include Customer's name in a customer list.

15. Assignment. Neither party may assign this Agreement without consent, except to a successor in connection with a merger or sale of substantially all assets, provided the assignee is not a direct competitor of the other party and assumes the assignor's obligations in writing.

16. Export and sanctions. Each party will comply with applicable export and sanctions laws. Customer will not permit users in embargoed jurisdictions to access the Services.

17. Force majeure. Neither party is liable for delay caused by events beyond its reasonable control, excluding payment obligations, if it gives prompt notice and uses reasonable efforts to mitigate.

18. Notices. Legal notices must be in writing and delivered by courier or certified mail to the addresses on the Order Form, with a copy by email. Notice is effective on receipt.

19. Entire agreement. This Agreement, including its schedules, Order Forms, and the Data Processing Addendum, is the entire agreement on its subject and supersedes prior proposals. A failure to enforce a provision is not a waiver. If a provision is unenforceable, the remainder stays in effect.

20. Counterparts. This Agreement may be signed in counterparts, including electronic signatures, each of which is deemed an original.

Operational notes supplied with the draft: Customer processes about 1.8 million orders a month across 420 stores. Forecast errors above 8% have caused stockouts in two holiday periods. Customer wants the right to terminate a single Order Form if monthly uptime misses 99.5% for two consecutive months, not only service credits. Customer also wants subprocessors that store Customer Data in the United States unless Customer approves another region. Provider's current draft is silent on data residency, audit frequency beyond once a year, and a termination right for repeated SLA misses.`;

const LOGS = `2026-12-18T02:11:04Z checkout-api level=info msg="request accepted" route=/v2/checkout request_id=req_91aa latency_ms=42
2026-12-18T02:11:04Z payments level=info msg="authorize start" request_id=req_91aa provider=stripe amount_cents=12840
2026-12-18T02:11:05Z payments level=error msg="authorize timeout" request_id=req_91aa provider=stripe timeout_ms=800
2026-12-18T02:11:05Z checkout-api level=warn msg="payment retry scheduled" request_id=req_91aa attempt=2
2026-12-18T02:11:06Z payments level=error msg="authorize timeout" request_id=req_91aa provider=stripe timeout_ms=800
2026-12-18T02:11:06Z checkout-api level=error msg="checkout failed" request_id=req_91aa reason=payment_timeout
2026-12-18T02:11:08Z checkout-api level=info msg="request accepted" route=/v2/checkout request_id=req_91ab latency_ms=39
2026-12-18T02:11:09Z payments level=info msg="authorize ok" request_id=req_91ab provider=stripe auth_id=ch_2201
2026-12-18T02:11:09Z inventory level=warn msg="reservation slow" sku=SKU-1842 wait_ms=640
2026-12-18T02:11:10Z inventory level=error msg="reservation failed" sku=SKU-1842 reason=lock_timeout holder=worker-7
2026-12-18T02:11:10Z checkout-api level=error msg="checkout failed" request_id=req_91ab reason=inventory_lock
2026-12-18T02:11:12Z worker-7 level=warn msg="lock held too long" lock=sku:SKU-1842 held_ms=5200
2026-12-18T02:11:14Z payments level=error msg="authorize timeout" request_id=req_91ac provider=stripe timeout_ms=800
2026-12-18T02:11:15Z checkout-api level=error msg="checkout failed" request_id=req_91ac reason=payment_timeout
2026-12-18T02:11:18Z checkout-api level=info msg="request accepted" route=/v2/checkout request_id=req_91ad
2026-12-18T02:11:19Z payments level=info msg="authorize ok" request_id=req_91ad provider=stripe
2026-12-18T02:11:19Z inventory level=info msg="reservation ok" sku=SKU-2201
2026-12-18T02:11:20Z checkout-api level=info msg="checkout complete" request_id=req_91ad order_id=ord_551
2026-12-18T02:11:22Z payments level=error msg="authorize timeout" request_id=req_91ae provider=stripe timeout_ms=800
2026-12-18T02:11:24Z inventory level=error msg="reservation failed" sku=SKU-1842 reason=lock_timeout holder=worker-7
2026-12-18T02:11:26Z deploy level=info msg="rollout started" service=payments version=2026.12.18-3
2026-12-18T02:11:40Z payments level=warn msg="provider latency high" provider=stripe p95_ms=910
2026-12-18T02:11:44Z checkout-api level=error msg="checkout failed" request_id=req_91af reason=payment_timeout
2026-12-18T02:11:48Z worker-7 level=error msg="deadlock suspected" lock=sku:SKU-1842 waiters=6
2026-12-18T02:12:01Z oncall level=info msg="page sent" service=checkout severity=1
2026-12-18T02:12:10Z payments level=info msg="circuit opened" provider=stripe failures=8 window_s=30
2026-12-18T02:12:18Z checkout-api level=warn msg="checkout rejected" reason=payments_circuit_open count=14
2026-12-18T02:13:02Z inventory level=info msg="lock released" lock=sku:SKU-1842 holder=worker-7
2026-12-18T02:13:20Z payments level=info msg="circuit half-open" provider=stripe
2026-12-18T02:13:22Z payments level=info msg="authorize ok" request_id=req_91b0 provider=stripe
2026-12-18T02:13:40Z payments level=info msg="circuit closed" provider=stripe
2026-12-18T02:13:44Z checkout-api level=info msg="request accepted" route=/v2/checkout request_id=req_91b1
2026-12-18T02:13:45Z payments level=info msg="authorize ok" request_id=req_91b1 provider=stripe
2026-12-18T02:13:45Z inventory level=warn msg="reservation slow" sku=SKU-1842 wait_ms=710
2026-12-18T02:13:46Z inventory level=info msg="reservation ok" sku=SKU-1842
2026-12-18T02:13:46Z checkout-api level=info msg="checkout complete" request_id=req_91b1 order_id=ord_552
2026-12-18T02:14:02Z worker-7 level=warn msg="gc pause" pause_ms=1800
2026-12-18T02:14:03Z inventory level=warn msg="reservation slow" sku=SKU-1904 wait_ms=880
2026-12-18T02:14:08Z payments level=warn msg="provider latency high" provider=stripe p95_ms=760
2026-12-18T02:14:11Z checkout-api level=info msg="request accepted" route=/v2/checkout request_id=req_91b2
2026-12-18T02:14:12Z payments level=error msg="authorize timeout" request_id=req_91b2 provider=stripe timeout_ms=800
2026-12-18T02:14:13Z checkout-api level=warn msg="payment retry scheduled" request_id=req_91b2 attempt=2
2026-12-18T02:14:14Z payments level=info msg="authorize ok" request_id=req_91b2 provider=stripe
2026-12-18T02:14:14Z inventory level=info msg="reservation ok" sku=SKU-2201
2026-12-18T02:14:15Z checkout-api level=info msg="checkout complete" request_id=req_91b2 order_id=ord_553
2026-12-18T02:14:40Z deploy level=info msg="rollout finished" service=payments version=2026.12.18-3
2026-12-18T02:15:01Z oncall level=info msg="incident opened" id=inc_441 service=checkout
2026-12-18T02:15:20Z metrics level=warn msg="checkout error rate" value=0.18 window_s=60
2026-12-18T02:15:40Z metrics level=info msg="checkout error rate" value=0.03 window_s=60
2026-12-18T02:16:00Z oncall level=info msg="customer reports" count=27 topic=checkout_spinner
2026-12-18T02:16:22Z inventory level=info msg="lock metrics" sku=SKU-1842 p95_wait_ms=640 max_hold_ms=5200
2026-12-18T02:16:40Z payments level=info msg="timeout budget" configured_ms=800 observed_p99_ms=1240
2026-12-18T02:17:05Z checkout-api level=info msg="dependency health" payments=degraded inventory=degraded
2026-12-18T02:18:11Z oncall level=info msg="mitigation noted" action=raise_payment_timeout_pending
2026-12-18T02:19:00Z metrics level=info msg="checkout success rate" value=0.992 window_s=300`;

const CODE = `// file: src/billing/invoice.ts
export function buildInvoice(order: Order) {
  const items = order.lines.map((line) => ({
    sku: line.sku,
    qty: line.qty,
    total: line.qty * line.price,
  }));
  const subtotal = items.reduce((sum, item) => sum + item.total, 0);
  const tax = Math.round(subtotal * order.taxRate);
  return { id: order.id, items, subtotal, tax, total: subtotal + tax, currency: order.currency };
}

// file: src/billing/receipt.ts
export function buildReceipt(order: Order) {
  let subtotal = 0;
  const rows = [];
  for (const line of order.lines) {
    const total = line.qty * line.price;
    subtotal += total;
    rows.push(line.sku + " x" + line.qty + " = " + total);
  }
  const tax = Math.round(subtotal * order.taxRate);
  return {
    orderId: order.id,
    rows,
    subtotal,
    tax,
    amountDue: subtotal + tax,
    currencyCode: order.currency,
  };
}

// file: src/billing/exportCsv.ts
export function exportInvoiceCsv(order: Order) {
  const header = "sku,qty,price,total";
  const lines = order.lines.map((line) => [line.sku, line.qty, line.price, line.qty * line.price].join(","));
  const subtotal = order.lines.reduce((sum, line) => sum + line.qty * line.price, 0);
  const tax = Math.round(subtotal * order.taxRate);
  return [header, ...lines, "subtotal,,," + subtotal, "tax,,," + tax, "total,,," + (subtotal + tax)].join("\\n");
}

// file: src/billing/types.ts
export type Order = {
  id: string;
  currency: string;
  taxRate: number;
  lines: { sku: string; qty: number; price: number }[];
};`;

const RESEARCH = `Note A — On-device summarization. A 2025 field study of support teams found that local 8B models produced usable ticket summaries for 81% of routine cases, with median latency of 1.4s on a laptop GPU. Failure cases were mostly multi-ticket incident narratives that required causal ordering.

Note B — Frontier review. The same study sent only the failed or high-severity summaries to a frontier model. Cloud token use fell 62% versus sending every raw ticket upstream. Human reviewers rated the hybrid answers within 0.2 points of full-cloud answers on a 5-point usefulness scale.

Note C — Cost shape. For document workloads, input tokens dominate. A 20-page contract is often 9k–14k input tokens. If a local pass compresses that to a 700-token brief, the frontier model sees roughly 6–8% of the original input, while still owning the risk analysis.

Note D — Quality risks. Hybrid routing fails when the local compressor drops a constraint the reasoner needed, when the classifier sends a subtle legal question entirely on-device, or when step handoff loses numbering and citations. Mitigations include keeping a short verbatim quote list, escalating low-confidence local outputs, and measuring answer quality beside token savings.

Note E — Latency. Local steps add a hop. For short prompts the extra hop can make hybrid slower than a single cloud call. For long-context prompts, smaller cloud inputs often repay the local pass, especially when the cloud model is queued.

Note F — Operational practice. Teams that logged per-step token ledgers were able to tune the classifier weekly. The useful metrics were cloud-token share, escalation rate, and a sampled human preference test, not token savings alone.

Note G — Classifier errors. In a replay of 1,200 internal prompts, 9% of light rewrites were escalated unnecessarily, and 4% of mixed legal reviews were kept entirely local. The second error was more costly. The team added a rule that any request mentioning liability, termination, or customer data with a document attached must include a cloud reasoning step.

Note H — Handoff size. When local notes exceeded 1,200 tokens, hybrid savings collapsed because the frontier model was billed for both the brief and a verbose restatement. Capping the brief and dropping raw logs from the cloud call restored most of the input-token reduction.

Note I — Evaluation set. The useful benchmark mixed short rewrites, long log files, contract review, multi-file refactors, and research synthesis. Reporting only the average hid the fact that short prompts saved little latency even when they saved tokens.

Note J — Hardware. The local pass ran on a 12 GB laptop GPU for 8B models and on CPU for smaller rewrite models. CPU rewrites were acceptable under two seconds. Long-document compression on CPU was the slow path and sometimes erased the latency benefit even when dollar cost fell.

Note K — Privacy. Several teams adopted hybrid routing primarily so raw tickets and contracts stayed on machines they controlled. Token cost was the second reason. A prototype that cannot show which bytes left the device will not satisfy that review, even if the bill goes down.

Note L — Fallback. When the local model was down, the safe fallback was Full Cloud, not a silent skip of the compression step. When the cloud model was down, Local Only remained available for routine work and refused high-risk reasoning unless the operator opted in.`;

export const PRESETS: PresetWorkload[] = [
  {
    id: "email-rewrite",
    title: "Quick email rewrite",
    blurb: "Routine rewrite that should stay on the local device.",
    prompt:
      "Rewrite this email so it is shorter, warmer, and still clear about the Friday deadline. Keep it under 90 words.",
    context:
      "Hi team — just circling back because I still have not seen the revised launch checklist. I need the final version by Friday at 3pm so legal can review it before Monday. If something is blocked, tell me today rather than waiting. Thanks.",
  },
  {
    id: "log-analysis",
    title: "Checkout log analysis",
    blurb: "Summarize noisy logs locally, then reason about the incident in the cloud.",
    prompt:
      "Summarize these checkout logs, extract the failing request ids and error reasons, then analyze the likely root cause and recommend the next three engineering actions. Format the result as a short incident memo.",
    context: LOGS,
  },
  {
    id: "contract-review",
    title: "Contract risk review",
    blurb: "Extract clauses on-device and send negotiation strategy to the frontier model.",
    prompt:
      "Review this services agreement. Extract the key commercial, liability, termination, and data clauses, summarize each party's obligations, then analyze legal and business risks and recommend a negotiation strategy for the customer. Format the answer as a client memo.",
    context: CONTRACT,
  },
  {
    id: "code-refactor",
    title: "Multi-file billing refactor",
    blurb: "Inventory duplicated billing logic locally and plan the refactor in the cloud.",
    prompt:
      "These billing files duplicate total, tax, and currency handling. Extract the shared behavior, then design a refactor that removes the duplication without changing observable totals. Call out edge cases and format a step-by-step migration checklist.",
    context: CODE,
  },
  {
    id: "research-synthesis",
    title: "Research synthesis",
    blurb: "Condense source notes locally and synthesize a recommendation in the cloud.",
    prompt:
      "Using these research notes, extract the quantitative findings, then synthesize a recommendation for when a team should use hybrid local/cloud routing versus full cloud. Include the main quality risks and format a one-page brief.",
    context: RESEARCH,
  },
  {
    id: "simple-qa",
    title: "Simple Q&A",
    blurb: "A short factual question that does not need a frontier model.",
    prompt: "What is a token in a large language model, and why do API bills count input and output tokens separately?",
    context: "",
  },
];

export const BENCHMARK_IDS = [
  "email-rewrite",
  "simple-qa",
  "log-analysis",
  "contract-review",
  "code-refactor",
  "research-synthesis",
] as const;

export function getPreset(id: string): PresetWorkload | undefined {
  return PRESETS.find((preset) => preset.id === id);
}
