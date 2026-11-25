import type {Language} from '../../i18n';
import type {ScreenContext} from './agentContext';

export type PromptItem = {id:string; text:string; action_id?:string; target?:unknown};
export type PromptResult = {status:'ready'|'empty';items:PromptItem[]};
export type PromptStage = NonNullable<ScreenContext['prompt_scene']>['stage'];

/** Older servers return the same model text without attribution. */
export function modelPrompts(value:unknown):string[] {
  if(!Array.isArray(value))return [];
  return [...new Set(value.filter((item):item is string=>typeof item==='string'&&item.trim().length>0&&item.length<=240).map(item=>item.trim()))].slice(0,3);
}

export function promptResult(value:{status?:unknown;items?:unknown;prompts?:unknown}):PromptResult {
  if(value.status==='empty')return {status:'empty',items:[]};
  if(value.status==='ready'){
    if(!Array.isArray(value.items))throw new Error('Invalid prompt result');
    const seen=new Set<string>();
    const items:PromptItem[]=[];
    for(const item of value.items){
      if(typeof item?.id!=='string'||!item.id||seen.has(item.id)||typeof item.action_id!=='string'||!item.action_id||!modelPrompts([item.text]).length)continue;
      seen.add(item.id);
      items.push({id:item.id,action_id:item.action_id,target:item.target,text:item.text.trim()});
      if(items.length===3)break;
    }
    if(!items.length)throw new Error('Invalid prompt result');
    return {status:'ready',items};
  }
  if(value.status!==undefined||!Array.isArray(value.prompts))throw new Error('Invalid prompt result');
  const items=modelPrompts(value.prompts).map(text=>({id:text,text}));
  return {status:items.length?'ready':'empty',items};
}

export function isPromptPilotScreen(context:ScreenContext):boolean {
  if(context.prompt_scene||context.page==='data')return true;
  if(context.page==='dashboard')return !context.widget_id||!context.board?.widgets.some(widget=>widget.id===context.widget_id&&widget.kind!=='chart');
  const analysis=['statistics','mining'].includes(context.page);
  return analysis&&context.analysis_category!=='guide'&&context.analysis_category!=='history';
}

export function promptContext(context:ScreenContext) {
  const scene=context.prompt_scene;
  if(!scene||scene.waiting)return undefined;
  const {stage,selection,column}=scene;
  const {dataset_id,dataset_version,filters,visible_analysis,board_id,widget_id,chart_display_scope}=context;
  if(!dataset_id)return undefined;
  const target={page:context.page,dataset_id,dataset_version};
  if(stage==='analysis_result'){
    if(!visible_analysis)return undefined;
    return {stage,selection,column,context:{...target,visible_analysis}};
  }
  if(stage==='dashboard_chart'){
    if(!board_id||!widget_id)return undefined;
    return {stage,selection,chart_state:scene.chart_state,chart_receipt:scene.chart_receipt,board_revision:scene.board_revision,context:{...target,board_id,widget_id,chart_display_scope}};
  }
  return {stage,selection,column,exploration_tab:scene.exploration_tab,exploration_scope:scene.exploration_scope,context:{...target,filters}};
}

const answerLanguages:Record<string,Language>={
  english:'en',영어:'en',korean:'ko',한국어:'ko',japanese:'ja',일본어:'ja',chinese:'zh-CN','simplified chinese':'zh-CN',중국어:'zh-CN',
  german:'de',독일어:'de',spanish:'es',스페인어:'es',french:'fr',프랑스어:'fr',portuguese:'pt',포르투갈어:'pt',
  russian:'ru',러시아어:'ru',arabic:'ar',아랍어:'ar',hindi:'hi',힌디어:'hi',italian:'it',이탈리아어:'it',
};

export function requestedPromptLanguage(value:string):Language|undefined {
  const matches=Array.from(value.matchAll(/\b(?:answer|respond|reply)\s+in\s+(simplified chinese|[a-z]+)\b|([가-힣]+)로\s*(?:대답|답변|응답)|(?:대답|답변|응답)(?:은|는|을)?\s*([가-힣]+)로/gi));
  const requested=matches.flatMap(match=>{
    const language=match.slice(1).find(Boolean)?.toLowerCase()||'';
    return Object.hasOwn(answerLanguages,language)?[answerLanguages[language]]:[];
  });
  return requested.at(-1);
}

export function promptRequestLanguage(text:string):'ko'|'en'|undefined {
  const englishRequest=/\b(?:could you|can you|explain|please|show me|tell me|what|which|why)\b/i;
  if(englishRequest.test(text.split(/[가-힣]/,1)[0]))return 'en';
  if(/[가-힣]{2,}/.test(text))return 'ko';
}

/** Insert at the cursor and preserve the whole existing draft, even with a selection. */
export function insertPrompt(draft:string,text:string,position:number,maxLength:number) {
  const before=draft.slice(0,position),after=draft.slice(position);
  const insert=(`${before&&!/\s$/.test(before)?' ':''}${text}${after&&!/^\s/.test(after)?' ':''}`);
  if(draft.length+insert.length>maxLength)return undefined;
  return {text:before+insert+after,caret:before.length+insert.length};
}
