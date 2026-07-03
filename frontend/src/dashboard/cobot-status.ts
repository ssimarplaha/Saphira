import type { JointSnapshot, RobotSide, TelemetrySnapshot } from "../types";
import { clampNumber, formatNumber } from "./format";
import { jointControlRange, jointControlValue } from "./gripper";
import { COBOT_SHOULDER_POSITIONS_M } from "./cobot-geometry";

export interface CoBotJointLimitValue {
  joint: JointSnapshot;
  range: { min: number; max: number };
  value: number;
  margin: number;
  ratio: number;
  nearestLimitRad: number;
}

export function sideJointValues(
  current: TelemetrySnapshot | null,
  side: RobotSide,
  includeHand: boolean,
): CoBotJointLimitValue[] {
  const sidePrefix = side === "right" ? "right/R_" : "left/L_";
  return (current?.joints ?? [])
    .filter((joint) => joint.name.startsWith(sidePrefix))
    .filter((joint) => includeHand || !joint.name.toLowerCase().includes("hand"))
    .map((joint) => {
      const range = jointControlRange(joint);
      const value = jointControlValue(joint, joint.target_rad ?? joint.value_rad);
      const span = range.max - range.min;
      const margin = span > 0 ? Math.min(0.08, span * 0.08) : 0;
      const ratio = span > 0 ? clampNumber((value - range.min) / span, 0, 1) : 0.5;
      const nearestLimitRad =
        span > 0 ? Math.min(Math.abs(value - range.min), Math.abs(range.max - value)) : Infinity;
      return { joint, range, value, margin, ratio, nearestLimitRad };
    })
    .filter((item) => Number.isFinite(item.value) && item.range.max > item.range.min);
}

export function limitLabel(current: TelemetrySnapshot | null, side: RobotSide): string {
  const values = sideJointValues(current, side, false);
  if (!values.length) return "-";
  const nearLimit = values.find((item) => {
    return item.value <= item.range.min + item.margin || item.value >= item.range.max - item.margin;
  });
  if (!nearLimit) return "Clear";
  return `${jointDisplayName(nearLimit.joint)} near limit`;
}

export function nearestLimitDetail(current: TelemetrySnapshot | null, side: RobotSide): string {
  const values = sideJointValues(current, side, true);
  if (!values.length) return "Limit detail waiting";
  const nearest = values.reduce((best, item) => {
    return item.nearestLimitRad < best.nearestLimitRad ? item : best;
  });
  return `${jointDisplayName(nearest.joint)}: ${formatNumber(nearest.nearestLimitRad * 57.295779513, 1)} deg to nearest limit`;
}

export function reachLabel(current: TelemetrySnapshot | null, side: RobotSide): string {
  const position = current?.tcp?.[side]?.position_m;
  const shoulder = COBOT_SHOULDER_POSITIONS_M[side];
  if (!position || position.length !== 3) return "-";
  const reach = Math.hypot(position[0] - shoulder[0], position[1] - shoulder[1], position[2] - shoulder[2]);
  return `${formatNumber(reach, 3)} m`;
}

export function jointDisplayName(joint: JointSnapshot): string {
  return joint.name.split("/").pop()?.replace(/^L_/, "").replace(/^R_/, "") || "Joint";
}
