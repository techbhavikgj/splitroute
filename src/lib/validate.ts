import { maxPromptChars } from "./config";
import { LIMITS } from "./limits";
import type { ChatMessage, RouteMode, RouteRequest } from "./types";

const MODES: RouteMode[] = ["hybrid", "cloud", "local"];

export class RequestError extends Error {
  status: number;
  constructor(message: string, status = 400) {
    super(message);
    this.status = status;
  }
}

export function parseMode(value: unknown, fallback: RouteMode = "hybrid"): RouteMode {
  if (value == null || value === "") return fallback;
  if (typeof value !== "string" || !MODES.includes(value as RouteMode)) {
    throw new RequestError("mode must be hybrid, cloud, or local");
  }
  return value as RouteMode;
}

export function modeFromModel(model: unknown): RouteMode {
  if (model == null || model === "") return "hybrid";
  if (typeof model !== "string") throw new RequestError("model must be a string");
  if (model.length > 80) throw new RequestError("model is too long");
  const value = model.trim().toLowerCase();
  if (["cloud", "full-cloud", "full_cloud", "frontier"].includes(value)) return "cloud";
  if (["local", "local-only", "local_only"].includes(value)) return "local";
  return "hybrid";
}

export function parseMaxTokens(value: unknown): number | undefined {
  if (value == null) return undefined;
  if (typeof value !== "number" || !Number.isInteger(value)) {
    throw new RequestError("max_tokens must be an integer");
  }
  if (value < 1 || value > LIMITS.maxTokens) {
    throw new RequestError(`max_tokens must be between 1 and ${LIMITS.maxTokens}`);
  }
  return value;
}

function asText(value: unknown, field: string): string {
  if (value == null) return "";
  if (typeof value !== "string") throw new RequestError(`${field} must be a string`);
  return value;
}

export function assertPromptBudget(prompt: string, context: string): void {
  if (prompt.length > LIMITS.maxMessageChars) {
    throw new RequestError(`prompt must be at most ${LIMITS.maxMessageChars} characters`);
  }
  if (context.length > maxPromptChars()) {
    throw new RequestError(`context must be at most ${maxPromptChars()} characters`);
  }
  const limit = maxPromptChars();
  if (prompt.length + context.length > limit) {
    throw new RequestError(`prompt and context must be at most ${limit} characters`);
  }
}

export function readMessages(value: unknown): ChatMessage[] {
  if (!Array.isArray(value) || value.length === 0) {
    throw new RequestError("messages is required");
  }
  if (value.length > LIMITS.maxMessages) {
    throw new RequestError(`messages must contain at most ${LIMITS.maxMessages} items`);
  }
  return value.map((item) => {
    if (!item || typeof item !== "object") throw new RequestError("invalid message");
    const message = item as { role?: unknown; content?: unknown };
    if (message.role !== "system" && message.role !== "user" && message.role !== "assistant") {
      throw new RequestError("message role must be system, user, or assistant");
    }
    if (typeof message.content !== "string") {
      throw new RequestError("message content must be a string");
    }
    if (message.content.length > LIMITS.maxMessageChars) {
      throw new RequestError(
        `each message must be at most ${LIMITS.maxMessageChars} characters`,
      );
    }
    return { role: message.role, content: message.content };
  });
}

export function messagesToPrompt(messages: ChatMessage[]): { prompt: string; context: string } {
  const usable = messages.filter((message) => message.role !== "system");
  const lastUser = [...usable].reverse().find((message) => message.role === "user");
  const prompt = lastUser?.content?.trim() || "";
  const prior = usable
    .filter((message) => message !== lastUser)
    .map((message) => `${message.role}: ${message.content}`)
    .join("\n\n");
  const system = messages
    .filter((message) => message.role === "system")
    .map((message) => message.content)
    .join("\n\n");
  const context = [system, prior].filter(Boolean).join("\n\n");
  return { prompt, context };
}

export function parseRouteRequest(body: unknown): Required<Pick<RouteRequest, "prompt">> & {
  mode: RouteMode;
  context: string;
  presetId?: string;
  maxTokens?: number;
} {
  if (!body || typeof body !== "object" || Array.isArray(body)) {
    throw new RequestError("JSON body required");
  }
  const input = body as Record<string, unknown>;
  let prompt = asText(input.prompt, "prompt").trim();
  let context = asText(input.context, "context");
  if (!prompt && input.messages != null) {
    const converted = messagesToPrompt(readMessages(input.messages));
    prompt = converted.prompt;
    context = context || converted.context;
  }
  if (!prompt) throw new RequestError("prompt is required");
  assertPromptBudget(prompt, context);
  return {
    mode: parseMode(input.mode),
    prompt,
    context,
    presetId: typeof input.presetId === "string" ? input.presetId.slice(0, 80) : undefined,
    maxTokens: parseMaxTokens(input.max_tokens ?? input.maxTokens),
  };
}
