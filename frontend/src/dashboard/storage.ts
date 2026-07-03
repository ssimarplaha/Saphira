import type { StoredSavedPosition } from "../types";

export const SAVED_POSITIONS_KEY = "openaxisSavedPositions";
export const SIM_VIEW_PANEL_KEY = "openaxisSimViewPanelVisible";

export interface StorageLike {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
}

export function loadSavedPositions(storage: StorageLike = localStorage): StoredSavedPosition[] {
  try {
    const raw = storage.getItem(SAVED_POSITIONS_KEY);
    const parsed: unknown = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? normalizeStoredPositions(parsed) : [];
  } catch (_error) {
    return [];
  }
}

export function persistSavedPositions(
  positions: StoredSavedPosition[],
  storage: StorageLike = localStorage,
): boolean {
  try {
    storage.setItem(SAVED_POSITIONS_KEY, JSON.stringify(positions));
    return true;
  } catch (_error) {
    return false;
  }
}

export function loadSimViewPanelVisible(storage: StorageLike = localStorage): boolean {
  try {
    return storage.getItem(SIM_VIEW_PANEL_KEY) !== "false";
  } catch (_error) {
    return true;
  }
}

export function persistSimViewPanelVisible(
  visible: boolean,
  storage: StorageLike = localStorage,
): boolean {
  try {
    storage.setItem(SIM_VIEW_PANEL_KEY, String(visible));
    return true;
  } catch (_error) {
    return false;
  }
}

function normalizeStoredPositions(values: unknown[]): StoredSavedPosition[] {
  const now = Date.now();
  return values
    .filter((value): value is Record<string, unknown> => {
      return typeof value === "object" && value !== null;
    })
    .map((value, index) => ({
      id: String(value.id || `${now}-${index + 1}`),
      name: typeof value.name === "string" && value.name ? value.name : `Position ${index + 1}`,
      created_at: Number(value.created_at) || now,
      joints: Array.isArray(value.joints)
        ? value.joints
            .filter((joint): joint is Record<string, unknown> => {
              return typeof joint === "object" && joint !== null;
            })
            .map((joint) => ({
              joint_id: Number(joint.joint_id),
              name: typeof joint.name === "string" ? joint.name : undefined,
              value_rad: Number(joint.value_rad),
            }))
            .filter((joint) => {
              return Number.isInteger(joint.joint_id) && Number.isFinite(joint.value_rad);
            })
        : [],
    }))
    .filter((position) => position.joints.length > 0);
}
