import { describe, expect, it } from "vitest";
import { getPreset } from "../src/lib/presets";
import { executeRoute } from "../src/lib/router";

describe("route execution", () => {
  it("runs hybrid contract review with local and cloud steps and a savings ledger", async () => {
    const preset = getPreset("contract-review")!;
    const result = await executeRoute({
      mode: "hybrid",
      prompt: preset.prompt,
      context: preset.context,
    });

    expect(result.answer.length).toBeGreaterThan(20);
    expect(result.steps.some((step) => step.target === "local")).toBe(true);
    expect(result.steps.some((step) => step.target === "cloud")).toBe(true);
    expect(result.ledger.cloudTokens).toBeGreaterThan(0);
    expect(result.ledger.localTokens).toBeGreaterThan(0);
    expect(result.ledger.cloudTokensSavedPct).toBeGreaterThan(0);
    expect(result.runtime.demoMode).toBe(true);

    const baseline = await executeRoute({
      mode: "cloud",
      prompt: preset.prompt,
      context: preset.context,
    });
    expect(result.ledger.cloudTokens).toBeLessThan(baseline.ledger.cloudTokens);
    expect(result.answer.toLowerCase()).toMatch(/negotiat|memo|liability/);
    expect(result.steps[0]?.output.toLowerCase()).toContain("brief");
  });

  it("spends zero cloud tokens in local-only mode", async () => {
    const preset = getPreset("email-rewrite")!;
    const result = await executeRoute({
      mode: "local",
      prompt: preset.prompt,
      context: preset.context,
    });
    expect(result.ledger.cloudTokens).toBe(0);
    expect(result.ledger.cloudCostUsd).toBe(0);
    expect(result.steps.every((step) => step.target === "local")).toBe(true);
  });

  it("uses only cloud tokens in full cloud mode", async () => {
    const result = await executeRoute({
      mode: "cloud",
      prompt: "What is a token?",
      context: "",
    });
    expect(result.steps).toHaveLength(1);
    expect(result.steps[0]?.target).toBe("cloud");
    expect(result.ledger.localTokens).toBe(0);
    expect(result.ledger.cloudTokens).toBeGreaterThan(0);
  });
});
