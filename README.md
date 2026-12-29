# SplitRoute

SplitRoute is an open-source hybrid local + cloud AI router. You choose whether a query runs entirely on a frontier cloud model, entirely on your own hardware, or is split so routine sub-tasks stay local and only heavy reasoning spends cloud tokens.

The app ships with a demo engine, so the web UI, proxy, and benchmark suite work with no API keys and no Ollama install.

## Research paper (v1, exploratory preprint)

Bhavik Lal. [Is Local LLM Extraction Necessary for Privacy-Conscious Delegation? An Exploratory Study of Accuracy, Cost, Latency and Identifier Leakage](paper/v1/splitroute_paper.pdf). Exploratory preprint, December 2026. Not peer reviewed.

- [Paper sources](paper/v1/) and [plain-English guide](paper/v1/splitroute_plain_english_guide.pdf)
- [Reproducibility artifact](research/v1-artifact/): synthetic benchmark, code and saved logs; run reproduce.sh to regenerate the results offline without paid API calls
- [Release v1.0-exploratory](https://github.com/techbhavikgj/splitroute/releases/tag/v1.0-exploratory)

The paper and guide are licensed under [CC BY 4.0](paper/v1/LICENSE.md). The application and the reproducibility artifact are licensed under MIT.

## What it does

- **Hybrid mode.** Classifies the query, splits multi-step work, runs light steps (summarize, extract, format, rewrite, simple Q&A) on the local model, and sends reasoning or synthesis to the cloud model.
- **Full Cloud mode.** Sends the whole query and context to the frontier model. This is the cost and token baseline.
- **Local Only mode.** Runs every step on the local model and spends zero cloud tokens.
- **Token ledger.** Records input/output tokens, local vs cloud split, dollar cost, cloud tokens saved, and latency for each request and sub-step.

## Run it

```bash
npm install
npm run dev
```

Open [http://127.0.0.1:43123](http://127.0.0.1:43123).

```bash
npm test
npm run build
```

## Connect real models

Copy `.env.example` to `.env.local`.

Local model, using Ollama or any OpenAI-compatible server:

```bash
ollama pull llama3.2
ollama serve
```

```bash
LOCAL_BASE_URL=http://127.0.0.1:11434/v1
LOCAL_MODEL=llama3.2
```

Cloud frontier model — set one key:

```bash
OPENAI_API_KEY=...
# or ANTHROPIC_API_KEY, XAI_API_KEY, OPENROUTER_API_KEY
CLOUD_PROVIDER=auto
```

If a configured provider is missing, SplitRoute falls back to the demo engine unless `DEMO_FALLBACK=0`.

List prices used for the ledger are in `src/lib/pricing.ts`. Override them with `CLOUD_INPUT_PRICE_PER_MILLION` and `CLOUD_OUTPUT_PRICE_PER_MILLION`. Local tokens are priced at $0.

## OpenAI-compatible proxy

```ts
import OpenAI from "openai";

const client = new OpenAI({
  apiKey: "unused",
  baseURL: "http://127.0.0.1:43123/v1",
});

const response = await client.chat.completions.create({
  model: "hybrid-router", // or "full-cloud" or "local-only"
  messages: [{ role: "user", content: "Summarize these logs and find the root cause." }],
});

const stream = await client.chat.completions.create({
  model: "hybrid-router",
  stream: true,
  stream_options: { include_usage: true },
  messages: [{ role: "user", content: "What is a token?" }],
});
```

`POST /v1/chat/completions` accepts `stream: true` and returns OpenAI `chat.completion.chunk` events ending in `data: [DONE]`. `stream_options.include_usage` adds a final usage chunk.

Tool-calling turns are passed through. Send `tools`, `tool_choice`, and `parallel_tool_calls`, and include assistant `tool_calls` plus `role: "tool"` messages with `tool_call_id`. Assistant `content` may be null when `tool_calls` is present. `local-only` sends tool turns to the local model. `hybrid-router` and `full-cloud` send tool turns to the cloud model, while requests without tools still use the hybrid split.

Demo-mode tool call:

```bash
curl http://127.0.0.1:43123/v1/chat/completions \
  -H "content-type: application/json" \
  -d '{"model":"hybrid-router","messages":[{"role":"user","content":"What is the weather in Seattle?"}],"tools":[{"type":"function","function":{"name":"get_weather","parameters":{"type":"object","properties":{"city":{"type":"string"}}}}}]}'
```

The demo response uses `finish_reason: "tool_calls"`. Return the tool output as `{"role":"tool","tool_call_id":"call_demo_1","content":"62F and cloudy"}`.

Coding agents:

- Cline: OpenAI Compatible provider, base URL `http://127.0.0.1:43123/v1`, model `hybrid-router`
- Continue: `provider: openai`, `apiBase: http://127.0.0.1:43123/v1`, `model: hybrid-router`
- Open WebUI: OpenAI connection URL `http://127.0.0.1:43123/v1`
- Cursor BYOK: override the OpenAI base URL to `http://127.0.0.1:43123/v1` and add model `hybrid-router`

`GET /v1/models` lists the three router models.

## Trace API

`POST /api/route` returns the answer plus the step-by-step plan, per-step token usage, and the savings ledger.

```bash
curl http://127.0.0.1:43123/api/route \
  -H "content-type: application/json" \
  -d '{"mode":"hybrid","prompt":"Rewrite this email","context":"Please send the checklist by Friday."}'
```

Other endpoints:

- `POST /api/plan` — preview the split with task types, suggested targets, and token/cost estimates
- `POST /api/route` and `POST /api/route/stream` accept `stepAssignments` or `stepOverrides` (`step-1` through `step-6` mapped to `{ "target": "local" | "cloud", "provider"?, "model"? }`) so a planned step can be forced onto a chosen device or cloud provider
- `POST /api/route/stream` — server-sent events for the live trace
- `POST /api/benchmark` — Hybrid vs Full Cloud across the built-in suite. The default run uses the demo engine and makes no paid calls. A live run requires `{"live":true,"confirm":"run-live-benchmark"}` and is capped at 2 tasks, 6 paid cloud calls, and 12,000 cloud tokens.
- `GET /api/status` — whether local and cloud providers are live or simulated
- `GET /api/health` — lightweight health check

## Request limits

The proxy rejects oversized or unbounded work before any model call:

- Request body: 64 KiB
- Messages: 16, each at most 24,000 characters
- Prompt plus context: 48,000 characters
- `max_tokens`: 1 to 2048
- Hybrid plans: at most 6 steps, with per-step and overall timeouts

Rate limits ignore client-supplied `X-Forwarded-For` and `X-Real-IP` unless `TRUST_PROXY=1`, and then only the rightmost forwarded hop is used. Status, health, plan, and model-list requests use a separate public rate-limit bucket from model routes. A global request and concurrency cap still applies within each bucket. Limited requests return `429` with `Retry-After`.

## License


MIT
