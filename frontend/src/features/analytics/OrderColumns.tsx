import {SelectField} from '../../components';
import {analysisColumnOptions} from './analysisAvailability';
import {AnalysisAvailabilityContext} from './useAnalysisAvailability';
import {useContext} from 'react';
import {t} from '../../i18n';
import type {AnalysisConfig,Dataset} from '../../types';
export function OrderColumns({config,dataset,change}:{config:AnalysisConfig;dataset?:Dataset|null;change:(value:AnalysisConfig)=>void}){
 const availability=useContext(AnalysisAvailabilityContext);
 const keys=config.order_columns?.length?config.order_columns:config.order_column?[config.order_column]:[''];
 const update=(next:string[])=>change({...config,order_columns:next,order_column:next[0]||''});
 const move=(i:number,delta:number)=>{const next=[...keys];[next[i],next[i+delta]]=[next[i+delta],next[i]];update(next);};
 return <div className="order-columns"><span className="config-label">{t('Time / order columns')}</span>{keys.map((key,i)=><div className="order-column-row" key={i}>
  <SelectField searchable label={`${i+1}. ${t('Order column')}`} value={key} options={analysisColumnOptions(dataset?.columns||[],availability?.roles[i===0?'order_column':'order_columns'],i===0?'order':'any',t,new Set([...keys.filter(name=>name!==key),...config.features]))} onChange={value=>update(keys.map((v,j)=>i===j?value:v))}/>
  <div className="button-row"><button type="button" className="icon-button" aria-label={`${t('Move up')} ${i+1}`} disabled={i===0} onClick={()=>move(i,-1)}>↑</button><button type="button" className="icon-button" aria-label={`${t('Move down')} ${i+1}`} disabled={i===keys.length-1} onClick={()=>move(i,1)}>↓</button><button type="button" className="icon-button" aria-label={`${t('Remove order column')} ${i+1}`} disabled={keys.length===1} onClick={()=>update(keys.filter((_,j)=>j!==i))}>×</button></div>
 </div>)}<button type="button" className="text-button" disabled={keys.length>=16||keys.some(k=>!k)} onClick={()=>update([...keys,''])}>{t('Add order column')}</button><p className="small-note">{t('Sort ascending by column priority. The first column must be numeric or temporal; combined keys must be unique and complete. Composite forecasts use observation steps, not elapsed time. Filter independent series first.')}</p></div>;
}
