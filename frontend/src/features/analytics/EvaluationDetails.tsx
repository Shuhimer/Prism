import { t, useLocale } from '../../i18n';
import { number } from '../../api';
import { evaluationView } from './evaluation';
import type { AnalysisResult } from '../../types';
import './evaluation.css';

export function EvaluationDetails({ result, showRows = false }: { result: Pick<AnalysisResult, 'method' | 'evaluation'>; showRows?:boolean }) {
  useLocale();
  const view = evaluationView(result);
  if (!view) return null;
  return <details className="analysis-evaluation">
    <summary>{t('Evaluation evidence')} · {t(view.label)}{showRows&&view.facts.filter(fact=>fact.label==='Evaluation rows').map(fact=><span key={fact.label}> · {t(fact.label)} {number(fact.value)}</span>)}</summary>
    {view.legacy ? <p className="small-note">{t('This saved result has no recorded evaluation contract. Its validation status is unknown.')}</p> :
      <dl>{view.facts.map(fact => <div key={fact.label}><dt>{t(fact.label)}</dt><dd>{fact.format === 'percent' ? `${number(Number(fact.value) * 100)}%` : fact.format === 'count' ? number(Number(fact.value)) : t(String(fact.value))}</dd></div>)}</dl>}
  </details>;
}
