import type {ReactNode} from 'react';
import {locale,t,tx} from '../../i18n';
import {number} from '../../api';
import type {AnalysisResult,SeriesCohort} from '../../types';
// A fixed interval may arrive in NumPy's base unit. Preserve calendar and ordinal labels.
export function displayCadence(cadence: string | null | undefined) {
 const value=/^(\d+) nanoseconds?$/.exec(cadence||'');
 if(!value)return cadence;
 const ns=Number(value[1]);
 if(!Number.isSafeInteger(ns)||ns<=0)return cadence;
 for(const [unit,scale] of [['day',86400000000000],['hour',3600000000000],['minute',60000000000],['second',1000000000],['millisecond',1000000]] as const){
  if(ns%scale===0)return new Intl.NumberFormat(locale(),{style:'unit',unit,unitDisplay:'long'}).format(ns/scale);
 }
 return cadence;
}
export function SeriesFacts({cohort}:{cohort?:SeriesCohort}){
 if(!cohort)return null;
 return <div className="series-facts"><p>{t('Selected rows')}: {typeof cohort.selected_rows==='number'?number(cohort.selected_rows):'—'} / {typeof cohort.source_rows==='number'?number(cohort.source_rows):'—'} · {t('Older rows outside the selected window')}: {typeof cohort.older_rows==='number'?number(cohort.older_rows):'—'}</p><p>{cohort.window_start} → {cohort.window_end}</p><p>{t('Cadence')}: {displayCadence(cohort.cadence)} · {cohort.grid_applied} · {cohort.time_zone}</p><p>{t('Order checked across the source; measurements checked only in the selected window.')}</p>{cohort.projection_warning&&<p>{cohort.projection_warning}</p>}</div>;
}
export function SeriesPreflight({cohort}:{cohort?:SeriesCohort}){
 if(!cohort)return null;
 return <div data-series-preflight="true" role="note"><p>{t(cohort.scope_applied==='latest'?'Latest contiguous window':'All ordered observations')} · n={number(cohort.selected_rows)} · {displayCadence(cohort.cadence)}</p><details><summary>{t('Series scope')}</summary><SeriesFacts cohort={cohort}/></details></div>;
}
export function DecompositionReceipt({result,context}:{result:AnalysisResult;context?:ReactNode}){
 const receipt=result.decomposition;if(result.method!=='seasonal_decompose'||!receipt)return null;
 const view=receipt.component_view==='seasonal'?'Seasonal component':receipt.component_view==='residual'?'Residual component':'Observed and trend';
 return <div className="analysis-compact-receipt seasonal-receipt" role="note" data-seasonal-receipt="true"><div className="compact-receipt-line"><span>{t(view)} · {t(receipt.model==='multiplicative'&&receipt.component_view!=='observed_trend'?'Dimensionless ratio':'Measurement units')} · n={typeof receipt.selected_rows==='number'?number(receipt.selected_rows):'—'}{receipt.scope?.scope_applied==='latest'?` · ${t('Latest contiguous window')}`:''}</span><details className="compact-receipt-details"><summary>{t('분석 참고')}</summary><p>{t(receipt.model==='multiplicative'?'Multiplicative':'Additive')} · {t('Observations per cycle')}: {receipt.period}</p><SeriesFacts cohort={receipt.scope}/>{typeof receipt.displayed_rows==='number'&&<p>{t('Displayed points')}: {number(receipt.displayed_rows)}</p>}<p>{t('Centered moving averages use future observations. Edge trend and residual values remain unavailable; this is not forecasting.')}</p>{context}</details></div>
  {typeof receipt.cycle_count==='number'&&receipt.cycle_count<3&&<strong>{t('Fewer than three cycles; seasonal evidence is limited.')}</strong>}
 </div>;
}

export function ForecastReceipt({result}:{result:AnalysisResult}){
 const cohort=result.series_cohort||result.decomposition?.scope;if(!cohort)return null;
 const isForecast=result.method!=='seasonal_decompose';
 return <details className="analysis-compact-receipt analysis-series-window" data-forecast-receipt={isForecast||undefined}>
   <summary>
     {isForecast?tx('Forecast window · {0} rows',[number(cohort.selected_rows)]):<>{t('Series scope')} · {t('Selected rows')} {number(cohort.selected_rows)}</>}
     {' · '}{t(cohort.scope_applied==='latest'?'Latest contiguous window':'All ordered observations')}
     {cohort.older_rows>0&&<> · {tx('Earlier rows excluded: {0}',[number(cohort.older_rows)])}</>}
     {cohort.window_start!=null&&cohort.window_end!=null&&<span> · <bdi>{cohort.window_start}</bdi> → <bdi>{cohort.window_end}</bdi></span>}
   </summary>
   <SeriesFacts cohort={cohort}/>
 </details>;
}
