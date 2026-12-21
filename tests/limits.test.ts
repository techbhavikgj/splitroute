import { beforeEach, describe, expect, it } from "vitest";
import { POST as benchmarkPost } from "../src/app/api/benchmark/route";
import { POST as planPost } from "../src/app/api/plan/route";
import { POST as routePost } from "../src/app/api/route/route";
import { POST as chatPost } from "../src/app/v1/chat/completions/route";
import { LIMITS } from "../src/lib/limits";
import { resetRateLimitForTests } from "../src/lib/rate-limit";
import { planRoute } from "../src/lib/splitter";

function jsonRequest(url: string, body: unknown, headers: Record<string, string> = {}) {
  return new Request(url, {
    method: "POST",
    headers: { "content-type": "application/json", ...headers },
    body: typeof body === "string" ? body : JSON.stringify(body),
  });
}

describe("request limits", () => {
  beforeEach(() => resetRateLimitForTests());

  it("rejects an oversized chat body with 413 before routing", async () => {
    const response = await chatPost(
      jsonRequest("http://localhost/v1/chat/completions", "x".repeat(LIMITS.maxBodyBytes + 10)),
    );
    expect(response.status).toBe(413);
    const payload = await response.json();
    expect(payload.error).toMatch(/too large/i);
  });

  it("rejects too many chat messages", async () => {
    const messages = Array.from({ length: LIMITS.maxMessages + 1 }, (_, index) => ({
      role: "user",
      content: `message ${index}`,
    }));
    const response = await chatPost(
      jsonRequest("http://localhost/v1/chat/completions", { messages }),
    );
    expect(response.status).toBe(400);
  });

  it("rejects an overly long chat message", async () => {
    const response = await chatPost(
      jsonRequest("http://localhost/v1/chat/completions", {
        messages: [{ role: "user", content: "a".repeat(LIMITS.maxMessageChars + 1) }],
      }),
    );
    expect(response.status).toBe(400);
  });

  it("rejects max_tokens above the cap", async () => {
    const response = await chatPost(
      jsonRequest("http://localhost/v1/chat/completions", {
        messages: [{ role: "user", content: "What is a token?" }],
        max_tokens: LIMITS.maxTokens + 1,
      }),
    );
    expect(response.status).toBe(400);
    const payload = await response.json();
    expect(payload.error).toMatch(/max_tokens/);
  });

  it("rejects malformed chat JSON and invalid message content", async () => {
    const malformed = await chatPost(
      jsonRequest("http://localhost/v1/chat/completions", "{not-json"),
    );
    expect(malformed.status).toBe(400);

    const invalid = await chatPost(
      jsonRequest("http://localhost/v1/chat/completions", {
        messages: [{ role: "user", content: { text: "nope" } }],
      }),
    );
    expect(invalid.status).toBe(400);
  });

  it("rejects oversized playground route and plan bodies", async () => {
    const huge = "y".repeat(LIMITS.maxBodyBytes + 20);
    const route = await routePost(jsonRequest("http://localhost/api/route", huge));
    const plan = await planPost(jsonRequest("http://localhost/api/plan", huge));
    expect(route.status).toBe(413);
    expect(plan.status).toBe(413);
  });

  it("rejects a playground prompt that exceeds the character budget", async () => {
    const response = await routePost(
      jsonRequest("http://localhost/api/route", {
        mode: "hybrid",
        prompt: "Summarize this.",
        context: "c".repeat(LIMITS.maxPromptChars),
      }),
    );
    expect(response.status).toBe(400);
  });

  it("rejects an oversized benchmark body", async () => {
    const response = await benchmarkPost(
      jsonRequest("http://localhost/api/benchmark", "z".repeat(LIMITS.maxBodyBytes + 5)),
    );
    expect(response.status).toBe(413);
  });

  it("keeps hybrid decomposition within the step cap", () => {
    const plan = planRoute(
      "Review this agreement. Extract clauses, then analyze risks and format a memo.",
      "MASTER SERVICES AGREEMENT ".repeat(40),
      "hybrid",
    );
    expect(plan.steps.length).toBeGreaterThan(0);
    expect(plan.steps.length).toBeLessThanOrEqual(LIMITS.maxSteps);
  });
});
