import {csvCell,download} from '../../api';
import {t} from '../../i18n';
import type {ChartResult} from '../../types';
import {exportImage,type ChartInstance} from './ChartViewLazy';

function record(value:unknown):Record<string,unknown>{
  if(Array.isArray(value))return Object.fromEntries(value.map((cell,index)=>[`value_${index+1}`,cell]));
  if(value!==null&&typeof value==='object')return value as Record<string,unknown>;
  return {value};
}

/** Serialize only the result already returned for this chart, on explicit request. */
export async function chartCsv(data:ChartResult['data']){
  const columns=new Set<string>();
  const chunkSize=2048;
  for(let index=0;index<data.length;index++){
    for(const key of Object.keys(record(data[index])))columns.add(key);
    if((index+1)%chunkSize===0)await new Promise(resolve=>setTimeout(resolve,0));
  }
  const headers=Array.from(columns);
  const parts:BlobPart[]=['\uFEFF',headers.map(csvCell).join(',')];
  for(let start=0;start<data.length;start+=chunkSize){
    const lines=data.slice(start,start+chunkSize).map(value=>{
      const row=record(value);
      return headers.map(key=>{
        const cell=Object.hasOwn(row,key)?row[key]:null;
        return csvCell(cell!==null&&typeof cell==='object'?JSON.stringify(cell):cell);
      }).join(',');
    });
    parts.push('\r\n',lines.join('\r\n'));
    if(start+chunkSize<data.length)await new Promise(resolve=>setTimeout(resolve,0));
  }
  return new Blob(parts,{type:'text/csv;charset=utf-8'});
}

export function chartExportActions(chart:ChartInstance|null,result:ChartResult|null,title:string){
  return [
    {label:t('PNG 이미지'),disabled:!chart,run:()=>exportImage(chart,title,'png')},
    {label:t('SVG 벡터 이미지'),disabled:!chart,run:()=>exportImage(chart,title,'svg')},
    {label:t('Chart result rows (CSV)'),disabled:!result?.data.length,run:async()=>{
      if(result?.data.length)download(await chartCsv(result.data),`${title||result.kind}.csv`,'text/csv;charset=utf-8');
    }},
  ];
}
