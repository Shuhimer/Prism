import {HelpTip} from '../inputs/HelpTip';
import {useId} from 'react';
import {SelectField} from '../../components';
import {t} from '../../i18n';
import {validRelativeDate,type SqlParameter} from './sqlParameters';

export function SqlTemporalParameter({value,onChange}:{value:SqlParameter;onChange:(patch:Partial<SqlParameter>)=>void}){
 const id=useId();
 const valid=value.source!=='relative'||validRelativeDate(value.value);
 return <>{value.source==='relative'?<label className="field sql-relative"><span>{t('Relative date / time')}<HelpTip label={t('Relative date / time')}>{t('today: local midnight · now: current time · w/d/h/m/s: weeks/days/hours/minutes/seconds')}</HelpTip></span><input value={value.value} onChange={e=>onChange({value:e.target.value})} placeholder="today - 10d" maxLength={256} aria-label={t('Relative date / time')} aria-describedby={!valid?`${id}-error`:undefined} spellCheck={false} aria-invalid={!valid}/>{!valid&&<small id={`${id}-error`} role="alert">{t('Use today or now with integer offsets, for example today - 10d or now - 30m.')}</small>}</label>:<label className="field"><span>{t('Day offset')}</span><input type="number" min={-36600} max={36600} value={value.offset_days} onChange={e=>onChange({offset_days:+e.target.value})}/></label>}
 <SelectField label={t('Date format')} value={value.format} onChange={format=>onChange({format:format as SqlParameter['format']})} options={[['native','Native date / time'],['iso','ISO text'],['compact_date','YYYYMMDD'],['compact_datetime','YYYYMMDDHHmmss']].map(([value,label])=>({value,label:t(label)}))}/></>;
}
