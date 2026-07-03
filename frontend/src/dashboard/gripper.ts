import type { JointSnapshot, RobotSide, TelemetrySnapshot } from "../types";
import { clampNumber, formatNumber } from "./format";

export const GRIPPER_OPEN_RAD = 0;
export const GRIPPER_CLOSE_LIMITS_RAD: Record<RobotSide, number> = {
  left: (50 * Math.PI) / 180,
  right: (-50 * Math.PI) / 180,
};

export interface JointRange {
  min: number;
  max: number;
}

export interface GripperRange extends JointRange {
  open: number;
  close: number;
}

export function gripperJointNameForSide(side: RobotSide): string {
  return side === "right" ? "right/R_Hand" : "left/L_Hand";
}

export function gripperSideForJoint(joint: Pick<JointSnapshot, "name"> | null): RobotSide | "" {
  const name = String(joint?.name || "");
  if (name === "left/L_Hand" || (name.startsWith("left/") && name.toLowerCase().includes("hand"))) {
    return "left";
  }
  if (
    name === "right/R_Hand" ||
    (name.startsWith("right/") && name.toLowerCase().includes("hand"))
  ) {
    return "right";
  }
  return "";
}

export function gripperMotionRange(
  joint: Partial<JointSnapshot> | null,
  side: RobotSide | "" = gripperSideForJoint(joint as JointSnapshot | null),
): GripperRange | null {
  const rangeMin = Number(joint?.range_min);
  const rangeMax = Number(joint?.range_max);
  const closeLimit = side ? GRIPPER_CLOSE_LIMITS_RAD[side] : Number.NaN;
  if (
    !side ||
    !Number.isFinite(rangeMin) ||
    !Number.isFinite(rangeMax) ||
    !Number.isFinite(closeLimit)
  ) {
    return null;
  }

  const openValue = clampNumber(GRIPPER_OPEN_RAD, rangeMin, rangeMax);
  const closeValue = clampNumber(closeLimit, rangeMin, rangeMax);
  return {
    min: Math.min(openValue, closeValue),
    max: Math.max(openValue, closeValue),
    open: openValue,
    close: closeValue,
  };
}

export function jointControlRange(joint: Partial<JointSnapshot>): JointRange {
  const gripperRange = gripperMotionRange(joint);
  if (gripperRange) {
    return gripperRange;
  }
  const rangeMin = Number(joint.range_min);
  const rangeMax = Number(joint.range_max);
  return {
    min: Number.isFinite(rangeMin) ? rangeMin : 0,
    max: Number.isFinite(rangeMax) ? rangeMax : 0,
  };
}

export function jointControlValue(joint: Partial<JointSnapshot>, valueRad: unknown): number {
  const numericValue = Number(valueRad);
  if (!Number.isFinite(numericValue)) {
    return 0;
  }
  const range = jointControlRange(joint);
  return clampNumber(numericValue, range.min, range.max);
}

export function clampGripperJointValue(joint: Partial<JointSnapshot>, valueRad: unknown): number {
  const numericValue = Number(valueRad);
  const range = gripperMotionRange(joint);
  return range ? clampNumber(numericValue, range.min, range.max) : numericValue;
}

export function gripperJointForSide(
  side: RobotSide,
  current: TelemetrySnapshot | null,
): JointSnapshot | null {
  const joints = Array.isArray(current?.joints) ? current.joints : [];
  const expectedName = gripperJointNameForSide(side);
  return (
    joints.find((joint) => joint.name === expectedName) ||
    joints.find((joint) => {
      const name = String(joint.name || "");
      return name.startsWith(`${side}/`) && name.toLowerCase().includes("hand");
    }) ||
    null
  );
}

export function gripperTargetRad(joint: JointSnapshot): number {
  const value = Number(joint.target_rad ?? joint.value_rad);
  const target = Number.isFinite(value) ? value : GRIPPER_OPEN_RAD;
  return clampGripperJointValue(joint, target);
}

export function gripperActionValue(
  joint: JointSnapshot,
  side: RobotSide,
  action: "open" | "close",
): number {
  const range = gripperMotionRange(joint, side);
  if (!range) {
    return gripperTargetRad(joint);
  }
  return action === "close" ? range.close : range.open;
}

export function gripperValueLabel(valueRad: number): string {
  return `${formatNumber(valueRad, 3)} rad / ${formatNumber(valueRad * 57.295779513, 1)} deg`;
}
