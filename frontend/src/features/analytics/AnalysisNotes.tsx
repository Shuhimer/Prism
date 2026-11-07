import {Info} from 'lucide-react';
import {t,translateMessage} from '../../i18n';

/** Keep the first scope notes visible; preserve all additional explanations. */
export function AnalysisNotes({notes}:{notes:string[]}) {
  if(!notes.length)return null;
  const render=(note:string,index:number)=><p key={index}><Info size={13} aria-hidden="true"/>{translateMessage(note)}</p>;
  return <div className="analysis-notes">{notes.slice(0,2).map(render)}{notes.length>2&&<details className="analysis-more-notes"><summary>{t('분석 참고')} ({notes.length-2})</summary>{notes.slice(2).map(render)}</details>}</div>;
}
