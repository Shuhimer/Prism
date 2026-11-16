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

/** Include negative coordinates and padding, excluding shelf objects. */
export function canvasBounds(widgets: Widget[], padding = 24) {
  const rectangles = widgets.flatMap((widget, index) => widget.placed === false ? [] : [widgetRect(widget, index)]);
  if (!rectangles.length) return { x: 0, y: 0, w: 800, h: 500 };
  const x = Math.min(...rectangles.map(rect => rect.x)) - padding;
  const y = Math.min(...rectangles.map(rect => rect.y)) - padding;
  return { x, y, w: Math.max(1, Math.max(...rectangles.map(rect => rect.x + rect.w)) - x + padding), h: Math.max(1, Math.max(...rectangles.map(rect => rect.y + rect.h)) - y + padding) };
}

export function fitCanvas(bounds: { x: number; y: number; w: number; h: number }, width: number, height: number) {
  const zoom = Math.min(1, Math.max(1, width) / bounds.w, Math.max(1, height) / bounds.h);
  return { zoom, pan: { x: (width - bounds.w * zoom) / 2 - bounds.x * zoom, y: (height - bounds.h * zoom) / 2 - bounds.y * zoom } };
}

/** Place below existing content without overlapping it; background is decorative. */
export function nextPlacement(widgets: Widget[]) {
  const rectangles = widgets.flatMap((widget, index) => widget.placed === false || widget.kind === 'background' ? [] : [widgetRect(widget, index)]);
  return rectangles.length ? { x: Math.min(...rectangles.map(rect => rect.x)), y: Math.max(...rectangles.map(rect => rect.y + rect.h)) + 16 } : { x: 24, y: 24 };
}

/** Report default: width determines scale; height scrolls without shrinking text. */
export function fitCanvasWidth(bounds: {x:number;y:number;w:number;h:number}, width:number) {
  const zoom=Math.max(1,width)/Math.max(1,bounds.w);
  return {zoom,pan:{x:-bounds.x*zoom,y:-bounds.y*zoom}};
}

/** Fit the measured stage; editor and presentation toolbars use different heights. */
export function fitCanvasViewport(bounds:{x:number;y:number;w:number;h:number}, viewport:{clientWidth:number;clientHeight:number}, mode:'width'|'all') {
  return mode==='width'?fitCanvasWidth(bounds,viewport.clientWidth):fitCanvas(bounds,viewport.clientWidth,viewport.clientHeight);
}

/** Visual reading order; leaves the saved layout and its layer order intact. */
export function readingOrder(widgets:Widget[]):Widget[]{
  return widgets.map((widget,index)=>({widget,index,rect:widgetRect(widget,index)}))
    .filter(({widget})=>widget.placed!==false&&widget.kind!=='background')
    .sort((a,b)=>a.rect.y-b.rect.y||a.rect.x-b.rect.x||a.rect.z-b.rect.z||a.index-b.index)
    .map(({widget})=>widget);
}

/** All canvas mutations must remain within the server's persisted layout contract. */
export function boundedRect(value:CanvasRect):CanvasRect {
  const clamp=(value:number,min:number,max:number,fallback:number)=>Number.isFinite(value)?Math.min(max,Math.max(min,value)):fallback;
  return {x:clamp(value.x,-1000000,1000000,0),y:clamp(value.y,-1000000,1000000,0),
    w:clamp(value.w,MIN_W,20000,MIN_W),h:clamp(value.h,MIN_H,20000,MIN_H),z:clamp(value.z,-10000,10000,0)};
}

/** Renumber visible layers to avoid overflowing z after repeated front/back actions. */
export function changeLayer(widgets:Widget[],id:string,direction:number):Widget[] {
  const ordered=widgets.map((widget,index)=>({widget,rect:widgetRect(widget,index),index})).filter(entry=>entry.widget.placed!==false)
    .sort((a,b)=>a.rect.z-b.rect.z||a.index-b.index);
  const target=ordered.find(entry=>entry.widget.id===id);
  if(!target)return widgets;
  const others=ordered.filter(entry=>entry!==target);
  const result=direction>0?[...others,target]:[target,...others];
  const layouts=new Map(result.map((entry,index)=>[entry.widget.id,{...entry.rect,z:index+1}]));
  return widgets.map(widget=>layouts.has(widget.id)?{...widget,layout:layouts.get(widget.id)!}:widget);
}
