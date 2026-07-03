import type { CommandResponse, DashboardCommand, HistoryResponse, TelemetrySnapshot } from "./types";

export class DashboardApi {
  private commandSequence = 0;

  constructor(private readonly baseUrl = "") {}

  async state(): Promise<TelemetrySnapshot> {
    return this.getJson<TelemetrySnapshot>("/api/state");
  }

  async history(limit = 240): Promise<HistoryResponse> {
    return this.getJson<HistoryResponse>(`/api/history?limit=${encodeURIComponent(limit)}`);
  }

  async command(payload: DashboardCommand): Promise<CommandResponse> {
    this.commandSequence += 1;
    const body: DashboardCommand & { command_id: string } = {
      command_id: `${Date.now()}-${payload.command}-${this.commandSequence}`,
      ...payload,
    };
    const response = await fetch(`${this.baseUrl}/api/command`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    return response.json() as Promise<CommandResponse>;
  }

  frameUrl(cacheKey = Date.now()): string {
    return `${this.baseUrl}/api/view/frame.png?t=${encodeURIComponent(cacheKey)}`;
  }

  private async getJson<T>(path: string): Promise<T> {
    const response = await fetch(`${this.baseUrl}${path}`, { cache: "no-store" });
    return response.json() as Promise<T>;
  }
}
