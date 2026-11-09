import type {ReactNode} from 'react';
import {t} from '../../i18n';
import type {AnalysisResult} from '../../types';
import {diagnosticNames} from './diagnosticSelection';
export function DiagnosticReceipt({result,context}:{result:AnalysisResult;context?:ReactNode}){
 const key=result.diagnostic_key;if(!key)return null;const r=result.diagnostic_receipt||{},evaluation=result.evaluation;
 const n=r.evaluation_rows??r.evaluated_rows??r.valid_rows??r.total_rows??evaluation?.test_rows,displayed=r.displayed_rows??r.displayed_points;
 return <div className="analysis-compact-receipt" data-diagnostic-receipt={key} role="note"><div className="compact-receipt-line"><span>{t(diagnosticNames[key])}{r.positive_class!=null?` · ${t('Positive class')}: ${String(r.positive_class)}`:''}{evaluation?.evaluation_kind?` · ${t(evaluation.evaluation_kind==='holdout'?'Holdout evaluation':evaluation.evaluation_kind==='training'?'Training-data evaluation':'Fitted without validation')}`:''}{n!=null?` · N=${n}`:''}{displayed!=null&&displayed!==n?` · ${t('Displayed points')}: ${displayed}`:''}</span><details className="compact-receipt-details"><summary>{t('Analysis context')}</summary>{r.positive_class!=null&&<p>{t('Positive class')}: {String(r.positive_class)}</p>}{r.residual_definition!=null&&<p>{t('Residual = actual − prediction')}</p>}<p>{t('Descriptive diagnostics do not establish model assumptions or calibrated probabilities.')}</p>{context}</details></div></div>;
}
