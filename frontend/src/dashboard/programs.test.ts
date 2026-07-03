import { describe, expect, it } from "vitest";
import {
  ROBOT_PROGRAM_SCHEMA,
  ROBOT_PROGRAM_VERSION,
  buildRobotProgramExport,
  extractRobotProgram,
  robotProgramFileName,
  savedPositionPayload,
} from "./programs";

describe("robot program helpers", () => {
  it("exports and strips runtime-only saved position fields for playback", () => {
    const position = {
      id: "p1",
      name: "Home",
      created_at: 10,
      joints: [{ joint_id: 1, name: "left/L_Shoulder", value_rad: 0.2 }],
    };

    expect(savedPositionPayload(position)).toEqual({
      name: "Home",
      joints: [{ joint_id: 1, value_rad: 0.2 }],
    });
    expect(buildRobotProgramExport([position], 1.4, true)).toMatchObject({
      schema: ROBOT_PROGRAM_SCHEMA,
      version: ROBOT_PROGRAM_VERSION,
      playback_speed_rad_per_sec: 1.4,
      playback_loop: true,
      positions: [
        {
          name: "Home",
          created_at: 10,
          joints: [{ joint_id: 1, name: "left/L_Shoulder", value_rad: 0.2 }],
        },
      ],
    });
  });

  it("imports nested and legacy array program shapes", () => {
    expect(
      extractRobotProgram(
        {
          program: {
            positions: [{ name: "A", joints: [{ joint_id: "2", value_rad: "0.4" }] }],
            playback_speed_rad_per_sec: "2.5",
            playback_loop: "yes",
          },
        },
        1,
        false,
      ),
    ).toMatchObject({
      playbackSpeed: 2.5,
      playbackLoop: true,
      positions: [{ name: "A", joints: [{ joint_id: 2, name: "Joint 2", value_rad: 0.4 }] }],
    });

    expect(
      extractRobotProgram([{ joints: [{ joint_id: 3, value_rad: -0.1 }] }], 1.2, true),
    ).toMatchObject({ playbackSpeed: 1.2, playbackLoop: true });
  });

  it("uses filesystem-safe timestamped names", () => {
    expect(robotProgramFileName(new Date("2026-07-03T12:34:56.789Z"))).toBe(
      "saphira-robot-program-2026-07-03T12-34-56-789Z.json",
    );
  });
});
