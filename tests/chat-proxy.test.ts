import { beforeEach, describe, expect, it } from "vitest";
import { GET as healthGet } from "../src/app/api/health/route";
import { GET as statusGet } from "../src/app/api/status/route";
import { POST as chatPost } from "../src/app/v1/chat/completions/route";
import { toAnthropicMessages } from "../src/lib/providers/anthropic";
import { readSseData } from "../src/lib/providers/sse";
import { LIMITS } from "../src/lib/limits";
import { rateLimit, resetRateLimitForTests } from "../src/lib/rate-limit";

const weatherTool = {
  type: "function",
  function: {
    name: "get_weather",
    description: "Look up the weather for a city",
    parameters: {
      type: "object",
      properties: { city: { type: "string" } },
      required: ["city"],
    },
  },
};

function jsonRequest(body: unknown) {
  return new Request("http://localhost/v1/chat/completions", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
}

async function readStream(response: Response): Promise<string> {
  return await response.text();
}

function ssePayloads(body: string): string[] {
  return body
    .split("\n\n")
    .map((frame) => frame.trim())
    .filter(Boolean)
    .map((frame) => frame.replace(/^data:\s*/, ""));
}

describe("chat proxy streaming and tools", () => {
  beforeEach(() => resetRateLimitForTests());

  it("streams OpenAI chat completion chunks and ends with DONE", async () => {
    const response = await chatPost(
      jsonRequest({
        model: "hybrid-router",
        stream: true,
        stream_options: { include_usage: true },
        messages: [{ role: "user", content: "What is a token in a language model?" }],
      }),
    );
    expect(response.status).toBe(200);
    expect(response.headers.get("content-type")).toMatch(/text\/event-stream/);
    const body = await readStream(response);
    const payloads = ssePayloads(body);
    expect(payloads.at(-1)).toBe("[DONE]");
    const chunks = payloads.slice(0, -1).map((item) => JSON.parse(item) as {
      object: string;
      choices: { delta?: { content?: string }; finish_reason?: string | null }[];
      usage?: { total_tokens: number };
    });
    expect(chunks.every((chunk) => chunk.object === "chat.completion.chunk")).toBe(true);
    expect(chunks.some((chunk) => (chunk.choices[0]?.delta?.content ?? "").length > 0)).toBe(true);
    expect(chunks.some((chunk) => chunk.choices[0]?.finish_reason === "stop")).toBe(true);
    expect(chunks.at(-1)?.usage?.total_tokens).toBeGreaterThan(0);
    expect(chunks.at(-1)?.choices).toEqual([]);
  });

  it("returns a demo tool call and accepts the tool result", async () => {
    const first = await chatPost(
      jsonRequest({
        model: "hybrid-router",
        messages: [{ role: "user", content: "What is the weather in Seattle?" }],
        tools: [weatherTool],
        tool_choice: "auto",
        parallel_tool_calls: false,
      }),
    );
    expect(first.status).toBe(200);
    const call = await first.json();
    expect(call.choices[0].finish_reason).toBe("tool_calls");
    expect(call.choices[0].message.tool_calls[0].function.name).toBe("get_weather");
    expect(call.choices[0].message.content).toBeNull();

    const second = await chatPost(
      jsonRequest({
        model: "hybrid-router",
        messages: [
          { role: "user", content: "What is the weather in Seattle?" },
          {
            role: "assistant",
            content: null,
            tool_calls: call.choices[0].message.tool_calls,
          },
          {
            role: "tool",
            tool_call_id: call.choices[0].message.tool_calls[0].id,
            content: "62F and cloudy",
          },
        ],
        tools: [weatherTool],
      }),
    );
    expect(second.status).toBe(200);
    const answer = await second.json();
    expect(answer.choices[0].finish_reason).toBe("stop");
    expect(answer.choices[0].message.content).toMatch(/62F and cloudy/);
  });

  it("streams tool call deltas", async () => {
    const response = await chatPost(
      jsonRequest({
        model: "local-only",
        stream: true,
        messages: [{ role: "user", content: "What is the weather in Seattle?" }],
        tools: [weatherTool],
      }),
    );
    expect(response.status).toBe(200);
    const payloads = ssePayloads(await readStream(response));
    expect(payloads.at(-1)).toBe("[DONE]");
    const chunks = payloads.slice(0, -1).map((item) => JSON.parse(item) as {
      choices: {
        delta?: { tool_calls?: { function?: { name?: string; arguments?: string } }[] };
        finish_reason?: string | null;
      }[];
    });
    expect(
      chunks.some((chunk) => chunk.choices[0]?.delta?.tool_calls?.[0]?.function?.name === "get_weather"),
    ).toBe(true);
    expect(chunks.some((chunk) => chunk.choices[0]?.finish_reason === "tool_calls")).toBe(true);
  });

  it("rejects oversized tool payloads and streaming requests over the message cap", async () => {
    const tooManyTools = await chatPost(
      jsonRequest({
        messages: [{ role: "user", content: "Use a tool" }],
        tools: Array.from({ length: LIMITS.maxTools + 1 }, (_, index) => ({
          type: "function",
          function: { name: `tool_${index}` },
        })),
      }),
    );
    expect(tooManyTools.status).toBe(400);

    const streamed = await chatPost(
      jsonRequest({
        stream: true,
        messages: Array.from({ length: LIMITS.maxMessages + 1 }, (_, index) => ({
          role: "user",
          content: `message ${index}`,
        })),
      }),
    );
    expect(streamed.status).toBe(400);

    const missingId = await chatPost(
      jsonRequest({
        messages: [
          { role: "user", content: "Continue" },
          { role: "tool", content: "result" },
        ],
      }),
    );
    expect(missingId.status).toBe(400);
  });

  it("keeps public status checks from consuming the model rate-limit bucket", async () => {
    for (let index = 0; index < LIMITS.publicGlobalRateLimit; index += 1) {
      const result = rateLimit(`public-${index}`, 1_000, 60_000, "public");
      expect(result.allowed).toBe(true);
    }
    expect(rateLimit("public-over", 1_000, 60_000, "public").allowed).toBe(false);
    expect(rateLimit("model-still-open", 1_000, 60_000, "model").allowed).toBe(true);

    resetRateLimitForTests();
    for (let index = 0; index < 61; index += 1) {
      await statusGet(new Request("http://localhost/api/status"));
    }
    const chat = await chatPost(
      jsonRequest({
        model: "hybrid-router",
        messages: [{ role: "user", content: "What is a token in a language model?" }],
      }),
    );
    expect(chat.status).toBe(200);
    const health = await healthGet(new Request("http://localhost/api/health"));
    expect(health.status).toBe(200);
  });

  it("maps tool messages into Anthropic tool results", () => {
    const converted = toAnthropicMessages([
      { role: "user", content: "Weather?" },
      {
        role: "assistant",
        content: null,
        tool_calls: [
          {
            id: "call_1",
            type: "function",
            function: { name: "get_weather", arguments: "{\"city\":\"Seattle\"}" },
          },
        ],
      },
      { role: "tool", tool_call_id: "call_1", content: "62F" },
    ]);
    expect(converted.messages[1]?.role).toBe("assistant");
    expect(converted.messages[2]?.role).toBe("user");
  });

  it("reads SSE data frames", async () => {
    const stream = new ReadableStream({
      start(controller) {
        controller.enqueue(new TextEncoder().encode("data: {\"ok\":true}\n\ndata: [DONE]\n\n"));
        controller.close();
      },
    });
    const frames: string[] = [];
    for await (const frame of readSseData(stream)) frames.push(frame);
    expect(frames).toEqual(['{"ok":true}', "[DONE]"]);
  });
});
