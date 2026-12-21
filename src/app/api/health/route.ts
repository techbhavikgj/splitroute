import { guard, json, options } from "@/lib/http";

export const runtime = "nodejs";

export function OPTIONS(request: Request) {
  return options(request);
}

export function GET(request: Request) {
  const limited = guard(request, 60, "public");
  if (limited) return limited;
  return json(request, { ok: true, service: "splitroute" });
}
