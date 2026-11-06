import { jointSupportNote, supportLabel } from './inputSupport';
import { useId, useState } from 'react';
import { t } from '../../i18n';
import { number } from '../../api';
export type SurfaceData = {
  x_label:string;y_label:string;value_label:string;class_label:string|null;display:'heatmap'|'surface';
  joint_support_counts?:Record<string,number>;joint_support_note?:string;
  rotation?:number;elevation?:number;xs:number[];ys:number[];minimum:number;maximum:number;
  cells:Array<{x:number;y:number;value:number;extrapolated:boolean;support_status?:string;support_reason?:string;support_distance?:number|null}>;
};
export function ResponseSurface({data,onView}:{data:SurfaceData;onView?:(view:Partial<Pick<SurfaceData,'display'|'rotation'|'elevation'>>)=>void}) {
  const [mode,setMode]=useState(data.display),[rotation,setRotation]=useState(data.rotation??35),[elevation,setElevation]=useState(data.elevation??35);
  const id=useId();
  const ratio=(z:number)=>data.maximum===data.minimum ? .5 :Math.max(0,Math.min(1,(z-data.minimum)/(data.maximum-data.minimum)));
  const color=(z:number)=>`hsl(${240-ratio(z)*190} 65% 48%)`;
  const yaw=rotation*Math.PI/180,pitch=elevation*Math.PI/180;
  const project=(x:number,y:number,z:number)=>({x:360+170*(x*Math.cos(yaw)-y*Math.sin(yaw)),y:260+80*(x*Math.sin(yaw)+y*Math.cos(yaw))*Math.sin(pitch)-180*z*Math.cos(pitch),depth:x*Math.sin(yaw)+y*Math.cos(yaw)});
  const point=(ix:number,iy:number)=>{const cell=data.cells[iy*data.xs.length+ix];return project(2*ix/(data.xs.length-1)-1,2*iy/(data.ys.length-1)-1,ratio(cell.value));};
  const faces=[];
  for(let y=0;y<data.ys.length-1;y++)for(let x=0;x<data.xs.length-1;x++){
    const corners=[[x,y],[x+1,y],[x+1,y+1],[x,y+1]];
    const cells=corners.map(([ix,iy])=>data.cells[iy*data.xs.length+ix]);
    const points=corners.map(([ix,iy])=>point(ix,iy));
    faces.push({key:`${x}-${y}`,points:points.map(p=>`${p.x},${p.y}`).join(' '),depth:points.reduce((v,p)=>v+p.depth,0),value:cells.reduce((v,c)=>v+c.value,0)/4,outside:cells.some(c=>c.extrapolated||c.support_status==='outside'),jointOutside:cells.some(c=>c.support_status==='outside'),x,y});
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
        {data.cells.map((cell,i)=>{const x=i%data.xs.length,y=Math.floor(i/data.xs.length);return <rect key={i} x={75+x*560/data.xs.length} y={350-(y+1)*290/data.ys.length} width={560/data.xs.length} height={290/data.ys.length} fill={color(cell.value)} stroke={cell.extrapolated||cell.support_status==='outside'?'var(--text)':'none'} strokeDasharray="3 2"><title>{`${data.x_label}=${number(cell.x)}, ${data.y_label}=${number(cell.y)}: ${number(cell.value)}${cell.extrapolated?' · '+t('Outside training range'):''} · ${t(supportLabel(cell.support_status))}`}</title></rect>;})}
        {[0,Math.floor((data.xs.length-1)/2),data.xs.length-1].map(i=><text key={i} x={75+(i+.5)*560/data.xs.length} y={373} textAnchor="middle" fill="currentColor" fontSize="13">{number(data.xs[i])}</text>)}
        {[0,Math.floor((data.ys.length-1)/2),data.ys.length-1].map(i=><text key={i} x={68} y={350-(i+.5)*290/data.ys.length+5} textAnchor="end" fill="currentColor" fontSize="13">{number(data.ys[i])}</text>)}
        <text x="350" y="405" textAnchor="middle" fill="currentColor">{data.x_label}</text><text x="75" y="35" fill="currentColor">{data.y_label}</text>
      </>:<>
        {faces.sort((a,b)=>a.depth-b.depth).map(face=><polygon key={face.key} points={face.points} fill={color(face.value)} stroke="var(--text)" strokeWidth=".4" strokeDasharray={face.outside?'3 2':undefined}><title>{`${data.x_label}: ${number(data.xs[face.x])} – ${number(data.xs[face.x+1])}; ${data.y_label}: ${number(data.ys[face.y])} – ${number(data.ys[face.y+1])}; ${t('Mean corner prediction')}: ${number(face.value)}${face.jointOutside?' · '+t('Outside joint-input summary'):face.outside?' · '+t('Outside training range'):''}`}</title></polygon>)}
        {axes.map((axis,i)=><g key={i}><line x1={origin.x} y1={origin.y} x2={axis.end.x} y2={axis.end.y} stroke="currentColor"/><text x={axis.end.x} y={axis.end.y+(i===2?-8:20)} textAnchor="middle" fill="currentColor" fontSize="13">{axis.name}</text></g>)}
        <text x="360" y="410" textAnchor="middle" fill="currentColor" fontSize="13">{data.x_label}: {number(data.xs[0])} – {number(data.xs.at(-1)!)} · {data.y_label}: {number(data.ys[0])} – {number(data.ys.at(-1)!)}</text>
      </>}
    </svg>
    <div style={{display:'flex',gap:8,alignItems:'center'}}><span>{data.value_label}: {number(data.minimum)}</span><span style={{flex:1,height:12,background:'linear-gradient(to right,hsl(240 65% 48%),hsl(145 65% 48%),hsl(50 65% 48%))'}}/><span>{number(data.maximum)}</span></div>
    {data.cells.some(c=>c.extrapolated||c.support_status==='outside')&&<p role="status">{t('Dashed cells exceed an individual range or the joint-input summary.')}</p>}
    <details className="analysis-evaluation"><summary>{t('Joint-input diagnostic')} · {t('Outside')}: {data.cells.filter(c=>c.support_status==='outside').length} · {t('Unknown')}: {data.cells.filter(c=>!c.support_status||c.support_status==='unknown').length}</summary><p className="small-note">{t(jointSupportNote)}</p></details>
    <p className="small-note">{t('Grid predictions with other inputs fixed. The 3D mesh connects sampled predictions; it does not imply continuity or causality.')}</p>
  </div>;
}
