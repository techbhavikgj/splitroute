import type { PriceQuote, TokenUsage } from "./types";

const WORD = /[A-Za-z0-9_]+/g;

/** Approximate tokenizer used when a provider does not return usage. */
export function estimateTokens(text: string): number {
  if (!text) return 0;
  const trimmed = text.trim();
  if (!trimmed) return 0;

  let tokens = 0;
  const words = trimmed.match(WORD) ?? [];
  for (const word of words) {
    tokens += Math.max(1, Math.ceil(word.length / 4));
  }

  const symbols = trimmed.replace(WORD, " ").replace(/\s+/g, "");
  tokens += symbols.length;

  const newlines = (trimmed.match(/\n/g) ?? []).length;
  tokens += Math.ceil(newlines / 2);

  return Math.max(1, tokens);
}

export function estimateMessagesTokens(
  messages: { role: string; content?: string | null; tool_calls?: { function?: { name?: string; arguments?: string } }[] }[],
): number {
  return messages.reduce((sum, message) => {
    const toolText = (message.tool_calls ?? [])
      .map((call) => `${call.function?.name ?? ""} ${call.function?.arguments ?? ""}`)
      .join(" ");
    return (
      sum +
      4 +
      estimateTokens(message.role) +
      estimateTokens(message.content ?? "") +
      estimateTokens(toolText)
    );
  }, 2);
}

export function usageFromCounts(
  inputTokens: number,
  outputTokens: number,
  estimated: boolean,
): TokenUsage {
  const input = Math.max(0, Math.round(inputTokens));
  const output = Math.max(0, Math.round(outputTokens));
  return {
    inputTokens: input,
    outputTokens: output,
    totalTokens: input + output,
    estimated,
  };
}

export function costUsd(
  inputTokens: number,
  outputTokens: number,
  price: Pick<PriceQuote, "inputPerMillion" | "outputPerMillion">,
): number {
  const input = (Math.max(0, inputTokens) * price.inputPerMillion) / 1_000_000;
  const output = (Math.max(0, outputTokens) * price.outputPerMillion) / 1_000_000;
  return roundUsd(input + output);
}

export function roundUsd(value: number): number {
  return Math.round(value * 1_000_000) / 1_000_000;
}

export function percentSaved(baseline: number, actual: number): number {
  if (baseline <= 0) return 0;
  const saved = ((baseline - actual) / baseline) * 100;
  return Math.round(Math.max(0, saved) * 10) / 10;
}

export function formatUsd(value: number): string {
  if (value === 0) return "$0.00";
  if (value < 0.01) return `$${value.toFixed(4)}`;
  return `$${value.toFixed(4)}`;
}

export function formatTokens(value: number): string {
  return new Intl.NumberFormat("en-US").format(Math.round(value));
}
