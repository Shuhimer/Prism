import type { CanvasRect, Widget } from './types';

export const MIN_W = 180;
export const MIN_H = 100;
export const SNAP = 10;

export function widgetRect(widget: Widget, index: number): CanvasRect {
  const legacy = { x: 24, y: 24 + index * 430, w: widget.wide ? 1280 : 640, h: 410, z: index + 1 };
  const value = widget.layout;
  if (!value) return legacy;
  return { x: Number.isFinite(value.x) ? value.x : legacy.x, y: Number.isFinite(value.y) ? value.y : legacy.y,
    w: Number.isFinite(value.w) ? Math.max(MIN_W, value.w) : legacy.w, h: Number.isFinite(value.h) ? Math.max(MIN_H, value.h) : legacy.h,
    z: Number.isFinite(value.z) ? value.z : legacy.z };
}

export function snapRect(candidate: CanvasRect, others: CanvasRect[], mode: 'move' | 'resize', threshold = SNAP): CanvasRect {
  const result = { ...candidate };
  const nearest = (value: number, targets: number[]) => targets.reduce((best, target) => Math.abs(target - value) < Math.abs(best - value) ? target : best, Infinity);
  if (mode === 'move') {
    const xTargets = others.flatMap(item => [item.x, item.x + item.w, item.x + item.w + 16, item.x - candidate.w - 16]);
    const yTargets = others.flatMap(item => [item.y, item.y + item.h, item.y + item.h + 16, item.y - candidate.h - 16]);
    const x = nearest(candidate.x, xTargets), y = nearest(candidate.y, yTargets);
    if (Math.abs(x - candidate.x) <= threshold) result.x = x;
    if (Math.abs(y - candidate.y) <= threshold) result.y = y;
  } else {
    const xTargets = others.flatMap(item => [item.x, item.x + item.w, item.x - 16, item.x + item.w + 16]);
    const yTargets = others.flatMap(item => [item.y, item.y + item.h, item.y - 16, item.y + item.h + 16]);
    const x = nearest(candidate.x + candidate.w, xTargets), y = nearest(candidate.y + candidate.h, yTargets);
    if (Math.abs(x - candidate.x - candidate.w) <= threshold) result.w = Math.max(MIN_W, x - candidate.x);
    if (Math.abs(y - candidate.y - candidate.h) <= threshold) result.h = Math.max(MIN_H, y - candidate.y);
  }
  return result;
}
