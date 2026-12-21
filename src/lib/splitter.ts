import { classifyQuery } from "./classifier";
import { LIMITS } from "./limits";
import type {
  Classification,
  PlannedStep,
  RouteMode,
  RoutePlan,
  StepKind,
  StepTarget,
  TaskType,
} from "./types";

const EMPTY_ESTIMATE = { inputTokens: 0, outputTokens: 0, totalTokens: 0, costUsd: 0 };

function taskTypeFor(kind: StepKind, classification: Classification, prompt: string): TaskType {
  if (kind === "compress") return "summarization";
  if (kind === "extract") return "extraction";
  if (kind === "format") return "formatting";
  if (/\b(refactor|function|typescript|javascript|code|bug|implement)\b/i.test(prompt)) return "coding";
  if (classification.lightIntents.includes("classify")) return "classification";
  if (kind === "reason" && classification.heavyIntents.includes("synthesize")) return "synthesis";
  if (kind === "full" || kind === "reason") return "reasoning";
  if (classification.lightIntents.includes("summarize")) return "summarization";
  if (classification.lightIntents.includes("extract")) return "extraction";
  if (classification.lightIntents.includes("format") || classification.lightIntents.includes("rewrite")) {
    return "formatting";
  }
  return "summarization";
}

function step(
  index: number,
  title: string,
  kind: StepKind,
  target: StepTarget,
  instruction: string,
  rationale: string,
  classification: Classification,
  prompt: string,
): PlannedStep {
  return {
    id: `step-${index + 1}`,
    index,
    title,
    kind,
    taskType: taskTypeFor(kind, classification, prompt),
    description: instruction,
    target,
    suggestedTarget: target,
    instruction,
    rationale,
    complexity: classification.complexity,
    estimate: { local: EMPTY_ESTIMATE, cloud: EMPTY_ESTIMATE },
  };
}

function wantsFormattedOutput(prompt: string): boolean {
  return /\b(format|markdown|report|memo|email|json|table|diff|checklist|rewrite)\b/i.test(
    prompt,
  );
}

function hybridSteps(prompt: string, context: string): PlannedStep[] {
  const classification = classifyQuery(prompt, context);
  const steps: PlannedStep[] = [];
  const make = (
    index: number,
    title: string,
    kind: StepKind,
    target: StepTarget,
    instruction: string,
    rationale: string,
  ) => step(index, title, kind, target, instruction, rationale, classification, prompt);

  if (classification.complexity === "light") {
    steps.push(
      make(
        0,
        "Answer on the local device",
        "answer",
        "local",
        "Answer the user request directly. Keep the response complete and concise.",
        "The classifier marked this as routine work a local model can finish.",
      ),
    );
    return steps;
  }

  if (classification.complexity === "heavy" && !classification.hasDocument) {
    steps.push(
      make(
        0,
        "Frontier reasoning",
        "reason",
        "cloud",
        "Solve the request with careful reasoning. Show the conclusion and the key tradeoffs.",
        "The request is short and reasoning-heavy, so splitting would not save meaningful context tokens.",
      ),
    );
    return steps;
  }

  let index = 0;
  if (classification.hasDocument || context.trim().length > 0) {
    steps.push(
      make(
        index,
        "Compress source material",
        "compress",
        "local",
        "Read the user request and source material. Produce a compact brief under 180 words: purpose, parties or components, constraints, and the facts a later reasoning step must not lose. Do not give the final recommendation yet.",
        "Large context is summarized on-device so the cloud model is not billed for the raw document.",
      ),
    );
    index += 1;
  }

  if (
    classification.lightIntents.includes("extract") ||
    classification.lightIntents.includes("summarize") ||
    classification.hasDocument
  ) {
    steps.push(
      make(
        index,
        "Extract structured facts",
        "extract",
        "local",
        "Extract the structured facts, clauses, symbols, errors, or claims needed to answer the request. Use at most 10 terse bullets and stay under 160 words. Do not write the final analysis.",
        "Extraction and listing are routine local tasks.",
      ),
    );
    index += 1;
  }

  steps.push(
    make(
      index,
      "Frontier reasoning and synthesis",
      "reason",
      "cloud",
      "Using the original request and the local notes, do the hard reasoning: tradeoffs, risks, design choices, or synthesis. Produce the substantive answer.",
      "Only the compressed notes and the reasoning task are sent to the frontier model.",
    ),
  );
  index += 1;

  if (wantsFormattedOutput(prompt) || classification.lightIntents.includes("format")) {
    steps.push(
      make(
        index,
        "Format the deliverable",
        "format",
        "local",
        "Turn the reasoning notes into the final deliverable the user asked for. Preserve every conclusion from the cloud step. Do not add new claims.",
        "Formatting, cleanup, and presentation stay on the local device.",
      ),
    );
  }

  return steps;
}

export function planRoute(
  prompt: string,
  context = "",
  mode: RouteMode = "hybrid",
): RoutePlan {
  const classification = classifyQuery(prompt, context);

  if (mode === "cloud") {
    return {
      mode,
      classification,
      summary: "Full Cloud sends the entire query and context to the frontier model.",
      steps: [
        step(
          0,
          "Full query on the cloud frontier model",
          "full",
          "cloud",
          "Answer the user request in full, using all provided context.",
          "Baseline path: no local offload.",
          classification,
          prompt,
        ),
      ],
      estimate: {
        cloudTokens: 0,
        localTokens: 0,
        costUsd: 0,
        fullCloudTokens: 0,
        fullCloudCostUsd: 0,
        cloudTokensSavedPct: 0,
        costSavedPct: 0,
      },
      cloudProviders: [],
    };
  }

  const steps = hybridSteps(prompt, context).map((planned, index) => {
    if (mode === "local") {
      return {
        ...planned,
        index,
        id: `step-${index + 1}`,
        target: "local" as const,
        rationale:
          planned.target === "cloud"
            ? "Local Only keeps this reasoning step on-device and spends zero cloud tokens."
            : planned.rationale,
      };
    }
    return { ...planned, index, id: `step-${index + 1}` };
  });

  const localCount = steps.filter((item) => item.target === "local").length;
  const cloudCount = steps.filter((item) => item.target === "cloud").length;
  const summary =
    mode === "local"
      ? `Local Only runs all ${steps.length} step${steps.length === 1 ? "" : "s"} on the local model.`
      : cloudCount === 0
        ? "Hybrid keeps this request entirely on the local device."
        : localCount === 0
          ? "Hybrid sends this request to the cloud frontier model."
          : `Hybrid runs ${localCount} local step${localCount === 1 ? "" : "s"} and ${cloudCount} cloud step${cloudCount === 1 ? "" : "s"}.`;

  if (steps.length === 0 || steps.length > LIMITS.maxSteps) {
    throw new Error(`Route plan must contain between 1 and ${LIMITS.maxSteps} steps`);
  }

  return {
    mode,
    classification,
    steps,
    summary,
    estimate: {
      cloudTokens: 0,
      localTokens: 0,
      costUsd: 0,
      fullCloudTokens: 0,
      fullCloudCostUsd: 0,
      cloudTokensSavedPct: 0,
      costSavedPct: 0,
    },
    cloudProviders: [],
  };
}
