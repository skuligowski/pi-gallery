import { execFile } from "node:child_process";
import { mkdtemp, readFile, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { promisify } from "node:util";
import { describe, expect, it } from "vitest";
import { compareTypes } from "./check-api-types.mjs";

const run = promisify(execFile);
const frontendDir = join(import.meta.dirname, "..");
const script = join(frontendDir, "scripts", "check-api-types.mjs");
const typesFile = join(frontendDir, "src", "api", "schema.d.ts");

async function check(file: string): Promise<{ code: number; output: string }> {
  try {
    const { stdout, stderr } = await run("node", [script, "--file", file], {
      cwd: frontendDir,
    });
    return { code: 0, output: stdout + stderr };
  } catch (error) {
    const failed = error as { code: number; stdout: string; stderr: string };
    return { code: failed.code, output: failed.stdout + failed.stderr };
  }
}

describe("api-contract", () => {
  it("WHEN the committed types equal the types generated from openapi.json THEN the types check exits 0", async () => {
    const committed = await readFile(typesFile, "utf8");

    expect(await compareTypes(committed, typesFile)).toBe(true);
    expect((await check(typesFile)).code).toBe(0);
  });

  it("WHEN the types file being checked differs from the types generated from openapi.json THEN the types check fails, and its message names the types file and scripts/contract.sh", async () => {
    const committed = await readFile(typesFile, "utf8");
    const stale = join(await mkdtemp(join(tmpdir(), "types-")), "schema.d.ts");
    await writeFile(stale, committed.replace(/version/g, "versionX"));

    const result = await check(stale);

    expect(result.code).not.toBe(0);
    expect(result.output).toContain(stale);
    expect(result.output).toContain("scripts/contract.sh");
  });
});
