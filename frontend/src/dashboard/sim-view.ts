import type { TelemetrySnapshot } from "../types";
import { optionalElementById } from "./dom";
import { formatTime } from "./format";
import { state } from "./app-state";
import { persistSimViewPanelVisible } from "./storage";

const SIM_VIEW_REFRESH_MS = 45;
const SIM_VIEW_ERROR_RETRY_MS = 260;
const BRAND_HIDE_SCROLL_Y = 120;
const BRAND_REVEAL_DELTA = 10;

export class SimViewController {
  private hadFrame = false;
  private framePending = false;
  private frameTimer: number | null = null;
  private lastFrameRequestAt = 0;
  private activeImageIndex = 0;
  private objectUrls = ["", ""];
  private brandLastScrollY = window.scrollY || 0;
  private brandRevealTravel = 0;
  private brandScrollFrame: number | null = null;

  bind(): void {
    window.addEventListener("wheel", (event) => this.handleBrandbarWheel(event), { passive: true });
    window.addEventListener("scroll", () => this.scheduleBrandbarVisibilityUpdate(), {
      passive: true,
    });
    this.updateBrandbarVisibility();
  }

  updatePanelVisibility(): void {
    document.body.classList.toggle("sim-view-collapsed", !state.simViewPanelVisible);
    const panel = document.querySelector(".sim-view-panel");
    const button = optionalElementById<HTMLButtonElement>("simViewToggleButton");
    panel?.removeAttribute("aria-hidden");
    if (button) {
      const label = state.simViewPanelVisible ? "Hide MuJoCo view" : "Show MuJoCo view";
      button.setAttribute("aria-label", label);
      button.setAttribute("aria-pressed", String(!state.simViewPanelVisible));
      button.title = label;
    }
    if (state.simViewPanelVisible) {
      this.scheduleFrame(0);
    } else {
      this.clearFrameTimer();
    }
  }

  togglePanel(): void {
    state.simViewPanelVisible = !state.simViewPanelVisible;
    persistSimViewPanelVisible(state.simViewPanelVisible);
    this.updatePanelVisibility();
  }

  renderTelemetry(current: TelemetrySnapshot | null): void {
    const modeEl = optionalElementById("simViewMode");
    const updatedEl = optionalElementById("simViewUpdated");
    const view = current?.view;
    state.simViewBrowserEnabled = !view || Boolean(view.browser_enabled);
    if (modeEl) {
      if (view?.native_enabled && view.browser_enabled) {
        modeEl.textContent = "Browser + native";
      } else if (view?.browser_enabled) {
        modeEl.textContent = "Browser";
      } else if (view?.native_enabled) {
        modeEl.textContent = "Native only";
      } else {
        modeEl.textContent = "Waiting";
      }
    }
    if (updatedEl) {
      updatedEl.textContent = current ? formatTime(current.timestamp) : "-";
    }

    if (view && !view.browser_enabled) {
      const placeholder = optionalElementById("simViewPlaceholder");
      this.images().forEach((image) => {
        image.classList.remove("is-active");
        image.removeAttribute("src");
      });
      this.objectUrls.forEach((objectUrl) => {
        if (objectUrl) {
          URL.revokeObjectURL(objectUrl);
        }
      });
      this.objectUrls = ["", ""];
      this.activeImageIndex = 0;
      this.hadFrame = false;
      this.framePending = false;
      if (placeholder) {
        placeholder.hidden = false;
        placeholder.textContent = "Browser view disabled";
      }
      this.setStatus("Browser view disabled");
      this.clearFrameTimer();
    } else if (state.simViewPanelVisible) {
      this.scheduleFrame(0);
    }
  }

  scheduleFrame(delay = SIM_VIEW_REFRESH_MS): void {
    this.clearFrameTimer();
    if (!this.shouldRefresh()) {
      return;
    }
    this.frameTimer = window.setTimeout(() => void this.refreshFrame(), Math.max(delay, 0));
  }

  private shouldRefresh(): boolean {
    return state.simViewPanelVisible && state.simViewBrowserEnabled;
  }

  private clearFrameTimer(): void {
    if (this.frameTimer === null) {
      return;
    }
    window.clearTimeout(this.frameTimer);
    this.frameTimer = null;
  }

  private images(): HTMLImageElement[] {
    return Array.from(document.querySelectorAll<HTMLImageElement>(".sim-view-image"));
  }

  private handleLoad(): void {
    const placeholder = optionalElementById("simViewPlaceholder");
    this.framePending = false;
    if (placeholder) {
      placeholder.hidden = true;
    }
    this.hadFrame = true;
    this.setStatus("Live browser view");
    this.scheduleFrame();
  }

  private handleError(): void {
    const placeholder = optionalElementById("simViewPlaceholder");
    this.framePending = false;
    if (!this.hadFrame) {
      this.images().forEach((image) => image.classList.remove("is-active"));
    }
    if (placeholder) {
      placeholder.hidden = this.hadFrame;
      placeholder.textContent = this.hadFrame ? "Waiting for next MuJoCo frame" : "Waiting for MuJoCo frame";
    }
    this.setStatus(this.hadFrame ? "Frame paused" : "Waiting for frame");
    this.scheduleFrame(SIM_VIEW_ERROR_RETRY_MS);
  }

  private async setFrameSource(objectUrl: string): Promise<boolean> {
    const images = this.images();
    if (images.length === 0) {
      return false;
    }
    const nextIndex = this.hadFrame ? 1 - this.activeImageIndex : 0;
    const nextImage = images[nextIndex] || images[0];
    const previousObjectUrl = this.objectUrls[nextIndex] || "";
    nextImage.src = objectUrl;
    await this.decodeImage(nextImage);
    await new Promise((resolve) => window.requestAnimationFrame(resolve));
    images.forEach((image, index) => {
      const active = index === nextIndex;
      image.classList.toggle("is-active", active);
      image.setAttribute("aria-hidden", String(!active));
    });
    this.objectUrls[nextIndex] = objectUrl;
    this.activeImageIndex = nextIndex;
    if (previousObjectUrl) {
      URL.revokeObjectURL(previousObjectUrl);
    }
    this.handleLoad();
    return true;
  }

  private async refreshFrame(): Promise<void> {
    this.frameTimer = null;
    if (!this.shouldRefresh() || this.images().length === 0 || this.framePending) {
      return;
    }
    const now = performance.now();
    const waitMs = SIM_VIEW_REFRESH_MS - (now - this.lastFrameRequestAt);
    if (waitMs > 0) {
      this.scheduleFrame(waitMs);
      return;
    }

    this.framePending = true;
    this.lastFrameRequestAt = now;
    let objectUrl = "";
    try {
      const response = await fetch(`/api/view/frame.png?t=${Date.now()}`, { cache: "no-store" });
      if (!response.ok) {
        throw new Error("MuJoCo frame unavailable");
      }
      const blob = await response.blob();
      if (!blob.size) {
        throw new Error("MuJoCo frame is empty");
      }
      objectUrl = URL.createObjectURL(blob);
      if (!this.shouldRefresh()) {
        URL.revokeObjectURL(objectUrl);
        this.framePending = false;
        return;
      }
      if (await this.setFrameSource(objectUrl)) {
        objectUrl = "";
      }
    } catch (_error) {
      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
      this.handleError();
    }
  }

  private async decodeImage(image: HTMLImageElement): Promise<void> {
    if (typeof image.decode === "function") {
      await image.decode();
      return;
    }
    if (image.complete && image.naturalWidth > 0) {
      return;
    }
    await new Promise<void>((resolve, reject) => {
      image.onload = () => resolve();
      image.onerror = () => reject(new Error("Image decode failed"));
    });
  }

  private setStatus(message: string): void {
    const statusEl = optionalElementById("simViewStatus");
    if (statusEl) {
      statusEl.textContent = message;
    }
  }

  private setBrandbarHidden(hidden: boolean): void {
    document.querySelector(".brandbar")?.classList.toggle("is-hidden", hidden);
  }

  private scheduleBrandbarVisibilityUpdate(): void {
    if (this.brandScrollFrame !== null) {
      return;
    }
    this.brandScrollFrame = window.requestAnimationFrame(() => this.updateBrandbarVisibility());
  }

  private updateBrandbarVisibility(): void {
    this.brandScrollFrame = null;
    const currentScrollY = Math.max(window.scrollY || document.documentElement.scrollTop || 0, 0);
    const deltaY = currentScrollY - this.brandLastScrollY;
    if (currentScrollY <= 24) {
      this.setBrandbarHidden(false);
      this.brandRevealTravel = 0;
    } else if (deltaY > 2 && currentScrollY > BRAND_HIDE_SCROLL_Y) {
      this.setBrandbarHidden(true);
      this.brandRevealTravel = 0;
    } else if (deltaY < -1) {
      this.brandRevealTravel += Math.abs(deltaY);
      if (this.brandRevealTravel >= BRAND_REVEAL_DELTA) {
        this.setBrandbarHidden(false);
        this.brandRevealTravel = 0;
      }
    } else if (deltaY >= 0) {
      this.brandRevealTravel = 0;
    }
    this.brandLastScrollY = currentScrollY;
  }

  private handleBrandbarWheel(event: WheelEvent): void {
    const currentScrollY = Math.max(window.scrollY || document.documentElement.scrollTop || 0, 0);
    if (event.deltaY < -BRAND_REVEAL_DELTA) {
      this.setBrandbarHidden(false);
      this.brandRevealTravel = 0;
    } else if (event.deltaY > BRAND_REVEAL_DELTA && currentScrollY > BRAND_HIDE_SCROLL_Y) {
      this.setBrandbarHidden(true);
      this.brandRevealTravel = 0;
    }
  }
}

export function normalizeDashboardUrl(): void {
  if (!window.history.replaceState) {
    return;
  }
  const dashboardPath = window.location.hostname === "openaxis" ? "/saphira" : "/openaxis/saphira";
  if (window.location.pathname === dashboardPath) {
    return;
  }
  if (window.location.pathname !== "/" && window.location.pathname !== "/index.html") {
    return;
  }
  window.history.replaceState(
    null,
    document.title,
    `${dashboardPath}${window.location.search}${window.location.hash}`,
  );
}
