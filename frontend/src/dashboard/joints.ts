import type { DashboardApi } from "../api";
import { setJoint } from "../commands";
import type { JointSnapshot, SavedJoint, TelemetrySnapshot } from "../types";
import { elementById, eventInput, optionalElementById } from "./dom";
import { escapeHtml, formatNumber } from "./format";
import { jointControlRange, jointControlValue } from "./gripper";
import { runtime, state } from "./app-state";

export class JointController {
  private pendingJointCommand: { jointId: number; valueRad: number } | null = null;
  private safetyRender: (() => void) | null = null;

  constructor(private readonly api: DashboardApi) {}

  setSafetyRender(callback: () => void): void {
    this.safetyRender = callback;
  }

  clearPending(): void {
    this.pendingJointCommand = null;
  }

  isCommandInFlight(): boolean {
    return runtime.commandInFlight;
  }

  currentJointById(jointId: number): JointSnapshot | null {
    const joints = Array.isArray(state.current?.joints) ? state.current.joints : [];
    return joints.find((joint) => Number(joint.joint_id) === Number(jointId)) || null;
  }

  captureCurrentPosition(): SavedJoint[] | null {
    if (!state.current?.joints) {
      return null;
    }
    return state.current.joints.map((joint) => {
      const slider = document.querySelector<HTMLInputElement>(
        `.joint-slider[data-joint-id="${joint.joint_id}"]`,
      );
      const sliderValue = slider ? Number(slider.value) : Number.NaN;
      const valueRad = Number.isFinite(sliderValue)
        ? sliderValue
        : Number(joint.target_rad ?? joint.value_rad);
      return {
        joint_id: joint.joint_id,
        name: joint.name,
        value_rad: valueRad,
      };
    });
  }

  bind(): void {
    const rangeList = elementById("rangeList");
    rangeList.addEventListener("pointerdown", (event) => {
      const input = eventInput(event);
      if (input?.classList.contains("joint-slider")) {
        runtime.activeSliderId = this.readJointId(input);
      }
    });
    rangeList.addEventListener("pointerup", (event) => this.handleRangeCommit(event));
    rangeList.addEventListener("pointercancel", (event) => this.handleRangeCommit(event));
    rangeList.addEventListener("input", (event) => this.handleRangeInput(event));
    rangeList.addEventListener("change", (event) => this.handleRangeCommit(event));
  }

  renderRangeList(current: TelemetrySnapshot): void {
    const rows = (current.joints ?? []).map((joint) => {
      const controlRange = jointControlRange(joint);
      const targetRad = jointControlValue(joint, joint.target_rad ?? joint.value_rad);
      const targetDeg = targetRad * 57.295779513;
      return `
        <div class="range-row ${joint.selected ? "selected" : ""}">
          <div class="range-name">${joint.index.toString().padStart(2, "0")}. ${escapeHtml(joint.name)}</div>
          <div class="range-value" id="jointRad-${joint.joint_id}">${formatNumber(targetRad, 3)} rad</div>
          <input
            class="joint-slider"
            data-joint-id="${joint.joint_id}"
            type="range"
            min="${controlRange.min}"
            max="${controlRange.max}"
            step="0.001"
            value="${targetRad}"
          >
          <div class="range-deg" id="jointDeg-${joint.joint_id}">${formatNumber(targetDeg, 1)} deg</div>
        </div>
      `;
    });
    elementById("rangeList").innerHTML = rows.join("");
  }

  renderTable(current: TelemetrySnapshot): void {
    const rows = (current.joints ?? []).map((joint) => `
      <tr class="${joint.selected ? "selected" : ""}">
        <td>${joint.index}</td>
        <td>${escapeHtml(joint.name)}</td>
        <td>${formatNumber(joint.value_rad, 4)}</td>
        <td>${formatNumber(joint.value_deg, 2)}</td>
        <td>${formatNumber(joint.range_min, 3)}</td>
        <td>${formatNumber(joint.range_max, 3)}</td>
      </tr>
    `);
    elementById("tableWrap").innerHTML = `
      <table>
        <thead>
          <tr>
            <th>#</th>
            <th>Joint</th>
            <th>Radians</th>
            <th>Degrees</th>
            <th>Min</th>
            <th>Max</th>
          </tr>
        </thead>
        <tbody>${rows.join("")}</tbody>
      </table>
    `;
  }

  handleSliderInput(jointId: number, value: unknown): void {
    runtime.activeSliderId = jointId;
    const joint = this.currentJointById(jointId);
    const valueRad = joint ? jointControlValue(joint, value) : Number(value);
    const slider = document.querySelector<HTMLInputElement>(
      `.joint-slider[data-joint-id="${jointId}"]`,
    );
    if (slider && Number(slider.value) !== valueRad) {
      slider.value = String(valueRad);
    }
    optionalElementById(`jointRad-${jointId}`)?.replaceChildren(`${formatNumber(valueRad, 3)} rad`);
    optionalElementById(`jointDeg-${jointId}`)?.replaceChildren(
      `${formatNumber(valueRad * 57.295779513, 1)} deg`,
    );
    this.queueJointCommand(jointId, valueRad);
  }

  handleSliderCommit(jointId: number, value: unknown): void {
    runtime.activeSliderId = null;
    this.queueJointCommand(jointId, Number(value), true);
  }

  queueJointCommand(jointId: number, valueRad: unknown, immediate = false): void {
    const joint = this.currentJointById(jointId);
    const commandValue = joint ? jointControlValue(joint, valueRad) : Number(valueRad);
    if (!Number.isFinite(commandValue)) {
      return;
    }
    this.pendingJointCommand = { jointId, valueRad: commandValue };
    if (immediate) {
      void this.drainCommandQueue();
    }
  }

  async drainCommandQueue(): Promise<void> {
    if (runtime.commandInFlight || this.pendingJointCommand === null) {
      return;
    }
    const command = this.pendingJointCommand;
    this.pendingJointCommand = null;
    runtime.commandInFlight = true;
    this.safetyRender?.();
    try {
      await this.api.command(setJoint(command.jointId, command.valueRad));
    } finally {
      runtime.commandInFlight = false;
      this.safetyRender?.();
      if (this.pendingJointCommand !== null) {
        void this.drainCommandQueue();
      }
    }
  }

  private handleRangeInput(event: Event): void {
    const input = eventInput(event);
    if (!input?.classList.contains("joint-slider")) {
      return;
    }
    const jointId = this.readJointId(input);
    if (jointId !== null) {
      this.handleSliderInput(jointId, input.value);
    }
  }

  private handleRangeCommit(event: Event): void {
    const input = eventInput(event);
    if (!input?.classList.contains("joint-slider")) {
      return;
    }
    const jointId = this.readJointId(input);
    if (jointId !== null) {
      this.handleSliderCommit(jointId, input.value);
    }
  }

  private readJointId(input: HTMLInputElement): number | null {
    const value = Number(input.dataset.jointId);
    return Number.isInteger(value) ? value : null;
  }
}
