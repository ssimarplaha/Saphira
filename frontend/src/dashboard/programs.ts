import type {
  ImportedRobotProgram,
  RobotProgram,
  SavedJoint,
  StoredSavedPosition,
} from "../types";
import {
  normalizePlaybackSpeed,
  normalizeProgramLoop,
  safeProgramName,
} from "./format";

export const ROBOT_PROGRAM_SCHEMA = "openaxis.saphira.robot-program" as const;
export const ROBOT_PROGRAM_VERSION = 1 as const;

export function savedPositionPayload(position: StoredSavedPosition): {
  name: string;
  joints: SavedJoint[];
} {
  return {
    name: position.name,
    joints: position.joints.map((joint) => ({
      joint_id: joint.joint_id,
      value_rad: joint.value_rad,
    })),
  };
}

export function buildRobotProgramExport(
  positions: StoredSavedPosition[],
  playbackSpeed: number,
  playbackLoop: boolean,
): RobotProgram {
  return {
    schema: ROBOT_PROGRAM_SCHEMA,
    version: ROBOT_PROGRAM_VERSION,
    exported_at: new Date().toISOString(),
    playback_speed_rad_per_sec: playbackSpeed,
    playback_loop: playbackLoop,
    positions: positions.map((position, index) => ({
      name: safeProgramName(position.name, `Position ${index + 1}`),
      joints: position.joints.map((joint) => ({
        joint_id: Number(joint.joint_id),
        name: safeProgramName(joint.name, `Joint ${joint.joint_id}`),
        value_rad: Number(joint.value_rad),
      })),
      created_at: Number(position.created_at) || Date.now(),
    })),
  };
}

export function robotProgramFileName(now = new Date()): string {
  const stamp = now.toISOString().replace(/[:.]/g, "-");
  return `saphira-robot-program-${stamp}.json`;
}

export function extractRobotProgram(
  parsed: unknown,
  currentPlaybackSpeed: number,
  currentPlaybackLoop: boolean,
): ImportedRobotProgram {
  if (Array.isArray(parsed)) {
    return {
      positions: normalizeImportedProgramPositions(parsed),
      playbackSpeed: currentPlaybackSpeed,
      playbackLoop: currentPlaybackLoop,
    };
  }
  if (!isRecord(parsed)) {
    throw new Error("Robot program file is not valid JSON.");
  }

  const nestedProgram = isRecord(parsed.program) ? parsed.program : null;
  const source = Array.isArray(parsed.positions) ? parsed : nestedProgram;
  if (!source || !Array.isArray(source.positions)) {
    throw new Error("Robot program must include saved positions.");
  }

  const rawSpeed =
    source.playback_speed_rad_per_sec ??
    source.speed_rad_per_sec ??
    parsed.playback_speed_rad_per_sec ??
    parsed.speed_rad_per_sec;
  const rawLoop = source.playback_loop ?? source.loop ?? parsed.playback_loop ?? parsed.loop;

  return {
    positions: normalizeImportedProgramPositions(source.positions),
    playbackSpeed: normalizePlaybackSpeed(rawSpeed, currentPlaybackSpeed),
    playbackLoop: normalizeProgramLoop(rawLoop, currentPlaybackLoop),
  };
}

function normalizeImportedProgramPositions(rawPositions: unknown[]): StoredSavedPosition[] {
  const importedAt = Date.now();
  return rawPositions.map((rawPosition, positionIndex) => {
    if (!isRecord(rawPosition)) {
      throw new Error(`Position ${positionIndex + 1} is not valid.`);
    }
    const rawJoints = rawPosition.joints;
    if (!Array.isArray(rawJoints) || !rawJoints.length) {
      throw new Error(`Position ${positionIndex + 1} has no joints.`);
    }

    const joints = rawJoints.map((rawJoint, jointIndex) => {
      if (!isRecord(rawJoint)) {
        throw new Error(`Position ${positionIndex + 1}, joint ${jointIndex + 1} is not valid.`);
      }
      const jointId = Number(rawJoint.joint_id);
      const valueRad = Number(rawJoint.value_rad);
      if (!Number.isInteger(jointId) || !Number.isFinite(valueRad)) {
        throw new Error(`Position ${positionIndex + 1}, joint ${jointIndex + 1} is missing data.`);
      }
      return {
        joint_id: jointId,
        name: safeProgramName(rawJoint.name, `Joint ${jointId}`),
        value_rad: valueRad,
      };
    });

    return {
      id: `${importedAt}-${positionIndex + 1}`,
      name: safeProgramName(rawPosition.name, `Position ${positionIndex + 1}`),
      joints,
      created_at: Number(rawPosition.created_at) || importedAt,
    };
  });
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}
