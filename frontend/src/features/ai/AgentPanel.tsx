import {dismissOnOutsideInteraction} from './dismissComposerPopup';
import {AgentObservationError} from './agentRunLifecycle';
import {AgentServiceReceipt} from './AgentServiceReceipt';
import {refreshAgentServices,acknowledgeAgentActions,canApplyAgentReply,hasPromptReceipt} from './agentReceipts';
import {AgentComposerControls} from './AgentComposerControls';
import {AgentTaskHistory} from './AgentTaskHistory';
import {answerAgentRun,requestAgentRun,waitAgentRun,type AgentRun} from './agentRuns';
import {nearConversationEnd} from './agentScroll';
import {AgentQuestion} from './AgentQuestion';
import type {UserAnswer} from './agentWorkflow';
import {useAgentModelSelection} from './useAgentModelSelection';
import {AgentProgress} from './AgentProgress';
import { t, tr, tx, useLocale } from '../../i18n';
import { useEffect, useId, useRef, useState, type Dispatch, type SetStateAction, type ReactNode } from 'react';
import { flushSync } from 'react-dom';
import { ImagePlus, Lightbulb, Settings2, Send, Sparkles, X } from 'lucide-react';
import {AgentMarkdown} from './AgentMarkdown';
import { AgentAnalysis } from './AgentAnalysis';
import { uuid, type Widget, type Job } from '../../types';
import { agentHistory, boardFingerprint, sameActionContext, mergeAgentProgress, agentScopeSummary, restoredConversationInput,agentTaskMemory,screenJobIds, pendingAgentQuestion } from './agentContext';
import { api, post, waitJob } from '../../api';
import type { AgentProposal, AgentReply, ScreenContext } from './agentContext';
import { useDialogFocus } from '../../useDialogFocus';
import '../../agent.css';
import { resizeComposer, submitOnEnter } from './agentComposer';
import { runAgentWorkflow } from './agentWorkflow';
import { useAgentPrompts } from './useAgentPrompts';
import { AgentSuggestions } from './AgentSuggestions';
import { insertPrompt, isPromptPilotScreen, promptContext, requestedPromptLanguage, promptRequestLanguage, type PromptItem, type PromptStage } from './agentPrompts';
import { selectedWorkspace } from '../home/workspaceUrl';
type AIModel = {id:string;name:string;scope:string;model:string;tags:string[];text_only:boolean;vision_status:string;has_api_key:boolean};
type AgentStatus={enabled:boolean;model:string|null;prompt_contract_version?:number;prompt_metrics_enabled?:boolean};
type PromptAttribution={item:PromptItem;scope:string;stage:PromptStage};
type PromptMetric='reveal'|'shown'|'chosen'|'completed'|'empty'|'failed';
type ResumeTask={message:string;context:ScreenContext;user_answers:UserAnswer[];model_id?:string};
export type AgentTurn = { promptAttribution?:PromptAttribution; completedPrompt?:boolean; restored?:boolean; priorHistory?:{role:'user'|'assistant';content:string}[]; context?:ScreenContext; resume?:ResumeTask; id?:string; error?:boolean; images?:string[]; role: 'user' | 'assistant'; content: string; reply?: AgentReply };
export function AgentPanel({ headerControls, onServiceChange, displayControls, openAnalysis, context, close, apply, readonly, recommendation, auto, saveAnalysis, turns, setTurns, openModels, modelsVersion, consumeRecommendation }: { headerControls?:ReactNode; onServiceChange?:(operations:string[])=>Promise<void>; displayControls?:ReactNode; openAnalysis?:(run:{id:string;dataset_id:string;method:string})=>void; context: ScreenContext; close: () => void; apply: (p: AgentProposal, target: 'builder' | 'board' | 'current', signal?:AbortSignal) => Promise<void>; readonly: boolean; consumeRecommendation:()=>void;openModels:()=>void;modelsVersion:number; turns:AgentTurn[];setTurns:Dispatch<SetStateAction<AgentTurn[]>>;saveAnalysis:(w:Widget) => void; recommendation?: { id: string; name: string; nonce: number }; auto: boolean; }) {
  const applyChanges=true;
  const [models,setModels] = useState<AIModel[]>([]), [images,setImages] = useState<string[]>([]), [imageBusy,setImageBusy] = useState(false);
  const {modelId,setModelId,modelReady,modelPreferenceFailed,retryModelPreference}=useAgentModelSelection();
  const [modelsLoading,setModelsLoading]=useState(true);
  const selectionReady=modelReady&&!modelsLoading;
  const selectedModelUnavailable=!modelsLoading&&!!modelId&&!models.some(model=>model.id===modelId);
  const composer=useRef<HTMLTextAreaElement>(null);
  const conversation = useRef<HTMLDivElement>(null);
  const followConversation = useRef(true);
  const [newResponse,setNewResponse] = useState(false);
  function showLatest(){followConversation.current=true;setNewResponse(false);const node=conversation.current;if(node)node.scrollTop=node.scrollHeight;}
  function trackConversation(){const node=conversation.current;if(!node)return;followConversation.current=nearConversationEnd(node);if(followConversation.current)setNewResponse(false);}
  const imageInput = useRef<HTMLInputElement>(null);
  const focus = useDialogFocus(()=>hide(),false);
  const [statusRetry,setStatusRetry] = useState(0);
  const [status, setStatus] = useState<AgentStatus|null>(null);
  const [waitingForAnalysis,setWaitingForAnalysis]=useState(false);
  const [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const [replyTarget,setReplyTarget]=useState<string>();
  const [drafts,setDrafts]=useState<Record<string,string>>({});
  const selectedQuestion=replyTarget ? pendingAgentQuestion(turns,replyTarget) : undefined;
  const pendingQuestion=selectedQuestion ?? pendingAgentQuestion(turns);
  const composerQuestion=pendingQuestion?.reply?.question;
  const message=drafts[composerQuestion?.id ?? ''] ?? '';
  function setDraft(questionId:string|undefined,value:string,onlyIfEmpty=false){
    const key=questionId ?? '';
    setDrafts(previous=>{
      if((onlyIfEmpty&&previous[key])||(previous[key] ?? '')===value)return previous;
      const next={...previous};
      if(value) next[key]=value;
      else delete next[key];
      return next;
    });
  }
  function writeAnswer(questionId:string){
    // Update the input’s description before focus announces the selected question.
    flushSync(()=>setReplyTarget(questionId));
    composer.current?.focus();
  }
  useEffect(() => {const node=conversation.current;if(!node)return;if(followConversation.current){node.scrollTop=node.scrollHeight;setNewResponse(false);}else setNewResponse(true);},[turns,busy,error]);
  useEffect(()=>{const element=composer.current;if(!element)return;const resize=()=>resizeComposer(element);resize();const observer=new ResizeObserver(resize);observer.observe(element);return()=>observer.disconnect();},[message,status?.enabled]);
  const activeRun=useRef<string|undefined>(undefined);
  const [stoppableRun,setStoppableRun]=useState<string>();
  const [stopping,setStopping]=useState(false);
  const stoppingRef=useRef(false);
  const submissionLocked=useRef(false);
  const controller = useRef<AbortController | null>(null), generation = useRef(0), seen = useRef(0);
  function hide(){generation.current++;controller.current?.abort();close();}
  const latest = useRef(context); latest.current = context;
  const actions = useRef({apply,readonly}); actions.current = {apply,readonly};
  useEffect(() => { const c = new AbortController(); api<AgentStatus>('/agent/status', {signal:c.signal}).then(setStatus).catch(e => {if (!c.signal.aborted) setError(e.message);}); return () => c.abort(); }, [statusRetry,modelsVersion]);
  useEffect(()=>()=>{controller.current?.abort();generation.current++;},[]);
  useEffect(() => {const c = new AbortController();setModelsLoading(true);api<{models:AIModel[]}>('/ai-models',{signal:c.signal}).then(result => {if(!c.signal.aborted)setModels(result.models || []);}).catch(() => {}).finally(()=>{if(!c.signal.aborted)setModelsLoading(false);});return () => c.abort();},[modelsVersion]);
  const uiLanguage=useLocale();
  const promptId=useId();
  const promptToggle=useRef<HTMLButtonElement>(null);
  const [suggestionsVisible,setSuggestionsVisible]=useState(false);
  const [insertFailed,setInsertFailed]=useState(false);
  const [composing,setComposing]=useState(false);
  const selectedPrompt=useRef<PromptAttribution|undefined>(undefined);
  const metricKeys=useRef(new Set<string>());
  const v2=status?.prompt_contract_version===2;
  const scopedPrompts=v2&&isPromptPilotScreen(context);
  const compact=scopedPrompts?promptContext(context):undefined;
  const workspace=selectedWorkspace();
  const promptScope=compact?JSON.stringify({workspace,readonly,...compact}):'';
  const currentPromptScope=useRef(promptScope);
  currentPromptScope.current=promptScope;
  const stage=compact?.stage;
  const completed=[...new Set(turns.flatMap(turn=>turn.completedPrompt&&turn.promptAttribution?.scope===promptScope?[turn.promptAttribution.item.id]:[]))].filter(id=>/^[a-f0-9]{32}$/.test(id)).slice(-24);
  const latestQuestion=turns.filter(turn=>turn.role==='user').at(-1)?.content??'';
  const responseLanguage=requestedPromptLanguage(latestQuestion);
  const requestLanguage=promptRequestLanguage(latestQuestion);
  const legacyContext={...context,prompt_scene:undefined,board:context.board?{...context.board,revision:undefined}:undefined};
  const modelRequest=modelId?{model_id:modelId}:{};
  const promptRequest=scopedPrompts?(compact?{contract_version:2,ui_language:uiLanguage,response_language:responseLanguage,request_language:requestLanguage,...compact,completed,...modelRequest}:undefined):
    {context:legacyContext,history:agentHistory(turns).slice(-6).map(turn=>({...turn,content:turn.content.slice(0,1500)})),readonly,has_images:images.length>0,...modelRequest};
  const canShowPrompts=!pendingQuestion&&!busy&&!imageBusy;
  const promptKey=promptRequest&&selectionReady&&!selectedModelUnavailable&&status?.enabled&&canShowPrompts?
    JSON.stringify({workspace,readonly,uiLanguage,modelsVersion,request:promptRequest}):'';
  const prompts=useAgentPrompts(promptKey,{open:suggestionsVisible,canRefresh:!message&&!composing});
  function promptMetric(event:PromptMetric,targetStage:PromptStage,key:string,latency?:number){
    if(!v2||!status?.prompt_metrics_enabled)return;
    const metricKey=JSON.stringify([event,key]);
    if(metricKeys.current.has(metricKey))return;
    metricKeys.current.add(metricKey);
    window.dispatchEvent(new CustomEvent('prism:next-question-metric',{detail:{event,stage:targetStage,duration_ms:latency}}));
  }
  useEffect(()=>{
    if(!promptKey||!stage)return;
    if(suggestionsVisible)promptMetric('reveal',stage,promptScope);
    if(!suggestionsVisible)return;
    if(prompts.status==='ready')promptMetric('shown',stage,promptScope,prompts.latency);
    if(prompts.status==='empty'||prompts.status==='failed')promptMetric(prompts.status,stage,promptScope,prompts.latency);
  },[promptKey,promptScope,stage,suggestionsVisible,status?.prompt_metrics_enabled,prompts.status,prompts.latency]);
  function closeSuggestions(restoreFocus=true){
    setSuggestionsVisible(false);
    setInsertFailed(false);
    if(restoreFocus)promptToggle.current?.focus();
  }
  useEffect(()=>{
    const toggle=promptToggle.current;
    if(!suggestionsVisible||!canShowPrompts||!toggle)return;
    const popup=toggle.ownerDocument.getElementById(promptId);
    if(!popup)return;
    return dismissOnOutsideInteraction(toggle,path=>path.includes(toggle)||path.includes(popup),()=>closeSuggestions(false));
  },[suggestionsVisible,canShowPrompts,promptId]);
  function choosePrompt(item:PromptItem){
    const input=composer.current;
    if(!input||!canShowPrompts||composing)return;
    const inserted=insertPrompt(input.value,item.text,input.selectionStart,input.maxLength);
    if(!inserted){setInsertFailed(true);return;}
    const sample=compact?.exploration_scope?.mode;
    selectedPrompt.current=stage&&item.action_id&&!input.value&&(!sample||sample==='all')?{item,scope:promptScope,stage}:undefined;
    if(stage&&item.action_id)promptMetric('chosen',stage,JSON.stringify([promptScope,item.id]));
    flushSync(()=>{setDraft(undefined,inserted.text);closeSuggestions(false);});
    input.focus();
    input.setSelectionRange(inserted.caret,inserted.caret);
  }
  const visionReady = models.some(m => m.vision_status === 'supported' && !m.text_only);
  async function attach(files:FileList|null) {
    if(!files?.length)return;setError('');setImageBusy(true);
    try {if(images.length + files.length > 4)throw new Error(t("이미지는 최대 4개까지 첨부할 수 있습니다."));
      const additions = await Promise.all(Array.from(files).map(file => {if(!['image/png','image/jpeg','image/webp','image/gif'].includes(file.type) || file.size > 2*1024*1024)throw new Error(t("이미지는 PNG·JPEG·WebP·GIF, 각 2 MiB 이하로 선택해 주세요."));return new Promise<string>((resolve,reject) => {const reader = new FileReader();reader.onload = () => resolve(String(reader.result));reader.onerror = () => reject(new Error(t("이미지를 읽을 수 없습니다.")));reader.readAsDataURL(file);});}));
      setImages(previous => [...previous,...additions].slice(0,4));
    }catch(e){setError(e instanceof Error ? e.message : t("이미지 첨부 실패"));}finally{setImageBusy(false);if(imageInput.current)imageInput.current.value='';}
  }
  async function dismissQuestion(id:string){
    if(busy||submissionLocked.current)return;
    submissionLocked.current=true;setBusy(true);const version=generation.current;
    const run=turns.find(turn=>turn.reply?.question?.id===id)?.reply?.run_id;
    try{
      if(run)await api(`/agent/runs/${run}/cancel`,post({}));
      setDraft(id,'');
      setTurns(previous=>previous.map(turn=>turn.reply?.question?.id===id?{...turn,reply:{...turn.reply,question:{...turn.reply.question,dismissed:true}}}:turn));
    }catch(error){setError(error instanceof Error?error.message:t('Application failed.'));}
    finally{if(version===generation.current){submissionLocked.current=false;setBusy(false);}}
  }

  async function send(value: string, override?: ScreenContext, questionId?:string) {
    const questionTurn=pendingAgentQuestion(turns,questionId);
    if(questionId&&!questionTurn)return;
    if(questionTurn?.reply?.question?.id.startsWith('approval-') && value!=='Approve' && value!=='Reject')return;
    if(questionTurn&&override)return;
    const sentImages=questionTurn||override?[]:images;
    const savedRun=questionTurn?.reply?.run_id;
    if ((!value.trim() && !sentImages.length) || busy || submissionLocked.current || imageBusy || !status?.enabled || (!savedRun&&!selectionReady)) return;
    if(!savedRun&&selectedModelUnavailable){setError(t('Previously selected model is unavailable; choose a model.'));return;}
    if(sentImages.length && !(modelId ? models.some(m => m.id === modelId && m.vision_status === 'supported' && !m.text_only) : visionReady)){setError(t("이미지 지원이 확인된 모델을 선택해 주세요."));return;}
    if(!questionTurn?.reply?.run_id&&questionTurn?.resume&&!sameActionContext(questionTurn.resume.context,latest.current)){setError(t('The screen changed. Cancel the pending question and start a new task.'));return;}
    const selected=selectedPrompt.current;
    const attribution=questionTurn?questionTurn.promptAttribution:
      !override&&!sentImages.length&&selected?.item.text===value&&selected.scope===currentPromptScope.current?selected:undefined;
    if(!questionTurn&&!override)selectedPrompt.current=undefined;
    value = value.trim() || t("첨부 이미지를 분석해 주세요.");
    submissionLocked.current=true;activeRun.current=undefined;setStoppableRun(undefined);
    const version = ++generation.current, c = new AbortController(); controller.current = c; setBusy(true); setError(''); if(!override)setDraft(questionTurn?.reply?.question?.id,'');
    const responseId=uuid();
    let resumeInfo:ResumeTask|undefined;
    let answerAccepted=false;
    const markAnswered=()=>{
      answerAccepted=true;
      setTurns(previous=>previous.map(turn=>turn.id===questionTurn?.id&&turn.reply?.question?{...turn,reply:{...turn.reply,question:{...turn.reply.question,answered:value}}}:turn));
    };
    const observeRun=(id:string)=>{
      if(version===generation.current&&!c.signal.aborted){activeRun.current=id;setStoppableRun(id);}
    };
    const record=(reply:AgentReply,settled=false)=>{
      if(version!==generation.current||c.signal.aborted)return;
      // The server may echo the accepted question in a polling checkpoint.
      if(answerAccepted&&reply.question&&reply.question.id===questionTurn?.reply?.question?.id){
        reply={...reply,question:undefined};
      }
      const completedPrompt=!!(settled&&attribution&&attribution.scope===currentPromptScope.current&&hasPromptReceipt(reply,attribution.item));
      if(completedPrompt&&attribution&&reply.run_id)promptMetric('completed',attribution.stage,`${reply.run_id}:${attribution.item.id}`);
      const turn:AgentTurn={id:responseId,role:'assistant',content:reply.message,reply,context:resumeInfo?.context,resume:reply.question?resumeInfo:undefined,promptAttribution:attribution,completedPrompt};
      setTurns(previous=>previous.some(turn=>turn.id===responseId)?previous.map(prior=>prior.id===responseId?turn:prior):[...previous,turn]);
    };
    const liveProgress=(events:NonNullable<AgentReply['progress']>)=>{if(version===generation.current&&!c.signal.aborted)setTurns(previous=>previous.some(turn=>turn.id===responseId)?previous.map(turn=>turn.id===responseId?{...turn,reply:{...mergeAgentProgress(turn.reply,events),run_id:activeRun.current}}:turn):[...previous,{id:responseId,role:'assistant',content:'',reply:{...mergeAgentProgress(undefined,events),run_id:activeRun.current}}]);};
    setWaitingForAnalysis(false);
    setTurns(old => [...old, {role:'user',content:questionTurn?.reply?.question?.id.startsWith('approval-')?t(value):value,images:sentImages}]);
    try {
      const initialScreen=questionTurn?.resume?.context || override || latest.current;
      const memory=agentTaskMemory(override?[]:turns,initialScreen);
      const sentContext={...initialScreen,prompt_scene:undefined,analysis_job_ids:questionTurn
        ? screenJobIds(initialScreen,[...(initialScreen.analysis_job_ids||[]),...(questionTurn.reply?.analysis_jobs?.map(job=>job.id)||[])])
        : memory.analysis_job_ids};
      const question=questionTurn?.reply?.question;
      const answers=[...(questionTurn?.resume?.user_answers||[])];
      if(question)answers.push({question_id:question.id,question:question.question,answer:value});
      const goal=questionTurn?.resume?.message||value;
      resumeInfo={message:goal,context:sentContext,user_answers:answers,model_id:questionTurn?.resume?.model_id||modelId||undefined};
      let reply:AgentReply;
      if(savedRun&&question){
        reply=await answerAgentRun(savedRun,question.id,value,c.signal,()=>{
          markAnswered();
          observeRun(savedRun);
        },partial=>liveProgress(partial.progress||[]));
      }else{
        const summary=questionTurn?.reply?.task_summary||memory.task_summary;
        reply=await runAgentWorkflow({message:goal,task_references:questionTurn?.reply?.task_references||memory.task_references,
          task_summary:summary,user_answers:answers,context:sentContext,history:agentHistory(turns,summary),
          apply_changes:applyChanges&&!readonly&&!override,app_changes:!override,model_id:resumeInfo.model_id,images:sentImages,
          ...(attribution?{prompt_receipt:true}:{})},{
          request:(body,onProgress)=>{setWaitingForAnalysis(false);return requestAgentRun(body,responseId,c.signal,partial=>onProgress?.(partial.progress||[]),observeRun);},
          liveProgress,
          ensureCurrent:()=>{c.signal.throwIfAborted();if(!sameActionContext(initialScreen,latest.current))throw new Error(t('The screen changed or automatic application is unavailable. Review and apply the proposal manually.'));},
          progress:partial=>{setWaitingForAnalysis(true);record({...partial,message:t('Analysis running; the agent will continue automatically.')});},
          wait:async id=>{try{await waitJob(await api<Job>(`/jobs/${id}`,{signal:c.signal}),undefined,c.signal);}catch(error){c.signal.throwIfAborted();const job=await api<Job>(`/jobs/${id}`,{signal:c.signal});if(!['failed','cancelled'].includes(job.status))throw error;}}
        });
      }
      if (version === generation.current) { activeRun.current=undefined;setStoppableRun(undefined);await refreshAgentServices(reply,onServiceChange); if(!questionTurn&&!override)setImages([]); reply.proposals = reply.proposals.map(p => ({...p,baseline:sentContext.board ? boardFingerprint(sentContext.board) : undefined,chartBaseline:JSON.stringify(sentContext.chart),builderBaseline:JSON.stringify(sentContext.builder_batch),preparationBaseline:JSON.stringify(sentContext.preparation)})); const requestedActions=reply.proposals.filter(p=>p.execution==='apply'&&!reply.task_state&&!reply.observation_lost);
        for(const proposal of requestedActions){
          try {
            if(!applyChanges||(actions.current.readonly&&proposal.type!=='app_action')||override||requestedActions.length!==1||!sameActionContext(sentContext,latest.current))throw new Error(t('The screen changed or automatic application is unavailable. Review and apply the proposal manually.'));
            await actions.current.apply(proposal,'current',c.signal);proposal.applied=true;
          } catch(error){proposal.application_error=error instanceof Error?error.message:t('Application failed.');}
        }
        await acknowledgeAgentActions(reply,(id,ids)=>api<AgentRun>(`/agent/runs/${id}/complete`,post({application_ids:ids})));
        if(reply.question&&resumeInfo)resumeInfo.model_id=reply.model_id||resumeInfo.model_id;
        record(reply,true);
        if(questionTurn?.reply?.question&&!answerAccepted)markAnswered(); } }
    catch(e) {if (!c.signal.aborted && version === generation.current) {if(e instanceof AgentObservationError){record(e.reply);if(!questionTurn&&!override)setImages([]);return;}const content=e instanceof Error?e.message:t("응답 실패");setTurns(previous=>previous.some(turn=>turn.id===responseId)?previous.map(turn=>turn.id===responseId?{...turn,error:true,content}:turn):[...previous,{id:responseId,role:'assistant',error:true,content}]);if(!override&&!answerAccepted)setDraft(questionTurn?.reply?.question?.id,value,true);}}
    finally {if (version === generation.current) {activeRun.current=undefined;setStoppableRun(undefined);submissionLocked.current=false;setBusy(false);}}
  }
  async function cancelRun(run?:AgentRun){
    const id=run?.id||activeRun.current;
    if(!id||stoppingRef.current)return;
    // Disabling Stop can move focus to the document body.
    const input=composer.current,invoker=input?.ownerDocument.activeElement;
    const restoreComposer=!run&&!!invoker&&!!input?.form?.contains(invoker);
    stoppingRef.current=true;setStopping(true);setError('');
    try{
      const result=await api<{id:string;state:string}>(`/agent/runs/${id}/cancel`,post({}));
      if(result.state!=='cancelled')return;
      setTurns(previous=>previous.some(turn=>turn.reply?.run_id===id)?previous.map(turn=>turn.reply?.run_id===id?{...turn,reply:{...turn.reply,task_state:'cancelled',task_error:undefined,question:turn.reply.question?{...turn.reply.question,dismissed:true}:undefined}}:turn):[...previous,{id:uuid(),role:'assistant',content:'',reply:{message:'',proposals:[],tools:[],model:'',run_id:id,task_state:'cancelled'}}]);
      if(id===activeRun.current){generation.current++;controller.current?.abort();activeRun.current=undefined;setStoppableRun(undefined);submissionLocked.current=false;setBusy(false);if(restoreComposer&&input&&(input.ownerDocument.activeElement===invoker||input.ownerDocument.activeElement===input.ownerDocument.body))input.focus();}
    }finally{stoppingRef.current=false;setStopping(false);}
  }
  async function openRun(run:AgentRun){
    if(busy)return;
    const c=new AbortController(),version=++generation.current;controller.current=c;activeRun.current=run.id;setStoppableRun(run.id);setBusy(true);setError('');
    try{
      run=await api<AgentRun>(`/agent/runs/${run.id}`,{signal:c.signal});
      setTurns(previous=>[...previous,...restoredConversationInput(previous,run)]);
      const showProgress=(partial:AgentReply)=>{
        if(version!==generation.current||c.signal.aborted)return;
        setTurns(previous=>[...previous.filter(turn=>turn.reply?.run_id!==run.id),{id:run.id,role:'assistant',restored:true,context:run.request.context,content:partial.message||'',reply:{...partial,message:partial.message||'',proposals:partial.proposals||[],tools:partial.tools||[],model:partial.model||'',run_id:run.id}}]);
      };
      const reply=await waitAgentRun(run,c.signal,showProgress);
      if(version!==generation.current)return;
      activeRun.current=undefined;setStoppableRun(undefined);
      await refreshAgentServices(reply,onServiceChange);
      if(run.state==='cancelled'&&reply.question)reply.question={...reply.question,dismissed:true};
      // Recovered work is reviewed against its original screen before application.
      reply.proposals=(reply.proposals||[]).map(p=>({...p,applied:!!p.applied,baseline:run.request.context.board?boardFingerprint(run.request.context.board):undefined,chartBaseline:JSON.stringify(run.request.context.chart),builderBaseline:JSON.stringify(run.request.context.builder_batch),preparationBaseline:JSON.stringify(run.request.context.preparation)}));
      setTurns(previous=>[...previous.filter(turn=>turn.reply?.run_id!==run.id),{id:run.id,role:'assistant',restored:true,context:run.request.context,content:reply.message,reply,resume:reply.question?{message:run.request.message,context:run.request.context,user_answers:run.request.user_answers||[],model_id:run.request.model_id}:undefined}]);
    }catch(error){if(!c.signal.aborted&&version===generation.current){
      if(error instanceof AgentObservationError)setTurns(previous=>[...previous.filter(turn=>turn.reply?.run_id!==run.id),{id:run.id,role:'assistant',restored:true,context:run.request.context,content:error.reply.message,reply:error.reply}]);
      else setError(error instanceof Error?error.message:t('Application failed.'));
    }}
    finally{if(version===generation.current){activeRun.current=undefined;setStoppableRun(undefined);setBusy(false);}}
  }
  async function applyManually(proposal:AgentProposal,target:'builder'|'board') {
    const owner=turns.find(turn=>turn.reply?.proposals.includes(proposal))?.reply;
    if(busy||proposal.applied||!canApplyAgentReply(owner,readonly,proposal.type))return;
    const version=++generation.current,c=new AbortController();controller.current=c;
    setBusy(true);setError('');
    try {await actions.current.apply(proposal,target,c.signal);proposal.applied=true;delete proposal.application_error;const reply=turns.find(turn=>turn.reply?.proposals.includes(proposal))?.reply;if(reply){const receipt={...reply,proposals:[{...proposal,execution:'apply' as const}]};await acknowledgeAgentActions(receipt,(id,ids)=>api<AgentRun>(`/agent/runs/${id}/complete`,post({application_ids:ids})));reply.application_ack_error=receipt.application_ack_error;reply.applied_assets=receipt.applied_assets;reply.task_references=receipt.task_references;}}
    catch(error){proposal.application_error=error instanceof Error?error.message:t('Application failed.');}
    finally {setTurns(previous=>[...previous]);if(version===generation.current)setBusy(false);}
  }
  useEffect(()=>{
    if(!recommendation||seen.current===recommendation.nonce||!status?.enabled||!selectionReady||selectedModelUnavailable)return;
    if(auto&&(busy||pendingQuestion||imageBusy||submissionLocked.current))return;
    seen.current=recommendation.nonce;
    const text=tr`${recommendation.name} 데이터의 차트와 주요 컬럼을 추천해 주세요.`;
    if(auto)void send(text,{page:'data',dataset_id:recommendation.id,text:tr`새로 등록한 데이터셋: ${recommendation.name}. 이 데이터셋의 메타데이터를 확인해 추천해 주세요.`});
    else setDraft(undefined,text,true);
    consumeRecommendation();
  },[recommendation,status,auto,selectionReady,selectedModelUnavailable,busy,pendingQuestion,imageBusy]);
  return <aside ref={focus} tabIndex={-1} className="agent-panel" role="complementary" aria-label={t("AI 에이전트")}><header><div><span className="eyebrow">{t("데이터 분석 도우미")}</span><h2><Sparkles size={20}/>{t("AI 에이전트")}</h2></div><div className="button-row">{headerControls}<button className="icon-button" aria-label={t("에이전트 닫기")} title={t("채팅 숨기기 · Esc (대화 유지)")} onClick={hide}><X size={19}/></button></div></header>
    <AgentTaskHistory busy={busy} onOpen={openRun} onResume={async run=>{await api(`/agent/runs/${run.id}/resume`,post({}));await openRun(run);}} onCancel={cancelRun} onDelete={async run=>{await api(`/agent/runs/${run.id}`,{method:'DELETE'});setTurns(previous=>previous.filter(turn=>turn.reply?.run_id!==run.id));}}/>
    {!status ? <p role="status">{t("AI 연결 상태 확인 중…")}</p> : !status.enabled ? <div className="agent-empty" role="status"><Sparkles/><h3>{t("AI 연결 설정이 필요합니다")}</h3><p>{t("모델 설정에서 사용할 AI 모델을 연결하세요. 접근 권한이 없으면 관리자에게 요청하세요.")}</p><button type="button" className="button primary" onClick={openModels}><Settings2 size={15}/>{t("AI 모델 설정")}</button></div> : <><div ref={conversation} onScroll={trackConversation} className="agent-conversation" role="log" aria-live="polite" aria-relevant="additions" aria-busy={busy}>{modelPreferenceFailed&&<article className="agent-turn agent-turn-error" role="alert"><p>{t('AI model preference could not be loaded. Retry or choose a model.')}</p><button type="button" className="text-button" onClick={retryModelPreference}>{t('다시 시도')}</button></article>}{!turns.length && <div className="agent-empty"><Sparkles/><h3>{t("어떤 발견을 도와드릴까요?")}</h3><p>{t("Ask to create or edit charts and dashboards in this workspace. Recommendations remain proposals; explicit changes can be applied automatically.")}</p></div>}{turns.map((turn,i) => <article key={i} className={`agent-turn ${turn.role}${turn.error?' agent-turn-error':''}`} role={turn.error?'alert':undefined}><small>{turn.error?t('응답 실패'):turn.role === 'user' ? t("나") : t("AI 에이전트")}</small><AgentMarkdown>{!turn.error&&turn.reply?.application_reason==='output_limit'?t('The model server stopped at its output limit. Try a smaller task or check the server output settings.'):turn.reply&&['Change declined.','Approved operation completed.','Approved job submitted. Check job status for completion.'].includes(turn.content)?t(turn.content):turn.content}</AgentMarkdown>{turn.reply&&<AgentServiceReceipt reply={turn.reply}/>}{turn.reply?.observation_lost&&<p role="status" className="small-note">{t('Task observation stopped. The server may still be working. Open recent tasks instead of resubmitting the same goal.')}</p>}{turn.reply?.task_state&&<p role="status" className="small-note">{t(turn.reply.task_state==='paused'?'Task paused. Completed results are kept.':'Task cancelled. Completed results are kept.')}</p>}{turn.reply?.task_error&&<details><summary>{t('Task details')}</summary><p>{t(turn.reply.task_error)}</p></details>}{turn.reply?.ui_refresh_error&&<p role="alert" className="small-note">{t('The change was saved, but the screen could not refresh. Reload the page; do not repeat the change.')}</p>}{turn.reply?.application_ack_error&&<p role="status" className="small-note">{t('The screen was updated, but recording the task receipt failed. Keep this result and check recent tasks.')}</p>}{turn.reply?.question&&<AgentQuestion question={turn.reply.question} busy={busy||!!turn.reply.task_state||!!turn.reply.observation_lost} onWrite={()=>writeAnswer(turn.reply!.question!.id)} onAnswer={answer=>void send(answer,undefined,turn.reply!.question!.id)} onDismiss={()=>dismissQuestion(turn.reply!.question!.id)}/>} {turn.images?.length ? <div className="agent-attachments">{turn.images.map((src,j) => <img key={j} src={src} alt={tr`사용자가 첨부한 이미지 ${j+1}`}/>)}</div> : null}{turn.reply?.model && <details className="agent-model-note"><summary>{t("응답 모델")}</summary><p>{turn.reply.model}{turn.reply.provider_model&&turn.reply.provider_model!==turn.reply.model&&<span> · {t('Provider-reported model')}: {turn.reply.provider_model}</span>}{turn.reply.model_rationale ? ` · ${turn.reply.model_rationale}` : ''}</p></details>}{turn.reply?.progress?.length ? <AgentProgress events={turn.reply.progress} settled={!!(turn.reply.observation_lost||turn.reply.task_state||turn.reply.service_changes?.length||turn.reply.proposals?.some(proposal=>proposal.applied))} questionSettled={!!(turn.reply.question?.answered||turn.reply.question?.dismissed)}/> : turn.reply?.tools?.length ? <details><summary>{tx("사용한 도구 {0}개",[turn.reply.tools.length])}</summary>{turn.reply.tools.map((t,j) => <p key={j}><strong>{t.name}</strong> · {t.summary}</p>)}</details> : null}{turn.reply?.application_reason==='tool_validation_failed'&&<details className="agent-model-note"><summary>{t('Workspace application details')}</summary><p>{t('The requested action failed tool validation. Review the tool trace or provide the missing settings.')}</p></details>}{turn.reply?.proposals?.map((p,j) => <section className="agent-proposal" key={j}><small>{p.applied?t('Applied change'):p.type === 'app_action'?t('App navigation'):p.type === 'preparation' ? t("전처리 워크플로우 제안") : p.type === 'sql_tuning' ? t("SQL 튜닝 제안") : p.type === 'dashboard' ? t("새 대시보드 제안") : p.type === 'set_filters' ? t("연동 필터 제안") : p.type.startsWith('update_') ? t("수정 제안 · 적용 전 확인") : t("차트 제안")}</small><h3>{p.title}</h3>{p.reason&&<AgentMarkdown>{t(p.reason)}</AgentMarkdown>}{(p.type==='preparation'||p.type==='sql_tuning')&&<><p className="small-note">{p.validation}</p><details><summary>{t("제안 설정·코드 확인")}</summary><pre>{p.sql||JSON.stringify(p.recipe,null,2)}</pre></details>{p.notes?.map((note,i)=><AgentMarkdown key={i}>{note}</AgentMarkdown>)}</>}{p.type === 'set_filters' && <p className="small-note">{t("대시보드 연동 필터 · 같은 데이터셋 위젯 전체 적용")}</p>}<ul>{p.charts.map((c,k) => <li key={k}>{c.title} · {c.kind}</li>)}{p.analysis_widgets?.map((item,k)=><li key={`analysis-${k}`}>{item.title} · {t('분석')}</li>)}</ul>{!!p.filters?.length && <pre>{JSON.stringify(p.filters,null,2)}</pre>}{p.type.startsWith('update_') && <details><summary>{t("변경할 설정 확인")}</summary><pre>{JSON.stringify({charts:p.charts,widget_updates:p.widget_updates},null,2)}</pre></details>}{p.applied&&<p role="status" className="agent-action-status">{t('Applied to the workspace.')}</p>}{p.application_error&&<p role="alert">{p.application_error}</p>}{!p.applied&&<div className="button-row">{p.type === 'chart' && <button className="button" disabled={!canApplyAgentReply(turn.reply,readonly,p.type)||busy||p.applied} onClick={() => void applyManually(p,'builder')}>{t("차트 빌더에서 열기")}</button>}<button className="button primary" disabled={!canApplyAgentReply(turn.reply,readonly,p.type)||busy||p.applied} onClick={() => void applyManually(p,'board')}>{p.type === 'app_action'?t('Open requested screen'):p.type === 'preparation' ? t("전처리 설정 적용") : p.type === 'sql_tuning' ? t("SQL 검토 패널에서 열기") : p.type === 'dashboard' ? t("새 대시보드 만들기") : p.type === 'set_filters' ? t("연동 필터 적용") : p.type.startsWith('update_') ? t("수정 적용") : t("미배치 위젯에 추가")}</button></div>}</section>)}{turn.reply?.analysis_jobs?.map(job => <AgentAnalysis open={openAnalysis} key={job.id} job={job} readonly={readonly} save={saveAnalysis}/>)}</article>)}{error&&<article className="agent-turn agent-turn-error" role="alert"><small>{t("응답 실패")}</small><p>{error}</p></article>}{busy && <p role="status" className="agent-thinking">{waitingForAnalysis?t('Analysis running; the agent will continue automatically.'):t('Agent is working…')}</p>}</div>{newResponse&&<button type="button" className="button agent-new-response" onClick={showLatest}>{t('New response · jump to latest')}</button>}{readonly && <p className="small-note">{t("조회 권한에서는 제안을 적용할 수 없습니다.")}</p>}<form onKeyDownCapture={event=>{if(event.key==='Escape'&&!event.nativeEvent.isComposing&&event.nativeEvent.keyCode!==229&&suggestionsVisible&&canShowPrompts){event.preventDefault();event.stopPropagation();closeSuggestions();}}} onSubmit={e => {e.preventDefault(); void send(message,undefined,composerQuestion?.id);}}>
      <AgentComposerControls suggestionControl={!pendingQuestion&&!busy?<button ref={promptToggle} type="button" className="button agent-next-question" aria-expanded={suggestionsVisible&&canShowPrompts} aria-controls={promptId} disabled={imageBusy} onClick={()=>{if(suggestionsVisible)closeSuggestions();else{prompts.requestNow();setSuggestionsVisible(true);}}}><Lightbulb size={14} aria-hidden="true"/>{t('다음 질문')}</button>:undefined} scopeDescription={agentScopeSummary(context)} models={models} value={modelId} onChange={setModelId} hasImages={!pendingQuestion&&images.length>0} disabled={busy||!!pendingQuestion} onManage={openModels} displayControls={displayControls}/>
      {suggestionsVisible&&canShowPrompts&&<AgentSuggestions id={promptId} status={scopedPrompts&&!compact&&!context.prompt_scene?.waiting?'empty':prompts.status==='idle'&&!selectionReady?'loading':prompts.status} items={prompts.items} draft={!!message} waiting={scopedPrompts&&!!context.prompt_scene?.waiting} modelUnavailable={selectedModelUnavailable||modelPreferenceFailed} insertFailed={insertFailed} close={closeSuggestions} retry={()=>prompts.requestNow(true)} openModels={openModels} choose={choosePrompt}/>}
      <label className="visually-hidden" htmlFor="agent-message">{t("에이전트에게 질문")}</label>{selectedQuestion&&composerQuestion&&<div className="agent-answer-target" id="agent-answer-target" title={composerQuestion.question}>{composerQuestion.question}</div>}<textarea disabled={!!composerQuestion?.id.startsWith('approval-')} ref={composer} id="agent-message" aria-describedby={selectedQuestion?'agent-answer-target':composerQuestion?`agent-question-${composerQuestion.id}`:undefined} value={message} maxLength={pendingQuestion?4000:8000} rows={1} onKeyDown={event=>{if(event.key==='Enter'&&event.altKey&&!event.nativeEvent.isComposing&&event.nativeEvent.keyCode!==229){event.preventDefault();const input=event.currentTarget;if(input.value.length-(input.selectionEnd-input.selectionStart)<(pendingQuestion?4000:8000)){input.setRangeText('\n',input.selectionStart,input.selectionEnd,'end');if(!composerQuestion)selectedPrompt.current=undefined;setDraft(composerQuestion?.id,input.value);}}else if(submitOnEnter({key:event.key,shiftKey:event.shiftKey,altKey:event.altKey,isComposing:event.nativeEvent.isComposing,keyCode:event.nativeEvent.keyCode})){event.preventDefault();void send(message,undefined,composerQuestion?.id);}}} onCompositionStart={()=>setComposing(true)} onCompositionEnd={()=>setComposing(false)} onChange={e => {if(!composerQuestion)selectedPrompt.current=undefined;setDraft(composerQuestion?.id,e.target.value);}} placeholder={t(composerQuestion?.id.startsWith('approval-')?'Use the approval buttons above.':pendingQuestion?'Type your answer…':'현재 데이터에서 무엇을 살펴볼까요?')}/><div className="agent-attachments">{!pendingQuestion&&images.map((src,i) => <div key={i}><img src={src} alt={tr`첨부 이미지 ${i+1}`}/><button type="button" className="icon-button" aria-label={tr`첨부 이미지 ${i+1} 제거`} disabled={busy} onClick={() => setImages(previous => previous.filter((_,j) => j!==i))}><X size={12}/></button></div>)}</div><input ref={imageInput} type="file" className="visually-hidden" accept="image/png,image/jpeg,image/webp,image/gif" multiple disabled={!!pendingQuestion} onChange={e => void attach(e.target.files)} aria-label={t("채팅 이미지 첨부")}/><div className="button-row">{!pendingQuestion&&<button type="button" className="button" disabled={busy || imageBusy || !visionReady || images.length>=4} title={!visionReady ? t("모델 관리에서 이미지 지원 모델을 등록해 주세요.") : t("최대 4개 · 각 2 MiB")} onClick={() => imageInput.current?.click()}><ImagePlus size={14}/>{t("이미지")}</button>}<small>{!pendingQuestion&&images.length ? tr`${images.length}개 첨부` : t("화면 맥락은 텍스트로 전달")}</small>{busy ? <button type="button" className="button" disabled={!stoppableRun||stopping} onClick={() => {void cancelRun().catch(error=>setError(error instanceof Error?error.message:t('Application failed.')));}}>{t("Stop task")}</button> : <button className="button primary" disabled={!!composerQuestion?.id.startsWith('approval-') || (!message.trim() && (!!pendingQuestion || !images.length)) || imageBusy || (!pendingQuestion?.reply?.run_id&&(!selectionReady||selectedModelUnavailable))}><Send size={14}/>{t("보내기")}</button>}</div></form></>}{error&&!status?.enabled && <div className="agent-conversation"><article className="agent-turn agent-turn-error" role="alert"><p>{error} {message && t("질문을 다시 보내 재시도할 수 있습니다.")}</p>{!status && <button className="button" onClick={() => {setError('');setStatusRetry(n => n+1);}}>{t("연결 다시 확인")}</button>}</article></div>}</aside>;
}
