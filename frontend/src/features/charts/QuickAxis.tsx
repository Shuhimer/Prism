import {ArrowLeft,ArrowRight,ArrowUp,ArrowDown,Rows3,Columns3} from 'lucide-react';
import {t} from '../../i18n';
import type {SearchOption} from '../inputs/selectOptions';
import {quickAxisCandidates} from './quickAxisCandidates';
import './quickAxis.css';

export type AxisListLayout = 'vertical' | 'horizontal';

export function QuickAxis({axis,value,options,layout,onToggleLayout,onChange,disabled=false}:{
  axis:'x'|'y'; value:string; options:SearchOption[]; layout:AxisListLayout;
  onToggleLayout?:()=>void; onChange:(value:string)=>void; disabled?:boolean;
}) {
  const eligible=options.filter(option=>!option.disabledReason);
  const {visible,previous,next}=quickAxisCandidates(eligible,value);
  if(!eligible.length)return null;
  const vertical=layout==='vertical';
  const Previous=vertical?ArrowUp:ArrowLeft, Next=vertical?ArrowDown:ArrowRight;
  const label=t(axis==='x'?'Quick X selection':'Quick Y selection');
  return <div className="quick-axis-group" role="group" aria-label={label}>
    {onToggleLayout&&<div className="quick-axis-toolbar"><span>{t('Quick column selection')}</span>
      <button type="button" className="icon-button" aria-label={t('Horizontal column list')} aria-pressed={!vertical}
        title={t(vertical?'Show columns horizontally':'Show columns vertically')} onClick={onToggleLayout}>
        {vertical?<Columns3 size={15}/>:<Rows3 size={15}/>}
      </button>
    </div>}
    <div className="quick-axis" data-layout={layout}>
      <button type="button" className="quick-axis-step" aria-label={`${t('Previous column')} (${axis.toUpperCase()})`} title={t('Previous column')} disabled={disabled||!previous} onClick={()=>previous&&onChange(previous.value)}><Previous size={14}/></button>
      <div className="quick-axis-candidates">{visible.map(option=><button type="button" key={option.value} title={option.label} aria-pressed={option.value===value} disabled={disabled} onClick={()=>{if(option.value!==value)onChange(option.value);}}>{option.label}</button>)}</div>
      <button type="button" className="quick-axis-step" aria-label={`${t('Next column')} (${axis.toUpperCase()})`} title={t('Next column')} disabled={disabled||!next} onClick={()=>next&&onChange(next.value)}><Next size={14}/></button>
    </div>
  </div>;
}
