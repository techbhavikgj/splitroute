import { describe, expect, it } from "vitest";
import { classifyQuery } from "../src/lib/classifier";
import { getPreset } from "../src/lib/presets";

describe("complexity classifier", () => {
  it("marks a short email rewrite as light", () => {
    const preset = getPreset("email-rewrite")!;
    const result = classifyQuery(preset.prompt, preset.context);
    expect(result.complexity).toBe("light");
    expect(result.lightIntents).toContain("rewrite");
  });

  it("marks a short factual question as light", () => {
    const result = classifyQuery(
      "What is a token in a large language model, and why do API bills count input and output tokens separately?",
    );
    expect(result.complexity).toBe("light");
  });

  it("marks a short architecture question as heavy", () => {
    const result = classifyQuery(
      "Design a consensus protocol for a distributed lock service and explain the tradeoffs versus a single leader.",
    );
    expect(result.complexity).toBe("heavy");
    expect(result.heavyIntents.length).toBeGreaterThan(0);
  });

  it("marks contract review with a long agreement as mixed", () => {
    const preset = getPreset("contract-review")!;
    const result = classifyQuery(preset.prompt, preset.context);
    expect(result.complexity).toBe("mixed");
    expect(result.hasDocument).toBe(true);
    expect(result.reasons.length).toBeGreaterThan(0);
  });

  it("marks log analysis as mixed because it combines extraction and root-cause reasoning", () => {
    const preset = getPreset("log-analysis")!;
    const result = classifyQuery(preset.prompt, preset.context);
    expect(result.complexity).toBe("mixed");
  });
});
