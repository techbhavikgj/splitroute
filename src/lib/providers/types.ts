import type { ChatMessage, TokenUsage, ToolCall, ToolChoice, ToolDefinition } from "../types";

export interface CompletionInput {
  messages: ChatMessage[];
  target: "local" | "cloud";
  maxTokens?: number;
  simulate?: boolean;
  tools?: ToolDefinition[];
  toolChoice?: ToolChoice;
  parallelToolCalls?: boolean;
  provider?: string;
  model?: string;
}

export interface CompletionOutput {
  text: string;
  toolCalls?: ToolCall[];
  finishReason: "stop" | "tool_calls" | "length";
  model: string;
  provider: string;
  simulated: boolean;
  usage: TokenUsage;
  latencyMs: number;
}

export interface StreamDelta {
  role?: "assistant";
  content?: string | null;
  tool_calls?: Array<{
    index: number;
    id?: string;
    type?: "function";
    function?: { name?: string; arguments?: string };
  }>;
}

export interface StreamEvent {
  delta: StreamDelta;
  finishReason?: "stop" | "tool_calls" | "length" | null;
  usage?: TokenUsage;
  model?: string;
}
