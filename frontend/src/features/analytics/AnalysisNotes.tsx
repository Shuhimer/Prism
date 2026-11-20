import {Info} from 'lucide-react';
import {t,translateMessage,tx} from '../../i18n';

export function analysisNote(note:string) {
  const family = /^Holm adjustment family: (\d+) requested columns\. Failed tests remain unreported\.$/.exec(note);
  if (family) return tx('Holm adjustment family: {0} requested columns. Failed tests remain unreported.', [family[1]]).join('');
  const unavailable = /^Omnibus Holm family retains all (\d+) requested columns; no omnibus test supplied an available p-value\.$/.exec(note);
  if (unavailable) return tx('Omnibus Holm family retains all {0} requested columns; no omnibus test supplied an available p-value.', [unavailable[1]]).join('');
  return translateMessage(note);
}

/** Keep the first scope notes visible; preserve all additional explanations. */
export function AnalysisNotes({notes}:{notes:string[]}) {
  if(!notes.length)return null;
  const render=(note:string,index:number)=><p key={index}><Info size={13} aria-hidden="true"/>{analysisNote(note)}</p>;
  return <div className="analysis-notes">{notes.slice(0,2).map(render)}{notes.length>2&&<details className="analysis-more-notes"><summary>{t('분석 참고')} ({notes.length-2})</summary>{notes.slice(2).map(render)}</details>}</div>;
}
