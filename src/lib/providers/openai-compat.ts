import { LIMITS, clampMaxTokens } from "../limits";
import { estimateMessagesTokens, estimateTokens, usageFromCounts } from "../tokens";
import type { ToolCall } from "../types";
import { readSseData } from "./sse";
import type { CompletionInput, CompletionOutput, StreamEvent } from "./types";

function headersFor(options: { apiKey: string; provider: string }): Record<string, string> {
  const headers: Record<string, string> = { "content-type": "application/json" };
  if (options.apiKey) headers.authorization = `Bearer ${options.apiKey}`;
  if (options.provider === "openrouter") {
    headers["HTTP-Referer"] = "https://localhost/splitroute";
    headers["X-Title"] = "SplitRoute";
  }
  return headers;
}

function requestBody(
  input: CompletionInput,
  model: string,
  stream: boolean,
): Record<string, unknown> {
  const body: Record<string, unknown> = {
    model,
    messages: input.messages,
    temperature: 0.2,
    max_tokens: clampMaxTokens(input.maxTokens, 1200),
    stream,
  };
  if (input.tools?.length) body.tools = input.tools;
  if (input.toolChoice != null) body.tool_choice = input.toolChoice;
  if (input.parallelToolCalls != null) body.parallel_tool_calls = input.parallelToolCalls;
  if (stream) body.stream_options = { include_usage: true };
  return body;
}

function readToolCalls(value: unknown): ToolCall[] | undefined {
  if (!Array.isArray(value) || value.length === 0) return undefined;
  const calls: ToolCall[] = [];
  for (const item of value) {
    if (!item || typeof item !== "object") continue;
    const call = item as {
      id?: unknown;
      function?: { name?: unknown; arguments?: unknown };
    };
    if (typeof call.function?.name !== "string") continue;
    calls.push({
      id: typeof call.id === "string" ? call.id : `call_${calls.length + 1}`,
      type: "function",
      function: {
        name: call.function.name,
        arguments: typeof call.function.arguments === "string" ? call.function.arguments : "",
      },
    });
  }
  return calls.length ? calls : undefined;
}

export async function openAiCompatComplete(
  input: CompletionInput,
  options: { baseUrl: string; apiKey: string; model: string; provider: string },
): Promise<CompletionOutput> {
  const started = Date.now();
  const response = await fetch(`${options.baseUrl}/chat/completions`, {
    method: "POST",
    headers: headersFor(options),
    body: JSON.stringify(requestBody(input, options.model, false)),
    signal: AbortSignal.timeout(LIMITS.providerTimeoutMs),
  });

  if (!response.ok) {
    const detail = await response.text();
    throw new Error(`${options.provider} request failed (${response.status}): ${detail.slice(0, 240)}`);
  }

  const payload = (await response.json()) as {
    choices?: {
      finish_reason?: string;
      message?: { content?: string | null; tool_calls?: unknown };
    }[];
    usage?: { prompt_tokens?: number; completion_tokens?: number };
    model?: string;
  };
  const choice = payload.choices?.[0];
  const toolCalls = readToolCalls(choice?.message?.tool_calls);
  const text = choice?.message?.content?.trim() || "";
  const estimated = payload.usage?.prompt_tokens == null || payload.usage?.completion_tokens == null;
  const inputTokens = payload.usage?.prompt_tokens ?? estimateMessagesTokens(input.messages);
  const outputTokens =
    payload.usage?.completion_tokens ?? estimateTokens(text || JSON.stringify(toolCalls ?? []));

  return {
    text,
    toolCalls,
    finishReason: toolCalls?.length || choice?.finish_reason === "tool_calls" ? "tool_calls" : "stop",
    model: payload.model || options.model,
    provider: options.provider,
    simulated: false,
    usage: usageFromCounts(inputTokens, outputTokens, estimated),
    latencyMs: Date.now() - started,
  };
}

export async function* openAiCompatStream(
  input: CompletionInput,
  options: { baseUrl: string; apiKey: string; model: string; provider: string },
): AsyncGenerator<StreamEvent> {
  const response = await fetch(`${options.baseUrl}/chat/completions`, {
    method: "POST",
    headers: headersFor(options),
    body: JSON.stringify(requestBody(input, options.model, true)),
    signal: AbortSignal.timeout(LIMITS.providerTimeoutMs),
  });
  if (!response.ok || !response.body) {
    const detail = await response.text();
    throw new Error(`${options.provider} stream failed (${response.status}): ${detail.slice(0, 240)}`);
  }

  let sawFinish = false;
  for await (const data of readSseData(response.body)) {
    if (data === "[DONE]") break;
    let payload: {
      model?: string;
      choices?: {
        delta?: StreamEvent["delta"];
        finish_reason?: string | null;
      }[];
      usage?: { prompt_tokens?: number; completion_tokens?: number };
    };
    try {
      payload = JSON.parse(data) as typeof payload;
    } catch {
      continue;
    }
    const choice = payload.choices?.[0];
    if (payload.usage && (!choice || choice.finish_reason == null) && !choice?.delta) {
      yield {
        delta: {},
        usage: usageFromCounts(
          payload.usage.prompt_tokens ?? estimateMessagesTokens(input.messages),
          payload.usage.completion_tokens ?? 0,
          payload.usage.prompt_tokens == null,
        ),
        model: payload.model || options.model,
      };
      continue;
    }
    const finish = choice?.finish_reason;
    if (finish) sawFinish = true;
    yield {
      delta: choice?.delta ?? {},
      finishReason:
        finish === "tool_calls" || finish === "length" || finish === "stop" ? finish : null,
      usage: payload.usage
        ? usageFromCounts(
            payload.usage.prompt_tokens ?? estimateMessagesTokens(input.messages),
            payload.usage.completion_tokens ?? 0,
            payload.usage.prompt_tokens == null,
          )
        : undefined,
      model: payload.model || options.model,
    };
  }
  if (!sawFinish) {
    yield { delta: {}, finishReason: "stop", model: options.model };
  }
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
