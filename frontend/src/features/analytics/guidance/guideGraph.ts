/** A small reader for the service-owned decision graph. It performs no inference. */
export type GuideAnswers=Record<string,string>;
export type GuideOption={value:string;label:string;next:string};
export type GuideQuestion={kind:'question';title:string;help?:string;options:GuideOption[]};
export type GuideResult={kind:'result';title:string;status:'ready'|'clarify';recommendations:{method:string;reason:string}[];checks:string[];next_steps:string[]};
export type GuideSpec={version:number;start:string;nodes:Record<string,GuideQuestion|GuideResult>;sources:{title:string;url:string}[]};
export type GuideStep={node_id:string;title:string;value:string;label:string};
export type GuidePosition={node_id:string;node:GuideQuestion|GuideResult;answers:GuideAnswers;path:GuideStep[]};
export type GuideContext={node_id:string;answers:GuideAnswers};

export function walkGuide(spec:GuideSpec,answers:GuideAnswers={}):GuidePosition {
  let node_id=spec.start;
  const path:GuideStep[]=[],active:GuideAnswers={},seen=new Set<string>();
  while(true){
    const node=spec.nodes[node_id];
    if(!node||seen.has(node_id))throw new Error('Invalid analysis guide graph.');
    seen.add(node_id);
    if(node.kind==='result'||answers[node_id]===undefined){
      if(Object.keys(answers).some(key=>!Object.hasOwn(active,key)))throw new Error('Analysis guide answers must follow the active path.');
      return {node_id,node,answers:active,path};
    }
    const option=node.options.find(item=>item.value===answers[node_id]);
    if(!option)throw new Error('Unknown analysis guide answer.');
    active[node_id]=option.value;
    path.push({node_id,title:node.title,value:option.value,label:option.label});
    node_id=option.next;
  }
}

/** Revising an earlier answer drops descendants before following the new branch. */
export function answerGuide(spec:GuideSpec,answers:GuideAnswers,node_id:string,value:string):GuideAnswers {
  const current=walkGuide(spec,answers),index=current.path.findIndex(step=>step.node_id===node_id);
  if(index<0&&current.node_id!==node_id)throw new Error('The question is not on the active analysis guide path.');
  const prefix=index<0?current.path:current.path.slice(0,index);
  const next=Object.fromEntries(prefix.map(step=>[step.node_id,step.value]));
  next[node_id]=value;
  return walkGuide(spec,next).answers;
}

export function rewindGuide(spec:GuideSpec,answers:GuideAnswers,node_id:string):GuideAnswers {
  const current=walkGuide(spec,answers),index=current.path.findIndex(step=>step.node_id===node_id);
  if(index<0)throw new Error('The question is not on the active analysis guide path.');
  return Object.fromEntries(current.path.slice(0,index).map(step=>[step.node_id,step.value]));
}
