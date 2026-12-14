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

export type CanvasAlignment = 'left'|'right'|'top'|'bottom'|'width'|'height';

/** Align a widget edge or copy one dimension from another placed widget. */
export function alignRect(value:CanvasRect, reference:CanvasRect, alignment:CanvasAlignment):CanvasRect {
  const result={...value};
  if(alignment==='left')result.x=reference.x;
  else if(alignment==='right')result.x=reference.x+reference.w-result.w;
  else if(alignment==='top')result.y=reference.y;
  else if(alignment==='bottom')result.y=reference.y+reference.h-result.h;
  else if(alignment==='width')result.w=reference.w;
  else result.h=reference.h;
  return boundedRect(result);
}

/** Exchange only the canvas positions; each widget retains its size and layer. */
export function swapRectPositions(first:CanvasRect,second:CanvasRect):[CanvasRect,CanvasRect] {
  return [{...first,x:second.x,y:second.y},{...second,x:first.x,y:first.y}];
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

/** Shared by manual placement and the report grid; keep an author's previous size. */
export function placementSize(widget: Widget) {
  const width = widget.kind === 'background' ? 1320 : widget.kind === 'table' ? 760 : widget.wide ? 1200 : widget.kind === 'image' ? 440 : 640;
  const height = widget.kind === 'background' ? 900 : widget.kind === 'table' ? 430 : 410;
  return { w: widget.layout?.w ?? width, h: widget.layout?.h ?? height };
}

export type GridPlacement = {id: string; before?: CanvasRect; after: CanvasRect};

/** Lay out matching drafts in creation order and keep existing canvas objects stationary. */
export function planShelfGrid(widgets: Widget[], ids: ReadonlySet<string>): GridPlacement[] {
  const drafts = widgets.filter(widget => widget.placed === false && widget.kind !== 'background' && ids.has(widget.id));
  if (drafts.length < 2) return [];
  return planWidgetGrid(widgets, drafts);
}

/** Place a group of new widgets in a free band, preserving existing canvas objects. */
export function planWidgetGrid(widgets: Widget[], drafts: Widget[],
  size = (widget:Widget) => ({...placementSize(widget), ...(widget.kind === 'table' && !widget.layout ? {w:1296} : {})}),
): GridPlacement[] {
  if (!drafts.length) return [];
  const gap = 16, reportWidth = 1296;
  const existing = widgets.flatMap((widget, i) => widget.placed !== false && widget.kind !== 'background' ? [widgetRect(widget, i)] : []);
  let x = 0, y = 0, rowHeight = 0, columns = 0;
  let z = Math.max(0, ...existing.map(rect => rect.z));
  const plan = drafts.map(widget => {
    const {w, h} = size(widget);
    if (columns === 2 || (columns && x + w > reportWidth)) {
      x = 0; y += rowHeight + gap; rowHeight = 0; columns = 0;
    }
    const after = {x, y, w, h, z: Math.min(++z, 10000)};
    x += w + gap;
    rowHeight = Math.max(rowHeight, h);
    columns++;
    return {id: widget.id, before: widget.layout, after};
  });
  const maxX = Math.max(...plan.map(item => item.after.x));
  const maxY = plan[plan.length - 1].after.y;
  const limit = 1000000;
  const origin = nextPlacement(widgets);
  const originX = Math.min(origin.x, limit - maxX);
  const height = y + rowHeight;
  const above = existing.length ? Math.min(...existing.map(rect => rect.y)) - height - gap : 24;
  const width = Math.max(...plan.map(item => item.after.x + item.after.w));
  // Near the edge of the canvas, look for a whole free band before giving up.
  const overlapsColumn = existing.filter(rect => rect.x < originX + width + gap && rect.x + rect.w + gap > originX);
  const bands = [origin.y, above, 24, -limit, ...overlapsColumn.map(rect => rect.y + rect.h + gap)];
  const originY = bands.find(top => top >= -limit && top + maxY <= limit &&
    overlapsColumn.every(rect => top >= rect.y + rect.h + gap || top + height + gap <= rect.y));
  if (originX < -limit || originY === undefined) return [];
  return plan.map(item => ({...item, after: {...item.after, x: originX + item.after.x, y: originY + item.after.y}}));
}

export function placementUnchanged(widgets: Widget[], changes: GridPlacement[]) {
  const current = new Map(widgets.map(widget => [widget.id, widget]));
  return changes.every(({id, after}) => {
    const widget = current.get(id), layout = widget?.layout;
    return widget?.placed === true && layout && layout.x === after.x && layout.y === after.y &&
      layout.w === after.w && layout.h === after.h && layout.z === after.z;
  });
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
