import {frameTask} from './lib/async/frameTask';
import {useChartActivation} from './features/charts/useChartActivation';
import {canAddWidget} from './features/dashboards/widgetPolicy';
import {useContextMenu,type ContextAction} from './features/context-menu/ContextMenu';
import { t } from './i18n';
import { memo, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type PointerEvent, type ReactNode, type RefObject, type CSSProperties } from 'react';
import { Archive, ArrowDown, ArrowUp, Grip, Maximize, MoveHorizontal, Minus, Plus } from 'lucide-react';
import { alignRect,boundedRect,changeLayer,canvasBounds, fitCanvas, fitCanvasViewport, snapRect, swapRectPositions, widgetRect, type CanvasAlignment } from './canvasLayout';
import {uuid, widgetTitleVisible} from './types';
import type { Board, CanvasRect, Widget } from './types';

type CanvasViewport = {fitMode:'width'|'all'|'manual';pan:{x:number;y:number};zoom:number};
type CanvasViewports = {editor:CanvasViewport;report:CanvasViewport};
const initialViewport:CanvasViewport = {fitMode:'width',pan:{x:40,y:35},zoom:1};
export const initialCanvasViewports:CanvasViewports = {editor:initialViewport,report:initialViewport};
type Gesture = { moved:boolean;pointerId:number;viewport:CanvasViewport; mode: 'pan' | 'move' | 'resize'; id?: string; startX: number; startY: number; rect?: CanvasRect };

function GeometryEditor({ value, onApply, onClose, showTitle, onTitle, receiveLinkedFilters, onReceiveLinkedFilters, references, onAlign, onSwap }: { receiveLinkedFilters?: boolean; onReceiveLinkedFilters?: (value:boolean)=>void; showTitle: boolean; onTitle: (value:boolean)=>void; value: CanvasRect; onApply: (rect: CanvasRect) => void; onClose: () => void; references:{id:string;title:string}[]; onAlign:(id:string,alignment:CanvasAlignment)=>void; onSwap:(id:string)=>void }) {
  const [fields, setFields] = useState(value);
  const [referenceId,setReferenceId]=useState('');
  useEffect(() => setFields(value), [value.x, value.y, value.w, value.h, value.z]);
  useEffect(()=>{if(!references.some(item=>item.id===referenceId))setReferenceId(references[0]?.id||'');},[references,referenceId]);
  return <form className="canvas-geometry" data-export-ignore="true" aria-label={t("선택 위젯 위치와 크기")} onSubmit={event => { event.preventDefault(); onApply(fields); }}>
    <strong>{t("선택 위젯")}</strong><label className="widget-title-toggle"><input type="checkbox" checked={showTitle} onChange={event=>onTitle(event.target.checked)}/>{t("위젯 제목 표시")}</label>{onReceiveLinkedFilters && <label className="widget-title-toggle"><input type="checkbox" checked={receiveLinkedFilters !== false} onChange={event=>onReceiveLinkedFilters(event.target.checked)}/>{t("Receive dashboard filters")}</label>}{(['x', 'y', 'w', 'h'] as const).map(key => <label key={key}>{({ x: t("X 위치"), y: t("Y 위치"), w: t("너비"), h: t("높이") })[key]}<input aria-label={({ x: t("X 위치"), y: t("Y 위치"), w: t("너비"), h: t("높이") })[key]} type="number" required step="1" min={key === 'w' ? 180 : key === 'h' ? 100 : -1000000} max={key === 'w' || key === 'h' ? 20000 : 1000000} value={Number.isFinite(fields[key]) ? fields[key] : ''} onChange={event => setFields(previous => ({ ...previous, [key]: event.target.valueAsNumber }))} /></label>)}
    {references.length>0&&<details className="canvas-align-tools"><summary>{t("Align with another widget")}</summary><label><span>{t("Reference widget")}</span><select aria-label={t("Reference widget")} value={referenceId} onChange={event=>setReferenceId(event.target.value)}>{references.map(item=><option key={item.id} value={item.id}>{item.title}</option>)}</select></label><div className="canvas-align-actions">{([['left',t('Align left')],['right',t('Align right')],['top',t('Align top')],['bottom',t('Align bottom')],['width',t('Match width')],['height',t('Match height')]] as const).map(([alignment,label])=><button key={alignment} type="button" className="button" disabled={!referenceId} onClick={()=>onAlign(referenceId,alignment)}>{label}</button>)}<button type="button" className="button" disabled={!referenceId} onClick={()=>onSwap(referenceId)}>{t('Swap positions')}</button></div></details>}
    <span className="canvas-nudge-hint">{t("Dashboard placement: Drag widgets to move and resize them. Use arrow keys for 10 px nudges; hold Shift for 1 px.")}</span>
    <span>px</span><button className="button primary" type="submit">{t("적용")}</button><button className="button" type="button" onClick={onClose}>{t("선택 해제")}</button>
  </form>;
}

// Geometry gestures update wrappers; unchanged charts/tables keep their React tree.
const WidgetContent=memo(function WidgetContent({widget,renderWidget}:{widget:Widget;renderWidget:(widget:Widget)=>ReactNode}) {
  const node=useRef<HTMLDivElement>(null);
  const content=["text","markdown","image","background"].includes(widget.kind || "");
  // Defer the data request as well as chart paint. Once opened, preserve the
  // widget's filters and live state when panning away. Export wakes this wrapper
  // through the same event as a deferred chart, including scheduled reports.
  const active=useChartActivation(node,!content);
  return <div ref={node} className="canvas-item-content" data-chart-deferred={active?undefined:'true'} aria-busy={!active}>{widget.showTitle === true && content && <h3 className="content-widget-title">{typeof widget.config?.title === "string" ? widget.config.title : widget.kind}</h3>}{active?renderWidget(widget):<div className="loading" role="status">{t('Loading…')}</div>}</div>;
});

export function CanvasBoard({ filterHint, board, update, editable, renderWidget, onPlace, onUnplace, focusRequest, onFocusConsumed, onEdit, widgetActions, savedViewports, presenting = false }: { filterHint?:ReactNode; widgetActions?:(widget:Widget)=>ContextAction[];onEdit?:(widget:Widget)=>void; presenting?: boolean; board: Board; update: (board: Board) => void; editable: boolean; renderWidget: (widget: Widget) => ReactNode; onPlace: (id: string, x?: number, y?: number) => void; onUnplace: (id: string) => void; focusRequest?: { id: string; nonce: number } | null; onFocusConsumed:()=>void; savedViewports:RefObject<CanvasViewports> }) {
  const contextMenu=useContextMenu();
  const stage = useRef<HTMLDivElement>(null);
  const gesture = useRef<Gesture | null>(null);
  const [viewports,setViewports]=useState(()=>savedViewports.current);
  const scope=presenting?'report':'editor';
  const viewport=viewports[scope];
  const setViewport=useCallback((apply:(current:CanvasViewport)=>CanvasViewport)=>{
    setViewports(current=>{
      const next=apply(current[scope]);
      return next===current[scope] ? current : {...current,[scope]:next};
    });
  },[scope]);
  useLayoutEffect(()=>{savedViewports.current=viewports;},[savedViewports,viewports]);
  const {pan,zoom,fitMode} = viewport;
  const setFitMode = (mode:CanvasViewport['fitMode']) => setViewport(current => current.fitMode===mode ? current : {...current,fitMode:mode});
  const latestDraft=useRef<{id:string;rect:CanvasRect}|null>(null);
  const moveCallback=useRef<(point:{clientX:number;clientY:number})=>void>(()=>{});
  const moveTask=useMemo(()=>frameTask<{clientX:number;clientY:number}>(point=>moveCallback.current(point)),[]);
  useEffect(()=>()=>moveTask.cancel(),[moveTask]);
  const [draft, setDraft] = useState<{ id: string; rect: CanvasRect } | null>(null);
  const [guides, setGuides] = useState<{ x?: number; y?: number }>({});
  const [selected, setSelected] = useState<string | null>(null);
  useLayoutEffect(() => {
    if (!focusRequest || presenting) return;
    const widget = board.widgets.find(item => item.id === focusRequest.id && item.placed !== false);
    const node = stage.current;
    if (widget && node) {
      const rectangle = widgetRect(widget, board.widgets.indexOf(widget));
      const {clientWidth,clientHeight} = node;
      setViewport(current => ({
        ...current,fitMode:'manual',
        pan:{x:clientWidth/2-(rectangle.x+rectangle.w/2)*current.zoom,y:clientHeight/2-(rectangle.y+rectangle.h/2)*current.zoom},
      }));
      setSelected(widget.id);
    }
    onFocusConsumed();
  }, [focusRequest,presenting,setViewport,onFocusConsumed,board.widgets]);
  const bounds = useMemo(()=>canvasBounds(board.widgets),[board.widgets]);
  const widgetIndexes=useMemo(()=>new Map(board.widgets.map((widget,index)=>[widget.id,index])),[board.widgets]);
  function fit(mode:'width'|'all') {
    setFitMode(mode);
    setSelected(null);
  }
  useLayoutEffect(() => {
    const node=stage.current;
    if (!node || fitMode==='manual') return;
    const adjust=()=>{
      if (!node.clientWidth || !node.clientHeight || node.closest('.exporting') || window.matchMedia('print').matches) return;
      const view=fitCanvasViewport(bounds,node,fitMode);
      setViewport(current => {
        if (current.fitMode!==fitMode || (current.zoom===view.zoom && current.pan.x===view.pan.x && current.pan.y===view.pan.y)) return current;
        return {...current,...view};
      });
    };
    adjust();
    const resize=frameTask(adjust);
    const observer=new ResizeObserver(() => resize.request());
    observer.observe(node);
    return () => {observer.disconnect();resize.cancel();};
  }, [presenting,fitMode,bounds,setViewport]);
  const rect = (widget: Widget, index: number) => draft?.id === widget.id ? draft.rect : widgetRect(widget, index);
  const visible = useMemo(()=>board.widgets.filter(item => item.placed !== false),[board.widgets]);
  const ordered = useMemo(()=>visible.map(widget => ({ widget, rect: rect(widget, widgetIndexes.get(widget.id)??-1) })).sort((a,b)=>a.rect.z-b.rect.z),[visible,widgetIndexes,draft]);
  function commit(id: string, value: CanvasRect) { setFitMode('manual');update({ ...board, widgets: board.widgets.map(item => item.id === id ? { ...item, layout: boundedRect(value), placed: true } : item) }); }
  function begin(event: PointerEvent, mode: Gesture['mode'], widget?: Widget) {
    if (presenting && fitMode==='width' && mode==='pan') return;
    if (event.button !== 0 || (mode !== 'pan' && !editable)) return;
    event.preventDefault(); event.stopPropagation();
    stage.current?.setPointerCapture(event.pointerId);
    const index = widget ? board.widgets.findIndex(item => item.id === widget.id) : -1;
    moveTask.cancel();latestDraft.current=null;
    gesture.current = { moved:false,pointerId:event.pointerId,viewport, mode, id: widget?.id, startX: event.clientX, startY: event.clientY, rect: widget ? widgetRect(widget, index) : undefined };
  }
  function move(event: PointerEvent) {
    const active=gesture.current;if(!active||event.pointerId!==active.pointerId)return;
    if(event.clientX!==active.startX||event.clientY!==active.startY)active.moved=true;
    moveTask.request({clientX:event.clientX,clientY:event.clientY});
  }
  moveCallback.current=applyMove;
  function applyMove(event:{clientX:number;clientY:number}) {
    const active=gesture.current;if(!active||!active.moved)return;
    const dx = event.clientX - active.startX, dy = event.clientY - active.startY;
    if (active.mode === 'pan') {
      setViewport(current => ({...current,fitMode:'manual',pan:{x:active.viewport.pan.x+dx,y:active.viewport.pan.y+dy}}));
      return;
    }
    if (!active.rect || !active.id) return;
    if(dx||dy)setFitMode('manual');
    const raw = active.mode === 'move' ? { ...active.rect, x: active.rect.x + dx / zoom, y: active.rect.y + dy / zoom } :
      { ...active.rect, w: Math.max(180, active.rect.w + dx / zoom), h: Math.max(100, active.rect.h + dy / zoom) };
    const others = visible.filter(item => item.id !== active.id && item.kind !== 'background').map(item => widgetRect(item,widgetIndexes.get(item.id)??-1));
    const snapped = boundedRect(snapRect(raw, others, active.mode, 10 / zoom));
    setGuides(active.mode === 'move' ? { x: snapped.x !== raw.x ? snapped.x : undefined, y: snapped.y !== raw.y ? snapped.y : undefined } :
      { x: snapped.w !== raw.w ? snapped.x + snapped.w : undefined, y: snapped.h !== raw.h ? snapped.y + snapped.h : undefined });
    latestDraft.current={id:active.id,rect:snapped};
    setDraft(latestDraft.current);
  }
  function end(event: PointerEvent) {
    const active=gesture.current;if(!active||event.pointerId!==active.pointerId)return;
    if(active.moved){moveTask.request({clientX:event.clientX,clientY:event.clientY});moveTask.flush();}
    else moveTask.cancel();
    const final=latestDraft.current;
    if(active.id&&final?.id===active.id)commit(final.id,final.rect);
    if(active.id)setSelected(active.id);
    gesture.current=null;latestDraft.current=null;setDraft(null);setGuides({});
    if(stage.current?.hasPointerCapture(event.pointerId))stage.current.releasePointerCapture(event.pointerId);
  }
  function cancelGesture(event?:PointerEvent) {
    const active=gesture.current;if(!active||event&&event.pointerId!==active.pointerId)return;
    moveTask.cancel();gesture.current=null;latestDraft.current=null;
    setDraft(null);setGuides({});setViewport(() => active.viewport);
    if(stage.current?.hasPointerCapture(active.pointerId))stage.current.releasePointerCapture(active.pointerId);
  }
  useEffect(()=>{
    const escape=(event:KeyboardEvent)=>{if(event.key==='Escape'&&gesture.current){event.preventDefault();event.stopPropagation();cancelGesture();}};
    window.addEventListener('keydown',escape,true);
    return()=>window.removeEventListener('keydown',escape,true);
  },[setViewport,moveTask]);
  useLayoutEffect(()=>{
    moveTask.cancel();latestDraft.current=null;gesture.current=null;setDraft(null);setGuides({});
  },[presenting,moveTask]);
  function layer(id:string,direction:number) { update({...board,widgets:changeLayer(board.widgets,id,direction)}); }
  const scale = (value: number) => {
    const minimum = stage.current ? Math.min(0.25, fitCanvas(bounds, stage.current.clientWidth, stage.current.clientHeight).zoom) : 0.25;
    setViewport(current => ({...current,fitMode:'manual',zoom:Math.max(minimum,Math.min(2,value))}));
  };
  useEffect(()=>{
    const node=stage.current;if(!node)return;
    const wheel=(event:WheelEvent)=>{
      if(!event.ctrlKey||!event.deltaY)return;
      event.preventDefault();
      const minimum=Math.min(.25,fitCanvas(bounds,node.clientWidth,node.clientHeight).zoom);
      setViewport(current => ({...current,fitMode:'manual',zoom:Math.max(minimum,Math.min(2,current.zoom*(event.deltaY<0?1.1:.9)))}));
    };
    node.addEventListener('wheel',wheel,{passive:false});
    return()=>node.removeEventListener('wheel',wheel);
  },[bounds,setViewport]);
  const selectedWidget = board.widgets.find(widget => widget.id === selected && widget.placed !== false);
  const fitAllLabel = presenting ? t('Fit to one screen') : t('전체 위젯 맞춤');
  const printScale = Math.min(1, 720 / bounds.w);
  const printStyle = { '--print-height': `${bounds.h * printScale}px`, '--print-transform': `translate(${-bounds.x * printScale}px, ${-bounds.y * printScale}px) scale(${printScale})` } as CSSProperties;
  return <div className={`canvas-shell ${presenting ? 'canvas-presenting' : ''} ${presenting && fitMode==='width'?'canvas-width-fit':''}`} style={printStyle}>
    <div className="canvas-controls" data-export-ignore="true">
      <div className="canvas-guidance">{filterHint}<span className="canvas-instructions">{presenting ? (fitMode==='width'?t("Fit to width · scroll vertically"):zoom < 0.65 ? t("전체 맞춤 · 글씨가 작으면 확대 후 빈 공간을 드래그하세요") : t("보고 보기 · 항목을 선택해 연동 조회")) : t("캔버스 · 빈 공간을 드래그해 이동")}</span></div>
      <div className="canvas-zoom-controls">
        <button className="icon-button" onClick={() => scale(zoom / 1.2)} aria-label={t("축소")} title={t("축소")}><Minus size={15}/></button>
        <span>{Math.round(zoom * 100)}%</span>
        <button className="icon-button" onClick={() => scale(zoom * 1.2)} aria-label={t("확대")} title={t("확대")}><Plus size={15}/></button>
        <div className="canvas-fit-options" role="group" aria-label={t('Canvas fit')}>
          <button className="icon-button" aria-pressed={fitMode==='width'} onClick={()=>fit('width')}><MoveHorizontal size={16} aria-hidden="true"/>{t('Fit to width')}</button>
          <button className="icon-button" aria-pressed={fitMode==='all'} onClick={()=>fit('all')} aria-label={fitAllLabel} title={fitAllLabel}><Maximize size={15} aria-hidden="true"/>{presenting&&fitAllLabel}</button>
        </div>
        <select className="canvas-fit-select" aria-label={t('Canvas fit')} value={fitMode} onChange={event=>{
          const mode=event.currentTarget.value;
          if(mode==='width'||mode==='all')fit(mode);
          else setFitMode('manual');
        }}>
          <option value="width">{t('Fit to width')}</option>
          <option value="all">{fitAllLabel}</option>
          <option value="manual">{t('Manual zoom')}</option>
        </select>
      </div>
    </div>
    {editable && selectedWidget && <GeometryEditor receiveLinkedFilters={selectedWidget.receiveLinkedFilters} onReceiveLinkedFilters={(selectedWidget.kind === undefined || selectedWidget.kind === 'chart' || selectedWidget.kind === 'table') ? receiveLinkedFilters=>update({...board,widgets:board.widgets.map(widget=>widget.id===selectedWidget.id?{...widget,receiveLinkedFilters}:widget)}) : undefined} showTitle={widgetTitleVisible(selectedWidget)} onTitle={showTitle=>update({...board,widgets:board.widgets.map(widget=>widget.id===selectedWidget.id?{...widget,showTitle}:widget)})} value={widgetRect(selectedWidget, board.widgets.indexOf(selectedWidget))} references={visible.filter(item=>item.id!==selectedWidget.id&&item.kind!=='background').map((item)=>({id:item.id,title:item.config?.title||item.kind||t('위젯')}))} onAlign={(referenceId,alignment)=>{const reference=board.widgets.find(item=>item.id===referenceId&&item.placed!==false);if(reference)commit(selectedWidget.id,alignRect(widgetRect(selectedWidget,widgetIndexes.get(selectedWidget.id)??-1),widgetRect(reference,widgetIndexes.get(reference.id)??-1),alignment));}} onSwap={referenceId=>{const reference=board.widgets.find(item=>item.id===referenceId&&item.placed!==false);if(!reference||reference.id===selectedWidget.id)return;const [selectedRect,referenceRect]=swapRectPositions(widgetRect(selectedWidget,widgetIndexes.get(selectedWidget.id)??-1),widgetRect(reference,widgetIndexes.get(reference.id)??-1));const node=stage.current;if(node){const {clientWidth,clientHeight}=node;setViewport(current=>({...current,fitMode:'manual',pan:{x:clientWidth/2-(selectedRect.x+selectedRect.w/2)*current.zoom,y:clientHeight/2-(selectedRect.y+selectedRect.h/2)*current.zoom}}));}update({...board,widgets:board.widgets.map(item=>item.id===selectedWidget.id?{...item,placed:true,layout:selectedRect}:item.id===reference.id?{...item,placed:true,layout:referenceRect}:item)});}} onApply={value => { if ([value.x, value.y, value.w, value.h].every(Number.isFinite) && Math.abs(value.x) <= 1000000 && Math.abs(value.y) <= 1000000 && value.w >= 180 && value.w <= 20000 && value.h >= 100 && value.h <= 20000) commit(selectedWidget.id, value); }} onClose={() => setSelected(null)} />}
    <div onContextMenu={event=>contextMenu(event,[{label:t("가로폭 맞춤"),run:()=>fit('width')},{label:fitAllLabel,run:()=>fit('all')},{label:t("확대"),separator:true,run:()=>scale(zoom*1.2)},{label:t("축소"),run:()=>scale(zoom/1.2)},{label:t("Reset zoom"),run:()=>scale(1)}])} ref={stage} className="canvas-stage" aria-label={t("대시보드 캔버스 · 빈 공간 드래그로 이동")} style={{ ...(presenting&&fitMode==='width'?{height:Math.max(350,bounds.h*zoom)}:{}), backgroundSize: `${24 * zoom}px ${24 * zoom}px`, backgroundPosition: `${pan.x}px ${pan.y}px` }} onDragOver={event => { if (editable && [...event.dataTransfer.types].includes('application/x-prism-widget')) event.preventDefault(); }} onDrop={event => { const id = event.dataTransfer.getData('application/x-prism-widget'); if (!editable || !id || !board.widgets.some(item => item.id === id)) return; event.preventDefault(); const bounds = stage.current!.getBoundingClientRect(); onPlace(id, (event.clientX - bounds.left - pan.x) / zoom, (event.clientY - bounds.top - pan.y) / zoom); }} onPointerDown={event => begin(event, 'pan')} onPointerMove={move} onPointerUp={end} onPointerCancel={cancelGesture} onLostPointerCapture={cancelGesture} tabIndex={0} onKeyDown={event => { if (!['ArrowUp','ArrowDown','ArrowLeft','ArrowRight'].includes(event.key)) return; if(presenting&&fitMode==='width')return; if (presenting && event.target === event.currentTarget) { event.preventDefault(); const dx=event.key==='ArrowRight'?-40:event.key==='ArrowLeft'?40:0,dy=event.key==='ArrowDown'?-40:event.key==='ArrowUp'?40:0; setViewport(current=>({...current,fitMode:'manual',pan:{x:current.pan.x+dx,y:current.pan.y+dy}})); return; } if (!editable || !selected || event.target !== event.currentTarget) return; const item = board.widgets.find(w => w.id === selected); if (!item) return; event.preventDefault(); const current = widgetRect(item,widgetIndexes.get(item.id)??-1); commit(selected, { ...current, x: current.x + (event.key === 'ArrowRight' ? 10 : event.key === 'ArrowLeft' ? -10 : 0), y: current.y + (event.key === 'ArrowDown' ? 10 : event.key === 'ArrowUp' ? -10 : 0) }); }}>
      <div className="canvas-world" style={{ transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})` }}>
        {guides.x !== undefined && <div className="canvas-guide vertical" style={{ left: guides.x }} />}{guides.y !== undefined && <div className="canvas-guide horizontal" style={{ top: guides.y }} />}
        {/* Pointer focus must not open geometry before chart pointerup. Keyboard focus still selects the widget. */}
        {ordered.map(({ widget, rect: item }) => <div className={`canvas-item ${editable && (selected === widget.id||draft?.id===widget.id) ? 'selected' : ''} ${widget.kind === 'background' ? 'canvas-background' : ''}`} key={widget.id} tabIndex={0} aria-label={widget.config?.title||widget.kind||t('위젯')} onFocus={event=>{if(editable&&event.target===event.currentTarget&&event.currentTarget.matches(':focus-visible'))setSelected(widget.id);}} onKeyDown={event=>{
            if(!editable||event.target!==event.currentTarget||!['ArrowUp','ArrowDown','ArrowLeft','ArrowRight'].includes(event.key))return;
            event.preventDefault();event.stopPropagation();const step=event.shiftKey?1:10;
            commit(widget.id,{...item,x:item.x+(event.key==='ArrowRight'?step:event.key==='ArrowLeft'?-step:0),y:item.y+(event.key==='ArrowDown'?step:event.key==='ArrowUp'?-step:0)});
          }} onContextMenu={event=>contextMenu(event,[...(widgetActions?.(widget)||[]),{label:t("Duplicate widget"),disabled:!editable||!canAddWidget(board.widgets),hint:!canAddWidget(board.widgets)?t("A dashboard supports up to 100 widgets."):undefined,run:()=>{if(!canAddWidget(board.widgets))return;const duplicate={...structuredClone(widget),id:uuid(),layout:boundedRect({...item,x:item.x+24,y:item.y+24,z:Math.max(...ordered.map(entry=>entry.rect.z))+1})};update({...board,widgets:changeLayer([...board.widgets,duplicate],duplicate.id,1)});setSelected(duplicate.id);}},{label:t("위젯 편집"),disabled:!editable||widget.kind==='analysis',run:()=>onEdit?.(widget)},{label:t("선택 위젯 위치와 크기"),disabled:!editable,run:()=>setSelected(widget.id)},{label:t("Bring to front"),separator:true,disabled:!editable,run:()=>layer(widget.id,1)},{label:t("Send to back"),disabled:!editable,run:()=>layer(widget.id,-1)},{label:t("미배치 위젯로 이동"),disabled:!editable,run:()=>onUnplace(widget.id)},{label:t("위젯 삭제"),separator:true,danger:true,disabled:!editable,run:()=>update({...board,widgets:board.widgets.filter(w=>w.id!==widget.id)})}])} style={{ left: item.x, top: item.y, width: item.w, height: item.h, zIndex: item.z }} onPointerDown={event => event.stopPropagation()} onClick={event => { if (editable && !(event.target as HTMLElement).closest('button,input,select,textarea,a,summary,label,[role="button"],.chart-canvas,.virtual-table')) setSelected(widget.id); }}>
          {editable && <div className="canvas-item-bar" data-export-ignore="true" onPointerDown={event => begin(event, 'move', widget)}><Grip size={15} /><span title={widget.config.title} aria-label={widget.config.title}>{widgetTitleVisible(widget) ? '' : widget.kind === 'background' ? t("배경 레이어") : widget.kind === 'image' ? t("이미지") : widget.kind === 'markdown' ? 'Markdown' : widget.kind === 'text' ? t("텍스트") : widget.config.title}</span><button className="icon-button" onPointerDown={event => event.stopPropagation()} onClick={() => layer(widget.id, -1)} aria-label={t("Send to back")} title={t("Send to back")}><ArrowDown size={13} /></button><button className="icon-button" onPointerDown={event => event.stopPropagation()} onClick={() => layer(widget.id, 1)} aria-label={t("Bring to front")} title={t("Bring to front")}><ArrowUp size={13} /></button><button className="icon-button" onPointerDown={event => event.stopPropagation()} onClick={() => onUnplace(widget.id)} aria-label={t("미배치 위젯로 이동")}><Archive size={13} /></button></div>}
          <WidgetContent widget={widget} renderWidget={renderWidget}/>
          {editable && <div className="canvas-resize" data-export-ignore="true" role="button" tabIndex={0} aria-label={t("크기 조절")} onPointerDown={event => begin(event, 'resize', widget)} onKeyDown={event => { if (!['ArrowUp','ArrowDown','ArrowLeft','ArrowRight'].includes(event.key)) return; event.preventDefault(); event.stopPropagation(); commit(widget.id, { ...item, w: Math.max(180, item.w + (event.key === 'ArrowRight' ? 10 : event.key === 'ArrowLeft' ? -10 : 0)), h: Math.max(100, item.h + (event.key === 'ArrowDown' ? 10 : event.key === 'ArrowUp' ? -10 : 0)) }); }} />}
        </div>)}
      </div>
    </div>
  </div>;
}
