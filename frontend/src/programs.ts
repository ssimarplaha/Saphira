import type { RobotProgram, SavedPosition } from "./types";

export const ROBOT_PROGRAM_SCHEMA = "openaxis.saphira.robot-program" as const;
export const ROBOT_PROGRAM_VERSION = 1 as const;

export function createRobotProgram(positions: SavedPosition[]): RobotProgram {
  return {
    schema: ROBOT_PROGRAM_SCHEMA,
    version: ROBOT_PROGRAM_VERSION,
    exported_at: new Date().toISOString(),
    positions,
  };
}

export function parseRobotProgram(value: unknown): RobotProgram {
  if (!isRecord(value)) {
    throw new Error("Robot program must be an object.");
  }
  if (value.schema !== ROBOT_PROGRAM_SCHEMA || value.version !== ROBOT_PROGRAM_VERSION) {
    throw new Error("Unsupported robot program schema or version.");
  }
  if (!Array.isArray(value.positions)) {
    throw new Error("Robot program positions must be a list.");
  }
  return value as unknown as RobotProgram;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}
