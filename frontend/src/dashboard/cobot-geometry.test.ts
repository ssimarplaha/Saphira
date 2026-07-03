import { describe, expect, it } from "vitest";
import {
  buildProjectedPoints,
  clampVectorDelta,
  coBotPlaneAxisNames,
  fallbackArmPoints,
  quaternionToEulerDegrees,
  vectorMagnitude,
} from "./cobot-geometry";

describe("Co-Bot geometry helpers", () => {
  it("projects fallback arm points into the selected teaching plane", () => {
    const points = fallbackArmPoints("left", [-0.02, 0, 0.32], "left/tcp", "xz");
    const projected = buildProjectedPoints(points, "left", "xz");

    expect(coBotPlaneAxisNames("xz")).toEqual({ horizontal: "X", vertical: "Z" });
    expect(points.at(-1)?.role).toBe("tcp");
    expect(projected.points.at(-1)?.x).toEqual(expect.any(Number));
    expect(projected.projection.scale).toBeGreaterThan(0);
  });

  it("clamps large TCP deltas without changing direction", () => {
    const delta = clampVectorDelta([0.1, 0, 0], 0.012);

    expect(vectorMagnitude(delta)).toBeCloseTo(0.012);
    expect(delta[0]).toBeGreaterThan(0);
  });

  it("converts identity quaternion to zero roll pitch yaw", () => {
    expect(quaternionToEulerDegrees([1, 0, 0, 0])).toEqual({
      roll: 0,
      pitch: 0,
      yaw: 0,
    });
  });
});
