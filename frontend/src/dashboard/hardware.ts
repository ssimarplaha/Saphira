import type { DashboardApi } from "../api";
import { setArduinoOutput } from "../commands";
import type { TelemetrySnapshot } from "../types";
import { elementById, optionalElementById } from "./dom";
import { state } from "./app-state";

export class HardwareController {
  constructor(private readonly api: DashboardApi) {}

  render(current: TelemetrySnapshot | null): void {
    const hardware = current?.hardware ?? null;
    const connected = Boolean(hardware?.connected);
    const enabledJointCount = Number(hardware?.enabled_joint_count || 0);
    const hasEnabledJoints = enabledJointCount > 0;
    const outputEnabled = Boolean(connected && hardware?.output_enabled);
    const stateEl = optionalElementById("arduinoConnectionState");
    const dotEl = optionalElementById("arduinoStatusDot");
    const toggleEl = optionalElementById<HTMLButtonElement>("arduinoOutputToggle");

    state.arduinoOutputEnabled = outputEnabled;
    if (stateEl) {
      if (!connected) {
        stateEl.textContent = "Not connected";
      } else if (!hasEnabledJoints) {
        stateEl.textContent = "Connected - no joints enabled";
      } else {
        stateEl.textContent = `Connected - ${enabledJointCount} joints`;
      }
    }
    dotEl?.classList.toggle("connected", connected);
    if (!toggleEl) {
      return;
    }

    toggleEl.disabled = !connected || !hasEnabledJoints;
    toggleEl.classList.toggle("active", outputEnabled);
    toggleEl.setAttribute("aria-pressed", outputEnabled ? "true" : "false");
    toggleEl.textContent = outputEnabled ? "Send On" : "Send Off";
    if (!connected) {
      toggleEl.title = "Saphira is not connected";
    } else if (!hasEnabledJoints) {
      toggleEl.title = "No calibrated joints are enabled";
    } else {
      toggleEl.title = "Toggle Saphira communication";
    }
  }

  async toggleOutput(): Promise<void> {
    const hardware = state.current?.hardware ?? null;
    if (!hardware?.connected || Number(hardware.enabled_joint_count || 0) <= 0) {
      this.render(state.current);
      return;
    }

    const previousEnabled = Boolean(hardware.output_enabled);
    const nextEnabled = !previousEnabled;
    hardware.output_enabled = nextEnabled;
    this.render({ available: true, hardware });

    try {
      const response = await this.api.command(setArduinoOutput(nextEnabled));
      if (!response.ok) {
        throw new Error("Arduino command failed.");
      }
    } catch (_error) {
      hardware.output_enabled = previousEnabled;
      this.render({ available: true, hardware });
    }
  }

  bind(): void {
    elementById("arduinoOutputToggle").dataset.action = "arduino-toggle";
  }
}
