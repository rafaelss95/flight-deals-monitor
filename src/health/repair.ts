import { mkdirSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { log } from "../log.js";
import { buildIssueBody, issueTitle, type IncidentReport } from "./issue.js";

export interface RepairConfig {
  token: string | null;
  repository: string | null;
  ref: string;
  incidentDir: string;
}

export function readRepairConfig(env: NodeJS.ProcessEnv): RepairConfig {
  return {
    token: blankToNull(env.GITHUB_TOKEN),
    repository: blankToNull(env.GITHUB_REPOSITORY),
    ref: blankToNull(env.GITHUB_REF_NAME) ?? "main",
    incidentDir: blankToNull(env.INCIDENT_DIR) ?? "data/incidents",
  };
}

export async function recordBreakage(config: RepairConfig, report: IncidentReport): Promise<void> {
  mkdirSync(config.incidentDir, { recursive: true });
  const base = resolve(config.incidentDir, report.incidentId);
  writeFileSync(
    `${base}.json`,
    JSON.stringify(
      { ...report, htmlSnapshot: undefined, htmlBytes: report.htmlSnapshot?.length ?? 0 },
      null,
      2,
    ),
  );
  writeFileSync(`${base}.html`, report.htmlSnapshot ?? "");
  log("warn", "Incident saved.", { path: `${base}.json` });

  if (!config.token || !config.repository) {
    log("warn", "GITHUB_TOKEN or GITHUB_REPOSITORY is missing. The issue was not opened.", {
      scraper: report.scraperId,
    });
    return;
  }

  const body = buildIssueBody(report);
  const title = issueTitle(report.scraperId);
  try {
    await ensureLabel(config, "scraper-broken");
    const existing = await findOpenIssue(config, title);
    if (existing) {
      await commentOnIssue(config, existing, body);
    } else {
      await createIssue(config, title, body);
    }
    await dispatchRepair(config, report);
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    log("error", "Failed to notify GitHub. The local incident was kept.", { message });
  }
}

async function ensureLabel(config: RepairConfig, name: string): Promise<void> {
  const response = await github(config, "POST", `/repos/${config.repository}/labels`, {
    name,
    color: "b60205",
    description: "Scraper with no readable price",
  });
  if (response.ok || response.status === 422) return;
  log("warn", "Could not create the scraper-broken label.", { status: response.status });
}

async function findOpenIssue(config: RepairConfig, title: string): Promise<number | null> {
  const response = await github(
    config,
    "GET",
    `/repos/${config.repository}/issues?state=open&labels=scraper-broken&per_page=50`,
  );
  if (!response.ok) return null;
  const issues = (await response.json()) as { number?: number; title?: string }[];
  const found = issues.find((issue) => issue.title === title && typeof issue.number === "number");
  return found?.number ?? null;
}

async function createIssue(config: RepairConfig, title: string, body: string): Promise<void> {
  let response = await github(config, "POST", `/repos/${config.repository}/issues`, {
    title,
    body,
    labels: ["scraper-broken"],
  });
  if (response.status === 422) {
    response = await github(config, "POST", `/repos/${config.repository}/issues`, { title, body });
  }
  if (!response.ok) {
    const text = await response.text();
    throw new Error(`Creating the issue failed (${response.status}): ${text.slice(0, 300)}`);
  }
  log("info", "Repair issue opened.", { title });
}

async function commentOnIssue(config: RepairConfig, number: number, body: string): Promise<void> {
  const response = await github(
    config,
    "POST",
    `/repos/${config.repository}/issues/${number}/comments`,
    { body },
  );
  if (!response.ok) {
    const text = await response.text();
    throw new Error(`Commenting on the issue failed (${response.status}): ${text.slice(0, 300)}`);
  }
}

async function dispatchRepair(config: RepairConfig, report: IncidentReport): Promise<void> {
  const response = await github(
    config,
    "POST",
    `/repos/${config.repository}/actions/workflows/repair-scraper.yml/dispatches`,
    {
      ref: config.ref,
      inputs: {
        scraper: report.scraperId,
        incident_id: report.incidentId,
        detail: report.detail.slice(0, 500),
      },
    },
  );
  if (!response.ok && response.status !== 204) {
    const text = await response.text();
    log("warn", "workflow_dispatch was not accepted. The issue, if opened, is still valid.", {
      status: response.status,
      body: text.slice(0, 300),
    });
    return;
  }
  log("info", "workflow_dispatch sent. This flow does not merge anything.", {
    scraper: report.scraperId,
  });
}

async function github(
  config: RepairConfig,
  method: string,
  path: string,
  body?: unknown,
): Promise<Response> {
  return fetch(`https://api.github.com${path}`, {
    method,
    headers: {
      authorization: `Bearer ${config.token ?? ""}`,
      accept: "application/vnd.github+json",
      "user-agent": "flight-deals-monitor",
      "x-github-api-version": "2022-11-28",
    },
    body: body === undefined ? null : JSON.stringify(body),
  });
}

function blankToNull(value: string | undefined): string | null {
  const trimmed = value?.trim();
  return trimmed ? trimmed : null;
}
