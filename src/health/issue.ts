export interface IncidentReport {
  scraperId: string;
  displayName: string;
  outcome: string;
  detail: string;
  consecutiveFailures: number;
  observedAt: string;
  htmlSnapshot: string | null;
  incidentId: string;
}

const ISSUE_HTML_LIMIT = 40_000;

export function buildIssueBody(report: IncidentReport): string {
  const html = report.htmlSnapshot ? report.htmlSnapshot.slice(0, ISSUE_HTML_LIMIT) : "(no HTML)";
  return [
    `Scraper \`${report.scraperId}\` (${report.displayName}) was marked broken after ${report.consecutiveFailures} searches in a row with no readable price.`,
    "",
    `- Status: \`${report.outcome}\``,
    `- When: ${report.observedAt}`,
    `- Incident: \`${report.incidentId}\``,
    `- Detail: ${report.detail}`,
    "",
    "The monitor does not invent prices. This issue asks a coding agent to open a fix pull request. Rafael reviews and approves it. Do not auto-merge.",
    "",
    "How to reproduce on the monitor machine:",
    "",
    "```bash",
    `npm run smoke -- ${report.scraperId}`,
    "```",
    "",
    "Where to edit:",
    "",
    `- \`src/scrapers/${report.scraperId}/\``,
    "- Parsers may only return a value the HTML actually shows.",
    "- If the status is `blocked` (HTTP 403, captcha, Access Denied), the VPS IP may have been rejected. Check that before changing a selector.",
    "",
    "<details><summary>Page HTML (truncated)</summary>",
    "",
    "```html",
    html,
    "```",
    "",
    "</details>",
  ].join("\n");
}

export function issueTitle(scraperId: string): string {
  return `[scraper-broken] ${scraperId}`;
}
