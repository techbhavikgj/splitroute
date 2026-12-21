import { maxPromptChars } from "./config";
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
  if (typeof model !== "string" || !model.trim()) return "hybrid";
  const value = model.trim().toLowerCase();
  if (["cloud", "full-cloud", "full_cloud", "frontier"].includes(value)) return "cloud";
  if (["local", "local-only", "local_only"].includes(value)) return "local";
  return "hybrid";
}

function asText(value: unknown): string {
  return typeof value === "string" ? value : "";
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
} {
  if (!body || typeof body !== "object") {
    throw new RequestError("JSON body required");
  }
  const input = body as Record<string, unknown>;
  let prompt = asText(input.prompt).trim();
  let context = asText(input.context);
  if (!prompt && Array.isArray(input.messages)) {
    const messages = input.messages
      .filter((item): item is ChatMessage => {
        if (!item || typeof item !== "object") return false;
        const message = item as ChatMessage;
        return (
          (message.role === "system" || message.role === "user" || message.role === "assistant") &&
          typeof message.content === "string"
        );
      })
      .slice(0, 40);
    const converted = messagesToPrompt(messages);
    prompt = converted.prompt;
    context = context || converted.context;
  }
  if (!prompt) throw new RequestError("prompt is required");
  const limit = maxPromptChars();
  if (prompt.length + context.length > limit) {
    throw new RequestError(`prompt and context must be at most ${limit} characters`);
  }
  return {
    mode: parseMode(input.mode),
    prompt,
    context,
    presetId: typeof input.presetId === "string" ? input.presetId : undefined,
  };
}
