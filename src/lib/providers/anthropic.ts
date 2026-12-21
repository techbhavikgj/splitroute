import { LIMITS, clampMaxTokens } from "../limits";
import { estimateMessagesTokens, estimateTokens, usageFromCounts } from "../tokens";
import type { ChatMessage } from "../types";
import type { CompletionInput, CompletionOutput } from "./types";

function splitSystem(messages: ChatMessage[]): { system: string; messages: ChatMessage[] } {
  const system = messages
    .filter((message) => message.role === "system")
    .map((message) => message.content)
    .join("\n\n");
  return {
    system,
    messages: messages.filter((message) => message.role !== "system"),
  };
}

export async function anthropicComplete(
  input: CompletionInput,
  options: { apiKey: string; model: string },
): Promise<CompletionOutput> {
  const started = Date.now();
  const split = splitSystem(input.messages);
  const response = await fetch("https://api.anthropic.com/v1/messages", {
    method: "POST",
    headers: {
      "content-type": "application/json",
      "x-api-key": options.apiKey,
      "anthropic-version": "2023-06-01",
    },
    body: JSON.stringify({
      model: options.model,
      max_tokens: clampMaxTokens(input.maxTokens, 1200),
      temperature: 0.2,
      system: split.system || undefined,
      messages: split.messages.map((message) => ({
        role: message.role === "assistant" ? "assistant" : "user",
        content: message.content,
      })),
    }),
    signal: AbortSignal.timeout(LIMITS.providerTimeoutMs),
  });

  if (!response.ok) {
    const detail = await response.text();
    throw new Error(`anthropic request failed (${response.status}): ${detail.slice(0, 240)}`);
  }

  const payload = (await response.json()) as {
    content?: { type?: string; text?: string }[];
    usage?: { input_tokens?: number; output_tokens?: number };
    model?: string;
  };
  const text = (payload.content ?? [])
    .filter((block) => block.type === "text" && block.text)
    .map((block) => block.text)
    .join("\n")
    .trim();
  const estimated = payload.usage?.input_tokens == null || payload.usage?.output_tokens == null;
  return {
    text,
    model: payload.model || options.model,
    provider: "anthropic",
    simulated: false,
    usage: usageFromCounts(
      payload.usage?.input_tokens ?? estimateMessagesTokens(input.messages),
      payload.usage?.output_tokens ?? estimateTokens(text),
      estimated,
    ),
    latencyMs: Date.now() - started,
  };
}
