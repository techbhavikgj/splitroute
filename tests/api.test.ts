import { beforeEach, describe, expect, it } from "vitest";
import { POST as benchmarkPost } from "../src/app/api/benchmark/route";
import { POST as planPost } from "../src/app/api/plan/route";
import { POST as routePost } from "../src/app/api/route/route";
import { GET as statusGet } from "../src/app/api/status/route";
import { POST as chatPost } from "../src/app/v1/chat/completions/route";
import { GET as modelsGet } from "../src/app/v1/models/route";
import { resetRateLimitForTests } from "../src/lib/rate-limit";

function jsonRequest(url: string, body: unknown) {
  return new Request(url, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
}

describe("API endpoints", () => {
  beforeEach(() => resetRateLimitForTests());

  it("reports demo runtime status", async () => {
    const response = await statusGet(new Request("http://localhost/api/status"));
    expect(response.status).toBe(200);
    const payload = await response.json();
    expect(payload.demoMode).toBe(true);
    expect(payload.presets.length).toBeGreaterThan(3);
  });

  it("previews a hybrid split", async () => {
    const response = await planPost(
      jsonRequest("http://localhost/api/plan", {
        mode: "hybrid",
        prompt:
          "Review this agreement. Extract the key clauses, then analyze risks and recommend a negotiation strategy.",
        context: "MASTER SERVICES AGREEMENT\n".repeat(80),
      }),
    );
    expect(response.status).toBe(200);
    const plan = await response.json();
    expect(plan.steps.length).toBeGreaterThan(1);
    expect(plan.steps.some((step: { target: string }) => step.target === "cloud")).toBe(true);
  });

  it("returns a full route trace", async () => {
    const response = await routePost(
      jsonRequest("http://localhost/api/route", {
        mode: "hybrid",
        prompt: "Rewrite this email so it is shorter and still mentions Friday.",
        context: "Please send the checklist by Friday.",
      }),
    );
    expect(response.status).toBe(200);
    const result = await response.json();
    expect(result.answer).toBeTruthy();
    expect(result.ledger).toBeTruthy();
    expect(result.steps.length).toBeGreaterThan(0);
    expect(result.mode).toBe("hybrid");
  });

  it("rejects an empty route request", async () => {
    const response = await routePost(jsonRequest("http://localhost/api/route", { mode: "hybrid" }));
    expect(response.status).toBe(400);
  });

  it("serves an OpenAI-compatible chat completion", async () => {
    const response = await chatPost(
      jsonRequest("http://localhost/v1/chat/completions", {
        model: "hybrid-router",
        messages: [{ role: "user", content: "What is a token in a language model?" }],
      }),
    );
    expect(response.status).toBe(200);
    const payload = await response.json();
    expect(payload.object).toBe("chat.completion");
    expect(payload.choices[0].message.role).toBe("assistant");
    expect(payload.choices[0].message.content.length).toBeGreaterThan(10);
    expect(payload.usage.total_tokens).toBeGreaterThan(0);
    expect(payload.splitroute.mode).toBe("hybrid");
  });

  it("rejects paid routes when no verified viewer is present", async () => {
    const previous = process.env.CURSOR_APP_ID;
    process.env.CURSOR_APP_ID = "app_test";
    try {
      const chat = await chatPost(
        jsonRequest("http://localhost/v1/chat/completions", {
          model: "hybrid-router",
          messages: [{ role: "user", content: "What is a token?" }],
        }),
      );
      const route = await routePost(
        jsonRequest("http://localhost/api/route", {
          mode: "hybrid",
          prompt: "What is a token?",
        }),
      );
      const benchmark = await benchmarkPost(
        new Request("http://localhost/api/benchmark", { method: "POST" }),
      );
      expect(chat.status).toBe(401);
      expect(route.status).toBe(401);
      expect(benchmark.status).toBe(401);
    } finally {
      if (previous == null) delete process.env.CURSOR_APP_ID;
      else process.env.CURSOR_APP_ID = previous;
    }
  });

  it("lists router models", async () => {
    const response = modelsGet(new Request("http://localhost/v1/models"));
    const payload = await response.json();
    expect(payload.data.map((model: { id: string }) => model.id)).toContain("hybrid-router");
  });

  it("runs hybrid, full cloud, and local-only playground routes", async () => {
    for (const mode of ["hybrid", "cloud", "local"] as const) {
      const response = await routePost(
        jsonRequest("http://localhost/api/route", {
          mode,
          prompt: "Rewrite this email so it is shorter and still mentions Friday.",
          context: "Please send the checklist by Friday.",
        }),
      );
      expect(response.status).toBe(200);
      const result = await response.json();
      expect(result.mode).toBe(mode);
      expect(result.answer.length).toBeGreaterThan(10);
      if (mode === "local") expect(result.ledger.cloudTokens).toBe(0);
      if (mode === "cloud") expect(result.ledger.localTokens).toBe(0);
    }
  });

  it("serves full-cloud and local-only chat completions", async () => {
    for (const model of ["full-cloud", "local-only"] as const) {
      const response = await chatPost(
        jsonRequest("http://localhost/v1/chat/completions", {
          model,
          messages: [{ role: "user", content: "What is a token in a language model?" }],
          max_tokens: 256,
        }),
      );
      expect(response.status).toBe(200);
      const payload = await response.json();
      expect(payload.object).toBe("chat.completion");
      expect(payload.splitroute.mode).toBe(model === "full-cloud" ? "cloud" : "local");
    }
  });

  it("runs the benchmark suite", async () => {
    const response = await benchmarkPost(
      new Request("http://localhost/api/benchmark", { method: "POST" }),
    );
    expect(response.status).toBe(200);
    const report = await response.json();
    expect(report.rows.length).toBeGreaterThan(3);
    expect(report.totals.cloudTokensSavedPct).toBeGreaterThan(0);
    expect(report.engine).toBe("demo");
    expect(report.paidCalls).toBe(0);
  });
});
