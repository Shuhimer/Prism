import {useState} from 'react';
import {t,tx} from '../../i18n';
import {number} from '../../api';
import type {Cell,Dataset} from '../../types';
import {SelectField} from '../inputs/SelectField';
import type {PreviewRows} from './ResultPreview';

type Props={
  source:Dataset; initialColumn?:string; atSource:boolean; parentName:string; columns:string[]; preview:PreviewRows|null;
  disabled:boolean; onAdd:(operation:string,column:string)=>void;
};

export function PreparationByColumn({source,initialColumn,atSource,parentName,columns,preview,disabled,onAdd}:Props){
  const [open,setOpen]=useState(atSource);
  const [selection,setSelection]=useState(initialColumn||'');
  const column=columns.includes(selection)?selection:'';
  const profile=atSource?source.columns.find(item=>item.name===column):undefined;
  const dtype=profile?.dtype??preview?.schema.find(item=>item.name===column)?.dtype;
  const numeric=profile?.numeric??/^(u?int|tinyint|smallint|bigint|hugeint|float|double|real|decimal|numeric)/i.test(dtype??'');
  const isText=/varchar|char|string|utf8|text/i.test(dtype??'');
  const missingColumns=open&&atSource&&!column?source.columns.filter(item=>item.missing>0).sort((a,b)=>b.missing-a.missing).slice(0,3):[];
  const rows=atSource?source.preview:preview?.rows;
  const examples:Cell[]=[];
  if(open&&column&&rows)for(const row of rows){
    const value=row[column];
    if(value!=null&&!examples.includes(value)&&String(value).trim()!=='')examples.push(value);
    if(examples.length===3)break;
  }
  const actions:[string,string][]=[
    ...(isText?[['trim','Clean extra spaces'],['replace','Standardize text labels']] as [string,string][]:[]),
    ...(numeric?[['treat_outliers','Review extreme values']] as [string,string][]:[]),
    ['fill_missing','Fill a missing value'],['drop_missing','Exclude incomplete rows'],
    ['cast','Change the column type'],['filter','Keep rows matching a condition'],['calculate','Derive a new measure'],
  ];
  return <details className="prepare-by-column" open={open} onToggle={event=>setOpen(event.currentTarget.open)}>
    <summary>{t('Plan a change from a column')}</summary>
    {open&&<div className="prepare-column-plan">
      <SelectField searchable label={t('Column to inspect')} value={column} onChange={setSelection}
        disabled={disabled} options={columns.map(name=>({value:name,label:name}))}/>
      {missingColumns.length>0&&<div className="prepare-column-evidence">{t('Columns with missing values')}{missingColumns.map(item=><button key={item.name} type="button" className="text-button" disabled={disabled} onClick={()=>setSelection(item.name)}>{item.name} · {number(item.missing)}</button>)}</div>}
      {column&&<div className="prepare-column-evidence" aria-live="polite">
        <span>{parentName}</span>{dtype&&<strong>{dtype}</strong>}
        {profile&&<span>{tx('Missing: {0}',[number(profile.missing)])}</span>}
        {examples.length>0&&<span>{t('Sample values')} · <code>{examples.map(value=>typeof value==='string'?JSON.stringify(value.slice(0,64)):String(value)).join(' / ')}</code></span>}
      </div>}
      {column&&<div className="prepare-column-intents" role="group" aria-label={t('What should change?')}>
        {actions.map(([kind,label])=><button key={kind} type="button" className="button" disabled={disabled} onClick={()=>onAdd(kind,column)}>{t(label)}</button>)}
      </div>}
    </div>}
  </details>;
}
