export type RouteMode = "hybrid" | "cloud" | "local";
export type StepTarget = "local" | "cloud";
export type Complexity = "light" | "mixed" | "heavy";
export type StepKind =
  | "answer"
  | "compress"
  | "extract"
  | "reason"
  | "format"
  | "full";

export type TaskType =
  | "extraction"
  | "summarization"
  | "formatting"
  | "classification"
  | "reasoning"
  | "coding"
  | "synthesis";

export interface StepAssignment {
  target: StepTarget;
  provider?: string;
  model?: string;
}

export interface TokenCostEstimate {
  inputTokens: number;
  outputTokens: number;
  totalTokens: number;
  costUsd: number;
}

export type ChatRole = "system" | "user" | "assistant" | "tool";

export interface ToolCall {
  id: string;
  type: "function";
  function: {
    name: string;
    arguments: string;
  };
}

export interface ToolDefinition {
  type: "function";
  function: {
    name: string;
    description?: string;
    parameters?: Record<string, unknown>;
  };
}

export type ToolChoice =
  | "none"
  | "auto"
  | "required"
  | { type: "function"; function: { name: string } };

export interface ChatMessage {
  role: ChatRole;
  content: string | null;
  name?: string;
  tool_call_id?: string;
  tool_calls?: ToolCall[];
}

export function messageText(message: { content?: string | null }): string {
  return typeof message.content === "string" ? message.content : "";
}

export interface PriceQuote {
  model: string;
  provider: string;
  inputPerMillion: number;
  outputPerMillion: number;
}

export interface Classification {
  complexity: Complexity;
  score: number;
  reasons: string[];
  lightIntents: string[];
  heavyIntents: string[];
  estimatedTokens: number;
  hasDocument: boolean;
  multiStep: boolean;
}

export interface PlannedStep {
  id: string;
  index: number;
  title: string;
  kind: StepKind;
  taskType: TaskType;
  description: string;
  target: StepTarget;
  suggestedTarget: StepTarget;
  instruction: string;
  rationale: string;
  complexity: Complexity;
  estimate: {
    local: TokenCostEstimate;
    cloud: TokenCostEstimate;
  };
}

export interface PlanEstimate {
  cloudTokens: number;
  localTokens: number;
  costUsd: number;
  fullCloudTokens: number;
  fullCloudCostUsd: number;
  cloudTokensSavedPct: number;
  costSavedPct: number;
}

export interface CloudProviderOption {
  id: string;
  provider: string;
  model: string;
  available: boolean;
  simulated: boolean;
}

export interface RoutePlan {
  mode: RouteMode;
  classification: Classification;
  steps: PlannedStep[];
  summary: string;
  estimate: PlanEstimate;
  cloudProviders: CloudProviderOption[];
}

export interface TokenUsage {
  inputTokens: number;
  outputTokens: number;
  totalTokens: number;
  estimated: boolean;
}

export interface StepTrace {
  id: string;
  index: number;
  title: string;
  kind: StepKind;
  target: StepTarget;
  rationale: string;
  model: string;
  provider: string;
  simulated: boolean;
  usage: TokenUsage;
  costUsd: number;
  latencyMs: number;
  output: string;
}

export interface Ledger {
  localInputTokens: number;
  localOutputTokens: number;
  localTokens: number;
  cloudInputTokens: number;
  cloudOutputTokens: number;
  cloudTokens: number;
  totalTokens: number;
  localCostUsd: number;
  cloudCostUsd: number;
  totalCostUsd: number;
  baselineCloudTokens: number;
  baselineCostUsd: number;
  baselineEstimated: boolean;
  cloudTokensSaved: number;
  cloudTokensSavedPct: number;
  costSavedUsd: number;
  costSavedPct: number;
  latencyMs: number;
}

export interface RouteResult {
  id: string;
  mode: RouteMode;
  plan: RoutePlan;
  answer: string;
  steps: StepTrace[];
  ledger: Ledger;
  runtime: RuntimeStatus;
  createdAt: string;
}

export interface RuntimeStatus {
  demoMode: boolean;
  local: {
    available: boolean;
    simulated: boolean;
    baseUrl: string;
    model: string;
  };
  cloud: {
    available: boolean;
    simulated: boolean;
    provider: string;
    model: string;
    price: PriceQuote;
  };
  cloudProviders: CloudProviderOption[];
}

export interface RouteRequest {
  mode?: RouteMode;
  prompt: string;
  context?: string;
  messages?: ChatMessage[];
  presetId?: string;
}
