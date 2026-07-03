import { describe, expect, it } from "vitest";
import type { JointSnapshot } from "../types";
import {
  gripperActionValue,
  gripperMotionRange,
  gripperSideForJoint,
  jointControlValue,
} from "./gripper";

const leftHand: JointSnapshot = {
  index: 1,
  joint_id: 7,
  name: "left/L_Hand",
  value_rad: 0,
  value_deg: 0,
  target_rad: 0,
  target_deg: 0,
  range_min: -0.2,
  range_max: 1,
  selected: false,
};

describe("gripper helpers", () => {
  it("calculates side-specific gripper ranges", () => {
    expect(gripperSideForJoint(leftHand)).toBe("left");
    expect(gripperMotionRange(leftHand)).toEqual({
      min: 0,
      max: expect.closeTo(0.8726646259971648),
      open: 0,
      close: expect.closeTo(0.8726646259971648),
    });
  });

  it("clamps joint controls to the active control range", () => {
    expect(gripperActionValue(leftHand, "left", "open")).toBe(0);
    expect(jointControlValue(leftHand, 2)).toBeCloseTo(0.8726646259971648);
  });
});
