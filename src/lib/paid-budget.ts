import { LIMITS } from "./limits";

export interface PaidBudget {
  maxCalls: number;
  maxTokens: number;
  calls: number;
  tokens: number;
  exhausted: boolean;
  countSimulated: boolean;
}

export function createPaidBudget(
  maxCalls: number = LIMITS.benchmarkLiveMaxPaidCalls,
  maxTokens: number = LIMITS.benchmarkLiveMaxCloudTokens,
  countSimulated = false,
): PaidBudget {
  return { maxCalls, maxTokens, calls: 0, tokens: 0, exhausted: false, countSimulated };
}

export function canSpendPaidCall(budget: PaidBudget): boolean {
  return !budget.exhausted && budget.calls < budget.maxCalls && budget.tokens < budget.maxTokens;
}

export function recordPaidCall(budget: PaidBudget, tokens: number): void {
  budget.calls += 1;
  budget.tokens += Math.max(0, tokens);
  if (budget.calls >= budget.maxCalls || budget.tokens >= budget.maxTokens) {
    budget.exhausted = true;
  }
}
