import { t } from '../../i18n';
import { useState, type Dispatch, type SetStateAction } from 'react';
import { AgentPanel, type AgentTurn } from './AgentPanel';
import { AgentModels } from './AgentModels';
import type { AgentProposal,ScreenContext } from './agentContext';
export function PreparationAgent({context,close,apply,busy,turns,setTurns}:{context:ScreenContext;close:()=>void;apply:(proposal:AgentProposal)=>Promise<void>;busy:boolean;turns:AgentTurn[];setTurns:Dispatch<SetStateAction<AgentTurn[]>>}){
  const [models,setModels]=useState(false),[version,setVersion]=useState(0);
  return models?<AgentModels close={()=>setModels(false)} onChanged={()=>setVersion(v=>v+1)}/>:<AgentPanel context={context} close={close} apply={async proposal=>{
    if(!['preparation','sql_tuning'].includes(proposal.type))throw new Error(t("이 화면에서는 전처리·SQL 제안만 적용할 수 있습니다."));
    await apply(proposal);
  }} readonly={busy} turns={turns} setTurns={setTurns} datasetChoices={[]} onDataset={()=>{}} consumeRecommendation={()=>{}} openModels={()=>setModels(true)} modelsVersion={version} saveAnalysis={()=>{}} auto={false} setAuto={()=>{}}/>;
}
