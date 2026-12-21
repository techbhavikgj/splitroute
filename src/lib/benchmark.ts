import { LIMITS } from "./limits";
import { createPaidBudget, type PaidBudget } from "./paid-budget";
import { BENCHMARK_IDS, getPreset } from "./presets";
import { cloudConfig } from "./config";
import { executeRoute } from "./router";
import { RequestError } from "./validate";
import { percentSaved, roundUsd } from "./tokens";
import type { RouteResult } from "./types";

export const LIVE_BENCHMARK_CONFIRM = "run-live-benchmark";

export interface BenchmarkRow {
  id: string;
  title: string;
  hybrid: Pick<RouteResult, "ledger" | "answer"> & { cloudTokens: number; costUsd: number; latencyMs: number };
  cloud: { cloudTokens: number; costUsd: number; latencyMs: number };
  cloudTokensSaved: number;
  cloudTokensSavedPct: number;
  costSavedPct: number;
}

export interface BenchmarkReport {
  rows: BenchmarkRow[];
  totals: {
    hybridCloudTokens: number;
    fullCloudTokens: number;
    hybridCostUsd: number;
    fullCloudCostUsd: number;
    cloudTokensSavedPct: number;
    costSavedPct: number;
    hybridLatencyMs: number;
    fullCloudLatencyMs: number;
  };
  demoMode: boolean;
  engine: "demo" | "live";
  paidCalls: number;
  paidCloudTokens: number;
  capReached: boolean;
  capMessage: string | null;
  liveAvailable: boolean;
}

export interface BenchmarkOptions {
  live?: boolean;
  maxPaidCalls?: number;
  maxCloudTokens?: number;
  maxTasks?: number;
  /** Test-only: count simulated cloud calls against the live cap. */
  forceLiveAccounting?: boolean;
}

function rowFrom(id: string, title: string, hybrid: RouteResult, cloud: RouteResult): BenchmarkRow {
  return {
    id,
    title,
    hybrid: {
      ledger: hybrid.ledger,
      answer: hybrid.answer,
      cloudTokens: hybrid.ledger.cloudTokens,
      costUsd: hybrid.ledger.cloudCostUsd,
      latencyMs: hybrid.ledger.latencyMs,
    },
    cloud: {
      cloudTokens: cloud.ledger.cloudTokens,
      costUsd: cloud.ledger.cloudCostUsd,
      latencyMs: cloud.ledger.latencyMs,
    },
    cloudTokensSaved: Math.max(0, cloud.ledger.cloudTokens - hybrid.ledger.cloudTokens),
    cloudTokensSavedPct: percentSaved(cloud.ledger.cloudTokens, hybrid.ledger.cloudTokens),
    costSavedPct: percentSaved(cloud.ledger.cloudCostUsd, hybrid.ledger.cloudCostUsd),
  };
}

function summarize(
  rows: BenchmarkRow[],
  meta: Omit<BenchmarkReport, "rows" | "totals">,
): BenchmarkReport {
  const hybridCloudTokens = rows.reduce((sum, row) => sum + row.hybrid.cloudTokens, 0);
  const fullCloudTokens = rows.reduce((sum, row) => sum + row.cloud.cloudTokens, 0);
  const hybridCostUsd = roundUsd(rows.reduce((sum, row) => sum + row.hybrid.costUsd, 0));
  const fullCloudCostUsd = roundUsd(rows.reduce((sum, row) => sum + row.cloud.costUsd, 0));
  return {
    rows,
    totals: {
      hybridCloudTokens,
      fullCloudTokens,
      hybridCostUsd,
      fullCloudCostUsd,
      cloudTokensSavedPct: percentSaved(fullCloudTokens, hybridCloudTokens),
      costSavedPct: percentSaved(fullCloudCostUsd, hybridCostUsd),
      hybridLatencyMs: rows.reduce((sum, row) => sum + row.hybrid.latencyMs, 0),
      fullCloudLatencyMs: rows.reduce((sum, row) => sum + row.cloud.latencyMs, 0),
    },
    ...meta,
  };
}

export async function runBenchmark(options: BenchmarkOptions = {}): Promise<BenchmarkReport> {
  const liveAvailable = Boolean(cloudConfig());
  const live = (Boolean(options.live) && liveAvailable) || Boolean(options.forceLiveAccounting);
  const budget: PaidBudget | undefined = live
    ? createPaidBudget(
        options.maxPaidCalls ?? LIMITS.benchmarkLiveMaxPaidCalls,
        options.maxCloudTokens ?? LIMITS.benchmarkLiveMaxCloudTokens,
        Boolean(options.forceLiveAccounting),
      )
    : undefined;
  const taskLimit = live
    ? Math.min(options.maxTasks ?? LIMITS.benchmarkLiveMaxTasks, BENCHMARK_IDS.length)
    : BENCHMARK_IDS.length;
  const deadline = Date.now() + LIMITS.benchmarkTimeoutMs;
  const rows: BenchmarkRow[] = [];
  let capReached = false;
  let capMessage: string | null = null;

  if (options.live && !liveAvailable) {
    capMessage = "Live providers are not configured, so this benchmark ran on the demo engine with no paid calls.";
  }

  for (const id of BENCHMARK_IDS.slice(0, taskLimit)) {
    if (Date.now() > deadline) {
      throw new RequestError("Benchmark timed out", 504);
    }
    if (budget?.exhausted) {
      capReached = true;
      capMessage = "Live benchmark stopped because the paid-call or token cap was reached.";
      break;
    }
    const preset = getPreset(id);
    if (!preset) continue;
    try {
      const run = {
        simulate: !live,
        budget,
      };
      const hybrid = await executeRoute(
        { mode: "hybrid", prompt: preset.prompt, context: preset.context },
        run,
      );
      const cloud = await executeRoute(
        { mode: "cloud", prompt: preset.prompt, context: preset.context },
        run,
      );
      rows.push(rowFrom(id, preset.title, hybrid, cloud));
    } catch (error) {
      if (error instanceof RequestError && error.status === 429) {
        capReached = true;
        capMessage = "Live benchmark stopped because the paid-call or token cap was reached.";
        break;
      }
      throw error;
    }
  }

  if (live && BENCHMARK_IDS.length > taskLimit && !capReached) {
    capReached = true;
    capMessage = `Live benchmark ran ${taskLimit} of ${BENCHMARK_IDS.length} tasks to stay within the paid-call cap.`;
  }

  return summarize(rows, {
    demoMode: !live,
    engine: live ? "live" : "demo",
    paidCalls: budget?.calls ?? 0,
    paidCloudTokens: budget?.tokens ?? 0,
    capReached,
    capMessage,
    liveAvailable,
  });
}
