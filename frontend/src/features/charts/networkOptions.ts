import type {EChartsOption} from 'echarts';
import type {ChartResult,NetworkNode,NetworkEdge} from '../../types';
import type {ChartLabels} from './chartOptions';
type Point=[number,number];
const add=(a:Point,b:Point,m=1):Point=>[a[0]+b[0]*m,a[1]+b[1]*m];
const unit=(a:Point):Point=>{const length=Math.hypot(...a);return length?[a[0]/length,a[1]/length]:[0,-1];};
/** Bounded deterministic presentation only. Opaque server identities never become coordinate filters. */
export function networkOption(payload:ChartResult,labels:ChartLabels,colors:string[],foreground:(color:string)=>string):EChartsOption{
 const nodes=(payload.nodes||[]) as NetworkNode[],edges=payload.data as NetworkEdge[],byId=new Map(nodes.map(node=>[node.id,node]));
 const point=(node:NetworkNode,api:any):Point=>{const radius=Math.max(24,Math.min(api.getWidth(),api.getHeight())*.31);return [api.getWidth()/2+node.x*radius,api.getHeight()/2+7+node.y*radius];};
 const radius=(api:any)=>Math.max(3,Math.min(14,Math.PI*Math.min(api.getWidth(),api.getHeight())*.31/Math.max(nodes.length,1)*.6));
 const line=(shape:Record<string,number>,width:number)=>({type:'bezierCurve',shape,style:{stroke:colors[0],fill:'none',lineWidth:width,opacity:.65},emphasis:{style:{stroke:colors[0],lineWidth:width+2,opacity:1}},blur:{style:{opacity:.15}}});
 const arrow=(tip:Point,direction:Point)=>{const v=unit(direction),side:Point=[-v[1],v[0]],base=add(tip,v,-7);return {type:'polygon',shape:{points:[tip,add(base,side,3.5),add(base,side,-3.5)]},style:{fill:colors[0],opacity:.85},emphasis:{style:{opacity:1}},blur:{style:{opacity:.15}}};};
 const renderEdge=(_params:any,api:any)=>{
  const edge=edges[Number(api.value(0))],source=byId.get(edge.source),target=byId.get(edge.target);if(!source||!target)return;
  const a=point(source,api),b=point(target,api),r=radius(api),width=1+4*Math.sqrt(Math.max(0,Math.min(1,edge.width_ratio||0)));
  if(edge.self_loop){
   const center:Point=[api.getWidth()/2,api.getHeight()/2+7],v=unit([center[0]-a[0],center[1]-a[1]]),side:Point=[-v[1],v[0]];
   const start=add(add(a,v,r+5),side,(r+5)*.5),end=add(add(a,v,r+5),side,-(r+5)*.5),c1=add(add(a,v,r+42),side,r+30),c2=add(add(a,v,r+42),side,-(r+30));
   return {type:'group',children:[line({x1:start[0],y1:start[1],x2:end[0],y2:end[1],cpx1:c1[0],cpy1:c1[1],cpx2:c2[0],cpy2:c2[1]},width),arrow(end,[end[0]-c2[0],end[1]-c2[1]])]};
  }
  const direction=unit([b[0]-a[0],b[1]-a[1]]),side:Point=[-direction[1],direction[0]],control=add([(a[0]+b[0])/2,(a[1]+b[1])/2],side,edge.reciprocal?25:0);
  const start=add(a,unit([control[0]-a[0],control[1]-a[1]]),r+1),end=add(b,unit([b[0]-control[0],b[1]-control[1]]),-(r+6));
  return {type:'group',children:[line({x1:start[0],y1:start[1],x2:end[0],y2:end[1],cpx1:control[0],cpy1:control[1]},width),arrow(end,[end[0]-control[0],end[1]-control[1]])]};
 };
 const renderNode=(_params:any,api:any)=>{
  const node=nodes[Number(api.value(0))],a=point(node,api),r=radius(api),fill=colors[0];
  return {type:'group',children:[{type:'circle',shape:{cx:a[0],cy:a[1],r},style:{fill,stroke:fill},emphasis:{style:{lineWidth:3}}},...(nodes.length<=20?[{type:'text',style:{x:a[0],y:a[1],text:node.label||'""',fill:foreground(fill),align:'center',verticalAlign:'middle',fontSize:10,width:Math.max(8,2*r-4),overflow:'truncate'}}]:[])]};
 };
 return {animation:false,aria:{enabled:true,label:{description:[`${labels.nodeCount||'Nodes'}: ${nodes.length}`,`${labels.edgeCount||'Relationships'}: ${edges.length}`,labels.nodeInfo||'Nodes show information only; select an edge to filter its original relationship.',labels.layoutInfo||'Circle layout is presentation, not data distance or causality.'].join('. ')}},
  title:{text:`${labels.nodeCount||'Nodes'} ${nodes.length} · ${labels.edgeCount||'Relationships'} ${edges.length}`,left:10,top:0,textStyle:{fontSize:10,fontWeight:'normal'}},
  tooltip:{trigger:'item',renderMode:'richText',confine:true,formatter:(event:unknown)=>{
    const item=(event as {data:{networkEdge?:NetworkEdge;networkNode?:NetworkNode}}).data;
    return item.networkEdge?[`${item.networkEdge.source_label} → ${item.networkEdge.target_label}`,`${labels.edgeWeight||'Weight'}: ${item.networkEdge.value_text}`,`${labels.count||'Count'}: ${item.networkEdge.count}`,item.networkEdge.value_status!=='finite'?item.networkEdge.value_status:'',labels.edgeInteraction||'Click selects the original source AND target relationship.'].filter(Boolean).join('\n'):item.networkNode?[item.networkNode.label,`${labels.nodeType||'Identity type'}: ${item.networkNode.type}`,`${labels.outgoing||'Source occurrences'}: ${item.networkNode.source_count}`,`${labels.incoming||'Target occurrences'}: ${item.networkNode.target_count}`,labels.nodeInfo||'Nodes show information only; select an edge to filter its original relationship.'].join('\n'):'';
  }},
  series:[{type:'custom',coordinateSystem:'none' as const,name:labels.edgeCount||'Relationships',renderItem:renderEdge as any,emphasis:{focus:'self' as const},data:edges.map((edge,index)=>({value:[index],networkEdge:edge,linkedSelection:payload.selections?.[index]}))},{type:'custom',coordinateSystem:'none' as const,name:labels.nodeCount||'Nodes',renderItem:renderNode as any,z:10,data:nodes.map((node,index)=>({value:[index],networkNode:node}))}] as unknown as EChartsOption['series'],
 };
}
