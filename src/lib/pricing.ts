import type { PriceQuote } from "./types";

/**
 * Standard list prices in USD per 1M tokens, checked against public
 * provider pages in December 2026. Override with env vars when a
 * contract rate differs. Local inference is billed at $0.
 */
export const PRICE_TABLE: Record<string, PriceQuote> = {
  "gpt-6.3-astra": {
    model: "gpt-6.3-astra",
    provider: "openai",
    inputPerMillion: 8,
    outputPerMillion: 40,
  },
  "gpt-6.2-sol": {
    model: "gpt-6.2-sol",
    provider: "openai",
    inputPerMillion: 2,
    outputPerMillion: 10,
  },
  "gpt-4o": {
    model: "gpt-4o",
    provider: "openai",
    inputPerMillion: 2.5,
    outputPerMillion: 10,
  },
  "claude-sonnet-5-5": {
    model: "claude-sonnet-5-5",
    provider: "anthropic",
    inputPerMillion: 2,
    outputPerMillion: 10,
  },
  "claude-sonnet-4-6": {
    model: "claude-sonnet-4-6",
    provider: "anthropic",
    inputPerMillion: 3,
    outputPerMillion: 15,
  },
  "grok-4.7": {
    model: "grok-4.7",
    provider: "xai",
    inputPerMillion: 2,
    outputPerMillion: 6,
  },
  "grok-4.3": {
    model: "grok-4.3",
    provider: "xai",
    inputPerMillion: 1.25,
    outputPerMillion: 2.5,
  },
  "demo-frontier": {
    model: "demo-frontier",
    provider: "demo",
    inputPerMillion: 8,
    outputPerMillion: 40,
  },
  "demo-local-8b": {
    model: "demo-local-8b",
    provider: "demo",
    inputPerMillion: 0,
    outputPerMillion: 0,
  },
};

export const LOCAL_PRICE: PriceQuote = {
  model: "local",
  provider: "local",
  inputPerMillion: 0,
  outputPerMillion: 0,
};

export function priceForModel(model: string, provider: string): PriceQuote {
  const direct = PRICE_TABLE[model];
  if (direct) return { ...direct, provider };
  const lowered = model.toLowerCase();
  const match = Object.values(PRICE_TABLE).find((quote) =>
    lowered.includes(quote.model.toLowerCase()),
  );
  if (match) return { ...match, model, provider };
  return {
    model,
    provider,
    inputPerMillion: 8,
    outputPerMillion: 40,
  };
}

export function applyPriceOverrides(quote: PriceQuote): PriceQuote {
  const input = Number(process.env.CLOUD_INPUT_PRICE_PER_MILLION);
  const output = Number(process.env.CLOUD_OUTPUT_PRICE_PER_MILLION);
  return {
    ...quote,
    inputPerMillion: Number.isFinite(input) && input >= 0 ? input : quote.inputPerMillion,
    outputPerMillion:
      Number.isFinite(output) && output >= 0 ? output : quote.outputPerMillion,
  };
}
