import type { DashboardApi } from "../api";
import {
  playSequence,
  setPlaybackLoop,
  setPlaybackSpeed,
  stopPlaybackCommand,
} from "../commands";
import type { SavedJoint, TelemetrySnapshot } from "../types";
import { dataActionElement, elementById, eventInput, inputById } from "./dom";
import { escapeHtml, formatNumber } from "./format";
import { replaceSavedPositions, state } from "./app-state";
import { persistSavedPositions } from "./storage";
import {
  buildRobotProgramExport,
  extractRobotProgram,
  robotProgramFileName,
  savedPositionPayload,
} from "./programs";

const SEQUENCE_STATUS_TIMEOUT_MS = 2600;
const PLAYBACK_SPEED_THROTTLE_MS = 120;

export class PlaybackController {
  private sequenceStatusRestoreTimer: number | null = null;
  private playbackSpeedTimer: number | null = null;

  constructor(
    private readonly api: DashboardApi,
    private readonly captureCurrentPosition: () => SavedJoint[] | null,
    private readonly clearJointPending: () => void,
  ) {}

  bind(): void {
    const list = elementById("savedPositionsList");
    list.addEventListener("click", (event) => this.handleSavedPositionClick(event));
    inputById("playbackSpeed").addEventListener("input", (event) => {
      const input = eventInput(event);
      if (input) {
        this.handlePlaybackSpeedInput(input.value);
      }
    });
    inputById("robotProgramImport").addEventListener("change", (event) => {
      void this.importRobotProgramFile(event);
    });
  }

  currentPlaybackSpeed(): number {
    const value = Number(inputById("playbackSpeed").value);
    return Number.isFinite(value) ? value : 1;
  }

  updatePlaybackSpeedLabel(value: unknown): void {
    elementById("playbackSpeedValue").textContent = `${formatNumber(Number(value), 1)} rad/s`;
  }

  renderPlaybackStatus(current: TelemetrySnapshot | null): void {
    const statusEl = elementById("playbackStatus");
    const playback = current?.playback;
    if (playback?.active) {
      const action = playback.loop ? "Looping" : "Playing";
      statusEl.textContent =
        `${action} ${playback.index}/${playback.count} at ` +
        `${formatNumber(playback.speed_rad_per_sec, 1)} rad/s`;
      return;
    }
    statusEl.textContent = state.playbackLoop ? "Ready - Loop on" : "Ready";
  }

  renderSavedPositions(): void {
    const listEl = elementById("savedPositionsList");
    const statusEl = elementById("sequenceStatus");
    if (this.sequenceStatusRestoreTimer !== null) {
      clearTimeout(this.sequenceStatusRestoreTimer);
      this.sequenceStatusRestoreTimer = null;
    }
    statusEl.textContent = `${state.savedPositions.length} position${state.savedPositions.length === 1 ? "" : "s"}`;
    if (!state.savedPositions.length) {
      listEl.innerHTML = `<div class="message">No saved positions</div>`;
      return;
    }

    listEl.innerHTML = state.savedPositions
      .map((position, index) => {
        const previewJoint = position.joints[0];
        const meta = previewJoint
          ? `${position.joints.length} joints - ${escapeHtml(previewJoint.name)} ${formatNumber(previewJoint.value_rad, 2)} rad`
          : `${position.joints.length} joints`;
        return `
          <div class="position-row">
            <div class="position-index">${String(index + 1).padStart(2, "0")}</div>
            <div>
              <div class="position-name">${escapeHtml(position.name)}</div>
              <div class="position-meta">${meta}</div>
            </div>
            <div class="position-actions">
              <button class="command-button" type="button" data-action="saved-go" data-position-id="${escapeHtml(position.id)}">Go</button>
              <button class="command-button danger" type="button" data-action="saved-delete" data-position-id="${escapeHtml(position.id)}">Delete</button>
            </div>
          </div>
        `;
      })
      .join("");
  }

  saveCurrentPosition(): void {
    const joints = this.captureCurrentPosition();
    if (!joints?.length) {
      return;
    }
    const nextIndex = state.savedPositions.length + 1;
    state.savedPositions.push({
      id: `${Date.now()}-${nextIndex}`,
      name: `Position ${nextIndex}`,
      joints,
      created_at: Date.now(),
    });
    persistSavedPositions(state.savedPositions);
    this.renderSavedPositions();
  }

  clearSavedPositions(): void {
    if (!state.savedPositions.length) {
      return;
    }
    replaceSavedPositions([]);
    persistSavedPositions(state.savedPositions);
    this.renderSavedPositions();
  }

  renderPlaybackLoopButton(): void {
    const loopButton = elementById("loopPlaybackButton");
    loopButton.classList.toggle("active", state.playbackLoop);
    loopButton.setAttribute("aria-pressed", String(state.playbackLoop));
    this.renderPlaybackStatus(state.current);
  }

  togglePlaybackLoop(): void {
    state.playbackLoop = !state.playbackLoop;
    const playbackActive = Boolean(state.current?.playback?.active);
    if (playbackActive && state.current?.playback) {
      state.current.playback.loop = state.playbackLoop;
    }
    this.renderPlaybackLoopButton();
    if (playbackActive) {
      void this.api.command(setPlaybackLoop(state.playbackLoop));
    }
  }

  async playSavedPositions(): Promise<void> {
    if (!state.savedPositions.length) {
      return;
    }
    this.clearJointPending();
    await this.api.command(
      playSequence(state.savedPositions.map(savedPositionPayload), this.currentPlaybackSpeed(), state.playbackLoop),
    );
  }

  async stopPlayback(): Promise<void> {
    this.clearJointPending();
    await this.api.command(stopPlaybackCommand());
  }

  handlePlaybackSpeedInput(value: unknown): void {
    this.updatePlaybackSpeedLabel(value);
    if (!state.current?.playback?.active) {
      return;
    }
    if (this.playbackSpeedTimer !== null) {
      clearTimeout(this.playbackSpeedTimer);
    }
    this.playbackSpeedTimer = window.setTimeout(() => {
      void this.api.command(setPlaybackSpeed(Number(value)));
    }, PLAYBACK_SPEED_THROTTLE_MS);
  }

  exportRobotProgram(): void {
    const program = buildRobotProgramExport(
      state.savedPositions,
      this.currentPlaybackSpeed(),
      state.playbackLoop,
    );
    const blob = new Blob([JSON.stringify(program, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = robotProgramFileName();
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 0);
    this.setSequenceStatusMessage(
      `Exported ${program.positions.length} position${program.positions.length === 1 ? "" : "s"}`,
    );
  }

  openRobotProgramImport(): void {
    inputById("robotProgramImport").click();
  }

  async importRobotProgramFile(event: Event): Promise<void> {
    const input = eventInput(event);
    const file = input?.files?.[0] ?? null;
    if (!file) {
      return;
    }
    try {
      const parsed: unknown = JSON.parse(await file.text());
      const program = extractRobotProgram(
        parsed,
        this.currentPlaybackSpeed(),
        state.playbackLoop,
      );
      replaceSavedPositions(program.positions);
      state.playbackLoop = program.playbackLoop;
      inputById("playbackSpeed").value = String(program.playbackSpeed);
      this.updatePlaybackSpeedLabel(program.playbackSpeed);
      persistSavedPositions(state.savedPositions);
      this.renderPlaybackLoopButton();
      this.renderSavedPositions();
      this.setSequenceStatusMessage(
        `Imported ${program.positions.length} position${program.positions.length === 1 ? "" : "s"}`,
      );
    } catch (_error) {
      this.setSequenceStatusMessage("Import failed: choose a robot program JSON file", 4200);
    } finally {
      if (input) {
        input.value = "";
      }
    }
  }

  async goToSavedPosition(positionId: string): Promise<void> {
    const position = state.savedPositions.find((item) => item.id === positionId);
    if (!position) {
      return;
    }
    this.clearJointPending();
    await this.api.command(
      playSequence([savedPositionPayload(position)], this.currentPlaybackSpeed(), false),
    );
  }

  private deleteSavedPosition(positionId: string): void {
    replaceSavedPositions(state.savedPositions.filter((position) => position.id !== positionId));
    persistSavedPositions(state.savedPositions);
    this.renderSavedPositions();
  }

  private setSequenceStatusMessage(message: string, timeoutMs = SEQUENCE_STATUS_TIMEOUT_MS): void {
    const statusEl = elementById("sequenceStatus");
    if (this.sequenceStatusRestoreTimer !== null) {
      clearTimeout(this.sequenceStatusRestoreTimer);
    }
    statusEl.textContent = message;
    this.sequenceStatusRestoreTimer = window.setTimeout(() => {
      this.sequenceStatusRestoreTimer = null;
      this.renderSavedPositions();
    }, timeoutMs);
  }

  private handleSavedPositionClick(event: Event): void {
    const actionEl = dataActionElement(event);
    if (!actionEl) {
      return;
    }
    const positionId = actionEl.dataset.positionId || "";
    if (actionEl.dataset.action === "saved-go") {
      void this.goToSavedPosition(positionId);
    } else if (actionEl.dataset.action === "saved-delete") {
      this.deleteSavedPosition(positionId);
    }
  }
}
