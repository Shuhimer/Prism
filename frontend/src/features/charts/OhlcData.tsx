import {candleTime} from './chartOptions';
import {useState} from 'react';
import {t} from '../../i18n';
import {number} from '../../api';
import {Table} from '../../components';
import type {ChartResult} from '../../types';
export function OhlcData({result}:{result:ChartResult}){
 const [open,setOpen]=useState(false),scope=result.ohlc;
 if(!scope)return null;
 const rows=result.data as {x:number;label:string;open:number;close:number;low:number;high:number;direction:string}[];
 const columns=['Candle time','Open price','Close price','Low price','High price','Direction'];
 return <details className="distribution-data" data-export-ignore="true" onToggle={event=>setOpen(event.currentTarget.open)}><summary>{t('OHLC data')}</summary>{open&&<>
  <p>{t('Valid candles')}: {number(scope.valid_rows)} · {t('Displayed candles')}: {number(scope.displayed_rows)} · {t('Excluded rows')}: {number(scope.excluded_rows)} · {t('Older valid candles omitted')}: {number(scope.older_valid_rows)}</p>
  <p>{candleTime(scope.window_start,scope.time_zone)} — {candleTime(scope.window_end,scope.time_zone)} · {scope.time_zone}</p>
  {scope.exclusions&&<p>{Object.entries(scope.exclusions).map(([reason,count])=>`${t(({missing_time:'Missing candle time',missing_or_nonfinite_prices:'Missing or nonfinite prices',invalid_envelope:'Invalid OHLC envelope'} as Record<string,string>)[reason]||reason)}: ${number(count)}`).join(' · ')}</p>}
  {scope.projection_warning&&<p role="note">{scope.projection_warning}</p>}
  <Table label={t('OHLC data')} columns={columns} translateHeaders rows={rows.map(row=>({'Candle time':candleTime(row.x,scope.time_zone),'Open price':row.open,'Close price':row.close,'Low price':row.low,'High price':row.high,'Direction':t(row.direction==='up'?'Rising candle':row.direction==='down'?'Falling candle':'Flat candle')}))}/>
 </>}</details>;
}
