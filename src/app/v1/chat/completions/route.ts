import { randomUUID } from "node:crypto";
import { executeRoute } from "@/lib/router";
import { corsHeaders, errorResponse, guard, json, options } from "@/lib/http";
import { messagesToPrompt, modeFromModel, RequestError } from "@/lib/validate";
import type { ChatMessage } from "@/lib/types";

export const runtime = "nodejs";

export function OPTIONS(request: Request) {
  return options(request);
}

function readMessages(body: Record<string, unknown>): ChatMessage[] {
  if (!Array.isArray(body.messages) || body.messages.length === 0) {
    throw new RequestError("messages is required");
  }
  return body.messages.slice(0, 40).map((item) => {
    if (!item || typeof item !== "object") throw new RequestError("invalid message");
    const message = item as { role?: string; content?: unknown };
    if (message.role !== "system" && message.role !== "user" && message.role !== "assistant") {
      throw new RequestError("message role must be system, user, or assistant");
    }
    if (typeof message.content !== "string") {
      throw new RequestError("message content must be a string");
    }
    return { role: message.role, content: message.content };
  });
}

export async function POST(request: Request) {
  const limited = guard(request);
  if (limited) return limited;
  try {
    const body = (await request.json()) as Record<string, unknown>;
    const messages = readMessages(body);
    const { prompt, context } = messagesToPrompt(messages);
    if (!prompt) throw new RequestError("a user message is required");
    const mode = modeFromModel(body.model);
    const result = await executeRoute({ mode, prompt, context });
    const created = Math.floor(Date.now() / 1000);
    const id = `chatcmpl-${randomUUID()}`;
    const model = typeof body.model === "string" && body.model ? body.model : "hybrid-router";
    const payload = {
      id,
      object: "chat.completion",
      created,
      model,
      choices: [
        {
          index: 0,
          message: { role: "assistant", content: result.answer },
          finish_reason: "stop",
        },
      ],
      usage: {
        prompt_tokens: result.ledger.localInputTokens + result.ledger.cloudInputTokens,
        completion_tokens: result.ledger.localOutputTokens + result.ledger.cloudOutputTokens,
        total_tokens: result.ledger.totalTokens,
      },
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

    if (body.stream === true) {
      const encoder = new TextEncoder();
      const stream = new ReadableStream({
        start(controller) {
          const chunk = {
            id,
            object: "chat.completion.chunk",
            created,
            model,
            choices: [
              {
                index: 0,
                delta: { role: "assistant", content: result.answer },
                finish_reason: null,
              },
            ],
          };
          const end = {
            id,
            object: "chat.completion.chunk",
            created,
            model,
            choices: [{ index: 0, delta: {}, finish_reason: "stop" }],
          };
          controller.enqueue(encoder.encode(`data: ${JSON.stringify(chunk)}\n\n`));
          controller.enqueue(encoder.encode(`data: ${JSON.stringify(end)}\n\n`));
          controller.enqueue(encoder.encode("data: [DONE]\n\n"));
          controller.close();
        },
      });
      return new Response(stream, {
        headers: {
          "content-type": "text/event-stream; charset=utf-8",
          "cache-control": "no-cache",
          ...corsHeaders(request),
        },
      });
    }

    return json(request, payload);
  } catch (error) {
    return errorResponse(request, error);
  }
}
