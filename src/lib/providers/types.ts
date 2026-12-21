import type { ChatMessage, TokenUsage } from "../types";

export interface CompletionInput {
  messages: ChatMessage[];
  target: "local" | "cloud";
  maxTokens?: number;
  simulate?: boolean;
}

export interface CompletionOutput {
  text: string;
  model: string;
  provider: string;
  simulated: boolean;
  usage: TokenUsage;
  latencyMs: number;
}
