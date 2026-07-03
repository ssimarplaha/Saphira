import type { RobotSide, TcpFrame, TcpJogMode, TelemetrySnapshot } from "./types";

export interface DashboardState {
  current: TelemetrySnapshot | null;
  controlMode: "joint" | "tcp" | "cobot";
  tcpSide: RobotSide;
  tcpFrame: TcpFrame;
  tcpJogMode: TcpJogMode;
  simViewPanelVisible: boolean;
}

export function createInitialState(): DashboardState {
  return {
    current: null,
    controlMode: "joint",
    tcpSide: "left",
    tcpFrame: "world",
    tcpJogMode: "linear",
    simViewPanelVisible: true,
  };
}
