import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { GET as statusGet } from "../src/app/api/status/route";
import { guard } from "../src/lib/http";
import { clientKey, resetRateLimitForTests } from "../src/lib/rate-limit";

function requestWith(headers: Record<string, string>) {
  return new Request("http://localhost/api/status", { headers });
}

describe("rate limit identity", () => {
  const originalTrust = process.env.TRUST_PROXY;

  beforeEach(() => {
    resetRateLimitForTests();
    delete process.env.TRUST_PROXY;
  });

  afterEach(() => {
    if (originalTrust == null) delete process.env.TRUST_PROXY;
    else process.env.TRUST_PROXY = originalTrust;
    resetRateLimitForTests();
  });

  it("ignores forged forwarding headers when no trusted proxy is configured", () => {
    const first = clientKey(
      requestWith({
        "x-forwarded-for": "203.0.113.10, 198.51.100.20",
        "x-real-ip": "203.0.113.10",
      }),
    );
    const second = clientKey(
      requestWith({
        "x-forwarded-for": "203.0.113.99",
        "x-real-ip": "198.51.100.77",
        "cf-connecting-ip": "192.0.2.4",
      }),
    );
    expect(first).toBe("direct");
    expect(second).toBe("direct");
  });

  it("uses only the rightmost forwarded hop behind a trusted proxy", () => {
    process.env.TRUST_PROXY = "1";
    const key = clientKey(
      requestWith({ "x-forwarded-for": "203.0.113.10, 198.51.100.20" }),
    );
    expect(key).toBe("198.51.100.20");
  });

  it("returns 429 with Retry-After and does not let header rotation bypass the limit", async () => {
    let limited: Response | null = null;
    for (let index = 0; index < 4; index += 1) {
      const request = requestWith({
        "x-forwarded-for": `203.0.113.${index}`,
        "x-real-ip": `198.51.100.${index}`,
      });
      const result = guard(request, 3);
      if (result) limited = result;
    }
    expect(limited?.status).toBe(429);
    expect(limited?.headers.get("Retry-After")).toBeTruthy();
    const payload = await limited?.json();
    expect(payload.error).toMatch(/rate limit/i);
  });

  it("applies the same spoof-resistant limit on the status endpoint", async () => {
    let lastStatus = 200;
    for (let index = 0; index < 61; index += 1) {
      const response = await statusGet(
        requestWith({
          "x-forwarded-for": `192.0.2.${index % 200}`,
          "x-real-ip": `198.51.100.${index % 200}`,
        }),
      );
      lastStatus = response.status;
      if (response.status === 429) {
        expect(response.headers.get("Retry-After")).toBeTruthy();
        break;
      }
    }
    expect(lastStatus).toBe(429);
  });
});
