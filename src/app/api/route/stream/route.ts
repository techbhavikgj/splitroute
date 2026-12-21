import { readJsonBody } from "@/lib/body";
import { executeRoute } from "@/lib/router";
import { beginWork, corsHeaders, errorResponse, guard, options } from "@/lib/http";
import { parseRouteRequest } from "@/lib/validate";

export const runtime = "nodejs";

export function OPTIONS(request: Request) {
  return options(request);
}

export async function POST(request: Request) {
  const limited = guard(request);
  if (limited) return limited;
  const work = beginWork(request);
  if (work instanceof Response) return work;
  try {
    const parsed = parseRouteRequest(await readJsonBody(request));
    const encoder = new TextEncoder();
    const stream = new ReadableStream({
      async start(controller) {
        const send = (event: string, data: unknown) => {
          controller.enqueue(encoder.encode(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`));
        };
        try {
          const result = await executeRoute(parsed, {
            onPlan: (plan) => send("plan", plan),
            onStep: (step) => send("step", step),
          });
          send("done", result);
        } catch (error) {
          const message = error instanceof Error ? error.message : "Route failed";
          send("error", { error: message });
        } finally {
          work.release();
          controller.close();
        }
      },
    });
    return new Response(stream, {
      headers: {
        "content-type": "text/event-stream; charset=utf-8",
        "cache-control": "no-cache, no-transform",
        connection: "keep-alive",
        ...corsHeaders(request),
      },
    });
  } catch (error) {
    work.release();
    return errorResponse(request, error);
  }
}
