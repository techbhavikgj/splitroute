import { runBenchmark } from "@/lib/benchmark";
import { errorResponse, guard, json, options } from "@/lib/http";

export const runtime = "nodejs";

export function OPTIONS(request: Request) {
  return options(request);
}

export async function POST(request: Request) {
  const limited = guard(request, 12);
  if (limited) return limited;
  try {
    const report = await runBenchmark();
    return json(request, report);
  } catch (error) {
    return errorResponse(request, error);
  }
}
