/**
 * Checks that the generated API types match openapi.json.
 *
 *   node scripts/check-api-types.mjs [--file FILE]
 *
 * FILE defaults to src/api/schema.d.ts. Run it from the frontend directory.
 */
import { execFile } from "node:child_process";
import { mkdtemp, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { promisify } from "node:util";

const run = promisify(execFile);
const frontendDir = join(import.meta.dirname, "..");
const defaultFile = join(frontendDir, "src", "api", "schema.d.ts");

/**
 * Checks that the generated API types match openapi.json.
 * @param {string} expected The freshly generated types.
 * @param {string} actualPath The committed types file.
 * @returns {Promise<boolean>} True when the file matches.
 */
export async function compareTypes(expected, actualPath) {
  try {
    return (await readFile(actualPath, "utf8")) === expected;
  } catch {
    return false;
  }
}

/** Generates the types from ../openapi.json in memory (through a temporary file). */
async function generateTypes() {
  const dir = await mkdtemp(join(tmpdir(), "api-types-"));
  try {
    const out = join(dir, "schema.d.ts");
    await run(
      join(frontendDir, "node_modules", ".bin", "openapi-typescript"),
      [join(frontendDir, "..", "openapi.json"), "-o", out],
      { cwd: frontendDir },
    );
    return await readFile(out, "utf8");
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
}

/**
 * @param {string[]} argv The command-line arguments after the script name.
 * @returns {Promise<number>} The exit code.
 */
async function main(argv) {
  const at = argv.indexOf("--file");
  const file = at === -1 ? defaultFile : argv[at + 1];
  if (file === undefined) {
    console.error("--file needs a path");
    return 64;
  }
  if (await compareTypes(await generateTypes(), file)) {
    return 0;
  }
  console.error(`${file} is out of date: run scripts/contract.sh`);
  return 1;
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  process.exitCode = await main(process.argv.slice(2));
}
