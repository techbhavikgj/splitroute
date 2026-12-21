import { randomUUID } from "node:crypto";
import { completeStep, getRuntimeStatus } from "./providers";
import { applyPriceOverrides, LOCAL_PRICE, priceForModel } from "./pricing";
import { planRoute } from "./splitter";
import { costUsd, estimateTokens, percentSaved, roundUsd } from "./tokens";
import type {
  ChatMessage,
  Ledger,
  PlannedStep,
  RouteMode,
  RouteResult,
  StepTrace,
} from "./types";

export interface ExecuteOptions {
  onPlan?: (plan: RouteResult["plan"]) => void;
  onStep?: (step: StepTrace) => void;
}

function compactBrief(notes: string, maxChars = 1400): string {
  const compact = notes.replace(/\n{3,}/g, "\n\n").trim();
  if (compact.length <= maxChars) return compact;
  return `${compact.slice(0, maxChars - 20).trim()}\n[brief truncated]`;
}

function systemFor(step: PlannedStep): string {
  return [
    "You are one step in a routed AI pipeline.",
    `Step: ${step.title}.`,
    `Target: ${step.target === "local" ? "local device model" : "cloud frontier model"}.`,
    "Follow the step instruction. Do not mention the routing pipeline unless asked.",
  ].join(" ");
}

function userFor(
  step: PlannedStep,
  prompt: string,
  context: string,
  prior: StepTrace[],
  mode: RouteMode,
): string {
  const parts = [`Step kind: ${step.kind}`, `Original request:\n${prompt}`];
  const includeRawContext =
    Boolean(context.trim()) &&
    (mode === "cloud" || step.kind === "full" || prior.length === 0);
  if (includeRawContext) {
    parts.push(`Source material:\n${context}`);
  }
  if (prior.length) {
    const notes = prior
      .map((item) => `## ${item.title} (${item.target})\n${item.output}`)
      .join("\n\n");
    const brief =
      step.target === "cloud" && mode === "hybrid" ? compactBrief(notes) : notes;
    parts.push(`Prior step outputs:\n${brief}`);
  }
  parts.push(`Step instruction:\n${step.instruction}`);
  return parts.join("\n\n");
}

export function buildLedger(
  steps: StepTrace[],
  baseline: { tokens: number; costUsd: number; estimated: boolean },
  latencyMs: number,
  cloudPrice: ReturnType<typeof applyPriceOverrides>,
): Ledger {
  const local = steps.filter((step) => step.target === "local");
  const cloud = steps.filter((step) => step.target === "cloud");
  const sum = (items: StepTrace[], key: "inputTokens" | "outputTokens") =>
    items.reduce((total, step) => total + step.usage[key], 0);

  const localInputTokens = sum(local, "inputTokens");
  const localOutputTokens = sum(local, "outputTokens");
  const cloudInputTokens = sum(cloud, "inputTokens");
  const cloudOutputTokens = sum(cloud, "outputTokens");
  const localTokens = localInputTokens + localOutputTokens;
  const cloudTokens = cloudInputTokens + cloudOutputTokens;
  const localCostUsd = 0;
  const cloudCostUsd = roundUsd(
    cloud.reduce((total, step) => total + step.costUsd, 0),
  );
  const cloudTokensSaved = Math.max(0, baseline.tokens - cloudTokens);
  const costSavedUsd = roundUsd(Math.max(0, baseline.costUsd - cloudCostUsd));

  return {
    localInputTokens,
    localOutputTokens,
    localTokens,
    cloudInputTokens,
    cloudOutputTokens,
    cloudTokens,
    totalTokens: localTokens + cloudTokens,
    localCostUsd,
    cloudCostUsd,
    totalCostUsd: cloudCostUsd + localCostUsd,
    baselineCloudTokens: baseline.tokens,
    baselineCostUsd: baseline.costUsd,
    baselineEstimated: baseline.estimated,
    cloudTokensSaved,
    cloudTokensSavedPct: percentSaved(baseline.tokens, cloudTokens),
    costSavedUsd,
    costSavedPct: percentSaved(baseline.costUsd, cloudCostUsd),
    latencyMs,
  };
}

export function estimateFullCloudBaseline(
  prompt: string,
  context: string,
  price: ReturnType<typeof applyPriceOverrides>,
): { tokens: number; costUsd: number; estimated: boolean } {
  const inputTokens = estimateTokens(
    `Answer the user request in full.\n${prompt}\n${context}`,
  );
  const outputTokens = Math.max(180, Math.round(estimateTokens(prompt) * 1.4) + 220);
  return {
    tokens: inputTokens + outputTokens,
    costUsd: costUsd(inputTokens, outputTokens, price),
    estimated: true,
  };
}

export async function executeRoute(
  input: { mode: RouteMode; prompt: string; context?: string },
  options: ExecuteOptions = {},
): Promise<RouteResult> {
  const started = Date.now();
  const context = input.context ?? "";
  const plan = planRoute(input.prompt, context, input.mode);
  options.onPlan?.(plan);
  const runtime = await getRuntimeStatus();
  const cloudPrice = runtime.cloud.price;
  const traces: StepTrace[] = [];

  for (const step of plan.steps) {
    const messages: ChatMessage[] = [
      { role: "system", content: systemFor(step) },
      {
        role: "user",
        content: userFor(step, input.prompt, context, traces, input.mode),
      },
    ];
    const completion = await completeStep({
      messages,
      target: step.target,
      maxTokens: step.target === "cloud" ? 1400 : 900,
    });
    const price =
      step.target === "local"
        ? LOCAL_PRICE
        : completion.simulated
          ? applyPriceOverrides(priceForModel("demo-frontier", "demo"))
          : cloudPrice;
    const trace: StepTrace = {
      id: step.id,
      index: step.index,
      title: step.title,
      kind: step.kind,
      target: step.target,
      rationale: step.rationale,
      model: completion.model,
      provider: completion.provider,
      simulated: completion.simulated,
      usage: completion.usage,
      costUsd: costUsd(completion.usage.inputTokens, completion.usage.outputTokens, price),
      latencyMs: completion.latencyMs,
      output: completion.text,
    };
    traces.push(trace);
    options.onStep?.(trace);
  }

  const latencyMs = Date.now() - started;
  const baseline =
    input.mode === "cloud"
      ? {
          tokens: traces.reduce((total, step) => total + step.usage.totalTokens, 0),
          costUsd: roundUsd(traces.reduce((total, step) => total + step.costUsd, 0)),
          estimated: traces.some((step) => step.usage.estimated),
        }
      : estimateFullCloudBaseline(input.prompt, context, cloudPrice);

  const ledger = buildLedger(traces, baseline, latencyMs, cloudPrice);
  const answer = traces[traces.length - 1]?.output ?? "";

  return {
    id: `rte_${randomUUID()}`,
    mode: input.mode,
    plan,
    answer,
    steps: traces,
    ledger,
    runtime,
    createdAt: new Date().toISOString(),
  };
}
