export function clampNumber(value: number, min: number, max: number): number {
  return Math.min(Math.max(value, min), max);
}

export function formatNumber(value: number, digits = 3): string {
  return Number.isFinite(value) ? value.toFixed(digits) : "-";
}

export function formatTime(timestampSeconds: number | undefined): string {
  if (!timestampSeconds) {
    return "No data yet";
  }
  return new Date(timestampSeconds * 1000).toLocaleTimeString();
}

export function escapeHtml(value: unknown): string {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

export function normalizePlaybackSpeed(value: unknown, fallback = 1): number {
  const numericValue = Number(value);
  return Number.isFinite(numericValue) ? clampNumber(numericValue, 0.1, 4) : fallback;
}

export function normalizeProgramLoop(value: unknown, fallback: boolean): boolean {
  if (typeof value === "boolean") {
    return value;
  }
  if (typeof value === "number") {
    return value !== 0;
  }
  if (typeof value === "string") {
    const normalizedValue = value.trim().toLowerCase();
    if (["true", "1", "yes", "on"].includes(normalizedValue)) {
      return true;
    }
    if (["false", "0", "no", "off"].includes(normalizedValue)) {
      return false;
    }
  }
  return fallback;
}

export function safeProgramName(value: unknown, fallback: string): string {
  const text = typeof value === "string" ? value.trim() : "";
  return text ? text.slice(0, 80) : fallback;
}
