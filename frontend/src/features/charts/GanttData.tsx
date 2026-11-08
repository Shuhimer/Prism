import {useState} from 'react';
import {candleTime} from './chartOptions';
import {t} from '../../i18n';
import {number} from '../../api';
import {Table} from '../../components';
import type {ChartResult} from '../../types';
export function GanttData({result}:{result:ChartResult}){
 const [open,setOpen]=useState(false),receipt=result.gantt;if(!receipt)return null;
 const rows=result.data as {lane:number;label:string;start:number;end:number;start_native:string;end_native:string;resource:string|null;duration_ms:number;duration_ns_text:string;milestone:boolean;coordinate_collapsed:boolean;matching_tuple_rows?:number}[];
 const columns=['Lane','Task label','Start time','End time','Resource','Duration (ms)','Exact duration (ns)','Milestone','Collapsed positive interval','Matching original rows','Native start (UTC)','Native end (UTC)'];
 return <details className="distribution-data" data-export-ignore="true" onToggle={event=>setOpen(event.currentTarget.open)}><summary>{t('Task interval data')}</summary>{open&&<><p>{t('All bounded intervals are retained; lane scrolling changes only the viewport.')}{' '}{t('Valid rows')}: {number(receipt.valid_rows)}/{number(receipt.source_rows)} · {receipt.time_zone}</p>{receipt.collapsed_count>0&&<p>{t('Collapsed positive intervals')}: {number(receipt.collapsed_count)}</p>}<Table label={t('Task interval data')} columns={columns} translateHeaders rows={rows.map(row=>({'Lane':row.lane+1,'Task label':JSON.stringify(row.label),'Start time':candleTime(row.start,receipt.time_zone),'End time':candleTime(row.end,receipt.time_zone),'Resource':row.resource==null?'—':JSON.stringify(row.resource),'Duration (ms)':row.duration_ms,'Exact duration (ns)':row.duration_ns_text,'Milestone':row.milestone,'Collapsed positive interval':row.coordinate_collapsed,'Matching original rows':row.matching_tuple_rows??null,'Native start (UTC)':row.start_native,'Native end (UTC)':row.end_native}))}/></>}</details>;
}
