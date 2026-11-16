import {useEffect,useRef,useState} from 'react';
import {ScanSearch} from 'lucide-react';
import {api,number,post} from '../../api';
import {t,tx} from '../../i18n';
import {HelpTip} from '../inputs/HelpTip';
import type {Relationship} from './model';
import type {KeyEvidence as Evidence} from './intelligence';
export function KeyEvidence({relationship,disabled,onCardinality}:{relationship:Relationship;disabled:boolean;onCardinality:(value:Relationship['cardinality'])=>void}){
 const [result,setResult]=useState<Evidence|null>(null),[error,setError]=useState(''),[busy,setBusy]=useState(false);
 const pending=useRef<AbortController|null>(null);
 const section=useRef<HTMLElement>(null);
 useEffect(()=>()=>pending.current?.abort(),[]);
 useEffect(()=>{if(!result)return;const panel=section.current?.closest<HTMLElement>('.relationship-inspector');if(panel&&section.current)panel.scrollTop+=section.current.getBoundingClientRect().top-panel.getBoundingClientRect().top-16;},[result]);
 async function inspect(){if(pending.current)return;const controller=new AbortController();pending.current=controller;setBusy(true);setError('');try{const value=await api<Evidence>('/relationships/evidence',{...post({relationship,max_rows:10000}),signal:controller.signal});if(!controller.signal.aborted)setResult(value);}catch(reason){if(!controller.signal.aborted)setError(String(reason));}finally{if(pending.current===controller){pending.current=null;if(!controller.signal.aborted)setBusy(false);}}}
 return <section ref={section} className="relation-evidence"><div className="button-row"><button type="button" className="button" disabled={disabled||busy} onClick={()=>void inspect()}><ScanSearch size={15}/>{t(busy?'Working…':'Check matching keys')}</button><HelpTip label={t('Check matching keys')}>{t('Checks up to 10,000 rows per dataset. A prefix sample cannot confirm population coverage or uniqueness.')}</HelpTip></div>
 {error&&<p role="alert" className="small-note">{error}</p>}
 {result&&<><strong>{t(result.scope==='full'?'Full key check':'Prefix sample check')}</strong><div className="relation-evidence-grid">{([['source',t('원본 데이터셋')],['target',t('대상 데이터셋')]] as const).map(([side,label])=><div key={side}><b>{label}</b><span>{tx('Checked {0} / {1} rows',[number(result[side].examined_rows),number(result[side].total_rows)])}</span><span>{t('Matching rows')}: {number(result[side].matched_rows)}</span><span>{t('Missing keys')}: {number(result[side].null_key_rows)}</span><span>{t('Duplicate key rows')}: {number(result[side].duplicate_key_rows)}</span></div>)}</div><p className="small-note">{t(result.warning)}</p>{result.cardinality&&<button type="button" className="text-button" disabled={disabled} onClick={()=>onCardinality(result.cardinality!)}>{t('Use checked cardinality')} · {{one_to_one:'1 : 1',one_to_many:'1 : N',many_to_one:'N : 1',many_to_many:'N : M'}[result.cardinality]}</button>}</>}
 </section>;
}
