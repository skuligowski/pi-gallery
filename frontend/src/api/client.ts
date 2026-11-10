export type HealthResult =
  | { kind: "ok"; version: string }
  | { kind: "unreachable" };

export function getHealth(): Promise<HealthResult> {
  throw new Error("not implemented");
}
