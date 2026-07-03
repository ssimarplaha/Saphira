import type { JointSnapshot, TelemetrySnapshot } from "../types";
import { elementById, optionalElementById } from "./dom";
import { clampNumber, formatNumber } from "./format";
import {
  clampGripperJointValue,
  gripperJointForSide,
  gripperMotionRange,
  gripperTargetRad,
  gripperValueLabel,
} from "./gripper";
import { runtime, state } from "./app-state";

export function renderCoBotGripper(current: TelemetrySnapshot | null): void {
  const slider = elementById<HTMLInputElement>("coBotGripperSlider");
  const valueEl = elementById("coBotGripperValue");
  const nameEl = elementById("coBotGripperName");
  const joint = gripperJointForSide(state.coBotSide, current);
  if (!joint) {
    slider.disabled = true;
    slider.dataset.jointId = "";
    valueEl.textContent = "-";
    nameEl.textContent = "Waiting for hand joint";
    optionalElementById("coBotGripperMeter")?.style.setProperty("width", "0%");
    slider.closest(".gripper-control")?.classList.remove("is-moving", "is-closed");
    return;
  }
  slider.disabled = false;
  const range = gripperMotionRange(joint);
  slider.min = String(range ? range.min : joint.range_min);
  slider.max = String(range ? range.max : joint.range_max);
  slider.step = "0.001";
  if (runtime.activeSliderId !== joint.joint_id) {
    updateCoBotGripperPreview(joint, gripperTargetRad(joint));
  }
}

export function updateCoBotGripperPreview(joint: JointSnapshot, valueRad: number): void {
  const slider = elementById<HTMLInputElement>("coBotGripperSlider");
  const valueEl = elementById("coBotGripperValue");
  const nameEl = elementById("coBotGripperName");
  const meterEl = optionalElementById("coBotGripperMeter");
  const range = gripperMotionRange(joint);
  const clampedValue = clampGripperJointValue(joint, valueRad);
  const closeSpan = range ? range.close - range.open : 0;
  const closure = range && Math.abs(closeSpan) > 1e-9
    ? clampNumber((clampedValue - range.open) / closeSpan, 0, 1)
    : 0;
  slider.disabled = false;
  slider.min = String(range ? range.min : joint.range_min);
  slider.max = String(range ? range.max : joint.range_max);
  slider.value = String(clampedValue);
  slider.dataset.jointId = String(joint.joint_id);
  valueEl.textContent = gripperValueLabel(clampedValue);
  nameEl.textContent = joint.name;
  meterEl?.style.setProperty("width", `${Math.round(closure * 100)}%`);
  slider.closest(".gripper-control")?.classList.toggle("is-moving", runtime.activeSliderId === joint.joint_id);
  slider.closest(".gripper-control")?.classList.toggle("is-closed", closure > 0.72);
}

export function renderCoBotPathStatus(currentPlaybackSpeed: number): void {
  const count = state.coBotPath.length;
  optionalElementById("coBotRecordPanel")?.classList.toggle("recording", state.coBotRecording);
  elementById("coBotPathStatus").textContent = state.coBotRecording
    ? `Recording ${count} points`
    : `${count} points`;
  elementById("coBotPathDetail").textContent = count
    ? `Recorded ${count} waypoint${count === 1 ? "" : "s"} at ${formatNumber(currentPlaybackSpeed, 1)} rad/s`
    : "Drag TCP or joints while recording";
  elementById<HTMLButtonElement>("coBotRecordButton").textContent = state.coBotRecording
    ? "Stop"
    : "Record";
  elementById<HTMLButtonElement>("coBotPlayPathButton").disabled = count === 0;
  elementById<HTMLButtonElement>("coBotClearPathButton").disabled =
    count === 0 && !state.coBotRecording;
}
