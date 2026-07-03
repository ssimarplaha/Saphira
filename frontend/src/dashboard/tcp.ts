import type { DashboardApi } from "../api";
import { setTcpJog } from "../commands";
import type {
  AxisName,
  DashboardCommand,
  GripperAction,
  JointSnapshot,
  RobotSide,
  TcpFrame,
  TcpJogMode,
  TelemetrySnapshot,
  Vector3,
} from "../types";
import { elementById, optionalElementById, readStringDataset, setActive, setText } from "./dom";
import { formatNumber } from "./format";
import {
  gripperActionValue,
  gripperJointForSide,
  gripperTargetRad,
  gripperValueLabel,
} from "./gripper";
import { runtime, state } from "./app-state";

const TCP_COMMAND_MS = 50;
const TCP_JOYSTICK_DEADBAND = 0.08;
const TCP_LINEAR_SPEED_RANGE = { min: 0.005, max: 0.08, step: 0.005 };
const TCP_ANGULAR_SPEED_RANGE = { min: 0.05, max: 1.2, step: 0.05 };

interface TcpVector {
  x: number;
  y: number;
  z: number;
}

export class TcpController {
  private pendingTcpCommand: DashboardCommand | null = null;
  private joystickActive = false;
  private vector: TcpVector = { x: 0, y: 0, z: 0 };

  constructor(
    private readonly api: DashboardApi,
    private readonly queueJointCommand: (jointId: number, valueRad: number, immediate?: boolean) => void,
    private readonly previewCoBotGripper: (joint: JointSnapshot, valueRad: number) => void,
  ) {}

  clearPending(): void {
    this.pendingTcpCommand = null;
  }

  bind(): void {
    elementById("tcpJoystick").addEventListener("pointerdown", (event) => this.startJoystick(event));
    elementById("tcpJoystick").addEventListener("pointermove", (event) => this.moveJoystick(event));
    ["pointerup", "pointercancel", "pointerleave"].forEach((eventName) => {
      elementById("tcpJoystick").addEventListener(eventName, () => this.stopJoystick());
      document.querySelectorAll<HTMLElement>("[data-action='tcp-z']").forEach((button) => {
        button.addEventListener(eventName, () => this.stopZ());
      });
    });
    document.querySelectorAll<HTMLElement>("[data-action='tcp-z']").forEach((button) => {
      button.addEventListener("pointerdown", () => {
        const direction = Number(button.dataset.direction || 0);
        this.startZ(direction);
      });
    });
  }

  setSide(side: RobotSide): void {
    const nextSide = side === "right" ? "right" : "left";
    const previousSide = state.tcpSide;
    this.pendingTcpCommand = null;
    if (previousSide !== nextSide) {
      this.sendStop(previousSide);
    }
    state.tcpSide = nextSide;
    this.stopJoystick(false);
    this.stopZ(false);
    setActive("tcpLeftButton", state.tcpSide === "left");
    setActive("tcpRightButton", state.tcpSide === "right");
    setText("tcpControlNote", `${state.tcpSide === "left" ? "Left" : "Right"} arm TCP`);
    this.renderReadout(state.current);
    this.renderGripper(state.current);
  }

  setFrame(frame: TcpFrame): void {
    state.tcpFrame = frame === "tool" ? "tool" : "world";
    setActive("tcpWorldFrameButton", state.tcpFrame === "world");
    setActive("tcpToolFrameButton", state.tcpFrame === "tool");
    this.sendMotionIfActive(true);
  }

  setJogMode(mode: TcpJogMode): void {
    state.tcpJogMode = mode === "reorient" ? "reorient" : "linear";
    setActive("tcpLinearModeButton", state.tcpJogMode === "linear");
    setActive("tcpReorientModeButton", state.tcpJogMode === "reorient");
    this.configureSpeedSlider();
    this.setVector(this.vector);
    this.sendMotionIfActive(true);
  }

  toggleAxisLock(axis: AxisName): void {
    state.tcpLocks[axis] = !state.tcpLocks[axis];
    this.renderAxisLocks();
    this.setVector(this.vector);
    this.sendMotionIfActive(true);
  }

  renderAxisLocks(): void {
    elementById("tcpLockXButton").classList.toggle("locked", state.tcpLocks.x);
    elementById("tcpLockYButton").classList.toggle("locked", state.tcpLocks.y);
    elementById("tcpLockZButton").classList.toggle("locked", state.tcpLocks.z);
  }

  configureSpeedSlider(): void {
    const slider = elementById<HTMLInputElement>("tcpStep");
    const range = state.tcpJogMode === "reorient" ? TCP_ANGULAR_SPEED_RANGE : TCP_LINEAR_SPEED_RANGE;
    const value = state.tcpJogMode === "reorient" ? state.tcpAngularSpeed : state.tcpLinearSpeed;
    slider.min = String(range.min);
    slider.max = String(range.max);
    slider.step = String(range.step);
    slider.value = String(value);
    this.updateStepLabel(value, false);
  }

  updateStepLabel(value: unknown, sendUpdate = true): void {
    const numericValue = Number(value);
    if (state.tcpJogMode === "reorient") {
      state.tcpAngularSpeed = Number.isFinite(numericValue) ? numericValue : state.tcpAngularSpeed;
      setText("tcpStepValue", `${formatNumber(state.tcpAngularSpeed * 57.295779513, 0)} deg/s`);
    } else {
      state.tcpLinearSpeed = Number.isFinite(numericValue) ? numericValue : state.tcpLinearSpeed;
      setText("tcpStepValue", `${formatNumber(state.tcpLinearSpeed * 1000, 0)} mm/s`);
    }
    this.setVector(this.vector);
    if (sendUpdate) {
      this.sendMotionIfActive(true);
    }
  }

  setGripper(action: GripperAction): void {
    const joint = gripperJointForSide(state.tcpSide, state.current);
    if (!joint) {
      return;
    }
    const valueRad = gripperActionValue(joint, state.tcpSide, action);
    this.queueJointCommand(joint.joint_id, valueRad, true);
    this.updateGripperStatus(joint, valueRad);
    if (state.coBotSide === state.tcpSide) {
      this.previewCoBotGripper(joint, valueRad);
    }
  }

  renderReadout(current: TelemetrySnapshot | null): void {
    const tcp = current?.tcp?.[state.tcpSide];
    if (!tcp || !Array.isArray(tcp.position_m)) {
      setText("tcpSiteName", `${state.tcpSide}/tcp`);
      setText("tcpX", "-");
      setText("tcpY", "-");
      setText("tcpZ", "-");
      return;
    }
    setText("tcpSiteName", tcp.site_name);
    setText("tcpX", `${formatNumber(tcp.position_m[0], 4)} m`);
    setText("tcpY", `${formatNumber(tcp.position_m[1], 4)} m`);
    setText("tcpZ", `${formatNumber(tcp.position_m[2], 4)} m`);
  }

  renderGripper(current: TelemetrySnapshot | null): void {
    const joint = gripperJointForSide(state.tcpSide, current);
    const openButton = optionalElementById<HTMLButtonElement>("tcpGripperOpenButton");
    const closeButton = optionalElementById<HTMLButtonElement>("tcpGripperCloseButton");
    if (openButton) openButton.disabled = !joint;
    if (closeButton) closeButton.disabled = !joint;
    if (!joint) {
      setText("tcpGripperStatus", "Gripper waiting for hand joint");
      return;
    }
    this.updateGripperStatus(joint);
  }

  sendStop(side: RobotSide = state.tcpSide): void {
    this.pendingTcpCommand = setTcpJog(side, state.tcpJogMode, state.tcpFrame, [0, 0, 0], [0, 0, 0]);
    void this.drainQueue();
  }

  sendMotionIfActive(force = false): void {
    if (state.controlMode !== "tcp") {
      return;
    }
    const magnitude = Math.hypot(this.vector.x, this.vector.y, this.vector.z);
    if (magnitude < 0.001) {
      if (force) {
        this.sendStop();
      }
      return;
    }
    this.queueCommand(this.vector);
    void this.drainQueue();
  }

  startInterval(): number {
    return window.setInterval(() => this.sendMotionIfActive(), TCP_COMMAND_MS);
  }

  drainInterval(): number {
    return window.setInterval(() => void this.drainQueue(), TCP_COMMAND_MS);
  }

  private currentStep(): number {
    const value = Number(elementById<HTMLInputElement>("tcpStep").value);
    return Number.isFinite(value) ? value : 0.025;
  }

  private setVector(nextVector: TcpVector): void {
    this.vector = {
      x: state.tcpLocks.x ? 0 : nextVector.x || 0,
      y: state.tcpLocks.y ? 0 : nextVector.y || 0,
      z: state.tcpLocks.z ? 0 : nextVector.z || 0,
    };
    const speed = this.currentStep();
    if (state.tcpJogMode === "reorient") {
      const scale = speed * 57.295779513;
      setText(
        "tcpVector",
        `RX ${formatNumber(this.vector.x * scale, 1)} deg/s, ` +
          `RY ${formatNumber(this.vector.y * scale, 1)} deg/s, ` +
          `RZ ${formatNumber(this.vector.z * scale, 1)} deg/s`,
      );
    } else {
      setText(
        "tcpVector",
        `X ${formatNumber(this.vector.x * speed, 3)} m/s, ` +
          `Y ${formatNumber(this.vector.y * speed, 3)} m/s, ` +
          `Z ${formatNumber(this.vector.z * speed, 3)} m/s`,
      );
    }
  }

  private updateKnob(x: number, y: number): void {
    const knob = elementById("tcpKnob");
    knob.style.left = `${50 + x * 40}%`;
    knob.style.top = `${50 - y * 40}%`;
  }

  private updateJoystickFromEvent(event: PointerEvent): void {
    const pad = elementById("tcpJoystick");
    const rect = pad.getBoundingClientRect();
    const centerX = rect.left + rect.width / 2;
    const centerY = rect.top + rect.height / 2;
    const radius = rect.width / 2;
    let x = (event.clientX - centerX) / radius;
    let y = (centerY - event.clientY) / radius;
    let magnitude = Math.hypot(x, y);
    if (magnitude > 1) {
      x /= magnitude;
      y /= magnitude;
      magnitude = 1;
    }
    if (magnitude < TCP_JOYSTICK_DEADBAND) {
      x = 0;
      y = 0;
    } else {
      const shaped = ((magnitude - TCP_JOYSTICK_DEADBAND) / (1 - TCP_JOYSTICK_DEADBAND)) ** 1.6;
      x = (x / magnitude) * shaped;
      y = (y / magnitude) * shaped;
    }
    this.updateKnob(state.tcpLocks.x ? 0 : x, state.tcpLocks.y ? 0 : y);
    this.setVector({ ...this.vector, x, y });
  }

  private startJoystick(event: Event): void {
    if (!(event instanceof PointerEvent)) {
      return;
    }
    this.joystickActive = true;
    (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId);
    this.updateJoystickFromEvent(event);
  }

  private moveJoystick(event: Event): void {
    if (!this.joystickActive || !(event instanceof PointerEvent)) {
      return;
    }
    this.updateJoystickFromEvent(event);
  }

  private stopJoystick(sendUpdate = true): void {
    this.joystickActive = false;
    this.updateKnob(0, 0);
    this.setVector({ ...this.vector, x: 0, y: 0 });
    if (sendUpdate) {
      this.sendMotionIfActive(true);
    }
  }

  private startZ(direction: number): void {
    this.setVector({ ...this.vector, z: state.tcpLocks.z ? 0 : direction > 0 ? 1 : -1 });
    this.sendMotionIfActive(true);
  }

  private stopZ(sendUpdate = true): void {
    this.setVector({ ...this.vector, z: 0 });
    if (sendUpdate) {
      this.sendMotionIfActive(true);
    }
  }

  private queueCommand(vector: TcpVector, side: RobotSide = state.tcpSide): void {
    const jog = this.tcpJogPayload(vector);
    this.pendingTcpCommand = setTcpJog(side, state.tcpJogMode, state.tcpFrame, jog.linear, jog.angular);
  }

  private tcpJogPayload(vector: TcpVector): { linear: Vector3; angular: Vector3 } {
    const speed = this.currentStep();
    if (state.tcpJogMode === "reorient") {
      return {
        linear: [0, 0, 0],
        angular: [vector.x * speed, vector.y * speed, vector.z * speed],
      };
    }
    return {
      linear: [vector.x * speed, vector.y * speed, vector.z * speed],
      angular: [0, 0, 0],
    };
  }

  private async drainQueue(): Promise<void> {
    if (runtime.tcpCommandInFlight || this.pendingTcpCommand === null) {
      return;
    }
    const command = this.pendingTcpCommand;
    this.pendingTcpCommand = null;
    runtime.tcpCommandInFlight = true;
    try {
      await this.api.command(command);
    } finally {
      runtime.tcpCommandInFlight = false;
      if (this.pendingTcpCommand !== null) {
        void this.drainQueue();
      }
    }
  }

  private updateGripperStatus(joint: JointSnapshot, valueRad = gripperTargetRad(joint)): void {
    setText("tcpGripperStatus", `${joint.name}: ${gripperValueLabel(valueRad)}`);
  }
}

export function axisNameFromAction(element: HTMLElement): AxisName | null {
  return readStringDataset(element, "axis", ["x", "y", "z"] as const);
}
