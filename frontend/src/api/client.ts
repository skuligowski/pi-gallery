import type { components } from "./schema";

type Health = components["schemas"]["Health"];

export type HealthResult =
  | { kind: "ok"; version: string }
  | { kind: "unreachable" };

// The type alone proves nothing about what a proxy in between answers with.
function isHealth(body: unknown): body is Health {
  if (typeof body !== "object" || body === null) {
    return false;
  }
  const { status, version } = body as Record<string, unknown>;
  return status === "ok" && typeof version === "string";
}

export async function getHealth(): Promise<HealthResult> {
  try {
    const response = await fetch("/api/health");
    if (response.status !== 200) {
      return { kind: "unreachable" };
    }
    const body: unknown = await response.json();
    return isHealth(body)
      ? { kind: "ok", version: body.version }
      : { kind: "unreachable" };
  } catch {
    return { kind: "unreachable" };
  }
}
