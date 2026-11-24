import { t } from './i18n';
export type LinkNode = {id:string;parent:string;right_parent?:string;mode?:string;x:number;y:number};
export function inputs(node:LinkNode):string[]{return node.mode==='source'?[]:node.mode==='join'||node.mode==='concat'?[node.parent,node.right_parent||'source']:[node.parent];}
export function pathTo<T extends LinkNode>(nodes:T[], target:string):T[] {
  const byId=new Map(nodes.map(n=>[n.id,n])),visiting=new Set<string>(),done=new Set<string>(),path:T[]=[];
  function visit(id:string){
    if(id==='source'||done.has(id))return;
    if(visiting.has(id))throw new Error(t("순환 연결은 허용하지 않습니다."));
    const node=byId.get(id);if(!node)throw new Error(t("입력 노드를 찾을 수 없습니다."));
    visiting.add(id);inputs(node).forEach(visit);visiting.delete(id);done.add(id);path.push(node);
  }
  visit(target);return path;
}
export function canConnect(nodes:LinkNode[], source:string, target:string){
  if(target==='source'||!nodes.some(n=>n.id===target&&n.mode!=='source')||source===target)return false;
  try{return !pathTo(nodes,source).some(n=>n.id===target);}catch{return false;}
}
export function layoutGraph<T extends LinkNode>(nodes:T[]):T[]{
  const depth=new Map<string,number>([['source',0]]),rows=new Map<number,number>();
  for(const node of nodes)for(const n of pathTo(nodes,node.id))depth.set(n.id,n.mode==='source'?0:1+Math.max(...inputs(n).map(id=>depth.get(id)||0)));
  return nodes.map(n=>{const level=depth.get(n.id)||0,row=rows.get(level)||(level===0?1:0);rows.set(level,row+1);return {...n,x:level*400,y:row*240+70};});
}

/** Place click-added nodes clear of the root, transformations and output cards. */
export function nextPosition(nodes:(LinkNode & {output_name:string})[], parent:string){
  const origin=nodes.find(node=>node.id===parent)??{x:0,y:70};
  const x=origin.x+310;
  let y=origin.y;
  const occupied=[{x:0,y:70},...nodes,...nodes.filter(node=>node.output_name).map(node=>({x:node.x+250,y:node.y+105}))];
  while(occupied.some(point=>Math.abs(point.x-x)<240&&Math.abs(point.y-y)<105))y+=160;
  return {x,y};
}
