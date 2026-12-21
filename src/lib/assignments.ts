import { cloudConfigFor, defaultCloudModel, type CloudProviderName } from "./config";
import { applyPriceOverrides, LOCAL_PRICE, priceForModel } from "./pricing";
import { costUsd, estimateTokens, percentSaved, roundUsd } from "./tokens";
import type {
  CloudProviderOption,
  PlanEstimate,
  PlannedStep,
  PriceQuote,
  RoutePlan,
  StepAssignment,
  StepTarget,
  TokenCostEstimate,
} from "./types";
import { RequestError } from "./validate";

const PROVIDERS: CloudProviderName[] = ["openai", "anthropic", "xai", "openrouter"];

export function listCloudProviders(): CloudProviderOption[] {
  return PROVIDERS.map((provider) => {
    const configured = cloudConfigFor(provider);
    return {
      id: provider,
      provider,
      model: configured?.model ?? defaultCloudModel(provider),
      available: Boolean(configured),
      simulated: !configured,
    };
  });
}

function sideEstimate(
  inputTokens: number,
  outputTokens: number,
  price: PriceQuote,
): TokenCostEstimate {
  return {
    inputTokens,
    outputTokens,
    totalTokens: inputTokens + outputTokens,
    costUsd: costUsd(inputTokens, outputTokens, price),
  };
}

export function estimatePlan(
  plan: RoutePlan,
  prompt: string,
  context: string,
  cloudPrice: PriceQuote,
): RoutePlan {
  const price = applyPriceOverrides(cloudPrice);
  const promptTokens = estimateTokens(prompt);
  const contextTokens = estimateTokens(context);
  const fullInput = Math.max(40, promptTokens + contextTokens + 24);
  const fullOutput = Math.max(180, Math.round(promptTokens * 1.4) + 220);
  let briefTokens = Math.min(280, Math.max(80, Math.round(contextTokens * 0.12)));

  const steps = plan.steps.map((step) => {
    const outputByKind: Record<PlannedStep["kind"], number> = {
      compress: briefTokens,
      extract: Math.min(220, 140 + Math.round(promptTokens * 0.2)),
      reason: Math.max(220, Math.round(promptTokens * 1.2) + 160),
      format: Math.max(160, Math.round(promptTokens * 0.8) + 80),
      answer: Math.max(80, Math.round(promptTokens * 0.8) + 40),
      full: fullOutput,
    };
    const outputTokens = outputByKind[step.kind];
    const localInput =
      step.kind === "reason" || step.kind === "format"
        ? promptTokens + briefTokens + 40
        : fullInput;
    const cloudInput = step.kind === "full" ? fullInput : localInput;
    if (step.kind === "compress") briefTokens = outputTokens;
    return {
      ...step,
      suggestedTarget: step.suggestedTarget || step.target,
      estimate: {
        local: sideEstimate(localInput, outputTokens, LOCAL_PRICE),
        cloud: sideEstimate(cloudInput, outputTokens, price),
      },
    };
  });

  return {
    ...plan,
    steps,
    estimate: summarize(steps, fullInput + fullOutput, costUsd(fullInput, fullOutput, price)),
    cloudProviders: listCloudProviders(),
  };
}

export function summarize(steps: PlannedStep[], fullCloudTokens: number, fullCloudCostUsd: number): PlanEstimate {
  const cloudTokens = steps.reduce((sum, step) => {
    return sum + (step.target === "cloud" ? step.estimate.cloud.totalTokens : 0);
  }, 0);
  const localTokens = steps.reduce((sum, step) => {
    return sum + (step.target === "local" ? step.estimate.local.totalTokens : 0);
  }, 0);
  const costUsdTotal = roundUsd(
    steps.reduce((sum, step) => {
      return sum + (step.target === "cloud" ? step.estimate.cloud.costUsd : step.estimate.local.costUsd);
    }, 0),
  );
  return {
    cloudTokens,
    localTokens,
    costUsd: costUsdTotal,
    fullCloudTokens,
    fullCloudCostUsd: roundUsd(fullCloudCostUsd),
    cloudTokensSavedPct: percentSaved(fullCloudTokens, cloudTokens),
    costSavedPct: percentSaved(fullCloudCostUsd, costUsdTotal),
  };
}

export function applyStepAssignments(
  plan: RoutePlan,
  assignments: Record<string, StepAssignment> | undefined,
): RoutePlan {
  if (!assignments) return plan;
  const known = new Set(plan.steps.map((step) => step.id));
  for (const id of Object.keys(assignments)) {
    if (!known.has(id)) throw new RequestError(`Unknown step assignment: ${id}`);
  }
  if (Object.keys(assignments).length > plan.steps.length) {
    throw new RequestError("Too many step assignments");
  }
  const steps = plan.steps.map((step) => {
    const assignment = assignments[step.id];
    if (!assignment) return step;
    return {
      ...step,
      target: assignment.target,
      rationale: `${step.rationale} Assigned by the user to ${assignment.target}${
        assignment.provider ? ` (${assignment.provider})` : ""
      }.`,
    };
  });
  return {
    ...plan,
    steps,
    estimate: summarize(steps, plan.estimate.fullCloudTokens, plan.estimate.fullCloudCostUsd),
  };
}

export function assignmentFor(
  stepId: string,
  assignments: Record<string, StepAssignment> | undefined,
): StepAssignment | undefined {
  return assignments?.[stepId];
}

export function isStepTarget(value: unknown): value is StepTarget {
  return value === "local" || value === "cloud";
}

export function cloudPriceQuote(): PriceQuote {
  return applyPriceOverrides(priceForModel("demo-frontier", "demo"));
}
