import { executeRoute } from "@/lib/router";
import { errorResponse, guard, json, options } from "@/lib/http";
import { parseRouteRequest } from "@/lib/validate";

export const runtime = "nodejs";

export function OPTIONS(request: Request) {
  return options(request);
}

export async function POST(request: Request) {
  const limited = guard(request);
  if (limited) return limited;
  try {
    const parsed = parseRouteRequest(await request.json());
    const result = await executeRoute(parsed);
    return json(request, result);
  } catch (error) {
    return errorResponse(request, error);
  }
}
