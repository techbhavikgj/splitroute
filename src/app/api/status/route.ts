import { getRuntimeStatus } from "@/lib/providers";
import { PRESETS } from "@/lib/presets";
import { errorResponse, guard, json, options } from "@/lib/http";

export const runtime = "nodejs";

export function OPTIONS(request: Request) {
  return options(request);
}

export async function GET(request: Request) {
  const limited = guard(request, 60, "public");
  if (limited) return limited;
  try {
    const status = await getRuntimeStatus();
    return json(request, {
      ...status,
      presets: PRESETS.map(({ id, title, blurb }) => ({ id, title, blurb })),
    });
  } catch (error) {
    return errorResponse(request, error);
  }
}
