import { rejectOversizedBody } from "@/lib/body";
import { runBenchmark } from "@/lib/benchmark";
import { beginWork, errorResponse, guard, json, options } from "@/lib/http";
import { requireViewer } from "@/lib/viewer";

export const runtime = "nodejs";

export function OPTIONS(request: Request) {
  return options(request);
}

export async function POST(request: Request) {
  const limited = guard(request, 12);
  if (limited) return limited;
  const denied = await requireViewer(request);
  if (denied) return denied;
  const work = beginWork(request);
  if (work instanceof Response) return work;
  try {
    await rejectOversizedBody(request);
    const report = await runBenchmark();
    const response = json(request, report);
    response.headers.set("cache-control", "private, no-store");
    return response;
  } catch (error) {
    return errorResponse(request, error);
  } finally {
    work.release();
  }
}
