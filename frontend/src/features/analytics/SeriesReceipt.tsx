import type {ReactNode} from 'react';
import {t} from '../../i18n';
import {number} from '../../api';
import type {AnalysisResult,SeriesCohort} from '../../types';
export function SeriesFacts({cohort}:{cohort?:SeriesCohort}){
 if(!cohort)return null;
 return <div className="series-facts"><p>{t('Selected rows')}: {typeof cohort.selected_rows==='number'?number(cohort.selected_rows):'—'} / {typeof cohort.source_rows==='number'?number(cohort.source_rows):'—'} · {t('Older rows outside the selected window')}: {typeof cohort.older_rows==='number'?number(cohort.older_rows):'—'}</p><p>{cohort.window_start} → {cohort.window_end}</p><p>{t('Cadence')}: {cohort.cadence} · {cohort.grid_applied} · {cohort.time_zone}</p><p>{t('Order checked across the source; measurements checked only in the selected window.')}</p>{cohort.projection_warning&&<p>{cohort.projection_warning}</p>}</div>;
}
export function SeriesPreflight({cohort}:{cohort?:SeriesCohort}){
 if(!cohort)return null;
 return <div data-series-preflight="true" role="note"><p>{t(cohort.scope_applied==='latest'?'Latest contiguous window':'All ordered observations')} · n={number(cohort.selected_rows)} · {cohort.cadence}</p><details><summary>{t('Series scope')}</summary><SeriesFacts cohort={cohort}/></details></div>;
}
export function DecompositionReceipt({result,context}:{result:AnalysisResult;context?:ReactNode}){
 const receipt=result.decomposition;if(result.method!=='seasonal_decompose'||!receipt)return null;
 const view=receipt.component_view==='seasonal'?'Seasonal component':receipt.component_view==='residual'?'Residual component':'Observed and trend';
 return <div className="analysis-compact-receipt seasonal-receipt" role="note" data-seasonal-receipt="true"><div className="compact-receipt-line"><span>{t(view)} · {t(receipt.model==='multiplicative'&&receipt.component_view!=='observed_trend'?'Dimensionless ratio':'Measurement units')} · n={typeof receipt.selected_rows==='number'?number(receipt.selected_rows):'—'}{receipt.scope?.scope_applied==='latest'?` · ${t('Latest contiguous window')}`:''}</span><details className="compact-receipt-details"><summary>{t('분석 참고')}</summary><p>{t(receipt.model==='multiplicative'?'Multiplicative':'Additive')} · {t('Observations per cycle')}: {receipt.period}</p><SeriesFacts cohort={receipt.scope}/>{typeof receipt.displayed_rows==='number'&&<p>{t('Displayed points')}: {number(receipt.displayed_rows)}</p>}<p>{t('Centered moving averages use future observations. Edge trend and residual values remain unavailable; this is not forecasting.')}</p>{context}</details></div>
  {typeof receipt.cycle_count==='number'&&receipt.cycle_count<3&&<strong>{t('Fewer than three cycles; seasonal evidence is limited.')}</strong>}
 </div>;
}

export function ForecastReceipt({result}:{result:AnalysisResult}){
 if(!result.series_cohort)return null;
 return <details className="analysis-compact-receipt" data-forecast-receipt><summary>{t('Forecast window')} · n={number(result.series_cohort.selected_rows)}</summary><SeriesFacts cohort={result.series_cohort}/></details>;
}
