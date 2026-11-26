import {dismissOnOutsideInteraction} from './dismissComposerPopup';
import {useEffect,useId,useRef,useState,type ReactNode} from 'react';
import {Focus,MoreHorizontal,Settings2} from 'lucide-react';
import {t,tx} from '../../i18n';
export type ChatModel={id:string;name:string;scope:string;model:string;text_only:boolean;vision_status:string};
/** Model choice stays next to the message; display options never occupy transcript space. */
export function AgentComposerControls({models,value,onChange,hasImages,disabled,onManage,displayControls,scopeDescription,suggestionControl}:{models:ChatModel[];value:string;onChange:(value:string)=>void;hasImages:boolean;disabled:boolean;onManage:()=>void;displayControls?:ReactNode;scopeDescription?:string;suggestionControl?:ReactNode}){
 const [open,setOpen]=useState<'scope'|'display'|null>(null);
 const root=useRef<HTMLDivElement>(null);
 const id=useId();
 useEffect(()=>{
  const menu=root.current?.querySelector<HTMLElement>(`[data-menu="${open}"]`);
  if(!open||!menu)return;
  const doc=menu.ownerDocument;
  function escape(event:KeyboardEvent){
   if(event.key!=='Escape'||event.isComposing)return;
   event.preventDefault();event.stopPropagation();
   setOpen(null);menu?.querySelector('button')?.focus();
  }
  doc.addEventListener('keydown',escape,true);
  const release=dismissOnOutsideInteraction(menu,path=>path.includes(menu),()=>setOpen(null));
  return ()=>{release();doc.removeEventListener('keydown',escape,true);};
 },[open]);
 function popup(kind:'scope'|'display',label:string,title:string,icon:ReactNode,contents:ReactNode){
  const expanded=open===kind;
  return <div data-menu={kind} className={`agent-composer-options ${kind==='scope'?'agent-scope':'agent-display-options'}`}>
   <button type="button" className="icon-button" aria-label={label} title={title} aria-expanded={expanded} aria-controls={expanded?`${id}-${kind}`:undefined} onClick={()=>setOpen(expanded?null:kind)}>{icon}</button>
   {expanded&&<div id={`${id}-${kind}`}>{contents}</div>}
  </div>;
 }
 const visionReady=models.some(m=>m.vision_status==='supported'&&!m.text_only);
 return <div className="agent-composer-controls" ref={root}><select aria-label={t('AI 응답 모델')} value={value} disabled={disabled} onChange={event=>onChange(event.target.value)}>
  <option value="" disabled={hasImages&&!visionReady}>{tx('자동 선택{0}',[hasImages?t(' · 이미지 지원 모델'):t(' · 요청에 맞는 모델')])}</option>
  {value&&!models.some(m=>m.id===value)&&<option value={value}>{t('Previously selected model is unavailable; choose a model.')}</option>}
  {models.map(m=><option key={m.id} value={m.id} disabled={hasImages&&(m.text_only||m.vision_status!=='supported')}>{m.name} · {m.model} · {m.scope==='personal'?t('개인'):t('공용')}</option>)}
 </select>{suggestionControl}{scopeDescription&&popup('scope',t('Current context'),scopeDescription,<Focus size={16}/>,scopeDescription)}<button type="button" className="icon-button" aria-label={t('AI 모델 관리')} title={t('AI 모델 관리')} disabled={disabled} onClick={onManage}><Settings2 size={16}/></button>
 {displayControls&&popup('display',t('Agent display mode'),t('Agent display mode'),<MoreHorizontal size={17}/>,displayControls)}</div>;
}
