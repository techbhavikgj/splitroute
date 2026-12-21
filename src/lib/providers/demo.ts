import { estimateMessagesTokens, estimateTokens, usageFromCounts } from "../tokens";
import type { ChatMessage, ToolCall } from "../types";
import { messageText } from "../types";
import type { CompletionInput, CompletionOutput, StreamEvent } from "./types";

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function lastUser(messages: ChatMessage[]): string {
  const message = [...messages].reverse().find((item) => item.role === "user");
  return message ? messageText(message) : "";
}

function demoToolCall(input: CompletionInput): ToolCall | null {
  if (!input.tools?.length || input.toolChoice === "none") return null;
  const last = input.messages[input.messages.length - 1];
  if (last?.role === "tool" || last?.role === "assistant") return null;
  const chosenName =
    input.toolChoice && typeof input.toolChoice === "object" ? input.toolChoice.function.name : "";
  const chosen = chosenName
    ? input.tools.find((tool) => tool.function.name === chosenName)
    : input.tools[0];
  if (!chosen) return null;
  const properties = chosen.function.parameters?.properties;
  const args: Record<string, string> = {};
  if (properties && typeof properties === "object") {
    const first = Object.keys(properties)[0];
    if (first) args[first] = lastUser(input.messages).slice(0, 80) || "demo";
  }
  return {
    id: "call_demo_1",
    type: "function",
    function: { name: chosen.function.name, arguments: JSON.stringify(args) },
  };
}

function demoToolAnswer(messages: ChatMessage[]): string | null {
  const last = messages[messages.length - 1];
  if (last?.role !== "tool") return null;
  return `Tool result received for ${last.tool_call_id ?? "the previous call"}: ${messageText(last) || "ok"}. The demo engine finished the tool loop.`;
}

function clip(text: string, max = 280): string {
  const compact = text.replace(/\s+/g, " ").trim();
  if (compact.length <= max) return compact;
  return `${compact.slice(0, max - 1)}…`;
}

function bulletsFrom(text: string, limit: number): string[] {
  const lines = text
    .split(/\n+/)
    .map((line) => line.replace(/^[-*\d.\s]+/, "").trim())
    .filter((line) => line.length > 24);
  const picked = lines.slice(0, limit);
  if (picked.length) return picked.map((line) => clip(line, 180));
  return [clip(text, 180)];
}

function detectTask(text: string): string {
  const value = text.toLowerCase();
  if (value.includes("master services agreement") || value.includes("contract")) return "contract";
  if (value.includes("checkout-api") || value.includes("authorize timeout")) return "logs";
  if (value.includes("buildinvoice") || value.includes("billing")) return "code";
  if (value.includes("on-device summarization") || value.includes("research notes")) return "research";
  if (value.includes("rewrite this email") || value.includes("launch checklist")) return "email";
  if (value.includes("what is a token")) return "qa";
  return "generic";
}

function stepKind(source: string): string {
  const match = source.match(/Step kind:\s*([a-z]+)/i);
  return match?.[1]?.toLowerCase() ?? "";
}

function localAnswer(task: string, instruction: string, source: string): string {
  const kind = stepKind(source);
  if (kind === "compress" || kind === "extract") {
    return localBrief(task, source);
  }
  if (kind === "format") {
    return formatDeliverable(task, source);
  }
  if (task === "email") {
    return [
      "Subject: Launch checklist by Friday",
      "",
      "Hi team,",
      "",
      "Could you send the revised launch checklist by Friday at 3pm? Legal needs it before Monday. If anything is blocked, please tell me today so we can clear it.",
      "",
      "Thanks,",
    ].join("\n");
  }
  if (task === "qa") {
    return "A token is a chunk of text a model reads or writes, often a word piece. APIs bill input tokens for the prompt and context you send, and output tokens for the text the model generates. Output tokens usually cost more because generation is the expensive part of the call.";
  }
  if (instruction.toLowerCase().includes("compress") || instruction.toLowerCase().includes("extract")) {
    return localBrief(task, source);
  }
  if (instruction.toLowerCase().includes("format")) {
    return formatDeliverable(task, source);
  }
  return [
    "Local device response:",
    clip(source, 500) || "The local model completed the routine request.",
  ].join("\n");
}

function localBrief(task: string, source: string): string {
  switch (task) {
    case "contract":
      return [
        "Local contract brief:",
        "- Parties: Northline Analytics LLC (Provider) and Harbor & Pine Retail Group, Inc. (Customer). Effective 3 March 2026.",
        "- Fees due in 30 days; renewal increase up to 7% with 60 days notice.",
        "- Customer owns data; Provider may not train shared foundation models on it.",
        "- Security incident notice within 72 hours of confirmation. SOC 2 Type II program.",
        "- Liability cap is 12 months of fees, with carve-outs for indemnity, confidentiality, and payment.",
        "- Convenience termination needs 30 days notice; data export lasts 30 days.",
        "- Uptime target 99.5%; credits are the sole downtime remedy.",
        "- Washington law, King County venue.",
      ].join("\n");
    case "logs":
      return [
        "Local log brief:",
        "- Failed requests: req_91aa, req_91ac, req_91ae, req_91af payment_timeout; req_91ab inventory_lock.",
        "- Stripe authorize timed out at 800ms; p95 provider latency reached 910ms.",
        "- worker-7 held sku:SKU-1842 for 5200ms; reservation lock_timeout followed.",
        "- Payments circuit opened after 8 failures in 30s and checkout rejected 14 requests.",
        "- Recovery: lock released, circuit half-open, later authorize succeeded.",
      ].join("\n");
    case "code":
      return [
        "Local code brief:",
        "- buildInvoice, buildReceipt, and exportInvoiceCsv each recompute line totals, subtotal, and rounded tax.",
        "- Field names differ: total vs amountDue, currency vs currencyCode, id vs orderId.",
        "- CSV column order is part of the observable output.",
        "- Shared inputs live on Order: id, currency, taxRate, lines[{sku, qty, price}].",
      ].join("\n");
    case "research":
      return [
        "Local research brief:",
        "- Local 8B summaries were usable for 81% of routine tickets; median latency 1.4s.",
        "- Sending only failed or severe cases upstream cut cloud tokens 62%.",
        "- Hybrid answers scored within 0.2 points of full-cloud answers.",
        "- A 20-page contract is often 9k-14k tokens; a local brief can be about 700 tokens.",
        "- Failure modes: dropped constraints, misclassified subtle questions, lost citations.",
        "- Short prompts can be slower in hybrid because of the extra local hop.",
      ].join("\n");
    default: {
      const facts = bulletsFrom(source, 6);
      return [`Local notes (${task}):`, ...facts.map((fact) => `- ${clip(fact, 140)}`)].join("\n");
    }
  }
}

function formatDeliverable(task: string, source: string): string {
  const cloudSection = source.split(/## Frontier reasoning[^\n]*\n/i)[1] ?? source;
  const reasoning = clip(cloudSection, 500);
  switch (task) {
    case "contract":
      return [
        "Client memo — Harbor & Pine services agreement",
        "",
        "The draft is negotiable. Priority asks are a higher liability cap for data incidents, incident notice measured from awareness, a longer export window, and a narrower feedback license.",
        "",
        reasoning,
      ].join("\n");
    case "logs":
      return [
        "Incident memo — checkout failures",
        "",
        "Impact: checkout failed on payment timeouts and an inventory lock, then the payments circuit opened.",
        "Cause: Stripe authorize latency exceeded the 800ms timeout while worker-7 held SKU-1842.",
        "Next: revisit the timeout, add a lock TTL, and alert on circuit-open and lock wait.",
        "",
        reasoning,
      ].join("\n");
    case "code":
      return [
        "Refactor checklist",
        "",
        "1. Add a shared pricing module for line totals, subtotal, tax, and grand total.",
        "2. Switch invoice, receipt, and CSV export to that module.",
        "3. Keep tax rounding and CSV column order unchanged.",
        "4. Delete the duplicated arithmetic after the fixtures pass.",
        "",
        reasoning,
      ].join("\n");
    case "research":
      return [
        "Brief — when to use hybrid routing",
        "",
        "Use hybrid mode for long-context work with a separable routine pass. Use full cloud for short, high-stakes reasoning.",
        "Track cloud-token share and sampled answer quality together.",
        "",
        reasoning,
      ].join("\n");
    default:
      return clip(reasoning, 900);
  }
}

function cloudAnswer(task: string, notes: string): string {
  switch (task) {
    case "contract":
      return [
        "Risk analysis and negotiation strategy",
        "",
        "The agreement is usable, but several terms favor Provider. The liability cap equals 12 months of fees and carves out confidentiality, indemnity, and payment, so a data incident can still become expensive if confidentiality is implicated. The 72-hour incident notice is workable, yet it starts at confirmation rather than awareness. Termination for convenience requires 30 days' notice and payment of accrued fees, with only 30 days of export access.",
        "",
        "Recommended asks: raise the liability cap for data-protection breaches, start the incident clock at awareness, extend export to 60 days, narrow the feedback license, and make service credits available without a support ticket when uptime misses are visible in Provider's status history.",
      ].join("\n");
    case "logs":
      return [
        "Likely root cause: checkout failed for two independent reasons that overlapped. Stripe authorize calls timed out at 800ms, and inventory worker-7 held the SKU-1842 lock long enough to cause reservation failures. After repeated payment timeouts the payments circuit opened and rejected further checkouts.",
        "",
        "Next actions:",
        "1. Raise or budget the Stripe timeout and confirm provider latency during the 02:11 window.",
        "2. Inspect worker-7 for the stuck SKU-1842 lock and add a lock TTL.",
        "3. Alert on payment circuit-open and inventory lock wait before checkout error rate spikes.",
      ].join("\n");
    case "code":
      return [
        "Refactor plan: introduce a single pricing module that computes line totals, subtotal, tax, and grand total. Invoice, receipt, and CSV export should call that module and only format the shared result.",
        "",
        "Edge cases: preserve Math.round on tax, keep currency field names at each boundary or version the callers, and add a fixture where quantity or price is zero. Do not change CSV column order.",
        "",
        "Migration: add the module, switch invoice, switch receipt, switch CSV export, then delete the duplicated arithmetic.",
      ].join("\n");
    case "research":
      return [
        "Use hybrid routing when the request carries long context and a separable routine pass: summarization, extraction, formatting, or boilerplate. Keep full cloud for short, high-stakes reasoning where a local hop adds latency and the prompt is already small.",
        "",
        "The notes support large input-token savings when a local compressor reduces a long document before the frontier call. Quality depends on the compressor keeping constraints, citations, and low-confidence cases. Measure cloud-token share together with sampled human preference, not savings alone.",
      ].join("\n");
    default:
      return [
        "Frontier synthesis:",
        "The request needs a reasoned answer rather than a restatement. The conclusion follows from the supplied notes, with the main uncertainty called out and a practical next step.",
        "",
        clip(notes || "No local notes were supplied; the cloud model answered from the original request.", 280),
      ].join("\n");
  }
}

export async function demoComplete(input: CompletionInput): Promise<CompletionOutput> {
  const started = Date.now();
  const toolCall = demoToolCall(input);
  const toolAnswer = demoToolAnswer(input.messages);
  const prompt = lastUser(input.messages);
  const source = input.messages.map((message) => messageText(message)).join("\n");
  const task = detectTask(source);
  const instruction = prompt;
  const text = toolCall
    ? ""
    : toolAnswer ??
      (input.target === "cloud"
        ? cloudAnswer(task, source)
        : localAnswer(task, instruction, source));

  const base = input.target === "local" ? 70 : 180;
  const jitter = Math.min(90, Math.round(estimateTokens(text || toolCall?.function.name || "") / 8));
  await sleep(base + jitter);

  const inputTokens = estimateMessagesTokens(input.messages);
  const outputTokens = estimateTokens(text || toolCall?.function.arguments || "tool");
  return {
    text,
    toolCalls: toolCall ? [toolCall] : undefined,
    finishReason: toolCall ? "tool_calls" : "stop",
    model: input.target === "local" ? "demo-local-8b" : "demo-frontier",
    provider: "demo",
    simulated: true,
    usage: usageFromCounts(inputTokens, outputTokens, true),
    latencyMs: Date.now() - started,
  };
}

function chunkText(text: string): string[] {
  if (!text) return [];
  const parts = text.match(/[\s\S]{1,48}/g);
  return parts ?? [text];
}

export async function* demoStream(input: CompletionInput): AsyncGenerator<StreamEvent> {
  const result = await demoComplete(input);
  const model = result.model;
  yield { delta: { role: "assistant" }, model };
  if (result.toolCalls?.length) {
    for (const [index, call] of result.toolCalls.entries()) {
      yield {
        delta: {
          tool_calls: [
            {
              index,
              id: call.id,
              type: "function",
              function: { name: call.function.name, arguments: "" },
            },
          ],
        },
        model,
      };
      for (const piece of chunkText(call.function.arguments)) {
        yield {
          delta: { tool_calls: [{ index, function: { arguments: piece } }] },
          model,
        };
      }
    }
  } else {
    for (const piece of chunkText(result.text)) {
      yield { delta: { content: piece }, model };
    }
  }
  yield {
    delta: {},
    finishReason: result.finishReason,
    usage: result.usage,
    model,
  };
}
