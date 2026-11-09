import {distributionGroupLabel,hasZeroMeasurementOrigin} from './distributionPresentation';
import {evidenceColumns,evidenceColumnTypes,densityBinsMerged} from './chartEvidencePresentation';
import {useState} from 'react';
import {Table,SelectField} from '../../components';
import {t} from '../../i18n';
import type {Cell,ChartResult} from '../../types';
const status=(value:unknown)=>value==null?null:t(value==='finite'?'Finite value':value==='overflow'?'Exceeds numeric range':value==='underflow'?'Below numerical precision':String(value).startsWith('unavailable')?'Unavailable':String(value));
const cell=(value:unknown):Cell=>value==null?null:['string','number','boolean'].includes(typeof value)?value as Cell:JSON.stringify(value);
/** Lazy shared virtual tables preserve raw text/status and complete aggregate receipts. */
export function ChartEvidenceData({result}:{result:ChartResult}){
 const [open,setOpen]=useState(false),[view,setView]=useState('values'),m=result.distribution_summary,a=result.aggregation,d=result.density2d,h=result.histogram;if(!m&&!a&&!d&&!h)return null;
 const groupLabels=new Map((m?.groups||[]).map(group=>[group.group_key,distributionGroupLabel(group,t)]));
 const details=Array.isArray(a?.groups)?a.groups as Record<string,unknown>[]:[];
 const rows=open?(result.data as Record<string,unknown>[]).map((row,index)=>({...details[index],...row})):[];
 const densityColumns=[`X${result.x_axis_type==='time'?' (ms)':''} · ${t('Lower bound')}`,`X${result.x_axis_type==='time'?' (ms)':''} · ${t('Upper bound')}`,`Y${result.y_axis_type==='time'?' (ms)':''} · ${t('Lower bound')}`,`Y${result.y_axis_type==='time'?' (ms)':''} · ${t('Upper bound')}`,t('Count')];
 const histogramColumns=[t('Lower bound'),t('Upper bound'),t('Count')];
 const columns=d?densityColumns:h?histogramColumns:evidenceColumns(m?.kind,view);
 const merged=d&&densityBinsMerged(d);
 const mapped:Record<string,Cell>[]=!open?[]:h?rows.map((r,index)=>Object.fromEntries(histogramColumns.map((key,col)=>[key,cell([h.edges[index],h.edges[index+1],r.value][col])]))):d?rows.map(r=>Object.fromEntries(densityColumns.map((key,index)=>[key,cell([r.x,r.x_end,r.y,r.y_end,r.value][index])]))):view==='groups'?(m?.groups||[]).map(g=>({'Group':distributionGroupLabel(g,t),'Valid rows':g.valid_rows,'Excluded rows':g.excluded_rows,'Applied bandwidth':g.bandwidth_text??null,'Bandwidth status':status(g.bandwidth_status),'Total outliers':cell(g.outlier_count),'Displayed outliers':cell(g.displayed_outlier_count),'Omitted outliers':cell(g.omitted_outlier_count),'Lower outliers':cell(g.lower_outlier_count),'Upper outliers':cell(g.upper_outlier_count)})):rows.map(r=>({'Label':cell(groupLabels.get(String(r.group_key))??r.label??r.measurement_text??r.x),'Series':cell(r.group!=null?groupLabels.get(String(r.group_key))??r.group:r.group),'Value':cell(r.value??r.median),'Value text':cell(r.value_text??r.median_text??r.values_text),'Numeric status':Array.isArray(r.values_status)?r.values_status.map(status).join(' / '):status(r.value_status??r.median_status),'Contributing rows':cell(r.contributing_count??r.count),'Source rows':cell(r.source_count),'Excluded rows':cell(r.excluded_count)}));
 return <details className="distribution-data" data-export-ignore="true" onToggle={e=>setOpen(e.currentTarget.open)}><summary>{t('Aggregate and distribution data')}</summary>{open&&<>
 {h&&<p data-histogram-resolution title={h.boundary_rule}>{t('Requested bins')}: {h.bins_requested} · {t('Effective bins')}: {h.bins_actual} · {t('Valid rows')}: {h.valid_rows} · {t('Excluded rows')}: {h.excluded_rows}{!h.constant&&h.bins_actual<h.bins_requested&&<> · {t('Representable bin edges are merged; counts use the effective edges.')}</>}</p>}
 {d&&<p data-density-resolution title={d.boundary_rule} aria-label={`${t('Requested bins')}: ${d.bins_requested??'—'}; ${t('Effective bins')}: X ${d.bins_actual?.x??'—'}, Y ${d.bins_actual?.y??'—'}`}>{t('Requested bins')}: {d.bins_requested??'—'} · {t('Effective bins')}: X {d.bins_actual?.x??'—'}, Y {d.bins_actual?.y??'—'} · {t('Valid rows')}: {d.valid_rows} · {t('Excluded rows')}: {d.excluded_rows}{merged&&<> · {t('Representable bin edges are merged; counts use the effective edges.')}</>}</p>}
 {m&&<p>{t(m.algorithm)} · N={m.valid_rows}/{m.source_rows} · {t('Excluded rows')}: {m.excluded_rows} · {t('Measurement coordinate')}: {m.measurement_origin_text} + axis × {m.measurement_coordinate_scale}{m.kind!=='box'&&<> · {t('Density coordinate')}: axis × {m.density_coordinate_scale}</>}</p>}
 {m?.kind==='kde'&&!hasZeroMeasurementOrigin(m)&&<p>{t('Range selection is unavailable for offset density coordinates. Native group selection remains available when a group is configured.')}</p>}
 {a&&<p>{t('Displayed / full groups')}: {String(a.displayed_groups??'—')}/{String(a.full_groups??'—')} · {t('Omitted groups')}: {String(a.omitted_groups??'—')} · {t('Denominator scope')}: {String(a.denominator_scope??'—')}</p>}
 {a&&<details><summary>{t('Aggregation receipt')}</summary>{Object.entries(a).filter(([,v])=>v==null||typeof v!=='object').map(([key,value])=><p key={key}>{key}: {String(value??'—')}</p>)}</details>}
 {m&&<SelectField label={t('Distribution evidence view')} value={view} options={[{value:'values',label:t('Displayed values')},{value:'groups',label:t(m.kind==='box'?'Total outliers':'Group counts and smoothing')}]} onChange={setView}/>}
 <Table key={`${m?.kind||(h?'histogram':d?'density2d':'aggregate')}:${view}`} columnTypes={d||h?Object.fromEntries(columns.map(key=>[key,'DECIMAL'])):evidenceColumnTypes(m?.kind,view)} label={t('Aggregate and distribution data')} translateHeaders={!d&&!h} columns={columns} rows={mapped}/>
 </>}</details>;
}
