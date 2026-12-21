import { clientKey, rateLimit } from "./rate-limit";
import { RequestError } from "./validate";

export function corsHeaders(request: Request): HeadersInit {
  const origin = request.headers.get("origin");
  const allowed = (process.env.CORS_ORIGINS || "")
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
  if (!origin || !allowed.includes(origin)) return {};
  return {
    "Access-Control-Allow-Origin": origin,
    "Access-Control-Allow-Headers": "authorization, content-type",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    Vary: "Origin",
  };
}

export function guard(request: Request, limit = 40): Response | null {
  const path = new URL(request.url).pathname;
  if (!rateLimit(`${clientKey(request)}:${path}`, limit)) {
    return Response.json(
      { error: "Rate limit exceeded. Try again in a minute." },
      { status: 429, headers: corsHeaders(request) },
    );
  }
  return null;
}

export function errorResponse(request: Request, error: unknown): Response {
  const status = error instanceof RequestError ? error.status : 500;
  const message = error instanceof Error ? error.message : "Unexpected error";
  return Response.json({ error: message }, { status, headers: corsHeaders(request) });
}

export function json(request: Request, body: unknown, status = 200): Response {
  return Response.json(body, { status, headers: corsHeaders(request) });
}

export function options(request: Request): Response {
  return new Response(null, { status: 204, headers: corsHeaders(request) });
}
