import {t} from '../../i18n';
import type {SearchOption} from '../inputs/selectOptions';
import {quickAxisCandidates} from './quickAxisCandidates';
import './quickAxis.css';

export function QuickAxis({axis,value,options,onChange,disabled=false}:{axis:'x'|'y';value:string;options:SearchOption[];onChange:(value:string)=>void;disabled?:boolean}) {
  const eligible=options.filter(option=>!option.disabledReason);
  const {visible,previous,next}=quickAxisCandidates(eligible,value);
  if(!eligible.length)return null;
  return <div className="quick-axis" role="group" aria-label={t(axis==='x'?'Quick X selection':'Quick Y selection')}>
    <button type="button" className="quick-axis-step" aria-label={`${t('Previous column')} (${axis.toUpperCase()})`} title={t('Previous column')} disabled={disabled||!previous} onClick={()=>previous&&onChange(previous.value)}>‹</button>
    <div className="quick-axis-candidates">{visible.map(option=><button type="button" key={option.value} title={option.label} aria-pressed={option.value===value} disabled={disabled} onClick={()=>{if(option.value!==value)onChange(option.value);}}>{option.label}</button>)}</div>
    <button type="button" className="quick-axis-step" aria-label={`${t('Next column')} (${axis.toUpperCase()})`} title={t('Next column')} disabled={disabled||!next} onClick={()=>next&&onChange(next.value)}>›</button>
  </div>;
}
