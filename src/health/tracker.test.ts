import { describe, expect, it } from "vitest";
import { applyOutcome, freshHealth } from "./tracker.js";

describe("scraper health", () => {
  const now = new Date("2026-12-02T12:00:00.000Z");

  it("marks the scraper broken only after N failures in a row", () => {
    let state = freshHealth("latam");
    state = applyOutcome(state, "blocked", "403", now, 3).state;
    state = applyOutcome(state, "empty", "no price", now, 3).state;
    expect(state.status).toBe("ok");
    const broken = applyOutcome(state, "malformed", "html changed", now, 3);
    expect(broken.becameBroken).toBe(true);
    expect(broken.state.status).toBe("broken");
    expect(broken.state.consecutiveFailures).toBe(3);
  });

  it("a real no-availability result is not a failure, and a good search recovers", () => {
    let state = freshHealth("gol");
    state = applyOutcome(state, "blocked", "403", now, 2).state;
    const emptyPage = applyOutcome(state, "no_availability", "no flight", now, 2);
    expect(emptyPage.state.consecutiveFailures).toBe(0);
    expect(emptyPage.state.status).toBe("ok");

    const broken = applyOutcome(
      applyOutcome(freshHealth("gol"), "error", "timeout", now, 1).state,
      "ok",
      "ok",
      now,
      1,
    );
    expect(broken.recovered).toBe(true);
    expect(broken.state.status).toBe("ok");
    expect(broken.state.consecutiveFailures).toBe(0);
  });

  it("does not treat a later failure as a new breakage while the source stays broken", () => {
    const first = applyOutcome(freshHealth("azul"), "blocked", "403", now, 1);
    expect(first.becameBroken).toBe(true);
    const again = applyOutcome(first.state, "blocked", "403", now, 1);
    expect(again.becameBroken).toBe(false);
    expect(again.state.status).toBe("broken");
    expect(again.state.consecutiveFailures).toBe(2);
  });
});
