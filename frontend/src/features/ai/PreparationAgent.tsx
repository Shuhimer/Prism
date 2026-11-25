import {requestAppAction,refreshAppServices} from './appBridge';
import { useState, type Dispatch, type SetStateAction } from 'react';
import {AgentHost} from './AgentHost';
import { AgentPanel, type AgentTurn } from './AgentPanel';
import { AgentModels } from './AgentModels';
import type { AgentProposal,ScreenContext } from './agentContext';
export function PreparationAgent({context,close,apply,busy,turns,setTurns}:{context:ScreenContext;close:()=>void;apply:(proposal:AgentProposal)=>Promise<void>;busy:boolean;turns:AgentTurn[];setTurns:Dispatch<SetStateAction<AgentTurn[]>>}){
  const [models,setModels]=useState(false),[version,setVersion]=useState(0);
  return models?<AgentModels close={()=>setModels(false)} onChanged={()=>setVersion(v=>v+1)}/>:<AgentHost onClose={close}>{(display,header)=><AgentPanel headerControls={<>{display}{header}</>} onServiceChange={refreshAppServices} context={context} close={close} apply={async proposal=>{
    if(!['preparation','sql_tuning'].includes(proposal.type)){await requestAppAction(proposal);return;}
    await apply(proposal);
  }} readonly={busy} turns={turns} setTurns={setTurns} consumeRecommendation={()=>{}} openModels={()=>setModels(true)} modelsVersion={version} saveAnalysis={()=>{}} auto={false}/>}</AgentHost>;
}
