import { getPreset } from "@/lib/presets";
import { planRoute } from "@/lib/splitter";
import { errorResponse, guard, json, options } from "@/lib/http";
import { parseRouteRequest } from "@/lib/validate";

export const runtime = "nodejs";

export function OPTIONS(request: Request) {
  return options(request);
}

export async function POST(request: Request) {
  const limited = guard(request, 60);
  if (limited) return limited;
  try {
    const body = await request.json();
    const parsed = parseRouteRequest(body);
    const preset = parsed.presetId ? getPreset(parsed.presetId) : undefined;
    const prompt = parsed.prompt || preset?.prompt || "";
    const context = parsed.context || preset?.context || "";
    return json(request, planRoute(prompt, context, parsed.mode));
  } catch (error) {
    return errorResponse(request, error);
  }
}
