export type RobotSide = "left" | "right";
export type TcpFrame = "world" | "tool";
export type TcpJogMode = "linear" | "reorient";
export type ControlMode = "joint" | "tcp" | "cobot";
export type CoBotPlane = "xy" | "xz" | "yz";
export type AxisName = "x" | "y" | "z";
export type GripperAction = "open" | "close";
export type Vector3 = [number, number, number];

export interface AxisLocks {
  x: boolean;
  y: boolean;
  z: boolean;
}

export interface JointSnapshot {
  index: number;
  joint_id: number;
  name: string;
  value_rad: number;
  value_deg: number;
  target_rad: number;
  target_deg: number;
  range_min: number;
  range_max: number;
  selected: boolean;
}

export interface TcpSnapshot {
  site_name: string;
  position_m: [number, number, number];
  quaternion_wxyz: [number, number, number, number];
}

export interface PlaybackSnapshot {
  active: boolean;
  index: number;
  count: number;
  speed_rad_per_sec: number;
  loop: boolean;
}

export interface HardwareSnapshot {
  enabled: boolean;
  connected: boolean;
  output_enabled: boolean;
  dry_run: boolean;
  port: string | null;
  enabled_joint_count: number;
  enabled_joints: string[];
}

export interface DashboardViewSnapshot {
  browser_enabled?: boolean;
  native_enabled?: boolean;
}

export interface ArmPointSnapshot {
  name?: string;
  role?: string;
  position_m?: number[];
  joint?: Partial<JointSnapshot>;
}

export interface ArmSnapshot {
  points?: ArmPointSnapshot[];
}

export interface TelemetrySnapshot {
  available: boolean;
  message?: string;
  timestamp?: number;
  event?: string;
  model_path?: string;
  joint_count?: number;
  joints?: JointSnapshot[];
  selected_joint?: JointSnapshot;
  tcp?: Record<RobotSide, TcpSnapshot>;
  arms?: Record<RobotSide, ArmSnapshot>;
  playback?: PlaybackSnapshot;
  hardware?: HardwareSnapshot;
  view?: DashboardViewSnapshot;
}

export interface HistoryResponse {
  available: boolean;
  items: TelemetrySnapshot[];
}

export interface SavedJoint {
  joint_id: number;
  name?: string;
  value_rad: number;
}

export interface SavedPosition {
  id?: string;
  name: string;
  joints: SavedJoint[];
  created_at?: number;
}

export interface StoredSavedPosition extends SavedPosition {
  id: string;
  created_at: number;
}

export interface CoBotPathSample extends StoredSavedPosition {
  side: RobotSide;
  tcp_position_m: Vector3;
}

export type DashboardCommand =
  | { command: "set_joint"; joint_id: number; value_rad: number }
  | { command: "reset_pose"; speed_rad_per_sec?: number }
  | { command: "stop_motion" }
  | {
      command: "play_sequence";
      positions: SavedPosition[];
      speed_rad_per_sec?: number;
      loop?: boolean;
    }
  | { command: "stop_playback" }
  | { command: "set_playback_speed"; speed_rad_per_sec: number }
  | { command: "set_playback_loop"; loop: boolean }
  | { command: "set_arduino_output"; enabled: boolean }
  | { command: "move_tcp"; side: RobotSide; delta_m: Vector3 }
  | {
      command: "set_tcp_velocity";
      side: RobotSide;
      frame: TcpFrame;
      velocity_mps: Vector3;
    }
  | {
      command: "set_tcp_jog";
      side: RobotSide;
      mode: TcpJogMode;
      frame: TcpFrame;
      linear_velocity_mps: Vector3;
      angular_velocity_rad_s: Vector3;
    };

export interface CommandResponse {
  ok: boolean;
  command?: DashboardCommand & {
    command_id: string;
    created_at: number;
  };
  error?: string;
}

export interface RobotProgram {
  schema: "openaxis.saphira.robot-program";
  version: 1;
  exported_at: string;
  playback_speed_rad_per_sec?: number;
  playback_loop?: boolean;
  positions: SavedPosition[];
}

export interface ImportedRobotProgram {
  positions: StoredSavedPosition[];
  playbackSpeed: number;
  playbackLoop: boolean;
}

export interface DashboardState {
  current: TelemetrySnapshot | null;
  history: TelemetrySnapshot[];
  savedPositions: StoredSavedPosition[];
  controlMode: ControlMode;
  tcpSide: RobotSide;
  tcpFrame: TcpFrame;
  tcpJogMode: TcpJogMode;
  tcpLocks: AxisLocks;
  tcpLinearSpeed: number;
  tcpAngularSpeed: number;
  coBotSide: RobotSide;
  coBotPlane: CoBotPlane;
  coBotGain: number;
  coBotJointMode: boolean;
  coBotGhostMode: boolean;
  playbackLoop: boolean;
  coBotCommandState: string;
  coBotRecording: boolean;
  coBotPath: CoBotPathSample[];
  simViewBrowserEnabled: boolean;
  simViewPanelVisible: boolean;
  arduinoOutputEnabled: boolean;
}
