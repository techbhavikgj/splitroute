import { guard, json, options } from "@/lib/http";

export const runtime = "nodejs";

export function OPTIONS(request: Request) {
  return options(request);
}

export function GET(request: Request) {
  const limited = guard(request, 60, "public");
  if (limited) return limited;
  const created = Math.floor(Date.now() / 1000);
  return json(request, {
    object: "list",
    data: [
      { id: "hybrid-router", object: "model", created, owned_by: "splitroute" },
      { id: "full-cloud", object: "model", created, owned_by: "splitroute" },
      { id: "local-only", object: "model", created, owned_by: "splitroute" },
    ],
  });
}
