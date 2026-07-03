import type { DashboardApi } from "../api";
import { moveTcp, playSequence, resetPose, setTcpJog, stopMotion } from "../commands";
import type { CoBotPathSample, CoBotPlane, JointSnapshot, RobotSide, SavedJoint, TelemetrySnapshot, Vector3 } from "../types";
import { elementById, eventInput, optionalElementById, setActive, setText, svgElementById } from "./dom";
import { clampNumber, escapeHtml, formatNumber } from "./format";
import { clampGripperJointValue, gripperJointForSide, jointControlRange, jointControlValue } from "./gripper";
import { replaceCoBotPath, runtime, state } from "./app-state";
import { savedPositionPayload } from "./programs";
import { CoBotPoint, CoBotProjection, buildProjectedPoints, clampVectorDelta, coBotFixedScale, coBotPlaneAxes, coBotPlaneAxisNames, fallbackArmPoints, normalizeCoBotJoint, pointFromSnapshot, quaternionToEulerDegrees, vectorMagnitude } from "./cobot-geometry";
import { jointDisplayName, limitLabel, nearestLimitDetail, reachLabel, sideJointValues } from "./cobot-status";
import { renderCoBotArmElements } from "./cobot-render";
import { renderCoBotGripper, renderCoBotPathStatus, updateCoBotGripperPreview } from "./cobot-ui";

const COBOT_COMMAND_MS = 35;
const COBOT_MAX_DELTA_M = 0.012;
const COBOT_DIRECT_MAX_DELTA_M = 0.006;
const COBOT_JOINT_DRAG_RAD_PER_PX = 0.006;
const COBOT_RECORD_MIN_INTERVAL_MS = 180;
const COBOT_RECORD_MIN_DISTANCE_M = 0.008;
const COBOT_RECORD_LIMIT = 90;

interface CoBotJointDrag {
  jointId: number;
  jointName: string;
  startX: number;
  startY: number;
  startValue: number;
  rangeMin: number;
  rangeMax: number;
  lastValue: number;
}

export class CoBotController {
  private pendingCommand: ReturnType<typeof moveTcp> | ReturnType<typeof setTcpJog> | null = null;
  private dragActive = false;
  private jointDrag: CoBotJointDrag | null = null;
  private lastPointer: { x: number; y: number } | null = null;
  private previewDelta: Vector3 = [0, 0, 0];
  private projection: CoBotProjection | null = null;
  private lastRecordAt = 0;
  private lastRecordTcp: Vector3 | null = null;

  constructor(
    private readonly api: DashboardApi,
    private readonly queueJointCommand: (jointId: number, valueRad: number, immediate?: boolean) => void,
    private readonly currentJointById: (jointId: number) => JointSnapshot | null,
    private readonly captureCurrentPosition: () => SavedJoint[] | null,
    private readonly clearJointPending: () => void,
    private readonly isJointCommandInFlight: () => boolean,
    private readonly currentPlaybackSpeed: () => number,
  ) {}

  bind(): void {
    const svg = elementById("coBotSvg");
    svg.addEventListener("pointermove", (event) => this.moveTcpDrag(event));
    ["pointerup", "pointercancel", "lostpointercapture"].forEach((eventName) => {
      svg.addEventListener(eventName, (event) => this.stopTcpDrag(event));
    });
    const gripper = elementById("coBotGripperSlider");
    gripper.addEventListener("pointerdown", () => this.startGripperInput());
    gripper.addEventListener("pointerup", (event) => this.handleGripperCommitFromEvent(event));
    gripper.addEventListener("pointercancel", (event) => this.handleGripperCommitFromEvent(event));
    gripper.addEventListener("input", (event) => this.handleGripperInputFromEvent(event));
    gripper.addEventListener("change", (event) => this.handleGripperCommitFromEvent(event));
  }

  setSide(side: RobotSide): void {
    state.coBotSide = side === "right" ? "right" : "left";
    this.pendingCommand = null;
    this.stopTcpDrag(null, false);
    setActive("coBotLeftButton", state.coBotSide === "left");
    setActive("coBotRightButton", state.coBotSide === "right");
    this.renderControlNote();
    this.renderAll(state.current);
  }

  setPlane(plane: CoBotPlane): void {
    state.coBotPlane = plane;
    this.stopTcpDrag(null, false);
    setActive("coBotPlaneXYButton", state.coBotPlane === "xy");
    setActive("coBotPlaneXZButton", state.coBotPlane === "xz");
    setActive("coBotPlaneYZButton", state.coBotPlane === "yz");
    this.renderFrameLabels();
    this.renderAll(state.current);
  }

  updateGainLabel(value: unknown): void {
    const numericValue = Number(value);
    state.coBotGain = Number.isFinite(numericValue) ? clampNumber(numericValue, 0.25, 5) : 1;
    setText("coBotGainValue", `${formatNumber(state.coBotGain, 2)}x`);
  }

  toggleJointMode(): void {
    state.coBotJointMode = !state.coBotJointMode;
    this.stopTcpDrag(null, false);
    this.renderJointMode();
    this.renderAll(state.current);
  }

  toggleGhostMode(): void {
    state.coBotGhostMode = !state.coBotGhostMode;
    this.previewDelta = [0, 0, 0];
    this.renderGhostMode();
    this.renderAll(state.current);
  }

  togglePathRecording(): void {
    state.coBotRecording = !state.coBotRecording;
    if (state.coBotRecording) {
      this.lastRecordAt = 0;
      this.lastRecordTcp = null;
      this.recordPathSample(state.current, true);
      this.setCommandState("Recording path");
    } else {
      this.setCommandState("Path recorded", 1200);
    }
    this.renderPathStatus();
    this.renderArm(state.current);
  }

  async playPath(): Promise<void> {
    if (!state.coBotPath.length) {
      return;
    }
    state.coBotRecording = false;
    this.renderPathStatus();
    this.clearJointPending();
    this.pendingCommand = null;
    this.setCommandState("Playing recorded path");
    await this.api.command(
      playSequence(state.coBotPath.map(savedPositionPayload), this.currentPlaybackSpeed(), false),
    );
  }

  clearPath(): void {
    state.coBotRecording = false;
    replaceCoBotPath([]);
    this.lastRecordAt = 0;
    this.lastRecordTcp = null;
    this.renderPathStatus();
    this.setCommandState("Path cleared", 900);
    this.renderArm(state.current);
  }

  async stopCommand(): Promise<void> {
    this.pendingCommand = null;
    this.clearJointPending();
    state.coBotRecording = false;
    this.jointDrag = null;
    runtime.activeSliderId = null;
    if (this.dragActive) {
      this.stopTcpDrag(null, false);
    }
    this.setCommandState("Stop requested");
    await this.api.command(stopMotion());
    this.setCommandState("Holding position", 1200);
    this.renderAll(state.current);
  }

  async resetPose(): Promise<void> {
    this.pendingCommand = null;
    state.coBotRecording = false;
    this.stopTcpDrag(null, false);
    this.setCommandState("Reset requested");
    await this.api.command(resetPose(this.currentPlaybackSpeed()));
    this.previewDelta = [0, 0, 0];
    this.setCommandState("Reset pose sent", 1200);
    this.renderAll(state.current);
  }

  renderAll(current: TelemetrySnapshot | null): void {
    this.renderControlNote();
    this.renderFrameLabels();
    this.renderJointMode();
    this.renderGhostMode();
    this.renderArm(current);
    this.renderReadout(current);
    this.renderGripper(current);
    this.renderSafety(current);
    this.renderTeachData(current);
    this.renderPathStatus();
  }

  renderReadout(current: TelemetrySnapshot | null): void {
    const tcp = current?.tcp?.[state.coBotSide];
    if (!tcp || !Array.isArray(tcp.position_m)) {
      setText("coBotStatus", "Waiting");
      setText("coBotX", "-");
      setText("coBotY", "-");
      setText("coBotZ", "-");
      this.renderSafety(current);
      this.renderTeachData(current);
      return;
    }
    setText("coBotStatus", this.dragActive || this.jointDrag ? "Moving" : "Live");
    setText("coBotX", `${formatNumber(tcp.position_m[0], 4)} m`);
    setText("coBotY", `${formatNumber(tcp.position_m[1], 4)} m`);
    setText("coBotZ", `${formatNumber(tcp.position_m[2], 4)} m`);
    this.renderSafety(current);
    this.renderTeachData(current);
  }

  renderSafety(current: TelemetrySnapshot | null): void {
    const status = optionalElementById("coBotSafetyState");
    const text = optionalElementById("coBotSafetyText");
    const command = optionalElementById("coBotCommandState");
    const reach = optionalElementById("coBotReachState");
    const limit = optionalElementById("coBotLimitState");
    if (!status || !text || !command || !reach || !limit) return;
    const hasTcp = Boolean(current?.tcp?.[state.coBotSide]?.position_m);
    const moving = this.dragActive || this.jointDrag;
    const commandBusy = runtime.coBotCommandInFlight || this.isJointCommandInFlight();
    const limitText = limitLabel(current, state.coBotSide);
    const limitWatch = limitText !== "Clear" && limitText !== "-";
    const safetyText = !hasTcp ? "Waiting" : moving ? "Moving" : limitWatch ? "Limit Watch" : "Live";
    const safetyClass = !hasTcp ? "warning" : moving ? "moving" : limitWatch ? "warning" : "live";
    status.className = `cobot-status-pill ${safetyClass}`;
    text.textContent = safetyText;
    command.textContent = commandBusy ? "Sending" : state.coBotCommandState;
    reach.textContent = reachLabel(current, state.coBotSide);
    limit.textContent = limitText;
  }

  renderGripper(current: TelemetrySnapshot | null): void {
    renderCoBotGripper(current);
  }

  updateGripperPreview(joint: JointSnapshot, valueRad: number): void {
    updateCoBotGripperPreview(joint, valueRad);
  }

  startInterval(): number {
    return window.setInterval(() => void this.drainQueue(), COBOT_COMMAND_MS);
  }

  private renderControlNote(): void {
    setText(
      "coBotControlNote",
      `${state.coBotSide === "left" ? "Left" : "Right"} arm ` +
        (state.coBotJointMode ? "TCP + joints" : "TCP"),
    );
    if (state.controlMode === "cobot") {
      setText("modeNote", state.coBotJointMode ? "Co-Bot TCP + joint drag" : "Co-Bot TCP drag");
    }
  }

  private renderJointMode(): void {
    const button = optionalElementById("coBotJointButton");
    if (!button) return;
    button.classList.toggle("active", state.coBotJointMode);
    button.setAttribute("aria-pressed", String(state.coBotJointMode));
  }

  private renderGhostMode(): void {
    const button = optionalElementById("coBotGhostButton");
    if (!button) return;
    button.classList.toggle("active", state.coBotGhostMode);
    button.setAttribute("aria-pressed", String(state.coBotGhostMode));
    button.textContent = state.coBotGhostMode ? "On" : "Off";
  }

  private renderFrameLabels(): void {
    const names = coBotPlaneAxisNames(state.coBotPlane);
    setText("coBotFrameLabel", `World frame / ${state.coBotPlane.toUpperCase()} plane`);
    setText("coBotFrameDetail", `Axes ${names.horizontal}-${names.vertical} in world frame`);
    setText("coBotHorizontalAxisLabel", names.horizontal);
    setText("coBotVerticalAxisLabel", names.vertical);
  }

  private coBotPoints(current: TelemetrySnapshot | null): CoBotPoint[] {
    const arm = current?.arms?.[state.coBotSide];
    const points = (arm?.points ?? [])
      .map((point) => pointFromSnapshot(point, this.coBotJointForPoint(point)))
      .filter((point): point is CoBotPoint => point !== null);
    if (points.length) {
      return points;
    }
    const tcp = current?.tcp?.[state.coBotSide];
    const position = tcp?.position_m;
    if (!position || position.length !== 3) {
      return [];
    }
    return fallbackArmPoints(state.coBotSide, position, tcp.site_name, state.coBotPlane);
  }

  private renderArm(current: TelemetrySnapshot | null): void {
    const { points, projection } = buildProjectedPoints(
      this.coBotPoints(current),
      state.coBotSide,
      state.coBotPlane,
    );
    this.projection = projection;
    renderCoBotArmElements({
      points,
      projection,
      previewDelta: this.previewDelta,
      dragActive: this.dragActive,
      jointDragId: this.jointDrag?.jointId ?? null,
      jointMode: state.coBotJointMode,
      ghostMode: state.coBotGhostMode,
      plane: state.coBotPlane,
      path: state.coBotPath,
      side: state.coBotSide,
    });
  }

  private renderTeachData(current: TelemetrySnapshot | null): void {
    const tcp = current?.tcp?.[state.coBotSide];
    const euler = tcp ? quaternionToEulerDegrees(tcp.quaternion_wxyz) : null;
    setText("coBotRoll", euler ? `${formatNumber(euler.roll, 1)} deg` : "-");
    setText("coBotPitch", euler ? `${formatNumber(euler.pitch, 1)} deg` : "-");
    setText("coBotYaw", euler ? `${formatNumber(euler.yaw, 1)} deg` : "-");
    setText("coBotLimitDetail", nearestLimitDetail(current, state.coBotSide));
    this.renderJointReadout(current);
  }

  private renderJointReadout(current: TelemetrySnapshot | null): void {
    const values = sideJointValues(current, state.coBotSide, true);
    const listEl = elementById("coBotJointReadout");
    if (!values.length) {
      listEl.innerHTML = `<div class="tcp-vector">Waiting for joint telemetry</div>`;
      return;
    }
    listEl.innerHTML = values
      .map((item) => {
        const nearLimit = item.value <= item.range.min + item.margin || item.value >= item.range.max - item.margin;
        const active = this.jointDrag?.jointId === item.joint.joint_id;
        return `
          <div class="cobot-joint-row${active ? " active" : ""}${nearLimit ? " limit" : ""}">
            <div class="cobot-joint-name">${escapeHtml(jointDisplayName(item.joint))}</div>
            <div class="cobot-joint-value">${formatNumber(item.value * 57.295779513, 1)} deg</div>
            <div class="cobot-limit-meter" title="${escapeHtml(nearestLimitDetail({ available: true, joints: [item.joint] }, state.coBotSide))}">
              <span class="cobot-limit-fill" style="width: ${Math.round(item.ratio * 100)}%"></span>
            </div>
          </div>
        `;
      })
      .join("");
  }

  private renderPathStatus(): void {
    renderCoBotPathStatus(this.currentPlaybackSpeed());
  }

  private startGripperInput(): void {
    const joint = gripperJointForSide(state.coBotSide, state.current);
    runtime.activeSliderId = joint ? joint.joint_id : null;
  }

  private handleGripperInputFromEvent(event: Event): void {
    const input = eventInput(event);
    if (input) this.handleGripperInput(input.value);
  }

  private handleGripperCommitFromEvent(event: Event): void {
    const input = eventInput(event);
    if (input) this.handleGripperCommit(input.value);
  }

  private handleGripperInput(value: unknown): void {
    const joint = gripperJointForSide(state.coBotSide, state.current);
    if (!joint) return;
    const valueRad = clampGripperJointValue(joint, value);
    if (!Number.isFinite(valueRad)) return;
    runtime.activeSliderId = joint.joint_id;
    this.setCommandState("Moving gripper");
    this.updateGripperPreview(joint, valueRad);
    this.queueJointCommand(joint.joint_id, valueRad);
  }

  private handleGripperCommit(value: unknown): void {
    const joint = gripperJointForSide(state.coBotSide, state.current);
    runtime.activeSliderId = null;
    if (!joint) return;
    const valueRad = clampGripperJointValue(joint, value);
    if (!Number.isFinite(valueRad)) return;
    this.updateGripperPreview(joint, valueRad);
    this.queueJointCommand(joint.joint_id, valueRad, true);
    this.setCommandState("Gripper target sent", 900);
  }

  private startTcpDrag(event: PointerEvent): void {
    if (state.controlMode !== "cobot") return;
    this.stopJointDrag(null, false);
    event.preventDefault();
    this.dragActive = true;
    this.previewDelta = [0, 0, 0];
    this.lastPointer = { x: event.clientX, y: event.clientY };
    this.setCommandState("Dragging TCP");
    svgElementById<SVGSVGElement>("coBotSvg").setPointerCapture(event.pointerId);
    (event.currentTarget as Element).classList.add("dragging");
    this.renderAll(state.current);
  }

  private moveTcpDrag(event: Event): void {
    if (!(event instanceof PointerEvent)) return;
    if (this.jointDrag) {
      this.moveJointDrag(event);
      return;
    }
    if (!this.dragActive || !this.lastPointer) return;
    event.preventDefault();
    const dx = event.clientX - this.lastPointer.x;
    const dy = event.clientY - this.lastPointer.y;
    if (Math.hypot(dx, dy) < 1) return;
    const delta = this.deltaFromPixels(dx, dy);
    this.lastPointer = { x: event.clientX, y: event.clientY };
    this.previewDelta = [
      this.previewDelta[0] + delta[0],
      this.previewDelta[1] + delta[1],
      this.previewDelta[2] + delta[2],
    ];
    if (state.coBotGhostMode) {
      this.queueJog(this.deltaVelocity(delta));
    } else {
      this.queueMove(delta);
    }
    this.renderArm(state.current);
    this.renderReadout(state.current);
    this.renderDelta(this.previewDelta);
  }

  handleSvgPointerDown(event: PointerEvent, target: Element): void {
    if (target instanceof SVGElement && target.dataset.action === "cobot-tcp-drag") {
      this.startTcpDrag(event);
      return;
    }
    if (target instanceof SVGElement && target.dataset.action === "cobot-joint-drag") {
      const jointId = Number(target.dataset.jointId);
      if (Number.isInteger(jointId)) this.startJointDrag(event, jointId);
    }
  }

  private stopTcpDrag(event: Event | null = null, render = true): void {
    if (this.jointDrag) {
      this.stopJointDrag(event, render);
      return;
    }
    if (!this.dragActive && this.lastPointer === null) return;
    if (event instanceof PointerEvent) {
      try {
        svgElementById<SVGSVGElement>("coBotSvg").releasePointerCapture(event.pointerId);
      } catch (_error) {
        // Browser capture may already be released on cancel.
      }
    }
    document.querySelector(".cobot-tcp-handle")?.classList.remove("dragging");
    if (state.coBotGhostMode) this.queueJog([0, 0, 0]);
    this.dragActive = false;
    this.lastPointer = null;
    this.previewDelta = [0, 0, 0];
    this.renderDelta();
    this.setCommandState("TCP released", 900);
    if (render) this.renderAll(state.current);
  }

  private startJointDrag(event: PointerEvent, jointId: number): void {
    if (state.controlMode !== "cobot" || !state.coBotJointMode) return;
    const joint = this.currentJointById(jointId);
    if (!joint) return;
    const controlRange = jointControlRange(joint);
    const startValue = jointControlValue(joint, joint.target_rad ?? joint.value_rad);
    event.preventDefault();
    event.stopPropagation();
    this.stopTcpDrag(null, false);
    this.jointDrag = {
      jointId,
      jointName: joint.name || `Joint ${jointId}`,
      startX: event.clientX,
      startY: event.clientY,
      startValue,
      rangeMin: controlRange.min,
      rangeMax: controlRange.max,
      lastValue: startValue,
    };
    runtime.activeSliderId = jointId;
    this.setCommandState("Dragging joint");
    svgElementById<SVGSVGElement>("coBotSvg").setPointerCapture(event.pointerId);
    this.renderJointDelta(this.jointDrag.jointName, startValue);
    this.renderAll(state.current);
  }

  private moveJointDrag(event: PointerEvent): void {
    if (!this.jointDrag) return;
    event.preventDefault();
    const dx = event.clientX - this.jointDrag.startX;
    const dy = event.clientY - this.jointDrag.startY;
    const dominantDelta = Math.abs(dx) >= Math.abs(dy) ? dx : -dy;
    const valueRad = clampNumber(
      this.jointDrag.startValue + dominantDelta * COBOT_JOINT_DRAG_RAD_PER_PX * state.coBotGain,
      this.jointDrag.rangeMin,
      this.jointDrag.rangeMax,
    );
    this.jointDrag.lastValue = valueRad;
    this.queueJointCommand(this.jointDrag.jointId, valueRad);
    this.renderJointDelta(this.jointDrag.jointName, valueRad);
  }

  private stopJointDrag(event: Event | null = null, render = true): void {
    if (!this.jointDrag) return;
    if (event instanceof PointerEvent) {
      try {
        svgElementById<SVGSVGElement>("coBotSvg").releasePointerCapture(event.pointerId);
      } catch (_error) {
        // Browser capture may already be released on cancel.
      }
    }
    const drag = this.jointDrag;
    this.jointDrag = null;
    runtime.activeSliderId = null;
    this.queueJointCommand(drag.jointId, drag.lastValue, true);
    this.renderDelta();
    this.setCommandState("Joint target sent", 900);
    if (render) this.renderAll(state.current);
  }

  private queueMove(delta: Vector3): void {
    if (vectorMagnitude(delta) < 1e-5) return;
    this.pendingCommand = moveTcp(state.coBotSide, delta);
    void this.drainQueue();
  }

  private queueJog(linearVelocityMps: Vector3): void {
    this.pendingCommand = setTcpJog(state.coBotSide, "linear", "world", linearVelocityMps, [0, 0, 0]);
    void this.drainQueue();
  }

  private async drainQueue(): Promise<void> {
    if (runtime.coBotCommandInFlight || this.pendingCommand === null) return;
    const command = this.pendingCommand;
    this.pendingCommand = null;
    runtime.coBotCommandInFlight = true;
    this.renderSafety(state.current);
    try {
      await this.api.command(command);
      this.setCommandState(command.command === "set_tcp_jog" ? "Moving to ghost target" : "TCP target sent", 500);
    } finally {
      runtime.coBotCommandInFlight = false;
      this.renderSafety(state.current);
      if (this.pendingCommand !== null) void this.drainQueue();
    }
  }

  private deltaFromPixels(dx: number, dy: number): Vector3 {
    const scale = this.projection?.scale && this.projection.scale > 0 ? this.projection.scale : coBotFixedScale(state.coBotPlane);
    const axes = this.projection?.axes ?? coBotPlaneAxes(state.coBotPlane);
    const delta: Vector3 = [0, 0, 0];
    delta[axes.horizontal] = (dx / scale) * state.coBotGain;
    delta[axes.vertical] = (-dy / scale) * state.coBotGain;
    return clampVectorDelta(delta, state.coBotGhostMode ? COBOT_MAX_DELTA_M : COBOT_DIRECT_MAX_DELTA_M);
  }

  private deltaVelocity(delta: Vector3): Vector3 {
    return delta.map((value) => value / 0.16) as Vector3;
  }

  private coBotJointForPoint(point: { name?: string; joint?: unknown }): JointSnapshot | null {
    const directJoint = normalizeCoBotJoint(point.joint);
    if (directJoint) return directJoint;
    const name = this.jointNameForPoint(point.name || "");
    return name && state.current?.joints ? state.current.joints.find((joint) => joint.name === name) ?? null : null;
  }

  private jointNameForPoint(pointName: string): string {
    const prefix = state.coBotSide === "right" ? "R_" : "L_";
    const normalized = pointName.toLowerCase();
    if (normalized.includes("shoulder")) return `${state.coBotSide}/${prefix}Shoulder`;
    if (normalized.includes("upperarm")) return `${state.coBotSide}/${prefix}UpperArm`;
    if (normalized.includes("elbow")) return `${state.coBotSide}/${prefix}Elbow`;
    if (normalized.includes("lowerarm")) return `${state.coBotSide}/${prefix}LowerArm`;
    if (normalized.includes("wrist")) return `${state.coBotSide}/${prefix}Wrist`;
    if (normalized.includes("hand") || normalized.includes("gripper_base")) return `${state.coBotSide}/${prefix}Hand`;
    return "";
  }

  private recordPathSample(current: TelemetrySnapshot | null, force = false): void {
    if (!state.coBotRecording && !force) return;
    const tcpPosition = current?.tcp?.[state.coBotSide]?.position_m as Vector3 | undefined;
    const joints = this.captureCurrentPosition();
    if (!tcpPosition || !joints?.length) return;
    const now = performance.now();
    if (!force && this.lastRecordTcp && now - this.lastRecordAt < COBOT_RECORD_MIN_INTERVAL_MS) return;
    if (!force && this.lastRecordTcp && vectorMagnitude([
      tcpPosition[0] - this.lastRecordTcp[0],
      tcpPosition[1] - this.lastRecordTcp[1],
      tcpPosition[2] - this.lastRecordTcp[2],
    ]) < COBOT_RECORD_MIN_DISTANCE_M) return;
    const index = state.coBotPath.length + 1;
    state.coBotPath.push({
      id: `${Date.now()}-cobot-${index}`,
      name: `Co-Bot Point ${index}`,
      side: state.coBotSide,
      tcp_position_m: [tcpPosition[0], tcpPosition[1], tcpPosition[2]],
      joints,
      created_at: Date.now(),
    } satisfies CoBotPathSample);
    if (state.coBotPath.length > COBOT_RECORD_LIMIT) {
      replaceCoBotPath(state.coBotPath.slice(-COBOT_RECORD_LIMIT));
    }
    this.lastRecordAt = now;
    this.lastRecordTcp = [tcpPosition[0], tcpPosition[1], tcpPosition[2]];
    this.renderPathStatus();
  }

  sampleRecording(current: TelemetrySnapshot): void {
    this.recordPathSample(current);
  }

  private renderDelta(delta: Vector3 = [0, 0, 0]): void {
    setText("coBotDelta", `Delta X ${formatNumber(delta[0], 3)} m, Y ${formatNumber(delta[1], 3)} m, Z ${formatNumber(delta[2], 3)} m`);
  }

  private renderJointDelta(jointName: string, valueRad: number): void {
    setText("coBotDelta", `Joint ${jointName} ${formatNumber(valueRad, 3)} rad`);
  }

  private setCommandState(message: string, ttlMs = 0): void {
    state.coBotCommandState = message || "Idle";
    this.renderSafety(state.current);
    if (ttlMs > 0) {
      window.setTimeout(() => {
        state.coBotCommandState = "Idle";
        this.renderSafety(state.current);
      }, ttlMs);
    }
  }
}
