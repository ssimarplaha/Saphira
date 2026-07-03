import type {
  CoBotPathSample,
  CoBotPlane,
  DashboardState,
  RobotSide,
  TcpFrame,
  TcpJogMode,
  TelemetrySnapshot,
} from "../types";
import { loadSavedPositions, loadSimViewPanelVisible } from "./storage";

export const DASHBOARD_ROUTE_PATH = "/openaxis/saphira";
export const OPENAXIS_ROUTE_PATH = "/saphira";
export const HISTORY_REFRESH_MS = 100;

export const state: DashboardState = {
  current: null,
  history: [],
  savedPositions: loadSavedPositions(),
  controlMode: "joint",
  tcpSide: "left",
  tcpFrame: "world",
  tcpJogMode: "linear",
  tcpLocks: { x: false, y: false, z: false },
  tcpLinearSpeed: 0.025,
  tcpAngularSpeed: 0.35,
  coBotSide: "left",
  coBotPlane: "xz",
  coBotGain: 1,
  coBotJointMode: false,
  coBotGhostMode: true,
  playbackLoop: false,
  coBotCommandState: "Idle",
  coBotRecording: false,
  coBotPath: [],
  simViewBrowserEnabled: true,
  simViewPanelVisible: loadSimViewPanelVisible(),
  arduinoOutputEnabled: false,
};

export interface DashboardRuntime {
  activeSliderId: number | null;
  commandInFlight: boolean;
  coBotCommandInFlight: boolean;
  tcpCommandInFlight: boolean;
  lastHistoryRefreshAt: number;
  lastHistorySignature: string;
  commandSequence: number;
}

export const runtime: DashboardRuntime = {
  activeSliderId: null,
  commandInFlight: false,
  coBotCommandInFlight: false,
  tcpCommandInFlight: false,
  lastHistoryRefreshAt: 0,
  lastHistorySignature: "",
  commandSequence: 0,
};

export function nextCommandId(commandName: string): string {
  runtime.commandSequence += 1;
  return `${Date.now()}-${commandName}-${runtime.commandSequence}`;
}

export function setCurrentTelemetry(current: TelemetrySnapshot): void {
  state.current = current;
}

export function replaceHistory(history: TelemetrySnapshot[]): void {
  state.history = history;
}

export function replaceSavedPositions(positions: DashboardState["savedPositions"]): void {
  state.savedPositions = positions;
}

export function replaceCoBotPath(path: CoBotPathSample[]): void {
  state.coBotPath = path;
}

export function robotSide(value: string | null | undefined): RobotSide {
  return value === "right" ? "right" : "left";
}

export function tcpFrame(value: string | null | undefined): TcpFrame {
  return value === "tool" ? "tool" : "world";
}

export function tcpJogMode(value: string | null | undefined): TcpJogMode {
  return value === "reorient" ? "reorient" : "linear";
}

export function coBotPlane(value: string | null | undefined): CoBotPlane {
  return value === "xy" || value === "yz" ? value : "xz";
}
