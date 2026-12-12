import {Info} from 'lucide-react';
import {t,translateMessage,tx} from '../../i18n';

export function analysisNote(note:string) {
  const family = /^Holm adjustment family: (\d+) requested columns\. Failed tests remain unreported\.$/.exec(note);
  if (family) return tx('Holm adjustment family: {0} requested columns. Failed tests remain unreported.', [family[1]]).join('');
  const unavailable = /^Omnibus Holm family retains all (\d+) requested columns; no omnibus test supplied an available p-value\.$/.exec(note);
  if (unavailable) return tx('Omnibus Holm family retains all {0} requested columns; no omnibus test supplied an available p-value.', [unavailable[1]]).join('');
  return translateMessage(note);
}

export function isAnalysisWarning(note:string) {
  return /insufficient|too (?:few|small)|fewer than|at least .*required|zero (?:variance|valid)|did not converge|non.?convergence|미만|부족|제외합니다/iu.test(note)
    || /\b(?:failed|unavailable)\b/iu.test(note)&&!/[Ff]ailed (?:columns are shown|tests remain unreported)/u.test(note);
}

export function AnalysisNotes({notes,warnings=false}:{notes:string[];warnings?:boolean}) {
  const visible = [...new Set(notes)].filter(note=>isAnalysisWarning(note)===warnings);
  if(!visible.length)return null;
  const content=visible.map(note=><p key={note}><Info size={13} aria-hidden="true"/>{analysisNote(note)}</p>);
  return warnings
    ? <div className="analysis-notes analysis-result-warnings" role="note">{content}</div>
    : <details className="analysis-notes analysis-more-notes"><summary>{t('분석 참고')}</summary>{content}</details>;
}
