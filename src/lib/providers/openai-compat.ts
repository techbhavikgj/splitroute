import { LIMITS, clampMaxTokens } from "../limits";
import { estimateMessagesTokens, estimateTokens, usageFromCounts } from "../tokens";
import type { CompletionInput, CompletionOutput } from "./types";

export async function openAiCompatComplete(
  input: CompletionInput,
  options: { baseUrl: string; apiKey: string; model: string; provider: string },
): Promise<CompletionOutput> {
  const started = Date.now();
  const headers: Record<string, string> = {
    "content-type": "application/json",
  };
  if (options.apiKey) headers.authorization = `Bearer ${options.apiKey}`;
  if (options.provider === "openrouter") {
    headers["HTTP-Referer"] = "https://localhost/splitroute";
    headers["X-Title"] = "SplitRoute";
  }

  const response = await fetch(`${options.baseUrl}/chat/completions`, {
    method: "POST",
    headers,
    body: JSON.stringify({
      model: options.model,
      messages: input.messages,
      temperature: 0.2,
      max_tokens: clampMaxTokens(input.maxTokens, 1200),
    }),
    signal: AbortSignal.timeout(LIMITS.providerTimeoutMs),
  });

  if (!response.ok) {
    const detail = await response.text();
    throw new Error(`${options.provider} request failed (${response.status}): ${detail.slice(0, 240)}`);
  }

  const payload = (await response.json()) as {
    choices?: { message?: { content?: string } }[];
    usage?: { prompt_tokens?: number; completion_tokens?: number };
    model?: string;
  };
  const text = payload.choices?.[0]?.message?.content?.trim() || "";
  const estimated = payload.usage?.prompt_tokens == null || payload.usage?.completion_tokens == null;
  const inputTokens = payload.usage?.prompt_tokens ?? estimateMessagesTokens(input.messages);
  const outputTokens = payload.usage?.completion_tokens ?? estimateTokens(text);

  return {
    text,
    model: payload.model || options.model,
    provider: options.provider,
    simulated: false,
    usage: usageFromCounts(inputTokens, outputTokens, estimated),
    latencyMs: Date.now() - started,
  };
}

export async function probeOpenAiCompat(baseUrl: string, apiKey = ""): Promise<boolean> {
  try {
    const headers: Record<string, string> = {};
    if (apiKey) headers.authorization = `Bearer ${apiKey}`;
    const response = await fetch(`${baseUrl}/models`, {
      headers,
      signal: AbortSignal.timeout(900),
    });
    return response.ok;
  } catch {
    return false;
  }
}
