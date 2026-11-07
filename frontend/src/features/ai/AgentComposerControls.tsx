import type {ReactNode} from 'react';
import {MoreHorizontal,Settings2} from 'lucide-react';
import {t,tx} from '../../i18n';
export type ChatModel={id:string;name:string;scope:string;model:string;text_only:boolean;vision_status:string};
/** Model choice stays next to the message; display options never occupy transcript space. */
export function AgentComposerControls({models,value,onChange,hasImages,disabled,onManage,displayControls}:{models:ChatModel[];value:string;onChange:(value:string)=>void;hasImages:boolean;disabled:boolean;onManage:()=>void;displayControls?:ReactNode}){
 const visionReady=models.some(m=>m.vision_status==='supported'&&!m.text_only);
 return <div className="agent-composer-controls"><select aria-label={t('AI 응답 모델')} value={value} disabled={disabled} onChange={event=>onChange(event.target.value)}>
  <option value="" disabled={hasImages&&!visionReady}>{tx('자동 선택{0}',[hasImages?t(' · 이미지 지원 모델'):t(' · 요청에 맞는 모델')])}</option>
  {value&&!models.some(m=>m.id===value)&&<option value={value}>{t('Previously selected model is unavailable; choose a model.')}</option>}
  {models.map(m=><option key={m.id} value={m.id} disabled={hasImages&&(m.text_only||m.vision_status!=='supported')}>{m.name} · {m.model} · {m.scope==='personal'?t('개인'):t('공용')}</option>)}
 </select><button type="button" className="icon-button" aria-label={t('AI 모델 관리')} title={t('AI 모델 관리')} onClick={onManage}><Settings2 size={16}/></button>
 {displayControls&&<details className="agent-composer-options"><summary aria-label={t('Agent display mode')} title={t('Agent display mode')}><MoreHorizontal size={17}/></summary><div>{displayControls}</div></details>}</div>;
}
