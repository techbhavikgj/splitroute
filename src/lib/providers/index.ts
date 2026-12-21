import {
  cloudConfig,
  cloudConfigFor,
  demoFallbackEnabled,
  localConfig,
  type CloudProviderName,
} from "../config";
import { listCloudProviders } from "../assignments";
import { applyPriceOverrides, priceForModel } from "../pricing";
import type { RuntimeStatus } from "../types";
import { anthropicComplete, anthropicStream } from "./anthropic";
import { demoComplete, demoStream } from "./demo";
import { openAiCompatComplete, openAiCompatStream, probeOpenAiCompat } from "./openai-compat";
import { canSpendPaidCall, recordPaidCall, type PaidBudget } from "../paid-budget";
import { RequestError } from "../validate";
import type { CompletionInput, CompletionOutput, StreamEvent } from "./types";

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
  cloudProviders: listCloudProviders(),
};
}

function selectedCloud(input: CompletionInput) {
  const requested = input.provider;
  if (requested && requested !== "demo" && requested !== "local") {
    return cloudConfigFor(requested as CloudProviderName);
  }
  return cloudConfig();
}

async function completeLocal(input: CompletionInput): Promise<CompletionOutput> {
  const local = localConfig();
  const model = input.model || local.model;
  if (await localAvailable()) {
    try {
      return await openAiCompatComplete(input, {
        baseUrl: local.baseUrl,
        apiKey: local.apiKey,
        model,
        provider: "local",
      });
    } catch (error) {
      if (!demoFallbackEnabled()) throw error;
    }
  } else if (!demoFallbackEnabled()) {
    throw new Error("Local model endpoint is unavailable");
  }
  const demo = await demoComplete({ ...input, target: "local" });
  return { ...demo, model: input.model || demo.model };
}

async function completeCloud(input: CompletionInput): Promise<CompletionOutput> {
  const cloud = selectedCloud(input);
  if (cloud) {
    try {
      const model = input.model || cloud.model;
      if (cloud.provider === "anthropic") {
        return await anthropicComplete(input, { apiKey: cloud.apiKey, model });
      }
      return await openAiCompatComplete(input, {
        baseUrl: cloud.baseUrl,
        apiKey: cloud.apiKey,
        model,
        provider: cloud.provider,
      });
    } catch (error) {
      if (!demoFallbackEnabled()) throw error;
    }
  } else if (!demoFallbackEnabled()) {
    throw new Error("No cloud API key is configured");
  }
  const demo = await demoComplete({ ...input, target: "cloud" });
  return { ...demo, model: input.model || demo.model, provider: input.provider || demo.provider };
}

async function streamLocal(input: CompletionInput): Promise<AsyncGenerator<StreamEvent>> {
  const local = localConfig();
  if (await localAvailable()) {
    return openAiCompatStream(input, {
      baseUrl: local.baseUrl,
      apiKey: local.apiKey,
      model: local.model,
      provider: "local",
    });
  }
  if (!demoFallbackEnabled()) throw new Error("Local model endpoint is unavailable");
  return demoStream({ ...input, target: "local" });
}

async function streamCloud(input: CompletionInput): Promise<AsyncGenerator<StreamEvent>> {
  const cloud = cloudConfig();
  if (cloud) {
    if (cloud.provider === "anthropic") {
      return anthropicStream(input, { apiKey: cloud.apiKey, model: cloud.model });
    }
    return openAiCompatStream(input, {
      baseUrl: cloud.baseUrl,
      apiKey: cloud.apiKey,
      model: cloud.model,
      provider: cloud.provider,
    });
  }
  if (!demoFallbackEnabled()) throw new Error("No cloud API key is configured");
  return demoStream({ ...input, target: "cloud" });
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

export async function* streamStep(input: CompletionInput): AsyncGenerator<StreamEvent> {
  if (input.simulate) {
    yield* demoStream(input);
    return;
  }
  try {
    const stream = input.target === "local" ? await streamLocal(input) : await streamCloud(input);
    yield* stream;
  } catch (error) {
    if (!demoFallbackEnabled()) throw error;
    yield* demoStream(input);
  }
}
