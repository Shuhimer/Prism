import {X} from 'lucide-react';
import {t} from '../../i18n';
import type {PromptItem} from './agentPrompts';

type Props={id:string;status:'idle'|'loading'|'ready'|'empty'|'failed';items:PromptItem[];draft:boolean;waiting:boolean;modelUnavailable:boolean;insertFailed:boolean;close:()=>void;retry:()=>void;openModels:()=>void;choose:(item:PromptItem)=>void};

export function AgentSuggestions({id,status,items,draft,waiting,modelUnavailable,insertFailed,close,retry,openModels,choose}:Props) {
  return <div id={id} tabIndex={-1} className="agent-prompts" role="group" aria-label={t('추천 질문')}>
    <div className="agent-prompts-heading"><span>{t('추천 질문')}</span><button type="button" className="icon-button" aria-label={t('추천 알림 닫기')} title={t('추천 알림 닫기')} onClick={close}><X size={14} aria-hidden="true"/></button></div>
    {modelUnavailable?<div><p role="status">{t('AI 연결 설정이 필요합니다')}</p><button type="button" className="text-button" onClick={openModels}>{t('AI 모델 설정')}</button></div>:
      waiting?<p role="status">{t('현재 화면이 준비되면 다음 질문을 만들 수 있습니다.')}</p>:
      status==='loading'?<p role="status">{t('다음 질문을 만드는 중…')}</p>:
      status==='failed'?<div><p role="status">{t('다음 질문을 만들지 못했습니다.')}</p><button type="button" className="text-button" onClick={retry}>{t('다시 시도')}</button></div>:
      status==='empty'?<p role="status">{t('추천할 다음 질문이 없습니다.')}</p>:
      status==='idle'?<button type="button" onClick={retry}>{t('현재 화면에서 질문 만들기')}</button>:null}
    {items.length>0&&draft&&<p className="agent-prompt-insert-label">{t('초안에 삽입')}</p>}
    {items.map(item=><button type="button" key={item.id} title={item.text} onClick={()=>choose(item)}>{item.text}</button>)}
    {insertFailed&&<p role="alert">{t('질문을 삽입할 공간이 부족합니다.')}</p>}
  </div>;
}
