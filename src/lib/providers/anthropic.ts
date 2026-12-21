import { LIMITS, clampMaxTokens } from "../limits";
import { estimateMessagesTokens, estimateTokens, usageFromCounts } from "../tokens";
import type { ChatMessage, ToolCall, ToolChoice } from "../types";
import { messageText } from "../types";
import { readSseData } from "./sse";
import type { CompletionInput, CompletionOutput, StreamEvent } from "./types";

function anthropicToolChoice(choice: ToolChoice | undefined, parallel: boolean | undefined) {
  if (!choice || choice === "auto") {
    return parallel === false
      ? { type: "auto", disable_parallel_tool_use: true }
      : { type: "auto" };
  }
  if (choice === "none") return undefined;
  if (choice === "required") {
    return parallel === false
      ? { type: "any", disable_parallel_tool_use: true }
      : { type: "any" };
  }
  return { type: "tool", name: choice.function.name };
}

export function toAnthropicMessages(messages: ChatMessage[]): {
  system: string;
  messages: { role: "user" | "assistant"; content: unknown }[];
} {
  const system = messages
    .filter((message) => message.role === "system")
    .map((message) => messageText(message))
    .join("\n\n");
  const converted: { role: "user" | "assistant"; content: unknown }[] = [];
  for (const message of messages) {
    if (message.role === "system") continue;
    if (message.role === "tool") {
      converted.push({
        role: "user",
        content: [
          {
            type: "tool_result",
            tool_use_id: message.tool_call_id,
            content: messageText(message),
          },
        ],
      });
      continue;
    }
    if (message.role === "assistant" && message.tool_calls?.length) {
      const blocks: unknown[] = [];
      if (messageText(message)) blocks.push({ type: "text", text: messageText(message) });
      for (const call of message.tool_calls) {
        let input: unknown = {};
        try {
          input = call.function.arguments ? JSON.parse(call.function.arguments) : {};
        } catch {
          input = { raw: call.function.arguments };
        }
        blocks.push({
          type: "tool_use",
          id: call.id,
          name: call.function.name,
          input,
        });
      }
      converted.push({ role: "assistant", content: blocks });
      continue;
    }
    converted.push({
      role: message.role === "assistant" ? "assistant" : "user",
      content: messageText(message),
    });
  }
  return { system, messages: converted };
}

function requestBody(input: CompletionInput, model: string, stream: boolean) {
  const split = toAnthropicMessages(input.messages);
  const body: Record<string, unknown> = {
    model,
    max_tokens: clampMaxTokens(input.maxTokens, 1200),
    temperature: 0.2,
    system: split.system || undefined,
    messages: split.messages,
    stream,
  };
  if (input.tools?.length && input.toolChoice !== "none") {
    body.tools = input.tools.map((tool) => ({
      name: tool.function.name,
      description: tool.function.description,
      input_schema: tool.function.parameters ?? { type: "object", properties: {} },
    }));
    body.tool_choice = anthropicToolChoice(input.toolChoice, input.parallelToolCalls);
  }
  return body;
}

function toolCallsFromContent(content: { type?: string; id?: string; name?: string; input?: unknown }[]): ToolCall[] {
  return content
    .filter((block) => block.type === "tool_use" && block.name)
    .map((block, index) => ({
      id: block.id || `call_${index + 1}`,
      type: "function" as const,
      function: {
        name: block.name || "tool",
        arguments: JSON.stringify(block.input ?? {}),
      },
    }));
}

export async function anthropicComplete(
  input: CompletionInput,
  options: { apiKey: string; model: string },
): Promise<CompletionOutput> {
  const started = Date.now();
  const response = await fetch("https://api.anthropic.com/v1/messages", {
    method: "POST",
    headers: {
      "content-type": "application/json",
      "x-api-key": options.apiKey,
      "anthropic-version": "2023-06-01",
    },
    body: JSON.stringify(requestBody(input, options.model, false)),
    signal: AbortSignal.timeout(LIMITS.providerTimeoutMs),
  });

  if (!response.ok) {
    const detail = await response.text();
    throw new Error(`anthropic request failed (${response.status}): ${detail.slice(0, 240)}`);
  }

  const payload = (await response.json()) as {
    content?: { type?: string; text?: string; id?: string; name?: string; input?: unknown }[];
    usage?: { input_tokens?: number; output_tokens?: number };
    model?: string;
    stop_reason?: string;
  };
  const blocks = payload.content ?? [];
  const text = blocks
    .filter((block) => block.type === "text" && block.text)
    .map((block) => block.text)
    .join("\n")
    .trim();
  const toolCalls = toolCallsFromContent(blocks);
  const estimated = payload.usage?.input_tokens == null || payload.usage?.output_tokens == null;
  return {
    text,
    toolCalls: toolCalls.length ? toolCalls : undefined,
    finishReason: toolCalls.length || payload.stop_reason === "tool_use" ? "tool_calls" : "stop",
    model: payload.model || options.model,
    provider: "anthropic",
    simulated: false,
    usage: usageFromCounts(
      payload.usage?.input_tokens ?? estimateMessagesTokens(input.messages),
      payload.usage?.output_tokens ?? estimateTokens(text || JSON.stringify(toolCalls)),
      estimated,
    ),
    latencyMs: Date.now() - started,
  };
}

export async function* anthropicStream(
  input: CompletionInput,
  options: { apiKey: string; model: string },
): AsyncGenerator<StreamEvent> {
  const response = await fetch("https://api.anthropic.com/v1/messages", {
    method: "POST",
    headers: {
      "content-type": "application/json",
      "x-api-key": options.apiKey,
      "anthropic-version": "2023-06-01",
    },
    body: JSON.stringify(requestBody(input, options.model, true)),
    signal: AbortSignal.timeout(LIMITS.providerTimeoutMs),
  });
  if (!response.ok || !response.body) {
    const detail = await response.text();
    throw new Error(`anthropic stream failed (${response.status}): ${detail.slice(0, 240)}`);
  }

  yield { delta: { role: "assistant" }, model: options.model };
  const toolIndex = new Map<number, number>();
  let nextTool = 0;
  let inputTokens = estimateMessagesTokens(input.messages);
  let outputTokens = 0;
  let finish: "stop" | "tool_calls" | "length" = "stop";

  for await (const data of readSseData(response.body)) {
    let event: {
      type?: string;
      index?: number;
      content_block?: { type?: string; id?: string; name?: string };
      delta?: { type?: string; text?: string; partial_json?: string; stop_reason?: string };
      usage?: { input_tokens?: number; output_tokens?: number };
      message?: { usage?: { input_tokens?: number; output_tokens?: number }; model?: string };
    };
    try {
      event = JSON.parse(data) as typeof event;
    } catch {
      continue;
    }
    if (event.type === "message_start" && event.message?.usage?.input_tokens != null) {
      inputTokens = event.message.usage.input_tokens;
    }
    if (event.type === "content_block_start" && event.content_block?.type === "tool_use") {
      const index = nextTool;
      nextTool += 1;
      if (typeof event.index === "number") toolIndex.set(event.index, index);
      finish = "tool_calls";
      yield {
        delta: {
          tool_calls: [
            {
              index,
              id: event.content_block.id,
              type: "function",
              function: { name: event.content_block.name, arguments: "" },
            },
          ],
        },
        model: options.model,
      };
    }
    if (event.type === "content_block_delta" && event.delta?.type === "text_delta" && event.delta.text) {
      outputTokens += estimateTokens(event.delta.text);
      yield { delta: { content: event.delta.text }, model: options.model };
    }
    if (
      event.type === "content_block_delta" &&
      event.delta?.type === "input_json_delta" &&
      event.delta.partial_json
    ) {
      const index = typeof event.index === "number" ? (toolIndex.get(event.index) ?? 0) : 0;
      yield {
        delta: {
          tool_calls: [{ index, function: { arguments: event.delta.partial_json } }],
        },
        model: options.model,
      };
    }
    if (event.type === "message_delta") {
      if (event.delta?.stop_reason === "tool_use") finish = "tool_calls";
      if (event.delta?.stop_reason === "max_tokens") finish = "length";
      if (event.usage?.output_tokens != null) outputTokens = event.usage.output_tokens;
    }
  }

  yield {
    delta: {},
    finishReason: finish,
    usage: usageFromCounts(inputTokens, outputTokens, false),
    model: options.model,
  };
}
