import type {RelatedFilter} from '../relationships/model';
import type {PromptReceipt} from './agentReceipts';
import type {AgentProgressEvent} from './AgentProgress';
import { t,tr,locale,timezone } from '../../i18n';
import { placementSize, planWidgetGrid, widgetRect } from '../../canvasLayout';
import type { AnalysisResult, Board, ChartConfig, CrossFilter, Dataset, AnalysisConfig, CanvasRect, VisibleAnalysisReference, Widget } from '../../types';
export type AnalysisGuidanceContext={node_id:string;answers:Record<string,string>};
export type BuilderBatchContext={charts:ChartConfig[];active_index:number;mode?:'template'|'collection'};
export type ChartDisplayScope = {board_id:string; widget_id:string; dataset_id:string; cross_filters:CrossFilter[]; related_filters:RelatedFilter[]; relationship_revision?:number};
export type ExplorationFocus={datasetId:string;tab:'preview'|'distribution'|'schema'|'summary';selection:'explicit'|'default'|'none';column?:string;scope?:{mode:'random'|'all'|'first'|'last';row_limit:number}};
export type UploadFocus={workspace:string;datasetId:string;version:string;page:'management'|'builder'};
export type ChartPromptEvidence={board_id:string;widget_id:string;dataset_id:string;scope:string;config:string;state:'pending'|'ready'|'failed';receipt?:string};
export type PromptScene={waiting?:boolean;chart_state?:'pending'|'ready'|'failed';chart_receipt?:string;board_revision?:number;stage:'dataset_exploration'|'analysis_result'|'dashboard_chart';selection:'explicit'|'default'|'none';column?:string;exploration_tab?:ExplorationFocus['tab'];exploration_scope?:ExplorationFocus['scope']};
export type ScreenContext = { prompt_scene?:PromptScene; chart_display_scope?:ChartDisplayScope; visible_analysis?:VisibleAnalysisReference; analysis_guidance?:AnalysisGuidanceContext; builder_batch?:BuilderBatchContext; analysis_category?:string;navigation_path?:string[]; preparation?:{recipe:Record<string,unknown>;selected_node:string}; page: string; dataset_version?:string; dataset_id?: string; board_id?: string; text: string; board?: {id:string;name:string;ui_fingerprint?:string;revision?:number;widgets:{id:string;kind:string;datasetId:string;placed?:boolean;config:ChartConfig;layout?:CanvasRect}[]}; filters?:CrossFilter[]; analysis_config?:AnalysisConfig; widget_id?:string; chart?:ChartConfig; scope?:'main'|'chart'; analysis_job_ids?:string[] };
type WidgetLayoutPatch = Partial<CanvasRect>;
export type AgentProposal = { application_id?:string; chart_dataset_ids?:string[];widget_layouts?:(WidgetLayoutPatch|null)[];report_notes?:string[];analysis_widgets?:{dataset_id?:string|null;job_id:string;title:string;view:'summary'|'plot'|'table';table_index:number;column_index?:number|null;diagnostic_key?:VisibleAnalysisReference['diagnostic_key']|null;config:ChartConfig}[]; execution?:'apply'; applied?:boolean; application_error?:string; app_action?:{dialog?:string;page:string;settings:string;dataset_id?:string|null;board_id?:string|null;analysis_category?:string;analysis_guidance?:{answers:Record<string,string>}|null;analysis_method?:string|null}; type: 'app_action' | 'preparation' | 'sql_tuning' | 'chart' | 'dashboard' | 'update_chart' | 'update_dashboard' | 'set_filters'; recipe?:Record<string,unknown>;sql?:string;validation?:string;notes?:string[];preparationBaseline?:string;board_id?:string; widget_id?:string; revision?:number|null; filters?:CrossFilter[]; widget_updates?:{widget_id:string;title?:string|null;text?:string|null;config?:ChartConfig;layout?:WidgetLayoutPatch|null;placed?:boolean}[]; baseline?:string; chartBaseline?:string;builderBaseline?:string; title: string; reason: string; dataset_id: string; charts: ChartConfig[] };
export type AgentReply = { prompt_receipts?:PromptReceipt[]; applied_assets?:{kind:"dashboard";id:string;revision?:number}[]; observation_lost?:boolean;service_jobs?:{id:string;kind?:string;status:string}[]; task_state?:'paused'|'cancelled';task_error?:string; ui_refresh_error?:boolean;application_ack_error?:boolean; service_changes?:string[]; task_references?:Record<string,unknown>; run_id?:string; task_summary?:string;question?:{id:string;question:string;options:string[];reason:string;answered?:string;dismissed?:boolean}; progress?:AgentProgressEvent[]; continuation?:{job_ids:string[];round:number}; application_reason?:'no_action_tool'|'tool_validation_failed'|'output_limit'|null; message: string; proposals: AgentProposal[]; tools: { name: string; summary: string }[]; model: string; model_id?:string;provider_model?:string|null;model_rationale?:string; analysis_jobs?: {id:string;kind:string;status:string;dataset_id:string;method:string}[] };
type ContextDescription = {
  dataset: {id:string;name?:string;rows?:number;columns?:{name:string;dtype:string}[];metadata_pending?:boolean}|null;
  board?:{id:string;title:string;readonly:boolean;widgets:unknown[]};
  [key:string]:unknown;
};
/** Reduce complete records before serialization; never cut JSON or a column name in half. */
export function boundedContextText(description:ContextDescription) {
  const originalColumns=description.dataset?.columns?.length||0;
  const originalWidgets=description.board?.widgets.length||0;
  const value={...description,dataset:description.dataset?{...description.dataset,columns:description.dataset.columns?.slice(0,350)}:null,
    board:description.board?{...description.board,widgets:description.board.widgets.slice(0,80)}:undefined,
    metadata_tools:['workspace_metadata','dataset_metadata'],omitted_columns:0,omitted_widgets:0};
  function serialize(){
    value.omitted_columns=originalColumns-(value.dataset?.columns?.length||0);
    value.omitted_widgets=originalWidgets-(value.board?.widgets.length||0);
    return JSON.stringify(value);
  }
  let text=serialize();
  while(text.length>16000&&((value.dataset?.columns?.length||0)+(value.board?.widgets.length||0)>0)){
    if(value.dataset?.columns?.length)value.dataset.columns=value.dataset.columns.slice(0,Math.floor(value.dataset.columns.length/2));
    if(value.board?.widgets.length)value.board.widgets=value.board.widgets.slice(0,Math.floor(value.board.widgets.length/2));
    text=serialize();
  }
  if(text.length<=16000)return text;
  // Large filters/chart parameters remain intact in the separate structured fields.
  return JSON.stringify({page:description.page,scope:description.scope,widget_id:description.widget_id,
    dataset:value.dataset?{id:value.dataset.id,name:value.dataset.name?.slice(0,200),rows:value.dataset.rows,metadata_pending:value.dataset.metadata_pending}:null,
    board:value.board?{id:value.board.id,title:value.board.title.slice(0,120),readonly:value.board.readonly}:undefined,
    omitted_columns:originalColumns,omitted_widgets:originalWidgets,metadata_tools:value.metadata_tools,
    details_in:['chart','builder_batch','filters','board','analysis_config','analysis_guidance'],description_reduced:true});
}
/** The screen sends only bounded graph identifiers, never question prose or raw values. */
function boundedAnalysisGuidance(value:AnalysisGuidanceContext|undefined):AnalysisGuidanceContext|undefined {
  if(!value||typeof value.node_id!=='string'||!value.node_id||value.node_id.length>80||!value.answers||typeof value.answers!=='object'||Array.isArray(value.answers))return undefined;
  const answers=Object.entries(value.answers);
  if(answers.length>12||answers.some(([key,answer])=>!key||key.length>80||typeof answer!=='string'||!answer||answer.length>80))return undefined;
  return {node_id:value.node_id,answers:Object.fromEntries(answers)};
}
/** Explicit allowlist: never serialize Dataset.preview, arbitrary UI/DOM, credentials or result tables. */
export function screenContext(input: { uploadFocus?:UploadFocus; workspace?:string; chartPromptEvidence?:ChartPromptEvidence; explorationFocus?:ExplorationFocus; selectedDatasetId?:string; analysisSelection?:'explicit'|'default'|'none'; chartDisplayScope?:ChartDisplayScope; builderCharts?:ChartConfig[];builderActiveIndex?:number;builderCollection?:boolean;analysisCategory?:string;analysisGuidance?:AnalysisGuidanceContext;navigationPath?:string[];page: string; dataset: Dataset | null; config: ChartConfig; board: Board; filters: { datasetId: string; conditions: CrossFilter[] }[]; analysis: AnalysisResult | null; currentResult?:{datasetId:string;reference:VisibleAnalysisReference}; analysisConfig?:AnalysisConfig; widgetId?:string }): ScreenContext {
  const {page,config,board,analysis}=input;
  const widget=page==='dashboard'?board.widgets.find(w=>w.id===input.widgetId):undefined;
  const scopedId=widget?widget.datasetId:input.dataset?.id;
  const dataset=input.dataset?.id===scopedId?input.dataset:null;
  const chart=widget?widget.config:page==='builder'?config:undefined;
  const filters=page==='builder'?(config.cross_filters||[]):page==='dashboard'?input.filters.filter(f=>f.datasetId===scopedId).flatMap(f=>f.conditions):[];
  const scope=widget?'chart':'main';
  const displayScope=input.chartDisplayScope;
  const currentDisplay=widget&&displayScope?.board_id===board.id&&displayScope.widget_id===widget.id&&displayScope.dataset_id===widget.datasetId?displayScope:undefined;
  const analysisPage=['statistics','mining'].includes(page);
  const guidePage=analysisPage&&input.analysisCategory==='guide';
  const resultScreen=analysisPage&&!guidePage&&input.analysisCategory!=='history';
  const resultInScope=resultScreen&&(!input.currentResult||input.currentResult.datasetId===scopedId);
  const visibleAnalysis:VisibleAnalysisReference|undefined=widget?.kind==='analysis'&&widget.runId
    ? {job_id:widget.runId, ...(widget.columnIndex!=null?{column_index:widget.columnIndex}:{}), ...(widget.diagnosticKey?{diagnostic_key:widget.diagnosticKey}:{})}
    : resultInScope&&analysis ? input.currentResult?.reference : undefined;
  const analysisGuidance=analysisPage?boundedAnalysisGuidance(input.analysisGuidance):undefined;
  const builderBatch=page==='builder'&&input.builderCharts?.length?{charts:JSON.parse(JSON.stringify(input.builderCharts.slice(0,100))) as ChartConfig[],active_index:input.builderActiveIndex||0,mode:(input.builderCollection?'collection':'template') as 'collection'|'template'}:undefined;
  const focus=input.explorationFocus?.datasetId===dataset?.id?input.explorationFocus:undefined;
  const evidence=input.chartPromptEvidence;
  const matchingEvidence=widget&&currentDisplay&&evidence?.board_id===board.id&&evidence.widget_id===widget.id&&evidence.dataset_id===widget.datasetId&&evidence.scope===JSON.stringify(currentDisplay)&&evidence.config===JSON.stringify(widget.config)?evidence:undefined;
  const upload=input.uploadFocus;
  const uploadTarget=!!upload&&upload.workspace===(input.workspace||'')&&upload.page===page&&upload.datasetId===input.selectedDatasetId;
  const uploadReady=uploadTarget&&dataset&&(dataset.managed_source?.current_version_id||dataset.id)===upload?.version;
  const promptScene:PromptScene|undefined=uploadTarget&&!dataset?{stage:'dataset_exploration',selection:'none',waiting:true}:uploadReady?{stage:'dataset_exploration',selection:'none'}:page==='data'&&input.selectedDatasetId&&!dataset?{stage:'dataset_exploration',selection:'none',waiting:true}:page==='data'&&dataset&&(!input.selectedDatasetId||dataset.id===input.selectedDatasetId)?{stage:'dataset_exploration',selection:focus?.selection||'none',column:focus?.column,exploration_tab:focus?.tab,exploration_scope:focus?.scope}:resultScreen&&visibleAnalysis?{stage:'analysis_result',selection:input.analysisSelection||'none'}:page==='dashboard'&&widget&&(!widget.kind||widget.kind==='chart')?{stage:'dashboard_chart',selection:'explicit',chart_state:matchingEvidence?.state||'pending',chart_receipt:matchingEvidence?.receipt,board_revision:board.revision,waiting:!dataset||!matchingEvidence||matchingEvidence.state==='pending'}:undefined;
  return {page,prompt_scene:promptScene,chart_display_scope:currentDisplay,dataset_version:dataset?.managed_source?.current_version_id||dataset?.id,analysis_category:input.analysisCategory,navigation_path:input.navigationPath,scope,
    ...(scopedId?{dataset_id:scopedId}:{}),...(page==='dashboard'?{board_id:board.id,board:boardSnapshot(board)}:{}),
    builder_batch:builderBatch,filters,visible_analysis:visibleAnalysis,analysis_guidance:analysisGuidance,analysis_config:analysisPage&&!guidePage?input.analysisConfig:undefined,...(widget?{widget_id:widget.id}:{}),chart,
    text:boundedContextText({ui_language:locale(),ui_timezone:timezone(),page,scope,widget_id:widget?.id,
      analysis_category:input.analysisCategory,navigation_path:input.navigationPath,analysis_guidance:analysisGuidance,
      dataset:dataset?{id:dataset.id,name:dataset.name,rows:dataset.rows,columns:dataset.columns.map(c=>({name:c.name,dtype:c.dtype}))}:scopedId?{id:scopedId,metadata_pending:true}:null,
      chart,builder_batch:builderBatch?{count:builderBatch.charts.length,active_index:builderBatch.active_index,mode:builderBatch.mode,charts:builderBatch.charts.map(chart=>({kind:chart.kind,title:chart.title,x:chart.x,y:chart.y})).slice(0,8),details_in:'builder_batch'}:undefined,board:page==='dashboard'?{id:board.id,title:board.name,readonly:board.role==='viewer',widgets:board.widgets.map((w,index)=>({id:w.id,kind:w.kind||'chart',title:w.config?.title,dataset_id:w.datasetId,placed:w.placed!==false,layout:widgetRect(w,index),chart:!w.kind||w.kind==='chart'?w.config:undefined,columns:w.agentColumns||w.tableColumns}))}:undefined,
      filters:page==='dashboard'?input.filters:filters,
      analysis:resultInScope&&analysis?{method:analysis.method,parameters:analysis.parameters,source_rows:analysis.source_rows,used_rows:analysis.used_rows}:undefined})};
}
export function proposalWidgets(proposal: AgentProposal, id: () => string, placed: boolean, existing: Widget[] = []) {
  const widgets:Widget[]=[...proposal.charts.map((config,index)=>({id:id(),datasetId:proposal.chart_dataset_ids?.[index]||proposal.dataset_id,config:{...config},kind:'chart' as const,wide:false,placed})),...(proposal.analysis_widgets||[]).map(item=>({id:id(),datasetId:item.dataset_id||proposal.dataset_id,config:{...item.config},kind:'analysis' as const,runId:item.job_id,view:item.view,tableIndex:item.table_index,columnIndex:item.column_index??undefined,diagnosticKey:item.diagnostic_key??undefined,wide:false,placed}))];
  for(const content of proposal.report_notes||[])widgets.push({id:id(),kind:'markdown',datasetId:proposal.dataset_id,config:{...proposal.charts[0],title:proposal.title} as ChartConfig,content,placed,wide:true});
  const additions=widgets.filter(widget=>!existing.some(item=>item.id===widget.id));
  if(!placed)return additions;
  const layouts=new Map(widgets.map((widget,index)=>[widget.id,proposal.widget_layouts?.[index]]));
  const ordered=[...additions.filter(widget=>widget.kind==='markdown'),...additions.filter(widget=>widget.kind!=='markdown')];
  const grid=agentGrid(existing,ordered,layouts);
  return additions.map(widget=>({...widget,layout:grid.get(widget.id)!}));
}

function agentWidgetSize(widget:Widget) {
  if(widget.kind==='markdown')return {w:1296,h:180};
  if(widget.kind==='analysis'&&widget.view==='table')return {w:1296,h:480};
  if(widget.kind==='chart'&&['matrix_heatmap','parallel','sankey','scatter_matrix'].includes(widget.config.kind))return {w:1296,h:480};
  return placementSize(widget);
}

function mergeWidgetLayout(rect:CanvasRect, patch?:WidgetLayoutPatch|null):CanvasRect {
  return {x:patch?.x??rect.x,y:patch?.y??rect.y,w:patch?.w??rect.w,h:patch?.h??rect.h,z:patch?.z??rect.z};
}

function agentGrid(existing:Widget[], drafts:Widget[], layouts:Map<string,WidgetLayoutPatch|null|undefined>) {
  const size=(widget:Widget)=>{
    const size=agentWidgetSize(widget), layout=layouts.get(widget.id);
    return {w:layout?.w??size.w,h:layout?.h??size.h};
  };
  const plan=planWidgetGrid(existing,drafts,size);
  const result=new Map(plan.map(({id,after})=>[id,mergeWidgetLayout(after,layouts.get(id))]));
  const pinned=drafts.filter(({id})=>layouts.get(id)?.x!=null||layouts.get(id)?.y!=null);
  const automatic=drafts.filter(widget=>!pinned.includes(widget));
  if(plan.length===drafts.length&&pinned.length&&automatic.length){
    const placed=pinned.map(widget=>({...widget,placed:true,layout:result.get(widget.id)!}));
    const blocksLayout=automatic.some(({id})=>placed.some(({layout})=>{
      const rect=result.get(id)!;
      return rect.x<layout.x+layout.w&&layout.x<rect.x+rect.w&&rect.y<layout.y+layout.h&&layout.y<rect.y+rect.h;
    }));
    if(blocksLayout){
      for(const {id} of automatic)result.delete(id);
      for(const {id,after} of planWidgetGrid([...existing,...placed],automatic,size)){
        result.set(id,mergeWidgetLayout(after,layouts.get(id)));
      }
    }
  }
  if(result.size!==drafts.length)throw new Error(t('There is insufficient canvas space for this group. Place the widgets individually.'));
  return result;
}

/** Compact stale-state token covers all widgets, including those omitted from model context. */
function widgetDigest(widgets:unknown[]) {
  const text=canonicalJson(widgets)!;let a=2166136261,b=5381;
  for(let index=0;index<text.length;index++){const code=text.charCodeAt(index);a=Math.imul(a^code,16777619);b=Math.imul(b,33)^code;}
  return `${text.length}:${(a>>>0).toString(16)}:${(b>>>0).toString(16)}`;
}
export const boardSnapshot = (board:Board) => {
  const widgets=board.widgets.map(w=>({id:w.id,kind:w.kind||'chart',datasetId:w.datasetId,placed:w.placed!==false,config:w.config,layout:w.layout}));
  return {id:board.id,name:board.name,revision:board.revision,widgets:widgets.slice(0,100),ui_fingerprint:widgetDigest(widgets)};
};
/** Object property order changes across server storage; array order remains meaningful. */
function canonicalJson(value:unknown):string|undefined {
  return JSON.stringify(value,(_key,item)=>item&&typeof item==='object'&&!Array.isArray(item)?Object.fromEntries(Object.keys(item).sort().map(key=>[key,item[key]])):item);
}
function matchesChartBaseline(baseline:string|undefined,config:ChartConfig){
  if(!baseline)return false;
  try{return canonicalJson(JSON.parse(baseline))===canonicalJson(config);}catch{return false;}
}
function matchesBuilderBaseline(baseline:string|undefined,batch:BuilderBatchContext|undefined){
 if(!baseline)return !batch;
 try{return canonicalJson(JSON.parse(baseline))===canonicalJson(batch);}catch{return false;}
}
export function assertProposalCurrent(proposal:AgentProposal, current:{board:Board;page:string;datasetId:string;config:ChartConfig;builderBatch?:BuilderBatchContext}) {
  if(current.board.role === 'viewer' && current.page==='dashboard') throw new Error(t("조회 권한에서는 제안을 적용할 수 없습니다."));
  if(proposal.type === 'update_chart' && !proposal.board_id) {
    if(current.page !== 'builder' || current.datasetId !== proposal.dataset_id || !matchesChartBaseline(proposal.chartBaseline,current.config)||!matchesBuilderBaseline(proposal.builderBaseline,current.builderBatch)) throw new Error(t("빌더 설정이 변경되었습니다. 최신 화면으로 다시 요청해 주세요."));
  } else if(proposal.type.startsWith('update_') || proposal.type === 'set_filters') {
    // Autosave may advance only the revision while a model is responding.
    // Compare UI content here; useBoards still saves with the latest server CAS revision.
    if(proposal.board_id !== current.board.id || !proposal.baseline || proposal.baseline !== boardFingerprint(boardSnapshot(current.board))) throw new Error(t("대시보드가 변경되었습니다. 최신 화면으로 다시 요청해 주세요."));
  }
}
export function patchBoardWidgets(board:Board, updates:NonNullable<AgentProposal['widget_updates']>) {
  if(updates.some(p => !board.widgets.some(w => w.id === p.widget_id))) throw new Error(t("수정 대상 위젯가 변경되었습니다."));
  const toPlace:Widget[]=[];
  const layouts=new Map<string,WidgetLayoutPatch|null|undefined>();
  const widgets=board.widgets.map((widget,index) => {
    const patch=updates.find(item=>item.widget_id===widget.id);
    if(!patch)return widget;
    const next={...widget};
    if(patch.config)next.config={...patch.config};
    if(patch.title!=null)next.config={...widget.config,title:patch.title,...(!widget.kind||widget.kind==='chart'?{auto_title:false}:{})};
    if(patch.text!=null&&(widget.kind==='text'||widget.kind==='markdown'))next.content=patch.text;
    if(widget.placed===false&&patch.placed===true&&!widget.layout){
      toPlace.push(next);
      layouts.set(widget.id,patch.layout);
      return next;
    }
    if(patch.layout)next.layout=mergeWidgetLayout(widgetRect(widget,index),patch.layout);
    if(patch.placed!=null)next.placed=patch.placed;
    return next;
  });
  if(!toPlace.length)return widgets;
  const grid=agentGrid(widgets,toPlace,layouts);
  return widgets.map(widget=>grid.has(widget.id)?{...widget,placed:true,layout:grid.get(widget.id)}:widget);
}
export const boardFingerprint = (board: {id:string;name:string;widgets:unknown[];ui_fingerprint?:string}) => canonicalJson({id:board.id,name:board.name,widgets:board.widgets,ui_fingerprint:board.ui_fingerprint})!;

export function sameActionContext(sent:ScreenContext,current:ScreenContext){
  return canonicalJson(sent.chart_display_scope??null)===canonicalJson(current.chart_display_scope??null) && sent.page===current.page && (sent.dataset_version??null)===(current.dataset_version??null) && (sent.analysis_category??null)===(current.analysis_category??null) && canonicalJson(sent.visible_analysis??null)===canonicalJson(current.visible_analysis??null) && canonicalJson(sent.analysis_guidance??null)===canonicalJson(current.analysis_guidance??null) && canonicalJson(sent.analysis_config??null)===canonicalJson(current.analysis_config??null) && canonicalJson(sent.preparation??null)===canonicalJson(current.preparation??null) && (sent.dataset_id??null)===(current.dataset_id??null) && (sent.widget_id??null)===(current.widget_id??null) && (sent.board_id??null)===(current.board_id??null) && canonicalJson(sent.builder_batch??null)===canonicalJson(current.builder_batch??null) && canonicalJson(sent.chart??null)===canonicalJson(current.chart??null) && canonicalJson(sent.filters??[])===canonicalJson(current.filters??[]) && (sent.board?boardFingerprint(sent.board):'')===(current.board?boardFingerprint(current.board):'');
}

/** Small composer disclosure; the visible target and the wire context share one source. */
export function agentScopeSummary(context:ScreenContext) {
  let description:{dataset?:{id?:unknown;name?:unknown};filters?:{conditions?:unknown[]}[]}={};
  try{const parsed:unknown=JSON.parse(context.text);if(parsed&&typeof parsed==='object'&&!Array.isArray(parsed))description=parsed;}catch{/* Older stored tasks can have truncated descriptions. */}
  const source=description.dataset&&description.dataset.id===context.dataset_id&&typeof description.dataset.name==='string'?description.dataset.name:undefined;
  const parts=[context.widget_id?tr`Chart: ${context.chart?.title||context.widget_id}`:context.board?tr`Dashboard: ${context.board.name}`:context.navigation_path?.at(-1)||context.page];
  if(context.builder_batch)parts.push(tr`Charts: ${context.builder_batch.charts.length}`);
  if(context.dataset_id)parts.push(tr`Dataset: ${source||context.dataset_id}`);
  const filters=context.board&&!context.widget_id&&Array.isArray(description.filters)?description.filters.reduce((sum:number,item:{conditions?:unknown[]})=>sum+(Array.isArray(item?.conditions)?item.conditions.length:0),0):context.filters?.length||0;
  parts.push(tr`Active filters: ${filters}`);
  return parts.join(' · ');
}

export function screenJobIds(screen:ScreenContext, previous:string[]) {
 const visible=screen.visible_analysis?.job_id;
 const ids=new Set(previous);
 if(visible){ids.delete(visible);ids.add(visible);}
 return [...ids].slice(-32);
}

/** A new screen must not inherit execution dependencies from an unrelated task. */
export function agentTaskMemory(turns:{context?:ScreenContext;reply?:AgentReply;error?:boolean}[],context:ScreenContext) {
 const matching=turns.filter(turn=>!turn.error&&turn.context&&turn.context.page===context.page&&(turn.context.dataset_version??null)===(context.dataset_version??null)&&
  (turn.context.dataset_id??null)===(context.dataset_id??null)&&(turn.context.board_id??null)===(context.board_id??null)&&
  (turn.context.widget_id??null)===(context.widget_id??null)&&canonicalJson(turn.context.filters||[])===canonicalJson(context.filters||[])&&
  canonicalJson(turn.context.chart_display_scope??null)===canonicalJson(context.chart_display_scope??null)&&
  canonicalJson(turn.context.visible_analysis??null)===canonicalJson(context.visible_analysis??null)&&(turn.context.analysis_category??null)===(context.analysis_category??null)&&canonicalJson(turn.context.analysis_guidance??null)===canonicalJson(context.analysis_guidance??null)&&canonicalJson(turn.context.analysis_config??null)===canonicalJson(context.analysis_config??null)&&
  canonicalJson(turn.context.builder_batch??null)===canonicalJson(context.builder_batch??null)&&canonicalJson(turn.context.chart??null)===canonicalJson(context.chart??null)&&canonicalJson(turn.context.preparation??null)===canonicalJson(context.preparation??null));
 const latest=[...matching].reverse().find(turn=>turn.reply);
 const sources=new Set([context.dataset_id,...(context.board?.widgets.map(widget=>widget.datasetId)||[])]);
 return {task_references:latest?.reply?.task_references,task_summary:latest?.reply?.task_summary,
  analysis_job_ids:screenJobIds(context,matching.flatMap(turn=>turn.reply?.analysis_jobs?.filter(job=>sources.has(job.dataset_id)).map(job=>job.id)||[]))};
}

/** A question card always answers its own task, even when another task was opened later. */
export function pendingAgentQuestion<T extends {reply?:AgentReply;resume?:unknown}>(turns:T[],questionId?:string):T|undefined {
 return [...turns].reverse().find(turn=>turn.resume&&turn.reply?.question&&!turn.reply.question.answered&&!turn.reply.question.dismissed&&!turn.reply.task_state&&!turn.reply.observation_lost&&(!questionId||turn.reply.question.id===questionId));
}

export function conversationKey(workspace:string|undefined, owner:string|undefined, board:string, widget:string|null|undefined) {
  return JSON.stringify([workspace??null,owner??null,widget?board:null,widget??null]);
}

export type ConversationMessage={role:'user'|'assistant';content:string};
type MemoryTurn=ConversationMessage&{id?:string;reply?:AgentReply;error?:boolean;restored?:boolean;priorHistory?:ConversationMessage[]};

/** Restore the authorized run's original question and decisions when the panel is reopened. */
export function restoredConversationInput(turns:MemoryTurn[],run:{id:string;request:{message:string;history?:ConversationMessage[];user_answers?:{question:string;answer:string}[]}}):MemoryTurn[] {
  const goalId=run.id+'-question';
  if(turns.some(turn=>turn.id===goalId||turn.reply?.run_id===run.id))return [];
  const history=turns.length?undefined:run.request.history;
  const goal:MemoryTurn={id:goalId,role:'user',content:run.request.message,priorHistory:history};
  const answers:MemoryTurn[]=(run.request.user_answers||[]).flatMap(({question,answer})=>[
    {role:'assistant' as const,content:question},{role:'user' as const,content:answer}]);
  return [goal,...answers];
}

/** Keep actual client outcomes in follow-up context; model prose is not an execution receipt. */
export function agentHistory(turns:MemoryTurn[], sentSummary?:string) {
  // Drop a prefix only when its replacement is in this request. A page or
  // filter change can legitimately exclude the previous execution checkpoint.
  let checkpoint=0, previousSummary='';
  if(sentSummary) turns.forEach((turn,index)=>{
    const summary=turn.error?undefined:turn.reply?.task_summary;
    if(summary&&summary!==previousSummary){
      if(summary===sentSummary&&!turn.restored)checkpoint=index;
      previousSummary=summary;
    }
  });
  const transcript=turns.slice(checkpoint).filter(turn=>!turn.error).flatMap<MemoryTurn>(turn=>[...(turn.priorHistory||[]),turn]);
  return transcript.slice(-512).map(turn=>{
    const reply=turn.reply;
    if(!reply)return {role:turn.role,content:turn.content.slice(0,8000)};
    const receipts=[
      ...(reply.question?['User decision receipt: '+JSON.stringify({question:reply.question.question,answer:reply.question.answered,status:reply.question.dismissed?'cancelled':reply.question.answered?'answered':'waiting'})]:[]),
      ...(reply.applied_assets?.length?['Saved dashboard receipts: '+JSON.stringify(reply.applied_assets.map(({id,revision})=>({id,revision})))]:[]),
      'Saved service operation receipts: '+JSON.stringify(reply.service_changes||[]),
      'Workspace action receipts (UI state, not server-save confirmation): '+JSON.stringify(reply.proposals.map(p=>({type:p.type,title:p.title,status:p.applied?'applied':p.application_error?'failed':'not_applied',dataset_id:p.dataset_id,board_id:p.board_id,widget_id:p.widget_id}))),
    ].join('\n').slice(0,8000);
    const text=turn.content.slice(0,Math.max(0,7999-receipts.length));
    return {role:turn.role,content:text?text+'\n'+receipts:receipts};
  });
}

/** Progress polling must not discard completed work from an earlier continuation. */
export function mergeAgentProgress(previous:AgentReply|undefined, progress:NonNullable<AgentReply['progress']>):AgentReply {
  return {...(previous || {message:'',proposals:[],tools:[],model:''}),progress};
}
