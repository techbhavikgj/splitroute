import { readJsonBody } from "@/lib/body";
import { completionPayload, runChatCompletion, streamChatCompletion } from "@/lib/chat";
import { beginWork, corsHeaders, errorResponse, guard, json, options } from "@/lib/http";
import { parseChatRequest, RequestError } from "@/lib/validate";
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

  let streaming = false;
  try {
    const parsed = parseChatRequest(await readJsonBody(request));
    if (parsed.stream) {
      streaming = true;
      const encoder = new TextEncoder();
      const stream = new ReadableStream({
        async start(controller) {
          try {
            for await (const frame of streamChatCompletion(parsed)) {
              controller.enqueue(encoder.encode(frame));
            }
          } catch (error) {
            const message = error instanceof Error ? error.message : "Stream failed";
            controller.enqueue(
              encoder.encode(`data: ${JSON.stringify({ error: { message } })}\n\n`),
            );
          } finally {
            work.release();
            controller.close();
          }
        },
      });
      return new Response(stream, {
        headers: {
          "content-type": "text/event-stream; charset=utf-8",
          "cache-control": "private, no-store",
          connection: "keep-alive",
          ...corsHeaders(request),
        },
      });
    }

    const result = await runChatCompletion(parsed);
    const response = json(request, completionPayload(result));
    response.headers.set("cache-control", "private, no-store");
    return response;
  } catch (error) {
    if (error instanceof RequestError) return errorResponse(request, error);
    return errorResponse(request, error);
  } finally {
    if (!streaming) work.release();
  }
}
