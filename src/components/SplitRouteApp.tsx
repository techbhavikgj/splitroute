"use client";

import { useEffect, useMemo, useState } from "react";
import { PRESETS, type PresetWorkload } from "@/lib/presets";
import { formatTokens, formatUsd } from "@/lib/tokens";
import type {
  Ledger,
  RouteMode,
  RoutePlan,
  RouteResult,
  RuntimeStatus,
  StepAssignment,
  StepTarget,
  StepTrace,
  TaskType,
} from "@/lib/types";

type View = "playground" | "benchmark" | "docs";

interface StatusPayload extends RuntimeStatus {
  presets: { id: string; title: string; blurb: string }[];
}

interface BenchmarkReport {
  demoMode: boolean;
  engine: "demo" | "live";
  paidCalls: number;
  capReached: boolean;
  capMessage: string | null;
  liveAvailable: boolean;
  rows: {
    id: string;
    title: string;
    hybrid: { cloudTokens: number; costUsd: number; latencyMs: number };
    cloud: { cloudTokens: number; costUsd: number; latencyMs: number };
    cloudTokensSavedPct: number;
    costSavedPct: number;
  }[];
  totals: {
    hybridCloudTokens: number;
    fullCloudTokens: number;
    hybridCostUsd: number;
    fullCloudCostUsd: number;
    cloudTokensSavedPct: number;
    costSavedPct: number;
    hybridLatencyMs: number;
    fullCloudLatencyMs: number;
  };
}

const SESSION_KEY = "splitroute-session";
const DEFAULTS_KEY = "splitroute-task-defaults";
const AUTORUN_KEY = "splitroute-autorun-defaults";

const TASK_TYPES: TaskType[] = [
  "extraction",
  "summarization",
  "formatting",
  "classification",
  "reasoning",
  "coding",
  "synthesis",
];

const FACTORY_DEFAULTS: Record<TaskType, StepTarget> = {
  extraction: "local",
  summarization: "local",
  formatting: "local",
  classification: "local",
  reasoning: "cloud",
  coding: "cloud",
  synthesis: "cloud",
};

function savedPercent(baseline: number, actual: number): number {
  if (baseline <= 0) return 0;
  return Math.round(Math.max(0, ((baseline - actual) / baseline) * 100) * 10) / 10;
}

function emptySession() {
  return { requests: 0, cloudTokensSaved: 0, costSavedUsd: 0 };
}

export function SplitRouteApp() {
  const [view, setView] = useState<View>("playground");
  const [status, setStatus] = useState<StatusPayload | null>(null);
  const [presetId, setPresetId] = useState(PRESETS[2]?.id ?? PRESETS[0].id);
  const [prompt, setPrompt] = useState(PRESETS[2]?.prompt ?? "");
  const [context, setContext] = useState(PRESETS[2]?.context ?? "");
  const [plan, setPlan] = useState<RoutePlan | null>(null);
  const [result, setResult] = useState<RouteResult | null>(null);
  const [liveSteps, setLiveSteps] = useState<StepTrace[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [benchmark, setBenchmark] = useState<BenchmarkReport | null>(null);
  const [session, setSession] = useState(emptySession);
  const [assignments, setAssignments] = useState<Record<string, StepAssignment>>({});
  const [typeDefaults, setTypeDefaults] = useState(FACTORY_DEFAULTS);
  const [autoRunDefaults, setAutoRunDefaults] = useState(false);

  useEffect(() => {
    const raw = localStorage.getItem(SESSION_KEY);
    if (raw) {
      try {
        setSession(JSON.parse(raw) as ReturnType<typeof emptySession>);
      } catch {
        setSession(emptySession());
      }
    }
    const storedDefaults = localStorage.getItem(DEFAULTS_KEY);
    if (storedDefaults) {
      try {
        setTypeDefaults({ ...FACTORY_DEFAULTS, ...JSON.parse(storedDefaults) });
      } catch {
        setTypeDefaults(FACTORY_DEFAULTS);
      }
    }
    setAutoRunDefaults(localStorage.getItem(AUTORUN_KEY) === "1");
    fetch("/api/status")
      .then((response) => response.json())
      .then((payload: StatusPayload) => setStatus(payload))
      .catch(() => setError("Could not load router status."));
  }, []);

  useEffect(() => {
    const handle = window.setTimeout(() => {
      void preview("hybrid").catch((err: unknown) => {
        setError(err instanceof Error ? err.message : "Preview failed");
      });
    }, 250);
    return () => window.clearTimeout(handle);
    // Preview whenever the prompt changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [prompt, context]);

  const selectedPreset = useMemo(
    () => PRESETS.find((preset) => preset.id === presetId),
    [presetId],
  );

  function remember(ledger: Ledger) {
    setSession((current) => {
      const next = {
        requests: current.requests + 1,
        cloudTokensSaved: current.cloudTokensSaved + ledger.cloudTokensSaved,
        costSavedUsd: current.costSavedUsd + ledger.costSavedUsd,
      };
      localStorage.setItem(SESSION_KEY, JSON.stringify(next));
      return next;
    });
  }

  function applyPreset(preset: PresetWorkload) {
    setPresetId(preset.id);
    setPrompt(preset.prompt);
    setContext(preset.context);
    setResult(null);
    setLiveSteps([]);
    setError(null);
  }

  function seedAssignments(nextPlan: RoutePlan, defaults = typeDefaults) {
    const next: Record<string, StepAssignment> = {};
    for (const step of nextPlan.steps) {
      next[step.id] = {
        target: defaults[step.taskType] ?? step.suggestedTarget,
      };
    }
    setAssignments(next);
    return next;
  }

  async function preview(mode: RouteMode, defaults = typeDefaults) {
    if (!prompt.trim()) {
      setPlan(null);
      setAssignments({});
      return null;
    }
    const response = await fetch("/api/plan", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ mode, prompt, context, presetId }),
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || "Preview failed");
    const nextPlan = payload as RoutePlan;
    setPlan(nextPlan);
    seedAssignments(nextPlan, defaults);
    return nextPlan;
  }

  async function planTasks() {
    setBusy("plan");
    setError(null);
    try {
      await preview("hybrid");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Plan failed");
    } finally {
      setBusy(null);
    }
  }

  function updateDefault(taskType: TaskType, target: StepTarget) {
    setTypeDefaults((current) => {
      const next = { ...current, [taskType]: target };
      localStorage.setItem(DEFAULTS_KEY, JSON.stringify(next));
      return next;
    });
  }

  function toggleAutoRun(enabled: boolean) {
    setAutoRunDefaults(enabled);
    localStorage.setItem(AUTORUN_KEY, enabled ? "1" : "0");
  }

  function assignStep(stepId: string, patch: Partial<StepAssignment>) {
    setAssignments((current) => ({
      ...current,
      [stepId]: { ...current[stepId], target: current[stepId]?.target ?? "local", ...patch },
    }));
  }

  const liveEstimate = useMemo(() => {
    if (!plan) return null;
    let cloudTokens = 0;
    let localTokens = 0;
    let costUsd = 0;
    for (const step of plan.steps) {
      const target = assignments[step.id]?.target ?? step.target;
      const side = target === "cloud" ? step.estimate.cloud : step.estimate.local;
      if (target === "cloud") cloudTokens += side.totalTokens;
      else localTokens += side.totalTokens;
      costUsd += side.costUsd;
    }
    return {
      cloudTokens,
      localTokens,
      costUsd,
      cloudTokensSavedPct: savedPercent(plan.estimate.fullCloudTokens, cloudTokens),
      costSavedPct: savedPercent(plan.estimate.fullCloudCostUsd, costUsd),
      fullCloudTokens: plan.estimate.fullCloudTokens,
      fullCloudCostUsd: plan.estimate.fullCloudCostUsd,
    };
  }, [plan, assignments]);

  async function run(mode: RouteMode, selected?: Record<string, StepAssignment>) {
    setBusy(mode);
    setError(null);
    setLiveSteps([]);
    setResult(null);
    let stepAssignments = selected;
    try {
      if (mode === "hybrid" && autoRunDefaults && !stepAssignments) {
        const nextPlan = await preview("hybrid");
        if (nextPlan) stepAssignments = seedAssignments(nextPlan);
      } else if (!stepAssignments) {
        await preview(mode);
      }
      const response = await fetch("/api/route/stream", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ mode, prompt, context, presetId, stepAssignments }),
      });
      if (!response.ok || !response.body) {
        const payload = await response.json().catch(() => ({ error: "Run failed" }));
        throw new Error(payload.error || "Run failed");
      }
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let finalResult: RouteResult | null = null;
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const chunks = buffer.split("\n\n");
        buffer = chunks.pop() ?? "";
        for (const chunk of chunks) {
          const event = chunk.match(/^event: (.+)$/m)?.[1];
          const dataLine = chunk.match(/^data: (.+)$/m)?.[1];
          if (!event || !dataLine) continue;
          const data = JSON.parse(dataLine) as RoutePlan | StepTrace | RouteResult | { error: string };
          if (event === "plan") setPlan(data as RoutePlan);
          if (event === "step") setLiveSteps((steps) => [...steps, data as StepTrace]);
          if (event === "done") finalResult = data as RouteResult;
          if (event === "error") throw new Error((data as { error: string }).error);
        }
      }
      if (!finalResult) throw new Error("The router finished without a result.");
      setResult(finalResult);
      remember(finalResult.ledger);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Run failed");
    } finally {
      setBusy(null);
    }
  }

  async function runBenchmark(live = false) {
    if (live) {
      const confirmed = window.confirm(
        "Run a capped live benchmark? This uses real provider keys, at most 2 tasks and 6 paid cloud calls.",
      );
      if (!confirmed) return;
    }
    setBusy("benchmark");
    setError(null);
    try {
      const response = await fetch("/api/benchmark", {
        method: "POST",
        headers: live ? { "content-type": "application/json" } : undefined,
        body: live ? JSON.stringify({ live: true, confirm: "run-live-benchmark" }) : undefined,
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || "Benchmark failed");
      setBenchmark(payload as BenchmarkReport);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Benchmark failed");
    } finally {
      setBusy(null);
    }
  }

  const steps = result?.steps ?? liveSteps;
  const ledger = result?.ledger;

  return (
    <main className="app">
      <header className="topbar">
        <div className="brand">
          <h1>SplitRoute</h1>
          <p>
            Keep routine work on your machine. Spend frontier cloud tokens only on the reasoning
            that needs them.
          </p>
        </div>
        <div className="pills">
          <span className="pill">
            Runtime <strong>{status?.demoMode === false ? "Live providers" : "Demo engine"}</strong>
          </span>
          <span className="pill local">
            Local <strong>{status?.local.model ?? "…"}</strong>
          </span>
          <span className="pill cloud">
            Cloud <strong>{status?.cloud.model ?? "…"}</strong>
          </span>
          <span className="pill save">
            Session saved <strong>{formatTokens(session.cloudTokensSaved)} cloud tokens</strong>
          </span>
        </div>
      </header>

      {status?.demoMode !== false && (
        <div className="banner">
          Demo mode is on. No API key or Ollama install is required. Local and cloud steps are
          simulated with realistic token counts, list-price costs, and latency so you can inspect
          routing before connecting real models.
        </div>
      )}

      <nav className="tabs">
        <button className={view === "playground" ? "active" : ""} onClick={() => setView("playground")}>
          Playground
        </button>
        <button className={view === "benchmark" ? "active" : ""} onClick={() => setView("benchmark")}>
          Benchmark
        </button>
        <button className={view === "docs" ? "active" : ""} onClick={() => setView("docs")}>
          Quickstart
        </button>
      </nav>

      {view === "playground" && (
        <section className="layout">
          <div className="panel">
            <h2>Query playground</h2>
            <p className="muted small">
              Pick a workload or write your own. The router previews which steps stay on the local
              device and which go to the cloud data center.
            </p>
            <div className="presets">
              {PRESETS.map((preset) => (
                <button
                  key={preset.id}
                  className={preset.id === presetId ? "active" : ""}
                  onClick={() => applyPreset(preset)}
                  title={preset.blurb}
                >
                  {preset.title}
                </button>
              ))}
            </div>
            {selectedPreset && <p className="muted small">{selectedPreset.blurb}</p>}
            <label className="field">
              Prompt
              <textarea value={prompt} onChange={(event) => setPrompt(event.target.value)} />
            </label>
            <label className="field">
              Context
              <textarea
                className="context"
                value={context}
                onChange={(event) => setContext(event.target.value)}
              />
            </label>
            <div className="actions">
              <button className="run hybrid" disabled={Boolean(busy)} onClick={() => planTasks()}>
                {busy === "plan" ? "Planning…" : "Plan Tasks"}
              </button>
              <button
                className="run hybrid"
                disabled={Boolean(busy) || !plan}
                onClick={() => run("hybrid", assignments)}
              >
                {busy === "hybrid" ? "Running selected plan…" : "Run Selected Plan"}
              </button>
              <button className="run cloud" disabled={Boolean(busy)} onClick={() => run("cloud")}>
                {busy === "cloud" ? "Running full cloud…" : "Run Full Cloud"}
              </button>
              <button className="run local" disabled={Boolean(busy)} onClick={() => run("local")}>
                {busy === "local" ? "Running local…" : "Run Local Only"}
              </button>
            </div>
            <label className="check">
              <input
                type="checkbox"
                checked={autoRunDefaults}
                onChange={(event) => toggleAutoRun(event.target.checked)}
              />
              Auto-run with my type defaults
            </label>
            {error && <p className="error">{error}</p>}
            <details className="defaults">
              <summary>Task-type defaults</summary>
              <div className="default-grid">
                {TASK_TYPES.map((taskType) => (
                  <label key={taskType}>
                    {taskType}
                    <select
                      value={typeDefaults[taskType]}
                      onChange={(event) => updateDefault(taskType, event.target.value as StepTarget)}
                    >
                      <option value="local">Local (Ollama)</option>
                      <option value="cloud">Cloud</option>
                    </select>
                  </label>
                ))}
              </div>
            </details>
            {plan && liveEstimate && (
              <div className="split">
                <h3>Plan and assign</h3>
                <p className="muted small">
                  {plan.summary} Classifier: {plan.classification.complexity} ({plan.classification.score}
                  /100). Toggle each sub-task, then run the exact assignments.
                </p>
                <div className="ledger">
                  <div className="metric">
                    <span>Estimated cloud tokens</span>
                    <strong>{formatTokens(liveEstimate.cloudTokens)}</strong>
                  </div>
                  <div className="metric">
                    <span>Estimated local tokens</span>
                    <strong>{formatTokens(liveEstimate.localTokens)}</strong>
                  </div>
                  <div className="metric">
                    <span>Estimated cost</span>
                    <strong>{formatUsd(liveEstimate.costUsd)}</strong>
                  </div>
                  <div className="metric">
                    <span>Savings vs full cloud</span>
                    <strong>
                      {liveEstimate.cloudTokensSavedPct}% tokens · {liveEstimate.costSavedPct}% cost
                    </strong>
                  </div>
                </div>
                {plan.steps.map((step) => {
                  const assignment = assignments[step.id] ?? { target: step.target };
                  const side = assignment.target === "cloud" ? step.estimate.cloud : step.estimate.local;
                  return (
                    <div className="step assign" key={step.id}>
                      <div className={`badge ${assignment.target}`}>
                        {assignment.target === "local" ? "LOCAL" : "CLOUD"}
                      </div>
                      <div>
                        <strong>{step.title}</strong>
                        <p>{step.description}</p>
                        <p className="muted small">
                          <span className="type">{step.taskType}</span> · {step.complexity} · ~
                          {formatTokens(side.totalTokens)} tokens · {formatUsd(side.costUsd)}
                        </p>
                        <div className="assign-row">
                          <label>
                            Run on
                            <select
                              aria-label={`Route ${step.title}`}
                              value={assignment.target}
                              onChange={(event) =>
                                assignStep(step.id, { target: event.target.value as StepTarget })
                              }
                            >
                              <option value="local">Local (Ollama)</option>
                              <option value="cloud">Cloud</option>
                            </select>
                          </label>
                          {assignment.target === "cloud" && plan.cloudProviders.length > 1 && (
                            <label>
                              Provider
                              <select
                                aria-label={`Provider for ${step.title}`}
                                value={assignment.provider ?? plan.cloudProviders[0]?.provider ?? ""}
                                onChange={(event) => {
                                  const chosen = plan.cloudProviders.find(
                                    (item) => item.provider === event.target.value,
                                  );
                                  assignStep(step.id, {
                                    target: "cloud",
                                    provider: chosen?.provider,
                                    model: chosen?.model,
                                  });
                                }}
                              >
                                {plan.cloudProviders.map((item) => (
                                  <option key={item.id} value={item.provider}>
                                    {item.provider} · {item.model}
                                    {item.simulated ? " (demo)" : ""}
                                  </option>
                                ))}
                              </select>
                            </label>
                          )}
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          <div className="panel">
            <h2>Execution trace and token ledger</h2>
            <p className="muted small">
              Each sub-step records where it ran, tokens in and out, dollar cost, and latency.
              Savings compare cloud tokens with an estimated or actual full-cloud baseline.
            </p>
            {ledger && (
              <div className="ledger">
                <div className="metric">
                  <span>Cloud tokens</span>
                  <strong>{formatTokens(ledger.cloudTokens)}</strong>
                </div>
                <div className="metric">
                  <span>Local tokens</span>
                  <strong>{formatTokens(ledger.localTokens)}</strong>
                </div>
                <div className="metric">
                  <span>Cloud tokens saved</span>
                  <strong>{ledger.cloudTokensSavedPct}%</strong>
                </div>
                <div className="metric">
                  <span>Cost vs full cloud</span>
                  <strong>
                    {formatUsd(ledger.totalCostUsd)} / {formatUsd(ledger.baselineCostUsd)}
                  </strong>
                </div>
                <div className="metric">
                  <span>Latency</span>
                  <strong>{ledger.latencyMs} ms</strong>
                </div>
                <div className="metric">
                  <span>Session cost saved</span>
                  <strong>{formatUsd(session.costSavedUsd)}</strong>
                </div>
              </div>
            )}
            {ledger?.baselineEstimated && (
              <p className="muted small">Full-cloud baseline is estimated until you run Full Cloud on the same prompt.</p>
            )}
            <div className="trace">
              {steps.map((step) => (
                <article key={`${step.id}-${step.latencyMs}`} className={step.target}>
                  <strong>
                    {step.target === "local" ? "LOCAL" : "CLOUD"} · {step.title}
                  </strong>
                  <p className="muted small">
                    {step.model} · in {formatTokens(step.usage.inputTokens)} · out{" "}
                    {formatTokens(step.usage.outputTokens)} · {formatUsd(step.costUsd)} · {step.latencyMs} ms
                    {step.simulated ? " · simulated" : ""}
                  </p>
                  <pre>{step.output}</pre>
                </article>
              ))}
            </div>
            {result && (
              <>
                <h3 style={{ marginTop: 16 }}>Final answer</h3>
                <div className="answer">{result.answer}</div>
              </>
            )}
          </div>
        </section>
      )}

      {view === "benchmark" && (
        <section className="panel">
          <h2>Benchmark comparison</h2>
          <p className="muted small">
            The default suite runs on the built-in demo engine and makes no paid model calls. It
            compares Hybrid and Full Cloud on cloud tokens, cost, and latency.
          </p>
          <div className="actions">
            <button className="run hybrid" disabled={Boolean(busy)} onClick={() => runBenchmark()}>
              {busy === "benchmark" ? "Running suite…" : "Run benchmark suite"}
            </button>
            {status?.cloud.available && (
              <button className="run cloud" disabled={Boolean(busy)} onClick={() => runBenchmark(true)}>
                Run capped live benchmark
              </button>
            )}
          </div>
          {error && <p className="error">{error}</p>}
          {benchmark?.capMessage && <p className="banner">{benchmark.capMessage}</p>}
          {benchmark && (
            <>
              <p className="muted small">
                Engine: {benchmark.engine === "live" ? "live providers" : "demo, 0 paid calls"}.
                Paid cloud calls: {benchmark.paidCalls}.
              </p>
              <div className="ledger">
                <div className="metric">
                  <span>Cloud tokens saved</span>
                  <strong>{benchmark.totals.cloudTokensSavedPct}%</strong>
                </div>
                <div className="metric">
                  <span>Cost reduction</span>
                  <strong>{benchmark.totals.costSavedPct}%</strong>
                </div>
                <div className="metric">
                  <span>Hybrid cloud tokens</span>
                  <strong>{formatTokens(benchmark.totals.hybridCloudTokens)}</strong>
                </div>
                <div className="metric">
                  <span>Full cloud tokens</span>
                  <strong>{formatTokens(benchmark.totals.fullCloudTokens)}</strong>
                </div>
                <div className="metric">
                  <span>Hybrid latency</span>
                  <strong>{benchmark.totals.hybridLatencyMs} ms</strong>
                </div>
                <div className="metric">
                  <span>Full cloud latency</span>
                  <strong>{benchmark.totals.fullCloudLatencyMs} ms</strong>
                </div>
              </div>
              <table>
                <thead>
                  <tr>
                    <th>Task</th>
                    <th>Hybrid cloud tokens</th>
                    <th>Full cloud tokens</th>
                    <th>Saved</th>
                    <th>Cost cut</th>
                    <th>Latency H / C</th>
                  </tr>
                </thead>
                <tbody>
                  {benchmark.rows.map((row) => (
                    <tr key={row.id}>
                      <td>{row.title}</td>
                      <td>{formatTokens(row.hybrid.cloudTokens)}</td>
                      <td>{formatTokens(row.cloud.cloudTokens)}</td>
                      <td>{row.cloudTokensSavedPct}%</td>
                      <td>{row.costSavedPct}%</td>
                      <td>
                        {row.hybrid.latencyMs} / {row.cloud.latencyMs} ms
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
        </section>
      )}

      {view === "docs" && (
        <section className="panel docs">
          <h2>Self-host quickstart</h2>
          <p className="muted">
            SplitRoute is an OpenAI-compatible proxy. Point any OpenAI SDK at the local server and
            choose <code>hybrid-router</code>, <code>full-cloud</code>, or <code>local-only</code>.
          </p>
          <h3>1. Start a local model</h3>
          <pre className="snippet">{`ollama pull llama3.2
ollama serve`}</pre>
          <h3>2. Configure providers</h3>
          <pre className="snippet">{`cp .env.example .env.local
# set one of OPENAI_API_KEY, ANTHROPIC_API_KEY, XAI_API_KEY, OPENROUTER_API_KEY
# LOCAL_BASE_URL=http://127.0.0.1:11434/v1
npm install
npm run dev`}</pre>
          <h3>3. Call the proxy</h3>
          <pre className="snippet">{`import OpenAI from "openai";

const client = new OpenAI({
  apiKey: "unused",
  baseURL: "http://127.0.0.1:43123/v1",
});

const response = await client.chat.completions.create({
  model: "hybrid-router",
  messages: [{ role: "user", content: "Summarize these logs and find the root cause." }],
});

const stream = await client.chat.completions.create({
  model: "hybrid-router",
  stream: true,
  stream_options: { include_usage: true },
  messages: [{ role: "user", content: "What is a token?" }],
});
for await (const chunk of stream) {
  process.stdout.write(chunk.choices[0]?.delta?.content ?? "");
}`}</pre>
          <h3>4. Tool calls for coding agents</h3>
          <p className="muted small">
            Requests with <code>tools</code>, assistant <code>tool_calls</code>, or{" "}
            <code>role: &quot;tool&quot;</code> are passed through. <code>local-only</code> uses the
            local model. <code>hybrid-router</code> and <code>full-cloud</code> send tool turns to
            the cloud model. Lightweight requests without tools still use the hybrid split.
          </p>
          <pre className="snippet">{`curl http://127.0.0.1:43123/v1/chat/completions \\
  -H "content-type: application/json" \\
  -d '{
    "model": "hybrid-router",
    "messages": [{"role":"user","content":"What is the weather in Seattle?"}],
    "tools": [{
      "type": "function",
      "function": {
        "name": "get_weather",
        "description": "Look up the weather for a city",
        "parameters": {
          "type": "object",
          "properties": { "city": { "type": "string" } },
          "required": ["city"]
        }
      }
    }]
  }'`}</pre>
          <p className="muted small">
            In demo mode the proxy answers that request with <code>finish_reason: &quot;tool_calls&quot;</code>{" "}
            and a <code>get_weather</code> call. Send the tool result back as a{" "}
            <code>role: &quot;tool&quot;</code> message with the same <code>tool_call_id</code>.
          </p>
          <h3>5. Connect a coding agent</h3>
          <p className="muted small">
            Use base URL <code>http://127.0.0.1:43123/v1</code> and model{" "}
            <code>hybrid-router</code>, <code>full-cloud</code>, or <code>local-only</code>. Any
            non-empty API key works for a local server.
          </p>
          <pre className="snippet">{`Cline: Settings → API Provider → OpenAI Compatible
  Base URL: http://127.0.0.1:43123/v1
  Model: hybrid-router

Continue: config.yaml
  models:
    - name: SplitRoute
      provider: openai
      model: hybrid-router
      apiBase: http://127.0.0.1:43123/v1
      apiKey: unused

Open WebUI: Admin → Settings → Connections → OpenAI API
  URL: http://127.0.0.1:43123/v1

Cursor BYOK: Settings → Models → OpenAI API Key
  Override OpenAI Base URL: http://127.0.0.1:43123/v1
  Add model: hybrid-router`}</pre>
          <h3>Trace endpoint</h3>
          <p className="muted small">
            <code>POST /api/route</code> returns the full step-by-step ledger. Modes are{" "}
            <code>hybrid</code>, <code>cloud</code>, and <code>local</code>.
          </p>
          <pre className="snippet">{`curl http://127.0.0.1:43123/api/route \\
  -H "content-type: application/json" \\
  -d '{"mode":"hybrid","prompt":"Rewrite this email","context":"..."}'`}</pre>
          <p className="muted small">
            With no keys and no local server, the same endpoints use the built-in demo engine.
            Cloud dollar amounts use published list prices and can be overridden with
            CLOUD_INPUT_PRICE_PER_MILLION and CLOUD_OUTPUT_PRICE_PER_MILLION.
          </p>
        </section>
      )}
    </main>
  );
}
