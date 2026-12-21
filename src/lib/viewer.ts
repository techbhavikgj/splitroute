import { requireIdentity } from "../../cursor/identity";

/** Returns a 401 response when the caller is not a verified signed-in viewer or API key. */
export async function requireViewer(request: Request): Promise<Response | null> {
  const identity = await requireIdentity(request);
  if (identity instanceof Response) return identity;
  return null;
}
