export const LIMITS = {
  maxBodyBytes: 65_536,
  maxMessages: 16,
  maxMessageChars: 24_000,
  maxPromptChars: 48_000,
  maxTokens: 2_048,
  maxSteps: 6,
  stepTimeoutMs: 45_000,
  routeTimeoutMs: 90_000,
  benchmarkTimeoutMs: 120_000,
  providerTimeoutMs: 40_000,
  clientRateLimit: 40,
  clientRateWindowMs: 60_000,
  globalRateLimit: 180,
  publicRateLimit: 60,
  publicGlobalRateLimit: 120,
  globalConcurrency: 6,
  maxTools: 32,
  maxToolCalls: 16,
  maxToolArgumentChars: 8_000,
  maxToolSchemaChars: 8_000,
  benchmarkRateLimit: 2,
  benchmarkLiveMaxTasks: 2,
  benchmarkLiveMaxPaidCalls: 6,
  benchmarkLiveMaxCloudTokens: 12_000,
} as const;

export function clampMaxTokens(value: number | undefined, fallback: number): number {
  const chosen = value ?? fallback;
  if (!Number.isFinite(chosen)) return fallback;
  return Math.min(LIMITS.maxTokens, Math.max(1, Math.floor(chosen)));
}
