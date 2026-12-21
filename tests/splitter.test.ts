import { describe, expect, it } from "vitest";
import { getPreset } from "../src/lib/presets";
import { planRoute } from "../src/lib/splitter";

describe("task splitter", () => {
  it("keeps a light request on the local device in hybrid mode", () => {
    const preset = getPreset("email-rewrite")!;
    const plan = planRoute(preset.prompt, preset.context, "hybrid");
    expect(plan.steps).toHaveLength(1);
    expect(plan.steps[0]?.target).toBe("local");
  });

  it("sends a short heavy request to the cloud in hybrid mode", () => {
    const plan = planRoute(
      "Design a consensus protocol for a distributed lock service and explain the tradeoffs versus a single leader.",
      "",
      "hybrid",
    );
    expect(plan.classification.complexity).toBe("heavy");
    expect(plan.steps).toHaveLength(1);
    expect(plan.steps[0]?.target).toBe("cloud");
  });

  it("splits mixed document work into local prep and cloud reasoning", () => {
    const preset = getPreset("contract-review")!;
    const plan = planRoute(preset.prompt, preset.context, "hybrid");
    const targets = plan.steps.map((step) => step.target);
    expect(targets).toContain("local");
    expect(targets).toContain("cloud");
    expect(plan.steps.some((step) => step.kind === "compress")).toBe(true);
    expect(plan.steps.some((step) => step.kind === "reason" && step.target === "cloud")).toBe(true);
    expect(plan.steps.at(-1)?.kind).toBe("format");
  });

  it("sends the entire query to the cloud in full cloud mode", () => {
    const preset = getPreset("contract-review")!;
    const plan = planRoute(preset.prompt, preset.context, "cloud");
    expect(plan.steps).toHaveLength(1);
    expect(plan.steps[0]?.target).toBe("cloud");
    expect(plan.steps[0]?.kind).toBe("full");
  });

  it("keeps every planned step local in local-only mode", () => {
    const preset = getPreset("log-analysis")!;
    const plan = planRoute(preset.prompt, preset.context, "local");
    expect(plan.steps.length).toBeGreaterThan(1);
    expect(plan.steps.every((step) => step.target === "local")).toBe(true);
  });
});
