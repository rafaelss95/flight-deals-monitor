#!/usr/bin/env node
// Smoke the public flight pages without uv. Python 3.13 still has to be installed.

import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const sources = ["google-flights", "azul", "gol", "latam", "skyscanner", "tap"];

function run(command, args) {
  const result = spawnSync(command, args, { cwd: root, stdio: "inherit" });
  if (result.error) {
    console.error(result.error.message);
    return 1;
  }
  return result.status ?? 1;
}

function python313() {
  for (const name of ["python3.13", "python3", "python"]) {
    const found = spawnSync(
      name,
      ["-c", "import sys; print(sys.version_info[0], sys.version_info[1])"],
      { encoding: "utf8" },
    );
    if (found.status === 0 && found.stdout.trim() === "3 13") {
      return name;
    }
  }
  console.error("Python 3.13 is required. Install it from https://www.python.org/downloads/");
  process.exit(1);
}

const python = python313();
const venvPython =
  process.platform === "win32"
    ? join(root, ".venv", "Scripts", "python.exe")
    : join(root, ".venv", "bin", "python");

if (!existsSync(venvPython)) {
  if (run(python, ["-m", "venv", join(root, ".venv")]) !== 0) {
    process.exit(1);
  }
}
if (run(venvPython, ["-m", "pip", "install", "-e", root]) !== 0) {
  process.exit(1);
}
if (run(venvPython, ["-m", "playwright", "install", "chromium"]) !== 0) {
  process.exit(1);
}

let failed = 0;
for (const source of sources) {
  console.log(`\n========== ${source} ==========\n`);
  if (run(venvPython, ["-m", "flight_deals", "smoke", source]) !== 0) {
    failed += 1;
  }
}
process.exit(failed === 0 ? 0 : 1);
