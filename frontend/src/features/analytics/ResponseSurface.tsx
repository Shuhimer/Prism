import { jointSupportNote, supportLabel } from './inputSupport';
import { useId, useState } from 'react';
import { t } from '../../i18n';
import { number } from '../../api';
import { paddedAxisExtent, resolveAxisExtent, type PlotLimits } from './analysisAxisLimits';
export type SurfaceData = {
  x_label:string;y_label:string;value_label:string;class_label:string|null;display:'heatmap'|'surface';
  joint_support_counts?:Record<string,number>;joint_support_note?:string;
  rotation?:number;elevation?:number;xs:number[];ys:number[];minimum:number;maximum:number;
  cells:Array<{x:number;y:number;value:number;extrapolated:boolean;support_status?:string;support_reason?:string;support_distance?:number|null}>;
};
type SurfacePoint = { x: number; y: number; z: number };

function cropFace(points: SurfacePoint[]) {
  for (const axis of ['x', 'y'] as const) {
    for (const edge of [0, 1]) {
      points = points.flatMap((b, index, polygon) => {
        const a = polygon[(index + polygon.length - 1) % polygon.length];
        const inside = (point: SurfacePoint) => edge === 0 ? point[axis] >= edge : point[axis] <= edge;
        if (inside(a) === inside(b)) return inside(b) ? [b] : [];
        const fraction = (edge - a[axis]) / (b[axis] - a[axis]);
        const intersect = { x: a.x + (b.x - a.x) * fraction, y: a.y + (b.y - a.y) * fraction, z: a.z + (b.z - a.z) * fraction, [axis]: edge };
        return inside(b) ? [intersect, b] : [intersect];
      });
    }
  }
  return points;
}

function surfaceAxis(values: number[], limits = {}) {
  const first = values[0], last = values.at(-1)!;
  const automatic = paddedAxisExtent({ min: first, max: last }, 'value')!;
  const resolved = resolveAxisExtent(automatic, limits, 'value');
  const min = resolved.min!, max = resolved.max!;
  const span = max - min;
  const position = (value: number) => {
    const fraction = Number.isFinite(value - min) && Number.isFinite(span)
      ? (value - min) / span : (value / 2 - min / 2) / (max / 2 - min / 2);
    return Math.max(-1e6, Math.min(1e6, fraction));
  };
  const edges = values.map((value, index) => index === 0 ? position(value) - (position(values[1]) - position(value)) / 2 : (position(values[index - 1]) + position(value)) / 2);
  edges.push(position(last) + (position(last) - position(values.at(-2)!)) / 2);
  return { min, max, position, edges, ticks: [min, min / 2 + max / 2, max] };
}

export function ResponseSurface({data,onView,limits = {}}:{data:SurfaceData;limits?:PlotLimits;onView?:(view:Partial<Pick<SurfaceData,'display'|'rotation'|'elevation'>>)=>void}) {
  const [mode,setMode]=useState(data.display),[rotation,setRotation]=useState(data.rotation??35),[elevation,setElevation]=useState(data.elevation??35);
  const id=useId();
  const xAxis=surfaceAxis(data.xs,limits.x),yAxis=surfaceAxis(data.ys,limits.y);
  const valueSpan=data.maximum-data.minimum;
  const ratio=(z:number)=> {
    if(valueSpan===0)return .5;
    const fraction=Number.isFinite(valueSpan)?(z-data.minimum)/valueSpan:(z/2-data.minimum/2)/(data.maximum/2-data.minimum/2);
    return Math.max(0,Math.min(1,fraction));
  };
  const color=(z:number)=>`hsl(${240-ratio(z)*190} 65% 48%)`;
  const yaw=rotation*Math.PI/180,pitch=elevation*Math.PI/180;
  const project=(x:number,y:number,z:number)=>({x:360+170*(x*Math.cos(yaw)-y*Math.sin(yaw)),y:260+80*(x*Math.sin(yaw)+y*Math.cos(yaw))*Math.sin(pitch)-180*z*Math.cos(pitch),depth:x*Math.sin(yaw)+y*Math.cos(yaw)});
  const faces=[];
  if(mode==='surface')for(let y=0;y<data.ys.length-1;y++)for(let x=0;x<data.xs.length-1;x++){
    if(data.xs[x]>=xAxis.max||data.xs[x+1]<=xAxis.min||data.ys[y]>=yAxis.max||data.ys[y+1]<=yAxis.min)continue;
    const corners=[[x,y],[x+1,y],[x+1,y+1],[x,y+1]];
    const cells=corners.map(([ix,iy])=>data.cells[iy*data.xs.length+ix]);
    const clipped=cropFace(cells.map(cell=>({x:xAxis.position(cell.x),y:yAxis.position(cell.y),z:ratio(cell.value)})));
    if(clipped.length<3)continue;
    const points=clipped.map(point=>project(2*point.x-1,2*point.y-1,point.z));
    faces.push({key:`${x}-${y}`,points:points.map(p=>`${p.x},${p.y}`).join(' '),depth:points.reduce((v,p)=>v+p.depth,0),value:cells.reduce((v,c)=>v+c.value/4,0),outside:cells.some(c=>c.extrapolated||c.support_status==='outside'),jointOutside:cells.some(c=>c.support_status==='outside'),x,y});
  }
  const switchMode=(next:SurfaceData['display'])=>{setMode(next);onView?.({display:next});};
  const axes=[{name:data.x_label,end:project(1.25,-1,0)},{name:data.y_label,end:project(-1,1.25,0)},{name:data.value_label,end:project(-1,-1,1.2)}];
  const origin=project(-1,-1,0);
  return <div className="response-surface" style={{minWidth:0}}>
    <div className="button-row"><button className="button" aria-pressed={mode==='heatmap'} onClick={()=>switchMode('heatmap')}>{t('Response heatmap')}</button><button className="button" aria-pressed={mode==='surface'} onClick={()=>switchMode('surface')}>{t('3D response surface')}</button></div>
    {mode==='surface'&&<div className="button-row"><label>{t('Rotation')}<input aria-label={t('Rotation')} type="range" min="0" max="360" value={rotation} onChange={e=>{setRotation(+e.target.value);onView?.({rotation:+e.target.value});}}/></label><label>{t('Elevation')}<input aria-label={t('Elevation')} type="range" min="15" max="75" value={elevation} onChange={e=>{setElevation(+e.target.value);onView?.({elevation:+e.target.value});}}/></label></div>}
    <svg viewBox="0 0 720 430" role="img" aria-labelledby={id} style={{width:'100%',maxHeight:460,display:'block',color:'var(--text)'}}>
      <title id={id}>{`${data.x_label} × ${data.y_label}: ${data.value_label}`}</title>
      {mode==='heatmap'?<>
        {data.cells.map((cell,i)=>{
          const x=i%data.xs.length,y=Math.floor(i/data.xs.length);
          const left=Math.max(0,xAxis.edges[x]),right=Math.min(1,xAxis.edges[x+1]);
          const bottom=Math.max(0,yAxis.edges[y]),top=Math.min(1,yAxis.edges[y+1]);
          if(left>=right||bottom>=top)return null;
          return <rect key={i} x={75+left*560} y={350-top*290} width={(right-left)*560} height={(top-bottom)*290} fill={color(cell.value)} stroke={cell.extrapolated||cell.support_status==='outside'?'var(--text)':'none'} strokeDasharray="3 2"><title>{`${data.x_label}=${number(cell.x)}, ${data.y_label}=${number(cell.y)}: ${number(cell.value)}${cell.extrapolated?' · '+t('Outside training range'):''} · ${t(supportLabel(cell.support_status))}`}</title></rect>;})}
        {xAxis.ticks.map((value,i)=><text key={i} x={75+i*280} y={373} textAnchor="middle" fill="currentColor" fontSize="13">{number(value)}</text>)}
        {yAxis.ticks.map((value,i)=><text key={i} x={68} y={355-i*145} textAnchor="end" fill="currentColor" fontSize="13">{number(value)}</text>)}
        <text x="350" y="405" textAnchor="middle" fill="currentColor">{data.x_label}</text><text x="75" y="35" fill="currentColor">{data.y_label}</text>
      </>:<>
        {faces.sort((a,b)=>a.depth-b.depth).map(face=><polygon key={face.key} points={face.points} fill={color(face.value)} stroke="var(--text)" strokeWidth=".4" strokeDasharray={face.outside?'3 2':undefined}><title>{`${data.x_label}: ${number(data.xs[face.x])} – ${number(data.xs[face.x+1])}; ${data.y_label}: ${number(data.ys[face.y])} – ${number(data.ys[face.y+1])}; ${t('Mean corner prediction')}: ${number(face.value)}${face.jointOutside?' · '+t('Outside joint-input summary'):face.outside?' · '+t('Outside training range'):''}`}</title></polygon>)}
        {axes.map((axis,i)=><g key={i}><line x1={origin.x} y1={origin.y} x2={axis.end.x} y2={axis.end.y} stroke="currentColor"/><text x={axis.end.x} y={axis.end.y+(i===2?-8:20)} textAnchor="middle" fill="currentColor" fontSize="13">{axis.name}</text></g>)}
        <text x="360" y="410" textAnchor="middle" fill="currentColor" fontSize="13">{data.x_label}: {number(xAxis.min)} – {number(xAxis.max)} · {data.y_label}: {number(yAxis.min)} – {number(yAxis.max)}</text>
      </>}
    </svg>
    <div style={{display:'flex',gap:8,alignItems:'center'}}><span>{data.value_label}: {number(data.minimum)}</span><span style={{flex:1,height:12,background:'linear-gradient(to right,hsl(240 65% 48%),hsl(145 65% 48%),hsl(50 65% 48%))'}}/><span>{number(data.maximum)}</span></div>
    {data.cells.some(c=>c.extrapolated||c.support_status==='outside')&&<p role="status">{t('Dashed cells exceed an individual range or the joint-input summary.')}</p>}
    <details className="analysis-evaluation"><summary>{t('Joint-input diagnostic')} · {t('Outside')}: {data.cells.filter(c=>c.support_status==='outside').length} · {t('Unknown')}: {data.cells.filter(c=>!c.support_status||c.support_status==='unknown').length}</summary><p className="small-note">{t(jointSupportNote)}</p></details>
    <p className="small-note">{t('Grid predictions with other inputs fixed. The 3D mesh connects sampled predictions; it does not imply continuity or causality.')}</p>
  </div>;
}
