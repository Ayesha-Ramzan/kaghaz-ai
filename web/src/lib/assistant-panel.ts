"use client";

import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";

export const PANEL_CORNERS = ["topLeft", "topRight", "bottomLeft", "bottomRight"] as const;
type Corner = (typeof PANEL_CORNERS)[number];
type Bounds = { left: number; top: number; width: number; height: number };
type Drag = { id: number; x: number; y: number; bounds: Bounds };

const edge = 8;
const minWidth = 300;
const minHeight = 340;

function clamp(value: number, low: number, high: number) {
  return Math.max(low, Math.min(value, high));
}

function viewport() {
  const root = document.documentElement;
  return {
    width: Math.min(root.clientWidth, window.visualViewport?.width ?? root.clientWidth),
    height: Math.min(root.clientHeight, window.visualViewport?.height ?? root.clientHeight),
  };
}

function keepOnScreen(bounds: Bounds): Bounds {
  const screen = viewport();
  const width = Math.max(1, Math.min(bounds.width, screen.width - edge * 2));
  const height = Math.max(1, Math.min(bounds.height, screen.height - edge * 2));
  return {
    width,
    height,
    left: clamp(bounds.left, edge, screen.width - width - edge),
    top: clamp(bounds.top, edge, screen.height - height - edge),
  };
}

function resize(start: Bounds, corner: Corner, dx: number, dy: number): Bounds {
  const fromLeft = corner.endsWith("Left");
  const fromTop = corner.startsWith("top");
  const right = start.left + start.width;
  const bottom = start.top + start.height;
  const screen = viewport();
  const availableWidth = fromLeft ? right - edge : screen.width - start.left - edge;
  const availableHeight = fromTop ? bottom - edge : screen.height - start.top - edge;
  const width = clamp(start.width + (fromLeft ? -dx : dx), Math.min(minWidth, availableWidth), availableWidth);
  const height = clamp(start.height + (fromTop ? -dy : dy), Math.min(minHeight, availableHeight), availableHeight);
  return {
    left: fromLeft ? right - width : start.left,
    top: fromTop ? bottom - height : start.top,
    width,
    height,
  };
}

export function useAssistantPanel() {
  const dialog = useRef<HTMLDialogElement>(null);
  const drag = useRef<Drag | null>(null);
  const [bounds, setBounds] = useState<Bounds>();

  useEffect(() => {
    const fit = () => setBounds((current) => current && keepOnScreen(current));
    window.addEventListener("resize", fit);
    window.visualViewport?.addEventListener("resize", fit);
    return () => {
      window.removeEventListener("resize", fit);
      window.visualViewport?.removeEventListener("resize", fit);
    };
  }, []);

  function start(event: PointerEvent<HTMLButtonElement>) {
    const rect = dialog.current?.getBoundingClientRect();
    if (!rect || drag.current || event.button !== 0) return;
    event.preventDefault();
    drag.current = {
      id: event.pointerId,
      x: event.clientX,
      y: event.clientY,
      bounds: keepOnScreen(rect),
    };
    event.currentTarget.setPointerCapture(event.pointerId);
  }

  function move(event: PointerEvent<HTMLButtonElement>, corner: Corner) {
    const state = drag.current;
    if (state?.id !== event.pointerId) return;
    setBounds(resize(state.bounds, corner, event.clientX - state.x, event.clientY - state.y));
  }

  function finish(event: PointerEvent<HTMLButtonElement>) {
    if (drag.current?.id === event.pointerId) drag.current = null;
  }

  function key(event: KeyboardEvent<HTMLButtonElement>, corner: Corner) {
    const rect = dialog.current?.getBoundingClientRect();
    if (!rect) return;
    const distance = event.shiftKey ? 32 : 12;
    const point = {
      ArrowLeft: [-distance, 0],
      ArrowRight: [distance, 0],
      ArrowUp: [0, -distance],
      ArrowDown: [0, distance],
    }[event.key];
    if (!point) return;
    event.preventDefault();
    setBounds(resize(keepOnScreen(rect), corner, point[0], point[1]));
  }

  return { dialog, bounds, start, move, finish, key };
}
