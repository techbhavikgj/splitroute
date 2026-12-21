import { estimateTokens } from "./tokens";
import type { Classification, Complexity } from "./types";

const LIGHT_PATTERNS: { id: string; re: RegExp }[] = [
  { id: "summarize", re: /\b(summar(?:y|ize|ise)|tl;?dr|brief|digest|overview)\b/i },
  { id: "extract", re: /\b(extract|pull out|list|parse|identify|pick out)\b/i },
  { id: "rewrite", re: /\b(rewrite|rephrase|proofread|edit|polish|shorten|grammar)\b/i },
  { id: "format", re: /\b(format|bullet|markdown|json|csv|table|outline)\b/i },
  { id: "translate", re: /\b(translate|translation)\b/i },
  { id: "classify", re: /\b(classify|categor(?:y|ize|ise)|label|tag)\b/i },
  { id: "email", re: /\b(email|e-mail|slack message|reply)\b/i },
  { id: "boilerplate", re: /\b(boilerplate|scaffold|stub|template|rename)\b/i },
  { id: "qa", re: /\b(what is|who is|when did|define|explain briefly)\b/i },
];

const HEAVY_PATTERNS: { id: string; re: RegExp }[] = [
  { id: "design", re: /\b(design|architect(?:ure)?|system design)\b/i },
  { id: "prove", re: /\b(prove|proof|derive|theorem|formal)\b/i },
  { id: "strategy", re: /\b(strategy|trade-?offs?|recommend|negotiat)/i },
  { id: "debug", re: /\b(root cause|debug|diagnos|why did|failure mode)\b/i },
  { id: "security", re: /\b(security audit|threat model|vulnerab|exploit)\b/i },
  { id: "synthesize", re: /\b(synthesi[sz]e|research|literature|compare approaches)\b/i },
  { id: "legal", re: /\b(legal risk|liability|indemnif|compliance risk)\b/i },
  { id: "refactor", re: /\b(refactor|redesign|migrate|restructure)\b/i },
  { id: "optimize", re: /\b(optimi[sz]e|algorithm|complexity|distributed|consensus)\b/i },
  { id: "reason", re: /\b(reason|implications|analyze|analyse|evaluate|assess)\b/i },
];

const DOCUMENT_PATTERNS =
  /\b(contract|agreement|transcript|log file|logs|policy|report|paper|codebase|multi-file|pages?)\b/i;

function hits(text: string, patterns: { id: string; re: RegExp }[]): string[] {
  return patterns.filter((pattern) => pattern.re.test(text)).map((pattern) => pattern.id);
}

function clamp(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value));
}

export function classifyQuery(prompt: string, context = ""): Classification {
  const text = `${prompt}\n${context}`.trim();
  const estimatedTokens = estimateTokens(text);
  const lightIntents = hits(text, LIGHT_PATTERNS);
  const heavyIntents = hits(text, HEAVY_PATTERNS);
  const hasDocument =
    context.trim().length > 800 ||
    estimatedTokens > 700 ||
    DOCUMENT_PATTERNS.test(text) ||
    (text.match(/```/g) ?? []).length >= 2;
  const multiStep =
    /\b(first|then|finally|after that|step\s*\d)\b/i.test(prompt) ||
    (prompt.match(/\n\s*[-*\d]/g) ?? []).length >= 3 ||
    (lightIntents.length > 0 && heavyIntents.length > 0);

  let score = 18;
  score += clamp(Math.round(estimatedTokens / 80), 0, 28);
  score += heavyIntents.length * 11;
  score -= lightIntents.length * 6;
  if (multiStep) score += 12;
  if (hasDocument) score += 8;
  if (hasDocument && heavyIntents.length > 0) score += 10;
  if (prompt.trim().length < 80 && heavyIntents.length === 0) score -= 10;
  score = clamp(score, 0, 100);

  const reasons: string[] = [];
  if (lightIntents.length) reasons.push(`Routine intents: ${lightIntents.join(", ")}`);
  if (heavyIntents.length) reasons.push(`Reasoning intents: ${heavyIntents.join(", ")}`);
  if (hasDocument) reasons.push("Long or document-like context can be compressed locally");
  if (multiStep) reasons.push("The request has multiple steps");
  if (!reasons.length) reasons.push("Short request with no strong routing signals");

  let complexity: Complexity;
  const routineOnly =
    heavyIntents.length === 0 &&
    (lightIntents.length > 0 || score < 36) &&
    score < 48;
  const heavyOnly =
    heavyIntents.length > 0 &&
    lightIntents.length === 0 &&
    !hasDocument &&
    score >= 45;

  if (routineOnly) complexity = "light";
  else if (heavyOnly) complexity = "heavy";
  else complexity = "mixed";

  return {
    complexity,
    score,
    reasons,
    lightIntents,
    heavyIntents,
    estimatedTokens,
    hasDocument,
    multiStep,
  };
}
