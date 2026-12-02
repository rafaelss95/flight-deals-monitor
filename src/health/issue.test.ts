import { describe, expect, it } from "vitest";
import { buildIssueBody } from "./issue.js";

describe("repair issue", () => {
  it("includes the scraper, the command, and the no-auto-merge rule", () => {
    const body = buildIssueBody({
      scraperId: "azul",
      displayName: "Azul",
      outcome: "blocked",
      detail: "HTTP 403",
      consecutiveFailures: 3,
      observedAt: "2026-12-02T12:00:00.000Z",
      htmlSnapshot: "<html>Access Denied</html>",
      incidentId: "2026-12-02T12-00-00.000Z-azul",
    });
    expect(body).toContain("`azul`");
    expect(body).toContain("npm run smoke -- azul");
    expect(body.toLowerCase()).toContain("do not auto-merge");
    expect(body).toContain("Access Denied");
    expect(body).toContain("blocked");
  });
});
