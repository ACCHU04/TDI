import { describe, expect, it } from "vitest";

import {
  evaluationScopeLine,
  modelSource,
  publicReleaseLabel,
  publicText,
} from "./public-labels";

describe("public labels", () => {
  it("neutralises internal week and reproduction wording", () => {
    expect(publicText("Week 12 pilot metrics")).toBe("Evaluation pilot metrics");
    expect(publicText("Week 10 candidate artifact")).toBe("candidate set");
    expect(publicText("Local reproduction")).toBe("Locally retrained model");
    expect(publicText("M3")).toBe("milestone");
  });

  it("keeps both provenance sources distinct", () => {
    expect(modelSource.original).toBe("Original research checkpoint");
    expect(modelSource.retrained).toBe("Locally retrained model");
    expect(publicReleaseLabel(null)).toBe("Evaluation release");
  });

  it("states the evaluation scope without claiming annotation completion", () => {
    expect(evaluationScopeLine).toContain("48 compound–target pairs");
    expect(evaluationScopeLine).toContain("47 publications");
    expect(evaluationScopeLine).toContain("in progress");
  });
});
