export function elementById<T extends HTMLElement = HTMLElement>(id: string): T {
  const element = document.getElementById(id);
  if (!element) {
    throw new Error(`Dashboard element #${id} is missing.`);
  }
  return element as T;
}

export function optionalElementById<T extends HTMLElement = HTMLElement>(id: string): T | null {
  return document.getElementById(id) as T | null;
}

export function svgElementById<T extends SVGElement = SVGElement>(id: string): T {
  const element = document.getElementById(id);
  if (!element) {
    throw new Error(`Dashboard SVG element #${id} is missing.`);
  }
  return element as unknown as T;
}

export function inputById(id: string): HTMLInputElement {
  return elementById<HTMLInputElement>(id);
}

export function canvasById(id: string): HTMLCanvasElement {
  return elementById<HTMLCanvasElement>(id);
}

export function setText(id: string, value: string): void {
  const element = optionalElementById(id);
  if (element) {
    element.textContent = value;
  }
}

export function setHidden(id: string, hidden: boolean): void {
  elementById(id).hidden = hidden;
}

export function setActive(id: string, active: boolean): void {
  elementById(id).classList.toggle("active", active);
}

export function dataActionElement(event: Event): HTMLElement | null {
  const target = event.target;
  if (!(target instanceof Element)) {
    return null;
  }
  return target.closest<HTMLElement>("[data-action]");
}

export function eventInput(event: Event): HTMLInputElement | null {
  return event.target instanceof HTMLInputElement ? event.target : null;
}

export function eventPointer(event: Event): PointerEvent | null {
  return event instanceof PointerEvent ? event : null;
}

export function readNumberDataset(
  element: HTMLElement | SVGElement,
  name: string,
): number | null {
  const value = element.dataset[name];
  if (value === undefined || value === "") {
    return null;
  }
  const numericValue = Number(value);
  return Number.isFinite(numericValue) ? numericValue : null;
}

export function readStringDataset<T extends string>(
  element: HTMLElement | SVGElement,
  name: string,
  allowed: readonly T[],
): T | null {
  const value = element.dataset[name];
  if (!value) {
    return null;
  }
  return allowed.includes(value as T) ? (value as T) : null;
}
