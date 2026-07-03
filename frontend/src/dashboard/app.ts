import { DashboardApi } from "../api";
import { resetPose } from "../commands";
import type {
  AxisName,
  CoBotPlane,
  ControlMode,
  GripperAction,
  RobotSide,
  TcpFrame,
  TcpJogMode,
  TelemetrySnapshot,
} from "../types";
import { ChartsController } from "./charts";
import { CoBotController } from "./cobot";
import { dataActionElement, elementById, eventInput, setActive, setHidden, setText } from "./dom";
import { HardwareController } from "./hardware";
import { JointController } from "./joints";
import { PlaybackController } from "./playback";
import { SimViewController, normalizeDashboardUrl } from "./sim-view";
import { TcpController, axisNameFromAction } from "./tcp";
import { HISTORY_REFRESH_MS, runtime, setCurrentTelemetry, state } from "./app-state";

const COMMAND_THROTTLE_MS = 16;
const REFRESH_MS = 100;

export class DashboardApp {
  private readonly api = new DashboardApi();
  private readonly charts = new ChartsController();
  private readonly hardware = new HardwareController(this.api);
  private readonly joints = new JointController(this.api);
  private readonly playback = new PlaybackController(
    this.api,
    () => this.joints.captureCurrentPosition(),
    () => this.joints.clearPending(),
  );
  private readonly cobot = new CoBotController(
    this.api,
    (jointId, valueRad, immediate) => this.joints.queueJointCommand(jointId, valueRad, immediate),
    (jointId) => this.joints.currentJointById(jointId),
    () => this.joints.captureCurrentPosition(),
    () => this.joints.clearPending(),
    () => this.joints.isCommandInFlight(),
    () => this.playback.currentPlaybackSpeed(),
  );
  private readonly tcp = new TcpController(
    this.api,
    (jointId, valueRad, immediate) => this.joints.queueJointCommand(jointId, valueRad, immediate),
    (joint, valueRad) => this.cobot.updateGripperPreview(joint, valueRad),
  );
  private readonly simView = new SimViewController();

  start(): void {
    normalizeDashboardUrl();
    this.bindEvents();
    this.joints.setSafetyRender(() => this.cobot.renderSafety(state.current));
    this.playback.updatePlaybackSpeedLabel(this.playback.currentPlaybackSpeed());
    this.playback.renderPlaybackLoopButton();
    this.tcp.renderAxisLocks();
    this.tcp.configureSpeedSlider();
    this.tcp.setJogMode("linear");
    this.tcp.setFrame("world");
    this.cobot.updateGainLabel(state.coBotGain);
    this.cobot.setPlane("xz");
    this.setControlMode("joint");
    this.tcp.setSide("left");
    this.cobot.setSide("left");
    this.hardware.render(null);
    this.playback.renderSavedPositions();
    this.simView.updatePanelVisibility();
    this.simView.renderTelemetry(null);
    void this.refresh();
    this.simView.scheduleFrame(0);
    window.setInterval(() => void this.refresh(), REFRESH_MS);
    window.setInterval(() => void this.joints.drainCommandQueue(), COMMAND_THROTTLE_MS);
    this.tcp.startInterval();
    this.tcp.drainInterval();
    this.cobot.startInterval();
    this.simView.bind();
  }

  private bindEvents(): void {
    this.joints.bind();
    this.playback.bind();
    this.tcp.bind();
    this.cobot.bind();
    this.hardware.bind();
    document.addEventListener("click", (event) => this.handleClick(event));
    document.addEventListener("input", (event) => this.handleInput(event));
    document.addEventListener("pointerdown", (event) => this.handlePointerDown(event));
  }

  private handleClick(event: Event): void {
    const element = dataActionElement(event);
    if (!element) return;
    const action = element.dataset.action || "";
    if (action === "save-position") this.playback.saveCurrentPosition();
    else if (action === "export-program") this.playback.exportRobotProgram();
    else if (action === "import-program") this.playback.openRobotProgramImport();
    else if (action === "play-saved") void this.playback.playSavedPositions();
    else if (action === "stop-playback") void this.playback.stopPlayback();
    else if (action === "toggle-loop") this.playback.togglePlaybackLoop();
    else if (action === "clear-saved") this.playback.clearSavedPositions();
    else if (action === "tcp-side") this.tcp.setSide((element.dataset.side as RobotSide) || "left");
    else if (action === "tcp-mode") this.tcp.setJogMode((element.dataset.mode as TcpJogMode) || "linear");
    else if (action === "tcp-frame") this.tcp.setFrame((element.dataset.frame as TcpFrame) || "world");
    else if (action === "tcp-axis-lock") this.toggleTcpAxisLock(element);
    else if (action === "tcp-gripper") this.tcp.setGripper((element.dataset.gripper as GripperAction) || "open");
    else if (action === "cobot-side") this.cobot.setSide((element.dataset.side as RobotSide) || "left");
    else if (action === "cobot-plane") this.cobot.setPlane((element.dataset.plane as CoBotPlane) || "xz");
    else if (action === "cobot-joint") this.cobot.toggleJointMode();
    else if (action === "cobot-ghost") this.cobot.toggleGhostMode();
    else if (action === "cobot-record") this.cobot.togglePathRecording();
    else if (action === "cobot-play-path") void this.cobot.playPath();
    else if (action === "cobot-clear-path") this.cobot.clearPath();
    else if (action === "cobot-stop") void this.cobot.stopCommand();
    else if (action === "cobot-reset") void this.cobot.resetPose();
    else if (action === "reset-pose") void this.sendResetCommand();
    else if (action === "mode") this.setControlMode((element.dataset.mode as ControlMode) || "joint");
    else if (action === "sim-view-toggle") this.simView.togglePanel();
    else if (action === "arduino-toggle") void this.hardware.toggleOutput();
  }

  private handleInput(event: Event): void {
    const input = eventInput(event);
    if (!input) return;
    if (input.id === "tcpStep") this.tcp.updateStepLabel(input.value);
    else if (input.id === "coBotGain") this.cobot.updateGainLabel(input.value);
  }

  private handlePointerDown(event: Event): void {
    if (!(event instanceof PointerEvent) || !(event.target instanceof Element)) {
      return;
    }
    this.cobot.handleSvgPointerDown(event, event.target);
  }

  private toggleTcpAxisLock(element: HTMLElement): void {
    const axis: AxisName | null = axisNameFromAction(element);
    if (axis) this.tcp.toggleAxisLock(axis);
  }

  private setControlMode(mode: ControlMode): void {
    state.controlMode = mode === "tcp" || mode === "cobot" ? mode : "joint";
    setHidden("jointModePanel", state.controlMode !== "joint");
    setHidden("tcpModePanel", state.controlMode !== "tcp");
    setHidden("coBotModePanel", state.controlMode !== "cobot");
    setActive("jointModeButton", state.controlMode === "joint");
    setActive("tcpModeButton", state.controlMode === "tcp");
    setActive("coBotModeButton", state.controlMode === "cobot");
    setText(
      "modeNote",
      {
        joint: "Joint sliders",
        tcp: "TCP joystick",
        cobot: state.coBotJointMode ? "Co-Bot TCP + joint drag" : "Co-Bot TCP drag",
      }[state.controlMode],
    );

    if (state.controlMode !== "tcp") {
      this.tcp.clearPending();
      this.tcp.sendStop();
    }
    if (state.controlMode !== "cobot") {
      state.coBotRecording = false;
      this.cobot.renderAll(state.current);
    }
    if (state.controlMode !== "joint") {
      this.joints.clearPending();
    }
    if (state.controlMode === "cobot") {
      this.cobot.renderAll(state.current);
    }
    if (state.controlMode === "tcp") {
      this.tcp.renderGripper(state.current);
    }
  }

  private async sendResetCommand(): Promise<void> {
    this.joints.clearPending();
    await this.api.command(resetPose(this.playback.currentPlaybackSpeed()));
  }

  private setWaiting(message: string): void {
    elementById("tableWrap").innerHTML = `<div class="message">${message}</div>`;
    elementById("rangeList").innerHTML = `<div class="message">${message}</div>`;
    this.tcp.renderReadout(null);
    this.tcp.renderGripper(null);
    this.cobot.renderAll(null);
    this.simView.renderTelemetry(null);
    this.hardware.render(null);
  }

  private renderSummary(current: TelemetrySnapshot): void {
    const selected = current.selected_joint;
    setText("overviewNote", `${state.history.length} snapshots`);
    setText("detailNote", selected?.name || "Current session");
    this.hardware.render(current);
    this.simView.renderTelemetry(current);
    this.playback.renderPlaybackStatus(current);
    this.tcp.renderReadout(current);
    this.tcp.renderGripper(current);
    this.cobot.renderReadout(current);
    this.cobot.renderGripper(current);
    this.cobot.renderSafety(current);
    if (state.controlMode === "cobot") {
      if (state.coBotRecording) this.cobot.sampleRecording(current);
      this.cobot.renderAll(current);
    }
  }

  private async refresh(): Promise<void> {
    try {
      const current = await this.api.state();
      if (!current.available) {
        this.setWaiting(current.message || "Waiting for MuJoCo telemetry.");
        return;
      }
      setCurrentTelemetry(current);
      this.renderSummary(current);
      if (state.controlMode === "joint" && runtime.activeSliderId === null) {
        this.joints.renderRangeList(current);
      }

      const now = performance.now();
      if (now - runtime.lastHistoryRefreshAt < HISTORY_REFRESH_MS) {
        return;
      }
      runtime.lastHistoryRefreshAt = now;
      const historyPayload = await this.api.history(160);
      const historyItems = historyPayload.items || [];
      const latestHistoryItem = historyItems[historyItems.length - 1];
      const signature = `${historyItems.length}:${latestHistoryItem?.timestamp ?? ""}`;
      if (signature === runtime.lastHistorySignature) {
        return;
      }
      runtime.lastHistorySignature = signature;
      state.history = historyItems;
      if (runtime.activeSliderId === null) {
        this.joints.renderTable(current);
      }
      this.charts.drawOverview();
      this.charts.drawDetail();
    } catch (_error) {
      this.setWaiting("Dashboard server is running, but telemetry is unavailable.");
    }
  }
}

export function startDashboard(): void {
  new DashboardApp().start();
}
