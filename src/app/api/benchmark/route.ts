import { readBodyBytes } from "@/lib/body";
import { LIVE_BENCHMARK_CONFIRM, runBenchmark } from "@/lib/benchmark";
import { beginWork, errorResponse, guard, json, options, tooManyRequests } from "@/lib/http";
import { LIMITS } from "@/lib/limits";
import { acquireBenchmarkLock } from "@/lib/rate-limit";
import { RequestError } from "@/lib/validate";
import { requireViewer } from "@/lib/viewer";

export const runtime = "nodejs";

export function OPTIONS(request: Request) {
  return options(request);
}

async function readBenchmarkRequest(request: Request): Promise<{ live: boolean }> {
  const bytes = await readBodyBytes(request);
  if (bytes.byteLength === 0) return { live: false };
  let body: unknown;
  try {
    body = JSON.parse(new TextDecoder().decode(bytes)) as unknown;
  } catch {
    throw new RequestError("JSON body required");
  }
  if (!body || typeof body !== "object" || Array.isArray(body)) {
    throw new RequestError("JSON body required");
  }
  const input = body as { live?: unknown; confirm?: unknown };
  if (input.live !== true) return { live: false };
  if (input.confirm !== LIVE_BENCHMARK_CONFIRM) {
    throw new RequestError("Live benchmark requires explicit confirmation");
  }
  return { live: true };
}

export async function POST(request: Request) {
  const limited = guard(request, LIMITS.benchmarkRateLimit);
  if (limited) return limited;
  const denied = await requireViewer(request);
  if (denied) return denied;
  const unlock = acquireBenchmarkLock();
  if (!unlock) return tooManyRequests(request, 1);
  const work = beginWork(request);
  if (work instanceof Response) {
    unlock();
    return work;
  }
  try {
    const parsed = await readBenchmarkRequest(request);
    const report = await runBenchmark({ live: parsed.live });
    const response = json(request, report);
    response.headers.set("cache-control", "private, no-store");
    return response;
  } catch (error) {
    return errorResponse(request, error);
  } finally {
    work.release();
    unlock();
  }
}
