import {nodeDescription,NodeIcon,nodeAppearance,nodeGroups,nodeGroupLabel} from './features/preparation/nodeAppearance';
import { IconAction } from './features/inputs/IconAction';
import { useLocale, t, tx } from './i18n';
import { useEffect, useId, useMemo, useRef, useState, type CSSProperties } from 'react';
import { Background, Controls, Handle, MarkerType, MiniMap, Position, ReactFlow, ReactFlowProvider, useReactFlow, useNodeConnections, useNodesInitialized, type Node, type NodeProps, type NodeChangeset } from '@xyflow/react';
import { GripVertical, LayoutGrid, Workflow } from 'lucide-react';
import { canConnect, layoutGraph, inputs } from './preparationGraph';
import { resizePreparationViewport, revealPreparationNode } from './preparationViewport';
import { preparationPaletteBounds, preparationPaletteWidth, readPreparationPaletteWidths, resizePreparationPalette, type PreparationPaletteMode } from './preparationPalette';
import '@xyflow/react/dist/style.css';

type Item={id:string;name:string;mode:string;steps?:{kind:string;column?:string;output?:string}[];parent:string;right_parent:string;output_name:string;x:number;y:number};
export type OutputState={status:string;error?:string;datasetId?:string;jobId?:string};
type Card=Node<{title:string;subtitle:string;kind:string;operation?:string;status?:string},'preparation'>;
function CardNode({id,data,selected}:NodeProps<Card>){
  const connections=useNodeConnections();
  const connected=(type:'source'|'target',handle?:string)=>connections.some(connection=>type==='source'?connection.source===id&&connection.sourceHandle===handle:connection.target===id&&connection.targetHandle===handle);

  return <div className={`dag-card ${selected?'selected':''} ${data.kind} tone-${nodeAppearance(data.operation||data.kind).group}`} onClick={event=>{if((event.target as Element).closest('.react-flow__handle'))event.stopPropagation();}}>
    {data.kind!=='source'&&<Handle className={connected('target','left')?'is-connected':''} id="left" type="target" position={Position.Left} style={{top:data.kind==='join'||data.kind==='concat'?'30%':'50%'}} isConnectable={data.kind!=='output'}/>}
    {(data.kind==='join'||data.kind==='concat')&&<Handle className={connected('target','right')?'is-connected':''} id="right" type="target" position={Position.Left} style={{top:'75%'}}/>}
    <div className="dag-card-heading"><NodeIcon kind={data.operation||data.kind}/><strong>{data.title}</strong></div>
    <span>{data.subtitle}</span>{data.status&&<small className={`dag-status ${data.status}`}>{({queued:t("대기"),running:t("실행 중"),succeeded:t("완료"),failed:t("실패")} as Record<string,string>)[data.status]||data.status}</small>}
    {data.kind!=='output'&&<Handle id="out" className={connected('source','out')?'is-connected':''} type="source" position={Position.Right}/>}
  </div>;
}
const nodeTypes={preparation:CardNode};
type PaletteItem={value:string;label:string};
type Props={revision?:number;palette:PaletteItem[];onAdd:(kind:string,position?:{x:number;y:number})=>void;onEdit:(id:string)=>void;items:Item[];active:string;sourceName:string;busy:boolean;states:Record<string,OutputState>;onSelect:(id:string)=>void;onMove:(id:string,x:number,y:number)=>void;onConnect:(source:string,target:string,side?:'left'|'right')=>void;onLayout:(items:Item[])=>void};
function Graph({revision,items,active,sourceName,busy,states,onSelect,onMove,onConnect,onLayout,palette,onAdd,onEdit}:Props){
  const flow=useReactFlow();
  const [expanded,setExpanded]=useState(false);
  const [paletteMode,setPaletteMode]=useState<PreparationPaletteMode>(()=>{
    try{const saved=localStorage.getItem('prism.preparation.palette');if(saved==='icons'||saved==='grid'||saved==='list')return saved;}catch{}
    return 'grid';
  });
  const workbenchRef=useRef<HTMLDivElement>(null);
  const paletteId=useId();
  const [workbenchWidth,setWorkbenchWidth]=useState(800);
  const [paletteWidths,setPaletteWidths]=useState(()=>{
    try{return readPreparationPaletteWidths(localStorage.getItem('prism.preparation.palette.widths'));}catch{return {};}
  });
  const paletteWidth=preparationPaletteWidth(paletteMode,workbenchWidth,paletteWidths);
  const paletteBounds=preparationPaletteBounds(paletteMode,workbenchWidth);
  const paletteDrag=useRef<{pointerId:number;startX:number;startWidth:number;direction:number}|null>(null);
  function setPaletteWidth(width:number){
    if(paletteMode==='icons')return;
    const clamped=Math.min(paletteBounds.max,Math.max(paletteBounds.min,width));
    setPaletteWidths(previous=>({...previous,[paletteMode]:clamped}));
  }
  useEffect(()=>{
    try{localStorage.setItem('prism.preparation.palette.widths',JSON.stringify(paletteWidths));}catch{}
  },[paletteWidths]);
  useEffect(()=>{
    const workbench=workbenchRef.current;if(!workbench)return;
    setWorkbenchWidth(workbench.clientWidth);
    const observer=new ResizeObserver(([entry])=>setWorkbenchWidth(entry.contentRect.width));
    observer.observe(workbench);
    return()=>observer.disconnect();
  },[]);
  // Controlled nodes must retain measured dimensions when the recipe recreates them.
  const [measurements,setMeasurements]=useState<Record<string,{width:number;height:number}>>({});
  function measure(changeset:NodeChangeset<Card>) {
    const changes=changeset.toArray();
    if (!busy) for (const change of changes) {
      if (change.type==='select' && change.selected) onSelect(change.id.replace(/^output:/,''));
      if (change.type==='position' && change.position && change.id!=='source' && !change.id.startsWith('output:')) onMove(change.id,change.position.x,change.position.y);
    }
    const dimensions=changes.filter(change=>change.type==='dimensions' && change.dimensions);
    if(!dimensions.length)return;
    setMeasurements(previous=>{
      const next={...previous};let changed=false;
      for(const change of dimensions){if(change.type!=='dimensions'||!change.dimensions)continue;const value=change.dimensions;
        if(next[change.id]?.width!==value.width||next[change.id]?.height!==value.height){next[change.id]=value;changed=true;}
      }
      return changed?next:previous;
    });
  }
  const canvasRef=useRef<HTMLDivElement>(null);
  const previousIds=useRef(new Set(items.map(item=>item.id)));
  const previousRevision=useRef(revision);
  const fittedRevision=useRef(revision);
  const nodesInitialized=useNodesInitialized();
  useEffect(()=>{
    if(!nodesInitialized||fittedRevision.current===revision)return;
    fittedRevision.current=revision;
    void flow.fitView({padding:.2,maxZoom:1,duration:150});
  },[revision,nodesInitialized,flow]);
  const droppedNode=useRef(false);
  useEffect(()=>{
    const added=items.filter(item=>!previousIds.current.has(item.id));
    previousIds.current=new Set(items.map(item=>item.id));
    const replaced=previousRevision.current!==revision;
    previousRevision.current=revision;
    if(replaced){droppedNode.current=false;return;}
    if(!added.length)return;
    // A drop already targets the pointer; only click insertion needs a reveal.
    if(droppedNode.current){droppedNode.current=false;return;}
    const canvas=canvasRef.current;const node=added.at(-1);
    if(!canvas||!node)return;
    void flow.setViewport(revealPreparationNode(flow.getViewport(),{width:canvas.clientWidth,height:canvas.clientHeight},{...node,width:220,height:110}));
  },[items,flow,revision]);
  useEffect(()=>{
    const canvas=canvasRef.current;if(!canvas)return;
    let previous={width:canvas.clientWidth,height:canvas.clientHeight};
    const observer=new ResizeObserver(([entry])=>{
      const next={width:entry.contentRect.width,height:entry.contentRect.height};
      if(next.width<=0||next.height<=0)return;
      if(previous.width!==next.width||previous.height!==next.height){
        // Resizing changes the viewing window, never the user's chosen zoom.
        void flow.setViewport(resizePreparationViewport(flow.getViewport(),previous,next));
        previous=next;
      }
    });
    observer.observe(canvas);
    return()=>observer.disconnect();
  },[flow]);
  const language=useLocale();
  const nodes=useMemo<Card[]>(()=>[
    {id:'source',type:'preparation' as const,position:{x:0,y:70},draggable:false,selected:active==='source',data:{title:sourceName||t("원본 데이터셋"),subtitle:t("원본 · 읽기 전용"),kind:'source'}},
    ...items.flatMap(n=>[
      {id:n.id,type:'preparation' as const,position:{x:n.x,y:n.y},selected:active===n.id,data:{title:n.name,subtitle:n.mode==='source'?t("원본 · 데이터셋"):n.mode==='join'?t("결합 · Join"):n.mode==='concat'?t("행 추가 · Concat"):n.mode==='gui'?t("변환 · GUI"):t("변환 · Python"),kind:n.mode,operation:n.mode==='gui'&&n.steps?.length===1?n.steps[0].kind:n.mode}},
      ...(n.output_name?[{id:`output:${n.id}`,type:'preparation' as const,position:{x:n.x+250,y:n.y+105},draggable:false,data:{title:n.output_name,subtitle:t("출력 · 새 데이터셋"),kind:'output',status:states[n.id]?.status}}]:[]),
    ])].map(node=>({...node,measured:measurements[node.id]})), [items,active,sourceName,states,language,measurements]);
  const edges=items.flatMap(n=>[
    ...inputs(n).map((parent,i)=>({id:`edge:${n.id}:${i}`,source:parent,sourceHandle:'out',target:n.id,targetHandle:i?'right':'left',label:n.mode==='join'||n.mode==='concat'?(i?t("오른쪽"):t("왼쪽")):undefined,type:'smoothstep',markerEnd:{type:MarkerType.ArrowClosed}})),
    ...(n.output_name?[{id:`result:${n.id}`,source:n.id,sourceHandle:'out',target:`output:${n.id}`,targetHandle:'left',type:'smoothstep',markerEnd:{type:MarkerType.ArrowClosed}}]:[]),
  ]);
  return <section className="dag-panel" aria-label={t("전처리 DAG")}>
    <header><div><Workflow size={18}/><strong>{t("전처리 그래프")}</strong><span>{tx("{0}개 소스 · {1}개 변환 · {2}개 출력",[1+items.filter(n=>n.mode==='source').length,items.filter(n=>n.mode!=='source').length,items.filter(n=>n.output_name).length])}</span></div><div className="button-row"><select className="preparation-palette-mode" aria-label={t('Node display')} value={paletteMode} onChange={e=>{setPaletteMode(e.target.value as PreparationPaletteMode);try{localStorage.setItem('prism.preparation.palette',e.target.value);}catch{}}}><option value="grid">{t('Grouped icons')}</option><option value="icons">{t('Icons only')}</option><option value="list">{t('Detailed view')}</option></select><IconAction label={t(expanded?"Collapse graph":"Expand graph")} icon={expanded?"collapse":"expand"} aria-expanded={expanded} onClick={()=>setExpanded(value=>!value)}/><button className="button" disabled={busy} onClick={()=>{onLayout(layoutGraph(items));setTimeout(()=>void flow.fitView({padding:.2,maxZoom:1}),50);}}><LayoutGrid size={15} aria-hidden="true"/>{t("자동 정렬")}</button><IconAction label={t("전체 보기")} icon="fit" onClick={()=>void flow.fitView({padding:.2,maxZoom:1})}/></div></header>
    <div ref={workbenchRef} className="preparation-workbench" data-palette-mode={paletteMode} data-expanded={expanded} style={{'--palette-width':`${paletteWidth}px`} as CSSProperties}><aside id={paletteId} className="preparation-palette" aria-label={t('Workflow nodes')}>
      {paletteMode!=='icons'&&<div className="preparation-palette-heading"><strong>{t('Workflow nodes')}</strong><span>{t('Drag or click to add')}</span></div>}
      <div className="preparation-palette-groups">{nodeGroups.map(group=>{const groupItems=palette.filter(item=>nodeAppearance(item.value).group===group);return groupItems.length>0&&<section className="preparation-node-group" key={group} aria-label={nodeGroupLabel(group)}><h3>{nodeGroupLabel(group)}</h3>{groupItems.map(item=><button className="button preparation-palette-item" key={item.value} aria-label={item.label} aria-description={nodeDescription(item.value)} title={item.label+' — '+nodeDescription(item.value)} disabled={busy||items.length>=40} draggable={!busy&&items.length<40} onDragStart={event=>{event.dataTransfer.setData('application/prism-preparation-node',item.value);event.dataTransfer.effectAllowed='copy';}} onClick={()=>onAdd(item.value)}><NodeIcon kind={item.value}/><span className="palette-item-copy">{item.label}<small>{nodeDescription(item.value)}</small></span>{paletteMode==='list'&&<GripVertical className="prepare-drag-grip" size={14} aria-hidden="true"/>}</button>)}</section>})}
      </div></aside>{paletteMode!=='icons'&&<div className="preparation-palette-resizer" role="separator" tabIndex={0} aria-label={t('Resize node palette')} aria-orientation="vertical" aria-controls={paletteId} aria-valuemin={Math.round(paletteBounds.min)} aria-valuemax={Math.round(paletteBounds.max)} aria-valuenow={paletteWidth}
        onPointerDown={event=>{if(event.button!==0)return;event.preventDefault();event.currentTarget.focus();event.currentTarget.setPointerCapture(event.pointerId);paletteDrag.current={pointerId:event.pointerId,startX:event.clientX,startWidth:paletteWidth,direction:getComputedStyle(event.currentTarget).direction==='rtl'?-1:1};}}
        onPointerMove={event=>{const drag=paletteDrag.current;if(drag?.pointerId===event.pointerId)setPaletteWidth(drag.startWidth+(event.clientX-drag.startX)*drag.direction);}}
        onPointerUp={event=>{if(paletteDrag.current?.pointerId!==event.pointerId)return;paletteDrag.current=null;event.currentTarget.releasePointerCapture(event.pointerId);}}
        onLostPointerCapture={()=>{paletteDrag.current=null;}}
        onPointerCancel={()=>{paletteDrag.current=null;}}
        onKeyDown={event=>{if(!['ArrowLeft','ArrowRight','Home','End'].includes(event.key))return;event.preventDefault();setPaletteWidth(resizePreparationPalette(paletteMode,workbenchWidth,paletteWidth,event.key,event.shiftKey,getComputedStyle(event.currentTarget).direction==='rtl'));}}
      />}<div onDragOver={event=>{event.preventDefault();event.dataTransfer.dropEffect='copy';}} onDrop={event=>{event.preventDefault();const kind=event.dataTransfer.getData('application/prism-preparation-node');if(!busy&&items.length<40&&palette.some(item=>item.value===kind)){droppedNode.current=true;onAdd(kind,flow.screenToFlowPosition({x:event.clientX,y:event.clientY}));}}} ref={canvasRef} className={`dag-canvas ${expanded?"expanded":"compact"}`}><ReactFlow nodes={nodes} onNodesChange={measure} edges={edges} nodeTypes={nodeTypes} fitView fitViewOptions={{maxZoom:1,padding:.2}} minZoom={.2} maxZoom={1.8} zoomOnScroll zoomOnPinch panOnScroll={false} preventScrolling nodesDraggable={!busy} nodesConnectable={!busy} elementsSelectable={!busy} deleteKeyCode={null}
      onNodeDoubleClick={(event,n)=>{if((event.target as Element).closest('.react-flow__handle'))return;if(!busy&&n.id!=='source')onEdit(n.id.replace(/^output:/,''));}}
      onNodeClick={(event,n)=>{if((event.target as Element).closest('.react-flow__handle'))return;if(!busy)onSelect(n.id.startsWith('output:')?n.id.slice(7):n.id);}}
      onConnect={c=>{if(c.source&&c.target)onConnect(c.source,c.target,c.targetHandle==='right'?'right':'left');}}
      isValidConnection={c=>canConnect(items,c.source,c.target)}
      defaultEdgeOptions={{style:{stroke:'var(--text-muted)',strokeWidth:1.5}}}>
      {!items.length&&<div className="preparation-canvas-hint"><Workflow size={24} aria-hidden="true"/><strong>{t('Build your first transformation')}</strong><span>{t('Drag or click to add')}</span></div>}<Background color="var(--divider)" gap={20}/><Controls showInteractive={false}/>{items.length>1&&<MiniMap nodeColor="var(--accent)" maskColor="var(--overlay)" pannable zoomable/>}
    </ReactFlow></div></div>
    <p className="small-note">{t("Drag to pan, scroll to zoom. Connect nodes to change inputs or branch; cycles are blocked.")}</p>
  </section>;
}
export function PreparationGraph(props:Props){return <ReactFlowProvider><Graph {...props}/></ReactFlowProvider>;}
