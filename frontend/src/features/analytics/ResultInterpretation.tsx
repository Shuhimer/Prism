import {useMemo} from 'react';
import {MessageSquareText} from 'lucide-react';
import {t, useLocale} from '../../i18n';
import type {AnalysisResult} from '../../types';
import {interpretAnalysisResult} from './interpretation';
import './resultInterpretation.css';

export function ResultInterpretation({result, compact = false}: {result: AnalysisResult; compact?: boolean}) {
  const language = useLocale();
  const lines = useMemo(() => interpretAnalysisResult(result), [result, language]);
  if (!lines.length) return null;
  const title = t('What this result means');
  const body = lines.map((line, i) => <p key={i}>{line}</p>);
  if (compact) return <details className="result-interpretation is-compact"><summary>{title}</summary>{body}</details>;
  return <section className="result-interpretation" aria-label={title}>
    <h3><MessageSquareText aria-hidden="true" size={16}/>{title}</h3>
    {body}
  </section>;
}
