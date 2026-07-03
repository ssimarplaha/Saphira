import type { CoBotPathSample, Vector3 } from "../types";
import { escapeHtml } from "./format";
import { svgElementById } from "./dom";
import {
  COBOT_COMFORT_REACH_M,
  COBOT_MAX_REACH_M,
  CoBotProjection,
  ProjectedCoBotPoint,
  coBotFixedScale,
  coBotPlaneAxes,
  vectorMagnitude,
} from "./cobot-geometry";
import { jointDisplayName } from "./cobot-status";

export interface CoBotArmRenderInput {
  points: ProjectedCoBotPoint[];
  projection: CoBotProjection | null;
  previewDelta: Vector3;
  dragActive: boolean;
  jointDragId: number | null;
  jointMode: boolean;
  ghostMode: boolean;
  plane: "xy" | "xz" | "yz";
  path: CoBotPathSample[];
  side: "left" | "right";
}

export function renderCoBotArmElements(input: CoBotArmRenderInput): void {
  const linePoints = input.points.map((point) => `${point.x.toFixed(1)},${point.y.toFixed(1)}`).join(" ");
  svgElementById("coBotArmHalo").setAttribute("points", linePoints);
  svgElementById("coBotArmLine").setAttribute("points", linePoints);
  svgElementById("coBotArmShadow").setAttribute("points", shadowPoints(input.points));
  renderWorkspaceZones(input);
  renderRecordedPath(input);
  renderGhost(input);
  renderNodes(input);
}

function renderNodes(input: CoBotArmRenderInput): void {
  const nodesEl = svgElementById("coBotNodes");
  nodesEl.innerHTML = input.points
    .map((point) => {
      const label = escapeHtml(pointLabel(point));
      if (point.role === "tcp") {
        return `
          <g>
            <circle class="cobot-tcp-handle${input.dragActive ? " dragging" : ""}" data-action="cobot-tcp-drag"
              cx="${point.x.toFixed(1)}" cy="${point.y.toFixed(1)}" r="18"></circle>
            <text class="cobot-node-label" x="${point.x.toFixed(1)}" y="${(point.y - 28).toFixed(1)}">${label}</text>
          </g>
        `;
      }
      const jointEnabled = input.jointMode && point.joint;
      const dragging = input.jointDragId !== null && point.joint?.joint_id === input.jointDragId;
      const className = jointEnabled ? ` cobot-joint-handle${dragging ? " dragging" : ""}` : "";
      const data = jointEnabled ? ` data-action="cobot-joint-drag" data-joint-id="${point.joint?.joint_id}"` : "";
      const title = jointEnabled ? `<title>${escapeHtml(point.joint?.name)}</title>` : "";
      return `
        <g>
          <circle class="cobot-node-marker${className}" cx="${point.x.toFixed(1)}"
            cy="${point.y.toFixed(1)}" r="${jointEnabled ? 11 : 7}"${data}>${title}</circle>
          <text class="cobot-node-label" x="${point.x.toFixed(1)}" y="${(point.y + 24).toFixed(1)}">${label}</text>
        </g>
      `;
    })
    .join("");
}

function renderGhost(input: CoBotArmRenderInput): void {
  const tcp = input.points.find((point) => point.role === "tcp") ?? input.points[input.points.length - 1];
  const visible = Boolean(
    input.ghostMode && input.dragActive && tcp && vectorMagnitude(input.previewDelta) > 1e-5,
  );
  const ghostTcp = svgElementById("coBotGhostTcp");
  const ghostLine = svgElementById("coBotGhostLine");
  const dragVector = svgElementById("coBotDragVector");
  const ghostElbow = svgElementById("coBotGhostElbow");
  ghostTcp.classList.toggle("visible", visible);
  ghostLine.classList.toggle("visible", visible);
  dragVector.classList.toggle("visible", visible);
  ghostElbow.classList.toggle("visible", false);
  if (!visible || !tcp) {
    ghostLine.setAttribute("points", "");
    return;
  }
  const offset = previewOffset(input);
  const targetX = tcp.x + offset.x;
  const targetY = tcp.y + offset.y;
  ghostTcp.setAttribute("cx", targetX.toFixed(1));
  ghostTcp.setAttribute("cy", targetY.toFixed(1));
  dragVector.setAttribute("x1", tcp.x.toFixed(1));
  dragVector.setAttribute("y1", tcp.y.toFixed(1));
  dragVector.setAttribute("x2", targetX.toFixed(1));
  dragVector.setAttribute("y2", targetY.toFixed(1));
  ghostLine.setAttribute("points", `${input.points[0]?.x ?? targetX},${input.points[0]?.y ?? targetY} ${targetX},${targetY}`);
}

function renderWorkspaceZones(input: CoBotArmRenderInput): void {
  const comfort = svgElementById<SVGEllipseElement>("coBotWorkspaceComfort");
  const maxZone = svgElementById<SVGEllipseElement>("coBotWorkspaceMax");
  const visible = input.points.length > 0 && input.projection !== null;
  comfort.classList.toggle("visible", visible);
  maxZone.classList.toggle("visible", visible);
  if (!visible || !input.projection) return;
  const shoulder = input.points[0] ?? { x: input.projection.shoulderX, y: input.projection.shoulderY };
  [comfort, maxZone].forEach((zone, index) => {
    const radius = (index === 0 ? COBOT_COMFORT_REACH_M : COBOT_MAX_REACH_M) * input.projection!.scale;
    zone.setAttribute("cx", shoulder.x.toFixed(1));
    zone.setAttribute("cy", shoulder.y.toFixed(1));
    zone.setAttribute("rx", Math.min(radius, 330).toFixed(1));
    zone.setAttribute("ry", Math.min(radius, 210).toFixed(1));
  });
}

function renderRecordedPath(input: CoBotArmRenderInput): void {
  const pathEl = svgElementById("coBotRecordedPath");
  if (!input.projection || !input.path.length) {
    pathEl.classList.remove("visible");
    pathEl.setAttribute("points", "");
    return;
  }
  const axes = input.projection.axes;
  const pathPoints = input.path
    .filter((sample) => sample.side === input.side)
    .map((sample) => ({
      x: input.projection!.shoulderX + (sample.tcp_position_m[axes.horizontal] - input.projection!.anchorH) * input.projection!.scale,
      y: input.projection!.shoulderY - (sample.tcp_position_m[axes.vertical] - input.projection!.anchorV) * input.projection!.scale,
    }));
  pathEl.classList.toggle("visible", pathPoints.length > 1);
  pathEl.setAttribute("points", pathPoints.map((point) => `${point.x.toFixed(1)},${point.y.toFixed(1)}`).join(" "));
}

function previewOffset(input: CoBotArmRenderInput): { x: number; y: number } {
  const axes = input.projection?.axes ?? coBotPlaneAxes(input.plane);
  const scale = input.projection?.scale ?? coBotFixedScale(input.plane);
  return {
    x: input.previewDelta[axes.horizontal] * scale,
    y: -input.previewDelta[axes.vertical] * scale,
  };
}

function shadowPoints(points: ProjectedCoBotPoint[]): string {
  return points.map((point) => `${(point.x + 12).toFixed(1)},${(point.y + 17).toFixed(1)}`).join(" ");
}

function pointLabel(point: ProjectedCoBotPoint): string {
  if (point.role === "tcp") return "TCP";
  return (point.name.split("/").pop() || "Joint")
    .replace("_Link", "")
    .replace("gripper_base", "Grip")
    .replace("UpperArm", "Upper")
    .replace("LowerArm", "Lower");
}

export { jointDisplayName };
