import { beforeEach, describe, expect, it } from "vitest";
import { POST as planPost } from "../src/app/api/plan/route";
import { POST as routePost } from "../src/app/api/route/route";
import { POST as streamPost } from "../src/app/api/route/stream/route";
import { getPreset } from "../src/lib/presets";
import { resetRateLimitForTests } from "../src/lib/rate-limit";

function jsonRequest(url: string, body: unknown) {
  return new Request(url, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
}

describe("plan and assign routing", () => {
  beforeEach(() => resetRateLimitForTests());

  it("returns task types, suggested targets, and estimates from /api/plan", async () => {
    const preset = getPreset("contract-review")!;
    const response = await planPost(
      jsonRequest("http://localhost/api/plan", {
        mode: "hybrid",
        prompt: preset.prompt,
        context: preset.context,
      }),
    );
    expect(response.status).toBe(200);
    const plan = await response.json();
    expect(plan.steps.length).toBeGreaterThan(1);
    expect(plan.steps.length).toBeLessThanOrEqual(6);
    for (const step of plan.steps) {
      expect(step.taskType).toMatch(
        /extraction|summarization|formatting|classification|reasoning|coding|synthesis/,
      );
      expect(step.suggestedTarget === "local" || step.suggestedTarget === "cloud").toBe(true);
      expect(step.estimate.local.totalTokens).toBeGreaterThan(0);
      expect(step.estimate.cloud.totalTokens).toBeGreaterThan(0);
      expect(step.description.length).toBeGreaterThan(10);
    }
    expect(plan.estimate.fullCloudTokens).toBeGreaterThan(0);
    expect(plan.cloudProviders.length).toBeGreaterThan(1);
  });

  it("honors per-step overrides on /api/route", async () => {
    const preset = getPreset("contract-review")!;
    const planned = await planPost(
      jsonRequest("http://localhost/api/plan", {
        mode: "hybrid",
        prompt: preset.prompt,
        context: preset.context,
      }),
    );
    const plan = await planned.json();
    const extract = plan.steps.find((step: { taskType: string }) => step.taskType === "extraction");
    const reason = plan.steps.find((step: { kind: string }) => step.kind === "reason");
    expect(extract?.target).toBe("local");
    expect(reason?.target).toBe("cloud");

    const response = await routePost(
      jsonRequest("http://localhost/api/route", {
        mode: "hybrid",
        prompt: preset.prompt,
        context: preset.context,
        stepAssignments: {
          [extract.id]: { target: "cloud", provider: "openai", model: "gpt-6.3-astra" },
          [reason.id]: { target: "local" },
        },
      }),
    );
    expect(response.status).toBe(200);
    const result = await response.json();
    const extractTrace = result.steps.find((step: { id: string }) => step.id === extract.id);
    const reasonTrace = result.steps.find((step: { id: string }) => step.id === reason.id);
    expect(extractTrace.target).toBe("cloud");
    expect(reasonTrace.target).toBe("local");
    expect(result.plan.steps.find((step: { id: string }) => step.id === extract.id).target).toBe("cloud");
  });

  it("accepts stepOverrides on the streaming route", async () => {
    const preset = getPreset("contract-review")!;
    const response = await streamPost(
      jsonRequest("http://localhost/api/route/stream", {
        mode: "hybrid",
        prompt: preset.prompt,
        context: preset.context,
        stepOverrides: {
          "step-1": { target: "cloud" },
        },
      }),
    );
    expect(response.status).toBe(200);
    const body = await response.text();
    expect(body).toContain("event: done");
    expect(body).toContain('"target":"cloud"');
  });

  it("rejects invalid step assignments with 400", async () => {
    const preset = getPreset("email-rewrite")!;
    const badTarget = await routePost(
      jsonRequest("http://localhost/api/route", {
        mode: "hybrid",
        prompt: preset.prompt,
        context: preset.context,
        stepAssignments: { "step-1": { target: "gpu" } },
      }),
    );
    expect(badTarget.status).toBe(400);

    const unknown = await routePost(
      jsonRequest("http://localhost/api/route", {
        mode: "hybrid",
        prompt: preset.prompt,
        context: preset.context,
        stepAssignments: { "step-6": { target: "cloud" } },
      }),
    );
    expect(unknown.status).toBe(400);

    const badProvider = await routePost(
      jsonRequest("http://localhost/api/route", {
        mode: "hybrid",
        prompt: preset.prompt,
        context: preset.context,
        stepAssignments: { "step-1": { target: "cloud", provider: "not-a-provider" } },
      }),
    );
    expect(badProvider.status).toBe(400);
  });
});
