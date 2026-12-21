import { LIMITS } from "./limits";

interface WindowState {
  count: number;
  resetAt: number;
}

export interface RateLimitResult {
  allowed: boolean;
  retryAfterSec: number;
}

export type RateBucket = "public" | "model";

const windows = new Map<string, WindowState>();
const globalWindows: Record<RateBucket, WindowState> = {
  public: { count: 0, resetAt: 0 },
  model: { count: 0, resetAt: 0 },
};
let inFlight = 0;
let benchmarkLocked = false;

const IP_PATTERN =
  /^(?:\d{1,3}(?:\.\d{1,3}){3}|[0-9a-fA-F:]+)$/;

function prune(now: number): void {
  if (windows.size < 2_000) return;
  for (const [key, state] of windows) {
    if (state.resetAt <= now) windows.delete(key);
  }
}

function hit(state: WindowState, limit: number, windowMs: number, now: number): RateLimitResult {
  if (state.resetAt <= now) {
    state.count = 1;
    state.resetAt = now + windowMs;
    return { allowed: true, retryAfterSec: 0 };
  }
  if (state.count >= limit) {
    return {
      allowed: false,
      retryAfterSec: Math.max(1, Math.ceil((state.resetAt - now) / 1000)),
    };
  }
  state.count += 1;
  return { allowed: true, retryAfterSec: 0 };
}

function validIp(value: string): boolean {
  return value.length > 0 && value.length <= 64 && IP_PATTERN.test(value);
}

/**
 * Rate-limit identity.
 * Client-supplied forwarding headers are ignored unless TRUST_PROXY=1.
 * Behind a trusted proxy, only the rightmost X-Forwarded-For hop is used,
 * because that is the address the proxy itself observed.
 */
export function clientKey(request: Request): string {
  if (process.env.TRUST_PROXY === "1") {
    const forwarded = request.headers.get("x-forwarded-for");
    if (forwarded) {
      const hops = forwarded
        .split(",")
        .map((hop) => hop.trim())
        .filter(Boolean);
      const rightmost = hops[hops.length - 1];
      if (rightmost && validIp(rightmost)) return rightmost;
    }
  }

  const socketAddress = socketAddressOf(request);
  if (socketAddress) return socketAddress;
  return "direct";
}

function socketAddressOf(request: Request): string | null {
  const candidate = request as Request & {
    ip?: unknown;
    socket?: { remoteAddress?: unknown };
  };
  const raw =
    (typeof candidate.socket?.remoteAddress === "string" && candidate.socket.remoteAddress) ||
    (typeof candidate.ip === "string" && candidate.ip) ||
    "";
  const normalized = raw.replace(/^::ffff:/, "");
  return validIp(normalized) ? normalized : null;
}

export function rateLimit(
  key: string,
  limit: number = LIMITS.clientRateLimit,
  windowMs: number = LIMITS.clientRateWindowMs,
  bucket: RateBucket = "model",
): RateLimitResult {
  const now = Date.now();
  prune(now);

  const globalWindow = globalWindows[bucket];
  if (globalWindow.resetAt <= now) {
    globalWindows[bucket] = { count: 0, resetAt: now + windowMs };
  }
  const activeGlobal = globalWindows[bucket];
  const globalLimit = bucket === "public" ? LIMITS.publicGlobalRateLimit : LIMITS.globalRateLimit;
  const globalResult = hit(activeGlobal, globalLimit, windowMs, now);
  if (!globalResult.allowed) return globalResult;

  const current = windows.get(key) ?? { count: 0, resetAt: 0 };
  const result = hit(current, limit, windowMs, now);
  windows.set(key, current);
  return result;
}

export function acquireWorkSlot(): (() => void) | null {
  if (inFlight >= LIMITS.globalConcurrency) return null;
  inFlight += 1;
  let released = false;
  return () => {
    if (released) return;
    released = true;
    inFlight = Math.max(0, inFlight - 1);
  };
}

export function acquireBenchmarkLock(): (() => void) | null {
  if (benchmarkLocked) return null;
  benchmarkLocked = true;
  let released = false;
  return () => {
    if (released) return;
    released = true;
    benchmarkLocked = false;
  };
}

export function resetRateLimitForTests(): void {
  windows.clear();
  globalWindows.public = { count: 0, resetAt: 0 };
  globalWindows.model = { count: 0, resetAt: 0 };
  inFlight = 0;
  benchmarkLocked = false;
}
