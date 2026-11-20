import {Pencil} from 'lucide-react';
import {t,tx} from '../../../i18n';

type Props={
  question:string;
  group:string;
  measurements:string[];
  disabled:boolean;
  needsConfirmation:boolean;
  onEdit:(role:'group'|'features')=>void;
  onConfirm:()=>void;
};

export function ComparisonQuestion({question,group,measurements,disabled,needsConfirmation,onEdit,onConfirm}:Props){
  const complete=Boolean(group&&measurements.length);
  const groupLabel=group||t('Choose a group column');
  const measureLabel=measurements.length?measurements.slice(0,2).join(', '):t('Choose measurements');
  const groupButton=<button type="button" key="group" disabled={disabled} onClick={()=>onEdit('group')}><bdi>{groupLabel}</bdi><Pencil size={12} aria-hidden="true"/></button>;
  const measureButton=<button type="button" key="features" disabled={disabled} onClick={()=>onEdit('features')}><bdi>{measureLabel}</bdi>{measurements.length>2&&<small>{tx('+{0} more',[measurements.length-2])}</small>}<Pencil size={12} aria-hidden="true"/></button>;
  return <section className="comparison-question" aria-label={t('Comparison question')}>
    <h3>{t('Comparison question')}</h3>
    {!complete&&<p className="small-note">{t('Select measured numeric columns and one separate group column.')}</p>}
    <div className="comparison-question-roles">
      {complete?tx(question,[groupButton,measureButton]):<>{groupButton}{measureButton}</>}
    </div>
    {needsConfirmation&&<div className="comparison-question-confirm">
      <span>{t('Confirm the group and measurements to run this comparison.')}</span>
      <button type="button" className="text-button" disabled={disabled||!complete} onClick={onConfirm}>{t('Confirm these columns')}</button>
    </div>}
  </section>;
}
