import {useState} from 'react';
import {Info,SlidersHorizontal} from 'lucide-react';
import {SelectField} from '../../components';
import {FeatureSelector} from '../../FeatureSelector';
import {t} from '../../i18n';
import type {ChartConfig,Dataset} from '../../types';
import {metricExpression,type MetricDefinition} from './model';

type Props={dataset:Dataset;draft:MetricDefinition;change:(value:MetricDefinition)=>void;busy:boolean;confirmed:boolean;confirm:(value:boolean)=>void;revision:boolean;save:()=>void;cancel:()=>void};
export function MetricEditor({dataset,draft,change,busy,confirmed,confirm,revision,save,cancel}:Props){
 const ratio=draft.calculation==='ratio',distinct=draft.calculation==='distinct_count';
 const [advanced,setAdvanced]=useState(!!(draft.description||draft.unit||draft.grain_columns.length||draft.filters.length||draft.filter_column||dataset.kind==='join'));
 const eligible=(aggregation:string)=>dataset.columns.filter(c=>aggregation==='count'||c.numeric).map(c=>({value:c.name,label:c.name}));
 const measure=dataset.columns.find(c=>c.name===draft.measure),denominator=dataset.columns.find(c=>c.name===draft.denominator);
 const issue=!measure?t('Select a measure column.'):!distinct&&draft.aggregation!=='count'&&!measure.numeric?t('This aggregation requires a numeric column.'):ratio&&(!denominator||((draft.denominator_aggregation||'sum')!=='count'&&!denominator.numeric))?t('Select a valid denominator column.'):dataset.kind==='join'&&!draft.grain_columns.length?t('Joined datasets require row grain keys before saving a metric.'):draft.filters.length>80?t('A metric supports up to 80 base filters. Remove extra filters before saving.'):'';
 return <form className="metric-editor" onSubmit={e=>{e.preventDefault();if(!issue)save();}}>
  <label className="field"><span>{t('Metric name')}</span><input required maxLength={120} value={draft.name} disabled={busy} onChange={e=>change({...draft,name:e.target.value})}/></label>
  <SelectField label={t('Metric calculation')} value={draft.calculation||'aggregate'} disabled={busy} options={[{value:'aggregate',label:t('Single aggregate')},{value:'distinct_count',label:t('Distinct count')},{value:'ratio',label:t('Ratio of aggregates')}]} onChange={value=>{if(value)change({...draft,calculation:value as MetricDefinition['calculation'],aggregation:value==='distinct_count'?'count':'sum'});}}/>
  <div className="metric-operand">
   <SelectField searchable label={ratio?t('Numerator column'):t('Metric measure')} value={draft.measure} disabled={busy} options={distinct?dataset.columns.map(c=>({value:c.name,label:c.name})):eligible(draft.aggregation)} empty={t('Select a column')} onChange={measure=>change({...draft,measure})}/>
   {!distinct&&<SelectField label={ratio?t('Numerator aggregation'):t('Aggregation')} value={draft.aggregation} disabled={busy} options={(ratio?['sum','count']:['sum','mean','count','median','min','max']).map(value=>({value,label:value.toUpperCase()}))} onChange={value=>{if(value)change({...draft,aggregation:value as ChartConfig['aggregation']});}}/>}
  </div>
  {ratio&&<div className="metric-operand"><SelectField searchable label={t('Denominator column')} value={draft.denominator||''} disabled={busy} options={eligible(draft.denominator_aggregation||'sum')} empty={t('Select a column')} onChange={denominator=>change({...draft,denominator})}/><SelectField label={t('Denominator aggregation')} value={draft.denominator_aggregation||'sum'} disabled={busy} options={['sum','count'].map(value=>({value,label:value.toUpperCase()}))} onChange={value=>{if(value)change({...draft,denominator_aggregation:value as 'sum'|'count'});}}/></div>}
  <div className="metric-formula" aria-label={t('Calculation preview')}><Info size={14} aria-hidden="true"/><code>{metricExpression(draft)}</code></div>
  {ratio&&<p className="small-note">{t('Aggregates are divided after grouping and filtering. Zero denominators produce missing values.')}</p>}
  {!distinct&&draft.aggregation==='count'&&<p className="small-note">{t('COUNT counts non-null values in the selected measure column.')}</p>}
  <details className="metric-optional" open={advanced} onToggle={e=>setAdvanced(e.currentTarget.open)}><summary><SlidersHorizontal size={14} aria-hidden="true"/>{t('Details, grain and base filters')}</summary>
   <label className="field"><span>{t('Description')}</span><textarea maxLength={2000} value={draft.description} disabled={busy} onChange={e=>change({...draft,description:e.target.value})}/></label>
   <label className="field"><span>{t('Unit')}</span><input maxLength={80} value={draft.unit} disabled={busy} onChange={e=>change({...draft,unit:e.target.value})}/></label>
   <FeatureSelector disabled={busy} label={t('Row grain keys (optional)')} options={dataset.columns.map(c=>c.name)} value={draft.grain_columns} limit={12} onChange={grain_columns=>change({...draft,grain_columns})}/>
   <p className="small-note">{t('Grain keys identify individual rows, not chart groups. Duplicate keys are rejected.')}</p>
   <fieldset className="metric-base-filters"><legend>{t('Metric base filters')}</legend><SelectField searchable label={t('Filter column')} value={draft.filter_column} disabled={busy} options={dataset.columns.map(c=>({value:c.name,label:c.name}))} empty={t('No filter')} onChange={filter_column=>change({...draft,filter_column})}/>{draft.filter_column&&<><SelectField label={t('Condition')} value={draft.filter_op} disabled={busy} options={['contains','eq','gt','lt'].map(value=>({value,label:value}))} onChange={value=>{if(value)change({...draft,filter_op:value as ChartConfig['filter_op']});}}/><label className="field"><span>{t('Filter value')}</span><input maxLength={10000} value={draft.filter_value} disabled={busy} onChange={e=>change({...draft,filter_value:e.target.value})}/></label></>}{draft.filters.map((filter,index)=><p key={index}>{filter.column} · {filter.operator}<button type="button" className="text-button" disabled={busy} onClick={()=>change({...draft,filters:draft.filters.filter((_,i)=>i!==index)})}>{t('Remove')}</button></p>)}</fieldset>
  </details>
  <label className="metric-snapshot-consent"><input type="checkbox" required checked={confirmed} disabled={busy} onChange={e=>confirm(e.target.checked)}/><span>{t('Fixed data version: scheduled refreshes will not change this metric until you create a new metric version.')}</span></label>
  {issue&&<p className="small-note metric-input-issue" role="status">{issue}</p>}
  <div className="button-row"><button type="submit" className="button primary" disabled={busy||!confirmed||!draft.name.trim()||!!issue}>{t(revision?'Save new version':'Save metric')}</button><button type="button" className="text-button" disabled={busy} onClick={cancel}>{t('Cancel')}</button></div>
 </form>;
}
