import { readJsonBody } from "@/lib/body";
import { beginWork, errorResponse, guard, json, options } from "@/lib/http";
import { executeRoute } from "@/lib/router";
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
    const result = await executeRoute(parsed);
    return json(request, result);
  } catch (error) {
    return errorResponse(request, error);
  } finally {
    work.release();
  }
}
