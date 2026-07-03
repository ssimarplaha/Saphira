import { describe, expect, it } from "vitest";
import {
  SAVED_POSITIONS_KEY,
  SIM_VIEW_PANEL_KEY,
  loadSavedPositions,
  loadSimViewPanelVisible,
  persistSavedPositions,
} from "./storage";

class MemoryStorage {
  readonly values = new Map<string, string>();

  getItem(key: string): string | null {
    return this.values.get(key) ?? null;
  }

  setItem(key: string, value: string): void {
    this.values.set(key, value);
  }
}

class FailingStorage {
  getItem(): string | null {
    throw new Error("blocked");
  }

  setItem(): void {
    throw new Error("blocked");
  }
}

describe("dashboard storage", () => {
  it("normalizes saved positions and persists stable JSON", () => {
    const storage = new MemoryStorage();
    storage.setItem(
      SAVED_POSITIONS_KEY,
      JSON.stringify([{ id: "a", name: "A", joints: [{ joint_id: "1", value_rad: "0.5" }] }]),
    );

    const positions = loadSavedPositions(storage);
    expect(positions).toEqual([
      {
        id: "a",
        name: "A",
        created_at: expect.any(Number),
        joints: [{ joint_id: 1, name: undefined, value_rad: 0.5 }],
      },
    ]);
    expect(persistSavedPositions(positions, storage)).toBe(true);
    expect(JSON.parse(storage.values.get(SAVED_POSITIONS_KEY) || "[]")).toHaveLength(1);
  });

  it("falls back when browser storage is unavailable", () => {
    const storage = new FailingStorage();

    expect(loadSavedPositions(storage)).toEqual([]);
    expect(loadSimViewPanelVisible(storage)).toBe(true);
    expect(persistSavedPositions([], storage)).toBe(false);
  });

  it("restores collapsed sim view preference", () => {
    const storage = new MemoryStorage();
    storage.setItem(SIM_VIEW_PANEL_KEY, "false");

    expect(loadSimViewPanelVisible(storage)).toBe(false);
  });
});
