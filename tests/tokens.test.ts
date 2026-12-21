import { describe, expect, it } from "vitest";
import { buildLedger, estimateFullCloudBaseline } from "../src/lib/router";
import { costUsd, estimateTokens, percentSaved, usageFromCounts } from "../src/lib/tokens";
import type { StepTrace } from "../src/lib/types";

function step(partial: Partial<StepTrace> & Pick<StepTrace, "target" | "usage" | "costUsd">): StepTrace {
  return {
    id: "step-1",
    index: 0,
    title: "step",
    kind: "answer",
    rationale: "",
    model: "test",
    provider: "test",
    simulated: true,
    latencyMs: 10,
    output: "ok",
    ...partial,
  };
}

describe("token and cost calculator", () => {
  it("estimates more tokens for longer text", () => {
    expect(estimateTokens("")).toBe(0);
    expect(estimateTokens("hello")).toBeGreaterThan(0);
    expect(estimateTokens("hello world, this is a longer sentence")).toBeGreaterThan(
      estimateTokens("hello"),
    );
  });

  it("prices cloud tokens from per-million rates", () => {
    const cost = costUsd(1_000_000, 500_000, { inputPerMillion: 8, outputPerMillion: 40 });
    expect(cost).toBe(28);
  });

  it("computes cloud token savings against a baseline", () => {
    expect(percentSaved(1000, 250)).toBe(75);
    expect(percentSaved(0, 10)).toBe(0);
    expect(percentSaved(100, 140)).toBe(0);
  });

  it("builds a ledger that separates local and cloud usage", () => {
    const ledger = buildLedger(
      [
        step({
          target: "local",
          usage: usageFromCounts(800, 200, true),
          costUsd: 0,
        }),
        step({
          target: "cloud",
          usage: usageFromCounts(300, 150, true),
          costUsd: costUsd(300, 150, { inputPerMillion: 8, outputPerMillion: 40 }),
        }),
      ],
      { tokens: 2000, costUsd: 0.04, estimated: true },
      420,
      { model: "demo-frontier", provider: "demo", inputPerMillion: 8, outputPerMillion: 40 },
    );

    expect(ledger.localTokens).toBe(1000);
    expect(ledger.cloudTokens).toBe(450);
    expect(ledger.cloudTokensSaved).toBe(1550);
    expect(ledger.cloudTokensSavedPct).toBe(77.5);
    expect(ledger.localCostUsd).toBe(0);
    expect(ledger.cloudCostUsd).toBeGreaterThan(0);
    expect(ledger.latencyMs).toBe(420);
  });

  it("estimates a full-cloud baseline from the raw prompt and context", () => {
    const baseline = estimateFullCloudBaseline("Summarize the agreement", "clause ".repeat(400), {
      model: "demo-frontier",
      provider: "demo",
      inputPerMillion: 8,
      outputPerMillion: 40,
    });
    expect(baseline.estimated).toBe(true);
    expect(baseline.tokens).toBeGreaterThan(400);
    expect(baseline.costUsd).toBeGreaterThan(0);
  });
});
