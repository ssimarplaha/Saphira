import type {
  DashboardCommand,
  RobotSide,
  SavedPosition,
  TcpFrame,
  TcpJogMode,
  Vector3,
} from "./types";

export function setJoint(jointId: number, valueRad: number): DashboardCommand {
  return { command: "set_joint", joint_id: jointId, value_rad: valueRad };
}

export function playSequence(
  positions: SavedPosition[],
  speedRadPerSec: number,
  loop: boolean,
): DashboardCommand {
  return {
    command: "play_sequence",
    positions,
    speed_rad_per_sec: speedRadPerSec,
    loop,
  };
}

export function setTcpJog(
  side: RobotSide,
  mode: TcpJogMode,
  frame: TcpFrame,
  linearVelocityMps: Vector3,
  angularVelocityRadS: Vector3 = [0, 0, 0],
): DashboardCommand {
  return {
    command: "set_tcp_jog",
    side,
    mode,
    frame,
    linear_velocity_mps: linearVelocityMps,
    angular_velocity_rad_s: angularVelocityRadS,
  };
}

export function moveTcp(side: RobotSide, deltaM: Vector3): DashboardCommand {
  return { command: "move_tcp", side, delta_m: deltaM };
}

export function setArduinoOutput(enabled: boolean): DashboardCommand {
  return { command: "set_arduino_output", enabled };
}

export function resetPose(speedRadPerSec: number): DashboardCommand {
  return { command: "reset_pose", speed_rad_per_sec: speedRadPerSec };
}

export function stopMotion(): DashboardCommand {
  return { command: "stop_motion" };
}

export function stopPlaybackCommand(): DashboardCommand {
  return { command: "stop_playback" };
}

export function setPlaybackSpeed(speedRadPerSec: number): DashboardCommand {
  return { command: "set_playback_speed", speed_rad_per_sec: speedRadPerSec };
}

export function setPlaybackLoop(loop: boolean): DashboardCommand {
  return { command: "set_playback_loop", loop };
}
