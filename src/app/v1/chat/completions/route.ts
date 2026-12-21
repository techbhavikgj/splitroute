import { randomUUID } from "node:crypto";
import { readJsonBody } from "@/lib/body";
import { executeRoute } from "@/lib/router";
import { beginWork, corsHeaders, errorResponse, guard, json, options } from "@/lib/http";
import {
  assertPromptBudget,
  messagesToPrompt,
  modeFromModel,
  parseMaxTokens,
  readMessages,
  RequestError,
} from "@/lib/validate";
import { requireViewer } from "@/lib/viewer";

export const runtime = "nodejs";

export function OPTIONS(request: Request) {
  return options(request);
}

export async function POST(request: Request) {
  const limited = guard(request);
  if (limited) return limited;
  const denied = await requireViewer(request);
  if (denied) return denied;
  const work = beginWork(request);
  if (work instanceof Response) return work;
  try {
    const body = await readJsonBody(request);
    if (!body || typeof body !== "object" || Array.isArray(body)) {
      throw new RequestError("JSON body required");
    }
    const input = body as Record<string, unknown>;
    const messages = readMessages(input.messages);
    const maxTokens = parseMaxTokens(input.max_tokens);
    const { prompt, context } = messagesToPrompt(messages);
    if (!prompt) throw new RequestError("a user message is required");
    assertPromptBudget(prompt, context);
    const mode = modeFromModel(input.model);
    const result = await executeRoute({ mode, prompt, context, maxTokens });
    const created = Math.floor(Date.now() / 1000);
    const id = `chatcmpl-${randomUUID()}`;
    const model = typeof input.model === "string" && input.model ? input.model : "hybrid-router";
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

    if (input.stream === true) {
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
          "cache-control": "private, no-store",
          ...corsHeaders(request),
        },
      });
    }

    const response = json(request, payload);
    response.headers.set("cache-control", "private, no-store");
    return response;
  } catch (error) {
    return errorResponse(request, error);
  } finally {
    work.release();
  }
}
