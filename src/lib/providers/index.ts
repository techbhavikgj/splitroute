import { cloudConfig, demoFallbackEnabled, localConfig } from "../config";
import { applyPriceOverrides, priceForModel } from "../pricing";
import type { RuntimeStatus } from "../types";
import { anthropicComplete } from "./anthropic";
import { demoComplete } from "./demo";
import { openAiCompatComplete, probeOpenAiCompat } from "./openai-compat";
import { canSpendPaidCall, recordPaidCall, type PaidBudget } from "../paid-budget";
import { RequestError } from "../validate";
import type { CompletionInput, CompletionOutput } from "./types";

let localProbe: { at: number; ok: boolean } | null = null;

export async function localAvailable(): Promise<boolean> {
  const now = Date.now();
  if (localProbe && now - localProbe.at < 10_000) return localProbe.ok;
  const local = localConfig();
  const ok = await probeOpenAiCompat(local.baseUrl, local.apiKey);
  localProbe = { at: now, ok };
  return ok;
}

export async function getRuntimeStatus(): Promise<RuntimeStatus> {
  const local = localConfig();
  const cloud = cloudConfig();
  const localOk = await localAvailable();
  const cloudPrice = applyPriceOverrides(
    cloud
      ? priceForModel(cloud.model, cloud.provider)
      : priceForModel("demo-frontier", "demo"),
  );
  return {
    demoMode: !localOk || !cloud,
    local: {
      available: localOk,
      simulated: !localOk,
      baseUrl: local.baseUrl,
      model: localOk ? local.model : "demo-local-8b",
    },
    cloud: {
      available: Boolean(cloud),
      simulated: !cloud,
      provider: cloud?.provider ?? "demo",
      model: cloud?.model ?? "demo-frontier",
      price: cloudPrice,
    },
  };
}

async function completeLocal(input: CompletionInput): Promise<CompletionOutput> {
  const local = localConfig();
  if (await localAvailable()) {
    try {
      return await openAiCompatComplete(input, {
        baseUrl: local.baseUrl,
        apiKey: local.apiKey,
        model: local.model,
        provider: "local",
      });
    } catch (error) {
      if (!demoFallbackEnabled()) throw error;
    }
  } else if (!demoFallbackEnabled()) {
    throw new Error("Local model endpoint is unavailable");
  }
  return demoComplete({ ...input, target: "local" });
}

async function completeCloud(input: CompletionInput): Promise<CompletionOutput> {
  const cloud = cloudConfig();
  if (cloud) {
    try {
      if (cloud.provider === "anthropic") {
        return await anthropicComplete(input, { apiKey: cloud.apiKey, model: cloud.model });
      }
      return await openAiCompatComplete(input, {
        baseUrl: cloud.baseUrl,
        apiKey: cloud.apiKey,
        model: cloud.model,
        provider: cloud.provider,
      });
    } catch (error) {
      if (!demoFallbackEnabled()) throw error;
    }
  } else if (!demoFallbackEnabled()) {
    throw new Error("No cloud API key is configured");
  }
  return demoComplete({ ...input, target: "cloud" });
}

export async function completeStep(
  input: CompletionInput,
  budget?: PaidBudget,
): Promise<CompletionOutput> {
  if (input.simulate) return demoComplete(input);
  const countsTowardBudget = Boolean(budget && input.target === "cloud");
  if (countsTowardBudget && budget && !canSpendPaidCall(budget)) {
    budget.exhausted = true;
    throw new RequestError("Live benchmark paid-call cap reached", 429);
  }
  const result = input.target === "local" ? await completeLocal(input) : await completeCloud(input);
  if (budget && input.target === "cloud" && (!result.simulated || budget.countSimulated)) {
    recordPaidCall(budget, result.usage.totalTokens);
  }
  return result;
}
