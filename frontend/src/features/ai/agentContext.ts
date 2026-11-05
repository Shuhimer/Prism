import type {AgentProgressEvent} from './AgentProgress';
import { t,locale,timezone } from '../../i18n';
import type { AnalysisResult, Board, ChartConfig, CrossFilter, Dataset, AnalysisConfig, Widget } from '../../types';
export type ScreenContext = { analysis_category?:string;navigation_path?:string[]; preparation?:{recipe:Record<string,unknown>;selected_node:string}; page: string; dataset_id?: string; board_id?: string; text: string; board?: {id:string;name:string;revision?:number;widgets:{id:string;kind:string;datasetId:string;placed?:boolean;config:ChartConfig;layout?:WidgetLayout}[]}; filters?:CrossFilter[]; analysis_config?:AnalysisConfig; widget_id?:string; chart?:ChartConfig; scope?:'main'|'chart'; analysis_job_ids?:string[] };
type WidgetLayout = {x:number;y:number;w:number;h:number;z:number};
export type AgentProposal = { analysis_widgets?:{job_id:string;title:string;view:'summary'|'plot'|'table';table_index:number;column_index?:number|null;config:ChartConfig}[]; execution?:'apply'; applied?:boolean; application_error?:string; type: 'preparation' | 'sql_tuning' | 'chart' | 'dashboard' | 'update_chart' | 'update_dashboard' | 'set_filters'; recipe?:Record<string,unknown>;sql?:string;validation?:string;notes?:string[];preparationBaseline?:string;board_id?:string; widget_id?:string; revision?:number|null; filters?:CrossFilter[]; widget_updates?:{widget_id:string;config?:ChartConfig;layout?:WidgetLayout;placed?:boolean}[]; baseline?:string; chartBaseline?:string; title: string; reason: string; dataset_id: string; charts: ChartConfig[] };
export type AgentReply = { progress?:AgentProgressEvent[]; continuation?:{job_ids:string[];round:number}; application_reason?:'no_action_tool'|'tool_validation_failed'|'output_limit'|null; message: string; proposals: AgentProposal[]; tools: { name: string; summary: string }[]; model: string; model_id?:string;provider_model?:string|null;model_rationale?:string; analysis_jobs?: {id:string;kind:string;status:string;dataset_id:string;method:string}[] };
/** Explicit allowlist: never serialize Dataset.preview, arbitrary UI/DOM, credentials or result tables. */
export function screenContext(input: { analysisCategory?:string;navigationPath?:string[];page: string; dataset: Dataset | null; config: ChartConfig; board: Board; filters: { datasetId: string; conditions: CrossFilter[] }[]; analysis: AnalysisResult | null; analysisConfig?:AnalysisConfig; widgetId?:string }): ScreenContext {
  const { page, config, board, filters, analysis } = input;
  const dataset = input.dataset;
  const scopedId = input.widgetId ? board.widgets.find(w => w.id === input.widgetId)?.datasetId : dataset?.id;
  return { page, analysis_category:input.analysisCategory,navigation_path:input.navigationPath, scope:input.widgetId ? 'chart' : 'main', ...(scopedId ? { dataset_id: scopedId } : {}), ...(page === 'dashboard' ? { board_id: board.id, board: boardSnapshot(board) } : {}), filters: (page==='dashboard'||input.widgetId?filters:[]).filter(f => f.datasetId === (input.widgetId ? board.widgets.find(w => w.id === input.widgetId)?.datasetId : dataset?.id)).flatMap(f => f.conditions), analysis_config: ['statistics','mining'].includes(page)?input.analysisConfig:undefined, ...(input.widgetId ? {widget_id:input.widgetId} : {}), chart: input.widgetId ? board.widgets.find(w => w.id === input.widgetId)?.config : page === 'builder' ? config : undefined, text: JSON.stringify({ ui_language:locale(),ui_timezone:timezone(),page,analysis_category:input.analysisCategory,navigation_path:input.navigationPath, dataset: dataset ? { id: dataset.id, name: dataset.name, rows: dataset.rows, columns: dataset.columns.slice(0, 350).map(c => ({ name: c.name, dtype: c.dtype })) } : null, chart: page === 'builder' ? config : undefined, board: page === 'dashboard' ? { title: board.name, readonly: board.role === 'viewer', widgets: board.widgets.slice(0, 80).map(w => ({ id: w.id, kind: w.kind || 'chart', title: w.config?.title, dataset_id: w.datasetId, placed: w.placed !== false, layout: w.layout, chart: !w.kind || w.kind === 'chart' ? w.config : undefined, columns: w.agentColumns || w.tableColumns })) } : undefined, filters: page === 'dashboard' ? filters : [], analysis: ['statistics','mining'].includes(page) && analysis ? { method: analysis.method, parameters: analysis.parameters, source_rows: analysis.source_rows, used_rows: analysis.used_rows } : undefined }).slice(0, 16000) };
}
export function proposalWidgets(proposal: AgentProposal, id: () => string, placed: boolean) {
  const widgets:Widget[]=[...proposal.charts.map(config=>({id:id(),datasetId:proposal.dataset_id,config:{...config},kind:'chart' as const,wide:false,placed})),...(proposal.analysis_widgets||[]).map(item=>({id:id(),datasetId:proposal.dataset_id,config:{...item.config},kind:'analysis' as const,runId:item.job_id,view:item.view,tableIndex:item.table_index,columnIndex:item.column_index??undefined,wide:false,placed}))];
  return widgets.map((widget,index)=>({...widget,...(placed?{layout:{x:40+index%2*660,y:40+Math.floor(index/2)*440,w:640,h:410,z:index+1}}:{})}));
}

export const boardSnapshot = (board:Board) => ({id:board.id,name:board.name,revision:board.revision,widgets:board.widgets.slice(0,100).map(w => ({id:w.id,kind:w.kind || 'chart',datasetId:w.datasetId,placed:w.placed !== false,config:w.config,layout:w.layout}))});
export function assertProposalCurrent(proposal:AgentProposal, current:{board:Board;page:string;datasetId:string;config:ChartConfig}) {
  if(current.board.role === 'viewer' && current.page==='dashboard') throw new Error(t("조회 권한에서는 제안을 적용할 수 없습니다."));
  if(proposal.type === 'update_chart' && !proposal.board_id) {
    if(current.page !== 'builder' || current.datasetId !== proposal.dataset_id || proposal.chartBaseline !== JSON.stringify(current.config)) throw new Error(t("빌더 설정이 변경되었습니다. 최신 화면으로 다시 요청해 주세요."));
  } else if(proposal.type.startsWith('update_') || proposal.type === 'set_filters') {
    // Autosave may advance only the revision while a model is responding.
    // Compare UI content here; useBoards still saves with the latest server CAS revision.
    if(proposal.board_id !== current.board.id || !proposal.baseline || proposal.baseline !== boardFingerprint(boardSnapshot(current.board))) throw new Error(t("대시보드가 변경되었습니다. 최신 화면으로 다시 요청해 주세요."));
  }
}
export function patchBoardWidgets(board:Board, updates:NonNullable<AgentProposal['widget_updates']>) {
  if(updates.some(p => !board.widgets.some(w => w.id === p.widget_id))) throw new Error(t("수정 대상 위젯가 변경되었습니다."));
  return board.widgets.map(widget => {const patch=updates.find(p => p.widget_id === widget.id);return patch ? {...widget,...(patch.config ? {config:{...patch.config}} : {}),...(patch.layout ? {layout:{...patch.layout}} : {}),...(patch.placed != null ? {placed:patch.placed} : {})} : widget;});
}
export const boardFingerprint = (board: {id:string;name:string;widgets:unknown[]}) => JSON.stringify({id:board.id,name:board.name,widgets:board.widgets});

export function sameActionContext(sent:ScreenContext,current:ScreenContext){
  return sent.page===current.page && sent.dataset_id===current.dataset_id && sent.widget_id===current.widget_id && sent.board_id===current.board_id && JSON.stringify(sent.chart)===JSON.stringify(current.chart) && JSON.stringify(sent.filters)===JSON.stringify(current.filters) && (sent.board?boardFingerprint(sent.board):'')===(current.board?boardFingerprint(current.board):'');
}

/** Keep actual client outcomes in follow-up context; model prose is not an execution receipt. */
export function agentHistory(turns:{role:'user'|'assistant';content:string;reply?:AgentReply;error?:boolean}[]) {
  return turns.filter(turn=>!turn.error).slice(-12).map(turn => ({role:turn.role,content:(turn.content.slice(0,4000)+(turn.reply ? '\nWorkspace action receipts (UI state, not server-save confirmation): '+JSON.stringify(turn.reply.proposals.map(p=>({type:p.type,title:p.title,status:p.applied?'applied':p.application_error?'failed':'not_applied',dataset_id:p.dataset_id,board_id:p.board_id,widget_id:p.widget_id}))) : '')).slice(0,8000)}));
}
