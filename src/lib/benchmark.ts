import { LIMITS } from "./limits";
import { BENCHMARK_IDS, getPreset } from "./presets";
import { executeRoute } from "./router";
import { RequestError } from "./validate";
import { percentSaved, roundUsd } from "./tokens";
import type { RouteResult } from "./types";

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
}

export async function runBenchmark(): Promise<BenchmarkReport> {
  const deadline = Date.now() + LIMITS.benchmarkTimeoutMs;
  const rows: BenchmarkRow[] = [];
  let demoMode = true;

  for (const id of BENCHMARK_IDS) {
    if (Date.now() > deadline) {
      throw new RequestError("Benchmark timed out", 504);
    }
    const preset = getPreset(id);
    if (!preset) continue;
    const [hybrid, cloud] = await Promise.all([
      executeRoute({ mode: "hybrid", prompt: preset.prompt, context: preset.context }),
      executeRoute({ mode: "cloud", prompt: preset.prompt, context: preset.context }),
    ]);
    demoMode = hybrid.runtime.demoMode || cloud.runtime.demoMode;
    rows.push({
      id,
      title: preset.title,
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
    });
  }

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
    demoMode,
  };
}
