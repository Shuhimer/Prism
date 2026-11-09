import {t} from '../../i18n';
import {SelectField} from '../../components';
import {HelpTip} from '../inputs/HelpTip';
export type RegularSeriesSettings={scope:'auto'|'full'|'latest';windowRows:number;grid:'auto'|'elapsed'|'calendar';timeZone:string};
export function RegularSeriesControls({value,change,scopeLabel,disabled=false,minimumRows=2}:{value:RegularSeriesSettings;change:(next:RegularSeriesSettings)=>void;scopeLabel?:string;disabled?:boolean;minimumRows?:number}){
 return <div className="regular-series-controls"><SelectField disabled={disabled} label={scopeLabel||t('Series scope')} value={value.scope} options={[{value:'auto',label:t('Automatic')},{value:'full',label:t('All ordered observations')},{value:'latest',label:t('Latest contiguous window')}]} onChange={scope=>change({...value,scope:scope as RegularSeriesSettings['scope']})}/>
  <label className="field"><span>{t('Series window rows')}<HelpTip label={t('Series window rows')}>{t('Auto retains all rows within the configured bound; otherwise it uses the latest contiguous window. Full rejects sources above the bound. No interpolation or random sampling.')}</HelpTip></span><input disabled={disabled} aria-label={t('Series window rows')} type="number" min={minimumRows} max="100000" step="1" value={Number.isFinite(value.windowRows)?value.windowRows:''} onChange={event=>change({...value,windowRows:event.target.value.trim()===''?NaN:Number(event.target.value)})}/></label>
  <SelectField disabled={disabled} label={t('Series grid')} value={value.grid} options={[{value:'auto',label:t('Automatic cadence')},{value:'elapsed',label:t('Elapsed interval')},{value:'calendar',label:t('Calendar cadence')}]} onChange={grid=>change({...value,grid:grid as RegularSeriesSettings['grid']})}/>
  <label className="field"><span>{t('Time zone (IANA)')}</span><input disabled={disabled} aria-label={t('Time zone (IANA)')} value={value.timeZone} placeholder="UTC" onChange={event=>change({...value,timeZone:event.target.value})}/></label>
 </div>;
}
