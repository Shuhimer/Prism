import type {Column} from '../../types';
import {categoryColumnCompatible,orderColumnCompatible} from './featureSelectionPolicy';

export type AvailabilityStatus={status:'eligible'|'unavailable'|'unknown';reasons:string[];minimum_rows?:number;valid_rows_upper_bound?:number};
export type AnalysisAvailability={dataset_id:string;metadata_status:'available'|'unknown';methods:Record<string,AvailabilityStatus>;roles:Record<string,Record<string,AvailabilityStatus>>;config_issues:string[]};
export type ColumnKind='any'|'numeric'|'category'|'order';

export function unavailableReason(status:AvailabilityStatus|undefined,translate:(text:string)=>string):string|undefined {
  if(status?.status!=='unavailable')return undefined;
  return status.reasons.map(reason=>reason==='Too few valid values for this input.'&&status.minimum_rows!=null&&status.valid_rows_upper_bound!=null
    ?translate('Requires at least {0} valid values; this column has {1}.').replace('{0}',String(status.minimum_rows)).replace('{1}',String(status.valid_rows_upper_bound))
    :translate(reason)).join(' ')||translate('This input is not available for this method.');
}

/** Keep incompatible options discoverable. Unknown statistics are never evidence of invalidity. */
export function analysisColumnOptions(columns:readonly Column[],statuses:Record<string,AvailabilityStatus>|undefined,kind:ColumnKind,translate:(text:string)=>string,excluded:ReadonlySet<string>=new Set()) {
  return columns.map(column=>{
    const typeReason=kind==='numeric'&&!column.numeric?'Requires a numeric column.':kind==='category'&&!categoryColumnCompatible(column)?'Requires a numeric or text category column.':kind==='order'&&!orderColumnCompatible(column,0)?'Requires a numeric or date/time column.':undefined;
    return {value:column.name,label:column.name,disabledReason:excluded.has(column.name)?translate('Already used in another input role.'):typeReason?translate(typeReason):unavailableReason(statuses?.[column.name],translate)};
  });
}
