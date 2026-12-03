// site/src/bind.format.test.js
// The site's one number format: a value that rounds to zero prints as 0, never -0 (A.382).
import { describe, expect, it } from "vitest";
import results from "./data/results.json";
import { formatted } from "./bind.js";

const SIGNED_ZERO = /^-0(\.0+)?$/;

describe("formatted (A.382)", () => {
  it("prints negative zero and a value that rounds to it without a sign", () => {
    expect(formatted(-0)).toBe("0");
    expect(formatted(-0.0001)).toBe("0");
  });

  it("keeps the sign of a value that does not round to zero", () => {
    expect(formatted(-0.0019)).toBe("-0.002");
  });

  it("prints no recorded Results value as a signed zero", () => {
    const numbers = results.milestones
      .flatMap((section) => (section.entries ?? []).map((entry) => entry.value))
      .filter((value) => typeof value === "number");
    expect(numbers.length).toBeGreaterThan(0);
    for (const value of numbers) {
      expect(formatted(value)).not.toMatch(SIGNED_ZERO);
    }
  });
});
