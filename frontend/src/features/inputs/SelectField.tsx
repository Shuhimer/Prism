import {SearchSelect} from './SearchSelect';
import {sourceLabel, t} from '../../i18n';
import {useId} from 'react';
import type {SearchOption} from './selectOptions';

export function SelectField({ label, value, onChange, options, empty = t("선택해 주세요"), disabled = false, searchable, required=false, presentation='list' }: { label: string; value: string; onChange: (value: string) => void; options: SearchOption[]; empty?: string; disabled?: boolean; searchable?: boolean; required?: boolean; presentation?: 'list'|'catalog' }) {
  const showSearch = presentation==='catalog' || options.some(option=>!!option.disabledReason) || (searchable ?? (/컬럼|열|축|변수|그룹|크기|키/.test(sourceLabel(label)) || options.length > 12));
  const id=useId();
  if(showSearch)return <SearchSelect label={label} value={value} onChange={onChange} options={options} empty={empty} disabled={disabled} required={required} presentation={presentation}/>;
  return <div className="field select-field"><label htmlFor={id}>{label}</label><select id={id} aria-label={label} value={value} onChange={event=>{if(!options.find(item=>item.value===event.target.value)?.disabledReason)onChange(event.target.value);}} disabled={disabled} required={required}>{!required&&<option value="">{empty}</option>}{options.map(item=><option key={item.value} value={item.value} disabled={!!item.disabledReason} title={item.disabledReason}>{item.label}</option>)}</select></div>;
}
