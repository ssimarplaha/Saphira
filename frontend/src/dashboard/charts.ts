import type { JointSnapshot } from "../types";
import { canvasById, elementById } from "./dom";
import { escapeHtml, formatNumber } from "./format";
import { state } from "./app-state";

const PALETTE = [
  "#3ecf8e",
  "#58a6ff",
  "#f4b75e",
  "#ef6b73",
  "#7bdff2",
  "#ff9f6e",
  "#9ecb67",
  "#e88cf4",
  "#ffd166",
  "#5eead4",
  "#f87171",
  "#60a5fa",
];

interface ChartPadding {
  top: number;
  right: number;
  bottom: number;
  left: number;
}

interface HistorySeries {
  name: string;
  values: number[];
}

export class ChartsController {
  drawOverview(): void {
    const canvas = canvasById("overviewChart");
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      return;
    }
    const series = this.getHistorySeries();
    if (!series.length) {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      return;
    }

    const values = series.flatMap((entry) => entry.values);
    const minY = Math.min(...values, -5);
    const maxY = Math.max(...values, 5);
    const pad = this.drawAxes(ctx, canvas.width, canvas.height, minY, maxY);
    const xSpan = Math.max(state.history.length - 1, 1);
    const ySpan = Math.max(maxY - minY, 1e-6);
    const selectedName = state.current?.selected_joint?.name;

    series.forEach((entry, index) => {
      ctx.strokeStyle = PALETTE[index % PALETTE.length];
      ctx.lineWidth = entry.name === selectedName ? 2.8 : 1.2;
      ctx.beginPath();
      entry.values.forEach((value, pointIndex) => {
        const x = pad.left + ((canvas.width - pad.left - pad.right) * pointIndex) / xSpan;
        const y = pad.top + ((canvas.height - pad.top - pad.bottom) * (maxY - value)) / ySpan;
        if (pointIndex === 0) {
          ctx.moveTo(x, y);
        } else {
          ctx.lineTo(x, y);
        }
      });
      ctx.stroke();
    });

    elementById("legend").innerHTML = series
      .map((entry, index) => {
        const color = PALETTE[index % PALETTE.length];
        return `
          <div class="legend-item">
            <span class="legend-swatch" style="background:${color};"></span>
            <span>${escapeHtml(entry.name)}</span>
          </div>
        `;
      })
      .join("");
  }

  drawDetail(): void {
    const canvas = canvasById("detailChart");
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      return;
    }
    const selected = state.current?.selected_joint;
    if (!selected || !state.history.length) {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      return;
    }

    const values = state.history.map((snapshot) => {
      const item = snapshot.joints?.find((entry) => entry.name === selected.name);
      return item ? item.value_deg : 0;
    });
    const minY = Math.min(...values, selected.range_min * 57.2958);
    const maxY = Math.max(...values, selected.range_max * 57.2958);
    const pad = this.drawAxes(ctx, canvas.width, canvas.height, minY, maxY);
    const xSpan = Math.max(values.length - 1, 1);
    const ySpan = Math.max(maxY - minY, 1e-6);

    ctx.strokeStyle = "#3ecf8e";
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    values.forEach((value, index) => {
      const x = pad.left + ((canvas.width - pad.left - pad.right) * index) / xSpan;
      const y = pad.top + ((canvas.height - pad.top - pad.bottom) * (maxY - value)) / ySpan;
      if (index === 0) {
        ctx.moveTo(x, y);
      } else {
        ctx.lineTo(x, y);
      }
    });
    ctx.stroke();

    const latest = values[values.length - 1] ?? 0;
    const x = canvas.width - pad.right;
    const y = pad.top + ((canvas.height - pad.top - pad.bottom) * (maxY - latest)) / ySpan;
    ctx.fillStyle = "#3ecf8e";
    ctx.beginPath();
    ctx.arc(x, y, 4, 0, Math.PI * 2);
    ctx.fill();
  }

  private drawAxes(
    ctx: CanvasRenderingContext2D,
    width: number,
    height: number,
    minY: number,
    maxY: number,
  ): ChartPadding {
    const pad = { top: 18, right: 18, bottom: 30, left: 48 };
    ctx.clearRect(0, 0, width, height);
    ctx.fillStyle = "#12181d";
    ctx.fillRect(0, 0, width, height);
    ctx.strokeStyle = "#2a343d";
    ctx.lineWidth = 1;
    for (let index = 0; index < 5; index += 1) {
      const y = pad.top + ((height - pad.top - pad.bottom) * index) / 4;
      ctx.beginPath();
      ctx.moveTo(pad.left, y);
      ctx.lineTo(width - pad.right, y);
      ctx.stroke();
    }

    ctx.fillStyle = "#98a6b3";
    ctx.font = "12px Inter, sans-serif";
    ctx.textAlign = "right";
    ctx.textBaseline = "middle";
    for (let index = 0; index < 5; index += 1) {
      const ratio = 1 - index / 4;
      const y = pad.top + ((height - pad.top - pad.bottom) * index) / 4;
      const value = minY + (maxY - minY) * ratio;
      ctx.fillText(formatNumber(value, 2), pad.left - 8, y);
    }
    return pad;
  }

  private getHistorySeries(): HistorySeries[] {
    const joints: JointSnapshot[] = state.current?.joints ?? [];
    if (!joints.length || !state.history.length) {
      return [];
    }
    return joints.map((joint) => ({
      name: joint.name,
      values: state.history.map((snapshot) => {
        const item = snapshot.joints?.find((entry) => entry.name === joint.name);
        return item ? item.value_deg : 0;
      }),
    }));
  }
}
