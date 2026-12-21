import { beforeEach, describe, expect, it } from "vitest";
import { POST as benchmarkPost } from "../src/app/api/benchmark/route";
import { runBenchmark } from "../src/lib/benchmark";
import { LIMITS } from "../src/lib/limits";
import { canSpendPaidCall, createPaidBudget, recordPaidCall } from "../src/lib/paid-budget";
import { resetRateLimitForTests } from "../src/lib/rate-limit";

function benchmarkRequest(body?: unknown) {
  return new Request("http://localhost/api/benchmark", {
    method: "POST",
    headers: body ? { "content-type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
}

describe("benchmark paid-call controls", () => {
  beforeEach(() => resetRateLimitForTests());

  it("runs the default suite on the demo engine with zero paid calls", async () => {
    const report = await runBenchmark();
    expect(report.engine).toBe("demo");
    expect(report.demoMode).toBe(true);
    expect(report.paidCalls).toBe(0);
    expect(report.rows.length).toBe(6);
    expect(report.capReached).toBe(false);
  });

  it("stops a live-accounted run when the paid-call cap is reached", async () => {
    const report = await runBenchmark({
      forceLiveAccounting: true,
      maxPaidCalls: 2,
      maxTasks: 6,
    });
    expect(report.capReached).toBe(true);
    expect(report.paidCalls).toBeLessThanOrEqual(2);
    expect(report.rows.length).toBeLessThan(6);
    expect(report.capMessage).toMatch(/cap/i);
  });

  it("tracks the paid-call and token budget", () => {
    const budget = createPaidBudget(2, 100);
    expect(canSpendPaidCall(budget)).toBe(true);
    recordPaidCall(budget, 40);
    recordPaidCall(budget, 70);
    expect(budget.calls).toBe(2);
    expect(budget.exhausted).toBe(true);
    expect(canSpendPaidCall(budget)).toBe(false);
  });

  it("rejects a live benchmark without explicit confirmation", async () => {
    const response = await benchmarkPost(benchmarkRequest({ live: true }));
    expect(response.status).toBe(400);
    const payload = await response.json();
    expect(payload.error).toMatch(/confirmation/i);
  });

  it("keeps an unconfirmed live request from spending paid calls", async () => {
    const response = await benchmarkPost(benchmarkRequest({}));
    expect(response.status).toBe(200);
    const report = await response.json();
    expect(report.engine).toBe("demo");
    expect(report.paidCalls).toBe(0);
  });

  it("allows only one benchmark at a time", async () => {
    const first = benchmarkPost(benchmarkRequest());
    const second = benchmarkPost(benchmarkRequest());
    const responses = await Promise.all([first, second]);
    const statuses = responses.map((response) => response.status).sort();
    expect(statuses).toEqual([200, 429]);
    const limited = responses.find((response) => response.status === 429);
    expect(limited?.headers.get("Retry-After")).toBeTruthy();
  });

  it("rate-limits benchmark runs separately from other routes", async () => {
    for (let index = 0; index < LIMITS.benchmarkRateLimit; index += 1) {
      const response = await benchmarkPost(benchmarkRequest());
      expect(response.status).toBe(200);
    }
    const limited = await benchmarkPost(benchmarkRequest());
    expect(limited.status).toBe(429);
    expect(limited.headers.get("Retry-After")).toBeTruthy();
  });
});
