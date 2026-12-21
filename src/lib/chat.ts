import { randomUUID } from "node:crypto";
import { LIMITS } from "./limits";
import { completeStep, streamStep } from "./providers";
import { encodeSse } from "./providers/sse";
import { executeRoute } from "./router";
import { estimateTokens } from "./tokens";
import type { ChatCompletionRequest } from "./validate";
import { RequestError, usesToolPassthrough } from "./validate";
import type { RouteMode, ToolCall } from "./types";

export interface ChatResult {
  id: string;
  created: number;
  model: string;
  text: string;
  toolCalls?: ToolCall[];
  finishReason: "stop" | "tool_calls" | "length";
  usage: { prompt_tokens: number; completion_tokens: number; total_tokens: number };
  splitroute: Record<string, unknown>;
}

function passthroughTarget(mode: RouteMode): "local" | "cloud" {
  return mode === "local" ? "local" : "cloud";
}

function usagePayload(prompt: number, completion: number) {
  return {
    prompt_tokens: prompt,
    completion_tokens: completion,
    total_tokens: prompt + completion,
  };
}

export async function runChatCompletion(request: ChatCompletionRequest): Promise<ChatResult> {
  const id = `chatcmpl-${randomUUID()}`;
  const created = Math.floor(Date.now() / 1000);

  if (usesToolPassthrough(request)) {
    const target = passthroughTarget(request.mode);
    const completion = await completeStep({
      messages: request.messages,
      target,
      maxTokens: request.maxTokens,
      tools: request.tools,
      toolChoice: request.toolChoice,
      parallelToolCalls: request.parallelToolCalls,
    });
    return {
      id,
      created,
      model: request.model,
      text: completion.text,
      toolCalls: completion.toolCalls,
      finishReason: completion.finishReason,
      usage: usagePayload(completion.usage.inputTokens, completion.usage.outputTokens),
      splitroute: {
        mode: request.mode,
        passthrough: true,
        target,
        demo: completion.simulated,
        provider: completion.provider,
        model: completion.model,
      },
    };
  }

  const { prompt, context } = messagesFrom(request);
  const result = await executeRoute({
    mode: request.mode,
    prompt,
    context,
    maxTokens: request.maxTokens,
  });
  return {
    id,
    created,
    model: request.model,
    text: result.answer,
    finishReason: "stop",
    usage: usagePayload(
      result.ledger.localInputTokens + result.ledger.cloudInputTokens,
      result.ledger.localOutputTokens + result.ledger.cloudOutputTokens,
    ),
    splitroute: {
      mode: result.mode,
      cloud_tokens: result.ledger.cloudTokens,
      local_tokens: result.ledger.localTokens,
      cloud_tokens_saved_pct: result.ledger.cloudTokensSavedPct,
      cost_usd: result.ledger.totalCostUsd,
      demo: result.runtime.demoMode,
      route_id: result.id,
    },
  };
}

function messagesFrom(request: ChatCompletionRequest): { prompt: string; context: string } {
  const usable = request.messages.filter((message) => message.role !== "system");
  const lastUser = [...usable].reverse().find((message) => message.role === "user");
  const prompt = (lastUser?.content ?? "").trim();
  const prior = usable
    .filter((message) => message !== lastUser)
    .map((message) => `${message.role}: ${message.content ?? ""}`)
    .join("\n\n");
  const system = request.messages
    .filter((message) => message.role === "system")
    .map((message) => message.content ?? "")
    .join("\n\n");
  return { prompt, context: [system, prior].filter(Boolean).join("\n\n") };
}

function chunkFrame(
  result: Pick<ChatResult, "id" | "created" | "model">,
  delta: Record<string, unknown>,
  finishReason: string | null,
) {
  return {
    id: result.id,
    object: "chat.completion.chunk",
    created: result.created,
    model: result.model,
    choices: [{ index: 0, delta, finish_reason: finishReason }],
  };
}

export function completionPayload(result: ChatResult) {
  const message: Record<string, unknown> = {
    role: "assistant",
    content: result.toolCalls?.length ? result.text || null : result.text,
  };
  if (result.toolCalls?.length) message.tool_calls = result.toolCalls;
  return {
    id: result.id,
    object: "chat.completion",
    created: result.created,
    model: result.model,
    choices: [{ index: 0, message, finish_reason: result.finishReason }],
    usage: result.usage,
    splitroute: result.splitroute,
  };
}

export async function* streamChatCompletion(
  request: ChatCompletionRequest,
): AsyncGenerator<string> {
  const id = `chatcmpl-${randomUUID()}`;
  const created = Math.floor(Date.now() / 1000);
  const meta = { id, created, model: request.model };
  const deadline = Date.now() + LIMITS.routeTimeoutMs;
  let promptTokens = 0;
  let completionTokens = 0;
  let finish: "stop" | "tool_calls" | "length" = "stop";
  let sentRole = false;

  const emit = (delta: Record<string, unknown>, finishReason: string | null = null) =>
    encodeSse(chunkFrame(meta, delta, finishReason));

  if (usesToolPassthrough(request) || request.mode !== "hybrid") {
    const target = usesToolPassthrough(request)
      ? passthroughTarget(request.mode)
      : request.mode === "local"
        ? "local"
        : "cloud";
    for await (const event of streamStep({
      messages: request.messages,
      target,
      maxTokens: request.maxTokens,
      tools: request.tools,
      toolChoice: request.toolChoice,
      parallelToolCalls: request.parallelToolCalls,
    })) {
      if (Date.now() > deadline) throw new RequestError("Route timed out", 504);
      if (!sentRole) {
        yield emit({ role: "assistant" });
        sentRole = true;
      }
      if (event.delta.content || event.delta.tool_calls) {
        yield emit(event.delta as Record<string, unknown>);
      }
      if (event.usage) {
        promptTokens = event.usage.inputTokens;
        completionTokens = event.usage.outputTokens;
      }
      if (event.finishReason) finish = event.finishReason;
      if (event.delta.content) completionTokens += estimateTokens(event.delta.content);
    }
  } else {
    const result = await runChatCompletion(request);
    promptTokens = result.usage.prompt_tokens;
    completionTokens = result.usage.completion_tokens;
    finish = result.finishReason;
    yield emit({ role: "assistant" });
    const pieces = result.text.match(/[\s\S]{1,48}/g) ?? [result.text];
    for (const piece of pieces) {
      if (Date.now() > deadline) throw new RequestError("Route timed out", 504);
      yield emit({ content: piece });
    }
  }

  yield emit({}, finish);
  if (request.includeUsage) {
    yield encodeSse({
      id,
      object: "chat.completion.chunk",
      created,
      model: request.model,
      choices: [],
      usage: usagePayload(promptTokens, completionTokens || 1),
    });
  }
  yield encodeSse("[DONE]");
}
