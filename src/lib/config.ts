export type CloudProviderName = "openai" | "anthropic" | "xai" | "openrouter";

export interface LocalConfig {
  baseUrl: string;
  model: string;
  apiKey: string;
}

export interface CloudConfig {
  provider: CloudProviderName;
  model: string;
  apiKey: string;
  baseUrl: string;
}

function trimSlash(url: string): string {
  return url.replace(/\/+$/, "");
}

export function localConfig(): LocalConfig {
  return {
    baseUrl: trimSlash(process.env.LOCAL_BASE_URL || "http://127.0.0.1:11434/v1"),
    model: process.env.LOCAL_MODEL || "llama3.2",
    apiKey: process.env.LOCAL_API_KEY || "",
  };
}

function providerKey(provider: CloudProviderName): string {
  switch (provider) {
    case "openai":
      return process.env.OPENAI_API_KEY || "";
    case "anthropic":
      return process.env.ANTHROPIC_API_KEY || "";
    case "xai":
      return process.env.XAI_API_KEY || "";
    case "openrouter":
      return process.env.OPENROUTER_API_KEY || "";
  }
}

export function configuredCloudProvider(): CloudProviderName | null {
  const requested = (process.env.CLOUD_PROVIDER || "auto").toLowerCase();
  const order: CloudProviderName[] = ["openai", "anthropic", "xai", "openrouter"];
  if (requested !== "auto" && order.includes(requested as CloudProviderName)) {
    const provider = requested as CloudProviderName;
    return providerKey(provider) ? provider : null;
  }
  return order.find((provider) => providerKey(provider)) ?? null;
}

export function cloudConfigFor(provider: CloudProviderName): CloudConfig | null {
  const apiKey = providerKey(provider);
  if (!apiKey) return null;
  return cloudConfigFrom(provider, apiKey);
}

export function defaultCloudModel(provider: CloudProviderName): string {
  switch (provider) {
    case "openai":
      return process.env.OPENAI_MODEL || "gpt-6.3-astra";
    case "anthropic":
      return process.env.ANTHROPIC_MODEL || "claude-sonnet-5-5";
    case "xai":
      return process.env.XAI_MODEL || "grok-4.7";
    case "openrouter":
      return process.env.OPENROUTER_MODEL || "openai/gpt-6.2-sol";
  }
}

function cloudConfigFrom(provider: CloudProviderName, apiKey: string): CloudConfig {
  switch (provider) {
    case "openai":
      return {
        provider,
        apiKey,
        model: defaultCloudModel(provider),
        baseUrl: trimSlash(process.env.OPENAI_BASE_URL || "https://api.openai.com/v1"),
      };
    case "anthropic":
      return {
        provider,
        apiKey,
        model: defaultCloudModel(provider),
        baseUrl: "https://api.anthropic.com/v1",
      };
    case "xai":
      return {
        provider,
        apiKey,
        model: defaultCloudModel(provider),
        baseUrl: trimSlash(process.env.XAI_BASE_URL || "https://api.x.ai/v1"),
      };
    case "openrouter":
      return {
        provider,
        apiKey,
        model: defaultCloudModel(provider),
        baseUrl: trimSlash(process.env.OPENROUTER_BASE_URL || "https://openrouter.ai/api/v1"),
      };
  }
}

export function cloudConfig(): CloudConfig | null {
  const provider = configuredCloudProvider();
  if (!provider) return null;
  return cloudConfigFor(provider);
}

export function demoFallbackEnabled(): boolean {
  return process.env.DEMO_FALLBACK !== "0";
}

export function maxPromptChars(): number {
  const raw = Number(process.env.MAX_PROMPT_CHARS || 48000);
  if (!Number.isFinite(raw)) return 48000;
  return Math.min(48000, Math.max(1000, Math.floor(raw)));
}
