import { maxPromptChars } from "./config";
import { LIMITS } from "./limits";
import type {
  ChatMessage,
  RouteMode,
  RouteRequest,
  StepAssignment,
  ToolCall,
  ToolChoice,
  ToolDefinition,
} from "./types";
import { messageText } from "./types";

const MODES: RouteMode[] = ["hybrid", "cloud", "local"];
const ROLES = new Set(["system", "user", "assistant", "tool"]);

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

function readContent(value: unknown, role: string, hasToolCalls: boolean): string | null {
  if (value == null) {
    if (role === "assistant" && hasToolCalls) return null;
    if (role === "tool" || role === "assistant") return "";
    throw new RequestError("message content must be a string");
  }
  if (typeof value === "string") {
    if (value.length > LIMITS.maxMessageChars) {
      throw new RequestError(`each message must be at most ${LIMITS.maxMessageChars} characters`);
    }
    return value;
  }
  if (Array.isArray(value)) {
    const text = value
      .map((part) => {
        if (!part || typeof part !== "object") throw new RequestError("invalid message content");
        const item = part as { type?: unknown; text?: unknown };
        if (item.type != null && item.type !== "text") {
          throw new RequestError("only text message content is supported");
        }
        if (typeof item.text !== "string") throw new RequestError("message content must be a string");
        return item.text;
      })
      .join("");
    if (text.length > LIMITS.maxMessageChars) {
      throw new RequestError(`each message must be at most ${LIMITS.maxMessageChars} characters`);
    }
    return text;
  }
  throw new RequestError("message content must be a string");
}

function readToolCalls(value: unknown): ToolCall[] | undefined {
  if (value == null) return undefined;
  if (!Array.isArray(value)) throw new RequestError("tool_calls must be an array");
  if (value.length > LIMITS.maxToolCalls) {
    throw new RequestError(`tool_calls must contain at most ${LIMITS.maxToolCalls} items`);
  }
  return value.map((item, index) => {
    if (!item || typeof item !== "object") throw new RequestError("invalid tool call");
    const call = item as {
      id?: unknown;
      type?: unknown;
      function?: { name?: unknown; arguments?: unknown };
    };
    if (call.type != null && call.type !== "function") {
      throw new RequestError("tool call type must be function");
    }
    const name = call.function?.name;
    const args = call.function?.arguments;
    if (typeof name !== "string" || !name || name.length > 64) {
      throw new RequestError("tool call name is invalid");
    }
    if (typeof args !== "string") throw new RequestError("tool call arguments must be a string");
    if (args.length > LIMITS.maxToolArgumentChars) {
      throw new RequestError(`tool call arguments must be at most ${LIMITS.maxToolArgumentChars} characters`);
    }
    const id = typeof call.id === "string" && call.id ? call.id.slice(0, 80) : `call_${index + 1}`;
    return { id, type: "function" as const, function: { name, arguments: args } };
  });
}

export function readTools(value: unknown): ToolDefinition[] | undefined {
  if (value == null) return undefined;
  if (!Array.isArray(value)) throw new RequestError("tools must be an array");
  if (value.length > LIMITS.maxTools) {
    throw new RequestError(`tools must contain at most ${LIMITS.maxTools} items`);
  }
  return value.map((item) => {
    if (!item || typeof item !== "object") throw new RequestError("invalid tool");
    const tool = item as { type?: unknown; function?: Record<string, unknown> };
    if (tool.type != null && tool.type !== "function") {
      throw new RequestError("tool type must be function");
    }
    const fn = tool.function;
    if (!fn || typeof fn !== "object") throw new RequestError("tool function is required");
    if (typeof fn.name !== "string" || !fn.name || fn.name.length > 64) {
      throw new RequestError("tool name is invalid");
    }
    if (fn.description != null && typeof fn.description !== "string") {
      throw new RequestError("tool description must be a string");
    }
    if (typeof fn.description === "string" && fn.description.length > 2_000) {
      throw new RequestError("tool description is too long");
    }
    let parameters: Record<string, unknown> | undefined;
    if (fn.parameters != null) {
      if (!fn.parameters || typeof fn.parameters !== "object" || Array.isArray(fn.parameters)) {
        throw new RequestError("tool parameters must be an object");
      }
      const encoded = JSON.stringify(fn.parameters);
      if (encoded.length > LIMITS.maxToolSchemaChars) {
        throw new RequestError("tool parameters are too large");
      }
      parameters = fn.parameters as Record<string, unknown>;
    }
    return {
      type: "function" as const,
      function: {
        name: fn.name,
        description: typeof fn.description === "string" ? fn.description : undefined,
        parameters,
      },
    };
  });
}

export function readToolChoice(value: unknown): ToolChoice | undefined {
  if (value == null) return undefined;
  if (value === "none" || value === "auto" || value === "required") return value;
  if (value && typeof value === "object" && !Array.isArray(value)) {
    const choice = value as { type?: unknown; function?: { name?: unknown } };
    if (choice.type === "function" && typeof choice.function?.name === "string" && choice.function.name) {
      return { type: "function", function: { name: choice.function.name.slice(0, 64) } };
    }
  }
  throw new RequestError("tool_choice is invalid");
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
    const message = item as {
      role?: unknown;
      content?: unknown;
      name?: unknown;
      tool_call_id?: unknown;
      tool_calls?: unknown;
    };
    if (typeof message.role !== "string" || !ROLES.has(message.role)) {
      throw new RequestError("message role must be system, user, assistant, or tool");
    }
    const toolCalls = readToolCalls(message.tool_calls);
    if (message.role === "tool") {
      if (typeof message.tool_call_id !== "string" || !message.tool_call_id) {
        throw new RequestError("tool messages require tool_call_id");
      }
    }
    const content = readContent(message.content, message.role, Boolean(toolCalls?.length));
    return {
      role: message.role as ChatMessage["role"],
      content,
      name: typeof message.name === "string" ? message.name.slice(0, 64) : undefined,
      tool_call_id:
        typeof message.tool_call_id === "string" ? message.tool_call_id.slice(0, 80) : undefined,
      tool_calls: toolCalls,
    };
  });
}

export function messagesToPrompt(messages: ChatMessage[]): { prompt: string; context: string } {
  const usable = messages.filter((message) => message.role !== "system");
  const lastUser = [...usable].reverse().find((message) => message.role === "user");
  const prompt = messageText(lastUser ?? { content: "" }).trim();
  const prior = usable
    .filter((message) => message !== lastUser)
    .map((message) => {
      const calls = message.tool_calls?.length
        ? ` tool_calls=${JSON.stringify(message.tool_calls)}`
        : "";
      const toolId = message.tool_call_id ? ` tool_call_id=${message.tool_call_id}` : "";
      return `${message.role}${toolId}: ${messageText(message)}${calls}`;
    })
    .join("\n\n");
  const system = messages
    .filter((message) => message.role === "system")
    .map((message) => messageText(message))
    .join("\n\n");
  const context = [system, prior].filter(Boolean).join("\n\n");
  return { prompt, context };
}

const ASSIGNMENT_PROVIDERS = new Set(["openai", "anthropic", "xai", "openrouter", "demo", "local"]);

export function readStepAssignments(value: unknown): Record<string, StepAssignment> | undefined {
  if (value == null) return undefined;
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    throw new RequestError("stepAssignments must be an object");
  }
  const entries = Object.entries(value as Record<string, unknown>);
  if (entries.length > 6) throw new RequestError("stepAssignments must contain at most 6 steps");
  const assignments: Record<string, StepAssignment> = {};
  for (const [id, raw] of entries) {
    if (!/^step-[1-6]$/.test(id)) throw new RequestError(`Invalid step id: ${id}`);
    if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
      throw new RequestError(`Invalid assignment for ${id}`);
    }
    const item = raw as { target?: unknown; provider?: unknown; model?: unknown };
    if (item.target !== "local" && item.target !== "cloud") {
      throw new RequestError(`Assignment target for ${id} must be local or cloud`);
    }
    if (item.provider != null) {
      if (typeof item.provider !== "string" || !ASSIGNMENT_PROVIDERS.has(item.provider)) {
        throw new RequestError(`Assignment provider for ${id} is invalid`);
      }
    }
    if (item.model != null) {
      if (typeof item.model !== "string" || item.model.length === 0 || item.model.length > 80) {
        throw new RequestError(`Assignment model for ${id} is invalid`);
      }
    }
    assignments[id] = {
      target: item.target,
      provider: typeof item.provider === "string" ? item.provider : undefined,
      model: typeof item.model === "string" ? item.model : undefined,
    };
  }
  return assignments;
}

export function parseRouteRequest(body: unknown): Required<Pick<RouteRequest, "prompt">> & {
  mode: RouteMode;
  context: string;
  presetId?: string;
  maxTokens?: number;
  stepAssignments?: Record<string, StepAssignment>;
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
    stepAssignments: readStepAssignments(input.stepAssignments ?? input.stepOverrides),
  };
}

export interface ChatCompletionRequest {
  model: string;
  mode: RouteMode;
  messages: ChatMessage[];
  maxTokens?: number;
  stream: boolean;
  includeUsage: boolean;
  tools?: ToolDefinition[];
  toolChoice?: ToolChoice;
  parallelToolCalls?: boolean;
}

export function parseChatRequest(body: unknown): ChatCompletionRequest {
  if (!body || typeof body !== "object" || Array.isArray(body)) {
    throw new RequestError("JSON body required");
  }
  const input = body as Record<string, unknown>;
  const messages = readMessages(input.messages);
  const maxTokens = parseMaxTokens(input.max_tokens ?? input.max_completion_tokens);
  if (input.stream != null && typeof input.stream !== "boolean") {
    throw new RequestError("stream must be a boolean");
  }
  let includeUsage = false;
  if (input.stream_options != null) {
    if (!input.stream_options || typeof input.stream_options !== "object" || Array.isArray(input.stream_options)) {
      throw new RequestError("stream_options must be an object");
    }
    const options = input.stream_options as { include_usage?: unknown };
    if (options.include_usage != null && typeof options.include_usage !== "boolean") {
      throw new RequestError("stream_options.include_usage must be a boolean");
    }
    includeUsage = options.include_usage === true;
  }
  if (input.parallel_tool_calls != null && typeof input.parallel_tool_calls !== "boolean") {
    throw new RequestError("parallel_tool_calls must be a boolean");
  }
  const tools = readTools(input.tools);
  const toolChoice = readToolChoice(input.tool_choice);
  const { prompt, context } = messagesToPrompt(messages);
  const toolLoop = messages.some(
    (message) => message.role === "tool" || Boolean(message.tool_calls?.length),
  );
  if (!prompt && !toolLoop) throw new RequestError("a user message is required");
  if (prompt || context) assertPromptBudget(prompt || "tool", context);
  const model = typeof input.model === "string" && input.model ? input.model : "hybrid-router";
  if (model.length > 80) throw new RequestError("model is too long");
  return {
    model,
    mode: modeFromModel(input.model),
    messages,
    maxTokens,
    stream: input.stream === true,
    includeUsage,
    tools,
    toolChoice,
    parallelToolCalls:
      typeof input.parallel_tool_calls === "boolean" ? input.parallel_tool_calls : undefined,
  };
}

export function usesToolPassthrough(request: ChatCompletionRequest): boolean {
  if (request.tools && request.tools.length > 0 && request.toolChoice !== "none") return true;
  return request.messages.some(
    (message) => message.role === "tool" || Boolean(message.tool_calls?.length),
  );
}
