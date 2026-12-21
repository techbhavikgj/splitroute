import { estimatePlan } from "@/lib/assignments";
import { readJsonBody } from "@/lib/body";
import { getPreset } from "@/lib/presets";
import { applyPriceOverrides, priceForModel } from "@/lib/pricing";
import { cloudConfig } from "@/lib/config";
import { planRoute } from "@/lib/splitter";
import { errorResponse, guard, json, options } from "@/lib/http";
import { assertPromptBudget, parseRouteRequest } from "@/lib/validate";

export const runtime = "nodejs";

export function OPTIONS(request: Request) {
  return options(request);
}

export async function POST(request: Request) {
  const limited = guard(request, 60, "public");
  if (limited) return limited;
  try {
    const parsed = parseRouteRequest(await readJsonBody(request));
    const preset = parsed.presetId ? getPreset(parsed.presetId) : undefined;
    const prompt = parsed.prompt || preset?.prompt || "";
    const context = parsed.context || preset?.context || "";
    assertPromptBudget(prompt, context);
    const cloud = cloudConfig();
    const price = applyPriceOverrides(
      priceForModel(cloud?.model ?? "demo-frontier", cloud?.provider ?? "demo"),
    );
    const planned = estimatePlan(planRoute(prompt, context, parsed.mode), prompt, context, price);
    return json(request, planned);
  } catch (error) {
    return errorResponse(request, error);
  }
}
