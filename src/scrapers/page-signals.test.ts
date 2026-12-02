import { describe, expect, it } from "vitest";
import { classifyPage } from "./page-signals.js";

describe("classifyPage", () => {
  it("separates a block from no availability", () => {
    expect(classifyPage({ httpStatus: 403, title: "Access Denied", text: "Reference #18" })).toBe(
      "blocked",
    );
    expect(
      classifyPage({ httpStatus: 200, title: "Skyscanner", text: "Are you a person or a robot?" }),
    ).toBe("blocked");
    expect(
      classifyPage({
        httpStatus: 200,
        title: "LATAM",
        text: "Não encontramos voos para essa data.",
      }),
    ).toBe("no_availability");
    expect(
      classifyPage({
        httpStatus: 200,
        title: "Google Voos",
        text: "17 resultados encontrados. R$ 588",
      }),
    ).toBeNull();
    expect(classifyPage({ httpStatus: 429, title: "Too Many Requests", text: "slow down" })).toBe(
      "blocked",
    );
    expect(
      classifyPage({
        httpStatus: 200,
        title: "LATAM",
        text: "Access Denied. Não encontramos voos para essa data.",
      }),
    ).toBe("blocked");
  });
});
