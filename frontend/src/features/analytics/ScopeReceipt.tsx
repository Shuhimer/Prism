import {number} from '../../api';
import {t,tx} from '../../i18n';
import type {AnalysisResult} from '../../types';
const labels:Record<string,string>={full:'Whole-data analysis',pairwise_uniform:'Pairwise correlation sample',pairwise_all:'All pairwise-valid observations',uniform:'Random observation sample',subject_uniform:'Uniform subject cohort sample',stratified:'Group/class-stratified sample',latest:'Latest ordered window',valid_only:'All complete observations',per_column:'Scope selected separately per column'};
export function ScopeReceipt({value,compact=false}:{value?:AnalysisResult['automatic_selection'];compact?:boolean}){
 if(!value)return null;
 return <div className="analysis-scope-receipt" role="note"><strong>{t(labels[value.strategy]||value.strategy)}</strong>{!compact&&value.population_rows!=null&&<span>{tx('Selected {0} of {1} observation rows',[number(value.selected_rows),number(value.population_rows)])}</span>}{!compact&&!['full','latest'].includes(value.strategy)&&value.excluded_invalid_rows!=null&&value.excluded_invalid_rows>0&&<span>{tx('{0} incomplete rows excluded before selection',[number(value.excluded_invalid_rows)])}</span>}</div>;
}
