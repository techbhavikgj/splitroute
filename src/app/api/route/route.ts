import { readJsonBody } from "@/lib/body";
import { beginWork, errorResponse, guard, json, options } from "@/lib/http";
import { executeRoute } from "@/lib/router";
import { parseRouteRequest } from "@/lib/validate";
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
    const parsed = parseRouteRequest(await readJsonBody(request));
    const result = await executeRoute(parsed);
    const response = json(request, result);
    response.headers.set("cache-control", "private, no-store");
    return response;
  } catch (error) {
    return errorResponse(request, error);
  } finally {
    work.release();
  }
}
