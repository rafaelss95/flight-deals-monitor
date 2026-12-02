#!/usr/bin/env node
// Smoke the public flight pages. Node downloads uv, and uv downloads Python 3.13.

import { spawnSync } from "node:child_process";
import { chmodSync, existsSync, mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const sources = ["google-flights", "azul", "gol", "latam", "skyscanner", "tap"];
const uvVersion = "0.13.12";

function run(command, args) {
  const result = spawnSync(command, args, { cwd: root, stdio: "inherit" });
  if (result.error) {
    console.error(result.error.message);
    return 1;
  }
  return result.status ?? 1;
}

function uvAsset() {
  const arch = process.arch === "arm64" ? "aarch64" : "x86_64";
  if (process.arch !== "arm64" && process.arch !== "x64") {
    console.error(`This installer does not have a build for ${process.arch}.`);
    process.exit(1);
  }
  if (process.platform === "linux") {
    return `uv-${arch}-unknown-linux-gnu`;
  }
  if (process.platform === "darwin") {
    return `uv-${arch}-apple-darwin`;
  }
  if (process.platform === "win32") {
    return `uv-${arch}-pc-windows-msvc`;
  }
  console.error(`This installer does not have a build for ${process.platform}.`);
  process.exit(1);
}

async function download(url, destination) {
  const response = await fetch(url);
  if (!response.ok) {
    console.error(`Download failed (${response.status}): ${url}`);
    process.exit(1);
  }
  writeFileSync(destination, Buffer.from(await response.arrayBuffer()));
}

async function uvBinary() {
  const folder = uvAsset();
  const binaryName = process.platform === "win32" ? "uv.exe" : "uv";
  const binary = join(root, ".tools", folder, binaryName);
  if (existsSync(binary)) {
    return binary;
  }
  mkdirSync(join(root, ".tools"), { recursive: true });
  const extension = process.platform === "win32" ? "zip" : "tar.gz";
  const archiveName = `${folder}.${extension}`;
  const archive = join(root, ".tools", archiveName);
  const url = `https://github.com/astral-sh/uv/releases/download/${uvVersion}/${archiveName}`;
  console.log(`Downloading Python installer ${uvVersion}.`);
  await download(url, archive);
  const extract = extension === "zip" ? ["-xf", archive] : ["-xzf", archive];
  if (run("tar", [...extract, "-C", join(root, ".tools")]) !== 0) {
    process.exit(1);
  }
  if (process.platform !== "win32") {
    chmodSync(binary, 0o755);
  }
  return binary;
}

const uv = await uvBinary();
console.log("Installing Python 3.13.");
if (run(uv, ["python", "install", "3.13"]) !== 0) {
  process.exit(1);
}
if (run(uv, ["sync", "--frozen"]) !== 0) {
  process.exit(1);
}
if (run(uv, ["run", "playwright", "install", "chromium"]) !== 0) {
  process.exit(1);
}

let failed = 0;
for (const source of sources) {
  console.log(`\n========== ${source} ==========\n`);
  if (run(uv, ["run", "flight-deals", "smoke", source]) !== 0) {
    failed += 1;
  }
}
process.exit(failed === 0 ? 0 : 1);
