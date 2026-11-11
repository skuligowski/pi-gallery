import type { components } from "./schema";

type Health = components["schemas"]["Health"];

export type HealthResult =
  | { kind: "ok"; version: string }
  | { kind: "unreachable" };

export async function getHealth(): Promise<HealthResult> {
  try {
    const response = await fetch("/api/health");
    if (!response.ok) {
      return { kind: "unreachable" };
    }
    const body = (await response.json()) as Health;
    return { kind: "ok", version: body.version };
  } catch {
    return { kind: "unreachable" };
  }
}
