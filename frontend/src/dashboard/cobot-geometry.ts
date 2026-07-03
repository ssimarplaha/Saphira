import type {
  ArmPointSnapshot,
  CoBotPlane,
  JointSnapshot,
  RobotSide,
  Vector3,
} from "../types";
import { clampNumber } from "./format";

export const COBOT_VIEWBOX = { width: 720, height: 460, padding: 54 } as const;
export const COBOT_BASE_SCALE = 1700;
export const COBOT_MIN_SCALE = 900;
export const COBOT_AXIS_NAMES = ["X", "Y", "Z"] as const;
export const COBOT_COMFORT_REACH_M = 0.22;
export const COBOT_MAX_REACH_M = 0.34;
export const COBOT_SHOULDER_POSITIONS_M: Record<RobotSide, Vector3> = {
  left: [-0.068, 0, 0.245],
  right: [0.068, -0.0004, 0.245],
};

export interface PlaneAxes {
  horizontal: 0 | 1 | 2;
  vertical: 0 | 1 | 2;
}

export interface ScreenPoint {
  x: number;
  y: number;
}

export interface CoBotPoint {
  name: string;
  role: string;
  position_m: Vector3;
  joint: JointSnapshot | null;
}

export interface ProjectedCoBotPoint extends CoBotPoint {
  x: number;
  y: number;
}

export interface CoBotProjection {
  scale: number;
  axes: PlaneAxes;
  anchorH: number;
  anchorV: number;
  shoulderX: number;
  shoulderY: number;
}

export interface EulerDegrees {
  roll: number;
  pitch: number;
  yaw: number;
}

export function coBotPlaneAxes(plane: CoBotPlane): PlaneAxes {
  if (plane === "xy") return { horizontal: 0, vertical: 1 };
  if (plane === "yz") return { horizontal: 1, vertical: 2 };
  return { horizontal: 0, vertical: 2 };
}

export function coBotPlaneAxisNames(plane: CoBotPlane): { horizontal: string; vertical: string } {
  const axes = coBotPlaneAxes(plane);
  return {
    horizontal: COBOT_AXIS_NAMES[axes.horizontal],
    vertical: COBOT_AXIS_NAMES[axes.vertical],
  };
}

export function coBotShoulderScreen(plane: CoBotPlane): ScreenPoint {
  if (plane === "xy") {
    return { x: COBOT_VIEWBOX.width / 2, y: COBOT_VIEWBOX.height / 2 };
  }
  return { x: COBOT_VIEWBOX.width / 2, y: 132 };
}

export function coBotFixedScale(plane: CoBotPlane): number {
  const screen = coBotShoulderScreen(plane);
  const horizontalRoom = Math.min(
    COBOT_VIEWBOX.width - COBOT_VIEWBOX.padding - screen.x,
    screen.x - COBOT_VIEWBOX.padding,
  );
  const verticalRoom = Math.min(
    screen.y - COBOT_VIEWBOX.padding,
    COBOT_VIEWBOX.height - COBOT_VIEWBOX.padding - screen.y,
  );
  const room = Math.max(Math.min(horizontalRoom, verticalRoom), COBOT_VIEWBOX.padding);
  const fitted = (room * 0.94) / COBOT_MAX_REACH_M;
  return Math.max(COBOT_MIN_SCALE, Math.min(COBOT_BASE_SCALE, fitted));
}

export function vectorMagnitude(vector: Vector3): number {
  return Math.hypot(vector[0], vector[1], vector[2]);
}

export function vectorDelta(target: Vector3, source: Vector3): Vector3 {
  return [target[0] - source[0], target[1] - source[1], target[2] - source[2]];
}

export function clampVectorDelta(delta: Vector3, limit: number): Vector3 {
  const magnitude = vectorMagnitude(delta);
  if (magnitude <= limit || magnitude <= 1e-9) {
    return delta;
  }
  const scale = limit / magnitude;
  return [delta[0] * scale, delta[1] * scale, delta[2] * scale];
}

export function quaternionToEulerDegrees(quaternion: unknown): EulerDegrees | null {
  if (!Array.isArray(quaternion) || quaternion.length !== 4) {
    return null;
  }
  const [w, x, y, z] = quaternion.map(Number);
  if (![w, x, y, z].every((value) => Number.isFinite(value))) {
    return null;
  }
  const sinrCosp = 2 * (w * x + y * z);
  const cosrCosp = 1 - 2 * (x * x + y * y);
  const roll = Math.atan2(sinrCosp, cosrCosp);
  const sinp = 2 * (w * y - z * x);
  const pitch = Math.abs(sinp) >= 1 ? Math.sign(sinp) * Math.PI / 2 : Math.asin(sinp);
  const sinyCosp = 2 * (w * z + x * y);
  const cosyCosp = 1 - 2 * (y * y + z * z);
  const yaw = Math.atan2(sinyCosp, cosyCosp);
  return {
    roll: roll * 57.295779513,
    pitch: pitch * 57.295779513,
    yaw: yaw * 57.295779513,
  };
}

export function normalizeArmPointPosition(value: unknown): Vector3 | null {
  if (!Array.isArray(value) || value.length !== 3) {
    return null;
  }
  const vector: Vector3 = [Number(value[0]), Number(value[1]), Number(value[2])];
  return vector.every((entry) => Number.isFinite(entry)) ? vector : null;
}

export function normalizeCoBotJoint(rawJoint: unknown): JointSnapshot | null {
  if (!isRecord(rawJoint)) {
    return null;
  }
  const jointId = Number(rawJoint.joint_id);
  const valueRad = Number(rawJoint.value_rad);
  const targetRad = Number(rawJoint.target_rad ?? rawJoint.value_rad);
  const rangeMin = Number(rawJoint.range_min);
  const rangeMax = Number(rawJoint.range_max);
  if (
    !Number.isFinite(jointId) ||
    !Number.isFinite(targetRad) ||
    !Number.isFinite(rangeMin) ||
    !Number.isFinite(rangeMax)
  ) {
    return null;
  }
  return {
    index: Number(rawJoint.index) || jointId,
    joint_id: jointId,
    name: String(rawJoint.name || `Joint ${jointId}`),
    value_rad: Number.isFinite(valueRad) ? valueRad : targetRad,
    value_deg: Number(rawJoint.value_deg) || targetRad * 57.295779513,
    target_rad: targetRad,
    target_deg: Number(rawJoint.target_deg) || targetRad * 57.295779513,
    range_min: rangeMin,
    range_max: rangeMax,
    selected: Boolean(rawJoint.selected),
  };
}

export function buildProjectedPoints(
  points: CoBotPoint[],
  side: RobotSide,
  plane: CoBotPlane,
): { points: ProjectedCoBotPoint[]; projection: CoBotProjection } {
  const axes = coBotPlaneAxes(plane);
  const shoulderScreen = coBotShoulderScreen(plane);
  const shoulderPoint = points[0];
  const anchor = shoulderPoint?.position_m ?? COBOT_SHOULDER_POSITIONS_M[side];
  const projection = {
    scale: coBotFixedScale(plane),
    axes,
    anchorH: anchor[axes.horizontal],
    anchorV: anchor[axes.vertical],
    shoulderX: shoulderScreen.x,
    shoulderY: shoulderScreen.y,
  };
  return {
    projection,
    points: points.map((point) => ({
      ...point,
      x: projection.shoulderX + (point.position_m[axes.horizontal] - projection.anchorH) * projection.scale,
      y: projection.shoulderY - (point.position_m[axes.vertical] - projection.anchorV) * projection.scale,
    })),
  };
}

export function fallbackArmPoints(
  side: RobotSide,
  tcpPosition: Vector3,
  siteName: string,
  plane: CoBotPlane,
): CoBotPoint[] {
  const shoulder = COBOT_SHOULDER_POSITIONS_M[side].slice() as Vector3;
  const axes = coBotPlaneAxes(plane);
  const reach = Math.max(vectorMagnitude(vectorDelta(tcpPosition, shoulder)), COBOT_COMFORT_REACH_M * 0.5);
  const upperLen = reach * 0.55;
  const lowerLen = reach - upperLen;
  const sh = shoulder[axes.horizontal];
  const sv = shoulder[axes.vertical];
  const th = tcpPosition[axes.horizontal];
  const tv = tcpPosition[axes.vertical];
  const planarDist = Math.max(Math.hypot(th - sh, tv - sv), 1e-5);
  const elbowDir = side === "left" ? -1 : 1;
  const baseAngle = Math.atan2(tv - sv, th - sh);
  const cosShoulder = (upperLen ** 2 + planarDist ** 2 - lowerLen ** 2) / Math.max(2 * upperLen * planarDist, 1e-9);
  const elbowAngle = baseAngle + elbowDir * Math.acos(clampNumber(cosShoulder, -1, 1));
  const elbow = shoulder.slice() as Vector3;
  elbow[axes.horizontal] = sh + Math.cos(elbowAngle) * upperLen;
  elbow[axes.vertical] = sv + Math.sin(elbowAngle) * upperLen;
  const wrist = elbow.map((value, axis) => value + (tcpPosition[axis] - value) * 0.7) as Vector3;
  return [
    point(`${side}/Shoulder`, "link", shoulder),
    point(`${side}/UpperArm`, "link", mid(shoulder, elbow)),
    point(`${side}/Elbow`, "link", elbow),
    point(`${side}/LowerArm`, "link", mid(elbow, wrist)),
    point(`${side}/Wrist`, "link", wrist),
    point(siteName || `${side}/tcp`, "tcp", tcpPosition),
  ];
}

export function pointFromSnapshot(snapshot: ArmPointSnapshot, joint: JointSnapshot | null): CoBotPoint | null {
  const position = normalizeArmPointPosition(snapshot.position_m);
  if (!position) {
    return null;
  }
  return {
    name: snapshot.name || "",
    role: snapshot.role || "link",
    position_m: position,
    joint,
  };
}

function mid(a: Vector3, b: Vector3): Vector3 {
  return a.map((value, index) => value + (b[index] - value) * 0.5) as Vector3;
}

function point(name: string, role: string, position: Vector3): CoBotPoint {
  return { name, role, position_m: position, joint: null };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}
