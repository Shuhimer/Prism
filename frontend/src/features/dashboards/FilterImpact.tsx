import {useState} from 'react';
import {createPortal} from 'react-dom';
import {X} from 'lucide-react';
import {t,tx} from '../../i18n';
import {useDialogFocus} from '../../useDialogFocus';
import {widgetTitle} from './WidgetGlyph';
import type {dashboardFilterTargets,TargetReason} from './filterTargets';
import './filterImpact.css';

type Targets=ReturnType<typeof dashboardFilterTargets>;
const reasons:Record<TargetReason,string>={
  mixed:'Same and related datasets',direct:'Same dataset',related:'Via dataset relationship',fixed:'Dashboard filters disabled',
  saved:'Saved analysis result',manual:'Regenerate the insight to apply',unrelated:'No filter path',selection:'Selection source',
};
function ImpactDialog({targets,sourceNames,close}:{targets:Targets;sourceNames:Map<string,string>;close:()=>void}){
  const ref=useDialogFocus(close);
  return createPortal(<div className="canvas-dialog-backdrop" onMouseDown={event=>{if(event.target===event.currentTarget)close();}}>
    <div className="canvas-dialog filter-impact-dialog" ref={ref} role="dialog" aria-modal="true" aria-label={t('Filter impact')} tabIndex={-1}>
      <div className="canvas-dialog-heading"><h2>{t('Filter impact')}</h2><button type="button" className="icon-button" aria-label={t('닫기')} onClick={close}><X size={16}/></button></div>
      <ul>{Array.from(targets.values(),({widget,reason,sources})=><li key={widget.id}>
        <strong>{widgetTitle(widget)}</strong><span>{t(reasons[reason])}{sources.size>0 && <> · {Array.from(sources,id=>sourceNames.get(id)||t('AI 에이전트')).join(', ')}</>}</span>
      </li>)}</ul>
    </div></div>,document.body);
}
export function FilterImpact({targets,sourceNames}:{targets:Targets;sourceNames:Map<string,string>}){
  const [open,setOpen]=useState(false);
  const count=Array.from(targets.values()).filter(target=>['direct','related','mixed'].includes(target.reason)).length;
  return <><button type="button" className="text-button" data-export-ignore="true" aria-haspopup="dialog" onClick={()=>setOpen(true)}>{tx('Filter targets ({0})',[count])}</button>
    {open&&<ImpactDialog targets={targets} sourceNames={sourceNames} close={()=>setOpen(false)}/>}</>;
}
