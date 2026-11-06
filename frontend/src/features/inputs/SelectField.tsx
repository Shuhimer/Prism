import {SearchSelect} from './SearchSelect';
import {sourceLabel, t} from '../../i18n';
import {useId} from 'react';

export function SelectField({ label, value, onChange, options, empty = t("선택해 주세요"), disabled = false, searchable }: { label: string; value: string; onChange: (value: string) => void; options: { value: string; label: string }[]; empty?: string; disabled?: boolean; searchable?: boolean }) {
  const showSearch = searchable ?? (/컬럼|열|축|변수|그룹|크기|키/.test(sourceLabel(label)) || options.length > 12);
  const id=useId();
  if(showSearch)return <SearchSelect label={label} value={value} onChange={onChange} options={options} empty={empty} disabled={disabled}/>;
  return <div className="field select-field"><label htmlFor={id}>{label}</label><select id={id} aria-label={label} value={value} onChange={event=>onChange(event.target.value)} disabled={disabled}><option value="">{empty}</option>{options.map(item=><option key={item.value} value={item.value}>{item.label}</option>)}</select></div>;
}
