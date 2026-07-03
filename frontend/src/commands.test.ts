import { describe, expect, it } from "vitest";
import { moveTcp, playSequence, setArduinoOutput, setJoint, setTcpJog } from "./commands";

describe("dashboard command builders", () => {
  it("builds stable joint and playback payloads", () => {
    expect(setJoint(4, 0.25)).toEqual({
      command: "set_joint",
      joint_id: 4,
      value_rad: 0.25,
    });
    expect(
      playSequence([{ name: "Home", joints: [{ joint_id: 1, value_rad: 0 }] }], 1.5, true),
    ).toEqual({
      command: "play_sequence",
      positions: [{ name: "Home", joints: [{ joint_id: 1, value_rad: 0 }] }],
      speed_rad_per_sec: 1.5,
      loop: true,
    });
  });

  it("builds stable TCP and hardware payloads", () => {
    expect(setTcpJog("left", "linear", "tool", [0.01, 0, 0])).toEqual({
      command: "set_tcp_jog",
      side: "left",
      mode: "linear",
      frame: "tool",
      linear_velocity_mps: [0.01, 0, 0],
      angular_velocity_rad_s: [0, 0, 0],
    });
    expect(moveTcp("right", [0, 0.01, 0])).toEqual({
      command: "move_tcp",
      side: "right",
      delta_m: [0, 0.01, 0],
    });
    expect(setArduinoOutput(false)).toEqual({ command: "set_arduino_output", enabled: false });
  });
});
