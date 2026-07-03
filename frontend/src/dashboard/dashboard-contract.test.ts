import { describe, expect, it } from "vitest";
import html from "../../index.html?raw";

const inlineHandlerPattern = /\son(?:click|input|change|pointer[a-z]*|lostpointercapture)\s*=/i;

describe("dashboard HTML contract", () => {
  it("does not use inline event handlers", () => {
    expect(html).not.toMatch(inlineHandlerPattern);
    expect(html).toContain('data-action="mode"');
    expect(html).toContain('data-action="tcp-side"');
    expect(html).toContain('data-action="cobot-stop"');
  });
});
