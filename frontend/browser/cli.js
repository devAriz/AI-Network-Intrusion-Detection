// Runs the real command-line program, predict_csv.py, so the browser tests can compare the
// dashboard's downloads and error messages with Python's own output, byte for byte.
import { execFile } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { promisify } from "node:util";

const run = promisify(execFile);
export const PROJECT = resolve(import.meta.dirname, "..", "..");
const PYTHON = process.env.NIDS_PYTHON ||
  [join(PROJECT, ".venv312", "Scripts", "python.exe"), join(PROJECT, ".venv", "Scripts", "python.exe")].find(existsSync);

// The model list, read from model_catalog.py so the tests never drift from the server's list.
const ALL_MODELS = [...readFileSync(join(PROJECT, "model_catalog.py"), "utf8")
  .matchAll(/"id": "(\w+)", "name": "([^"]+)",\s*"model_path": "([^"]+)"/g)]
  .map(([, id, name, path]) => ({ id, name, path }));
// Keep the historical regression matrix separate from the new schema journeys.
export const MODELS = ALL_MODELS.filter(({ id }) => !id.startsWith("ml_"));
export const ADDITIONAL_MODELS = ALL_MODELS.filter(({ id }) => id.startsWith("ml_"));

let counter = 0;
const scratch = join(PROJECT, ".verification", "cli", `${process.pid}-${Date.now()}`);

/**
 * Label a CSV with one model through the CLI. `input` is a project-relative path or the
 * file's bytes. Resolves to { ok: true, csv: Buffer } or { ok: false, message }.
 */
export async function cli(input, modelId) {
  mkdirSync(scratch, { recursive: true });
  counter += 1;
  let inputPath = typeof input === "string" ? join(PROJECT, input) : join(scratch, `input-${counter}.csv`);
  if (typeof input !== "string") writeFileSync(inputPath, input);
  const output = join(scratch, `output-${counter}.csv`);
  const model = ALL_MODELS.find((m) => m.id === modelId);
  try {
    await run(PYTHON, ["predict_csv.py", inputPath, output, "--model", model.path], { cwd: PROJECT, timeout: 240000 });
    return { ok: true, csv: readFileSync(output) };
  } catch (error) {
    const line = (error.stdout || "").split(/\r?\n/).find((l) => l.startsWith("ERROR: "));
    if (!line) throw error;
    return { ok: false, message: line.slice("ERROR: ".length) };
  }
}

// The page shows Python's message with a capital first letter.
export const sentence = (text) => text.charAt(0).toUpperCase() + text.slice(1);
