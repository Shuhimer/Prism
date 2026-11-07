import type {TableColumnKind, TableFilter} from './tableView';
/** Inject translation so labels can be reused without application context. */
export function filterLabels(kind:TableColumnKind,t:(key:string)=>string):Record<TableFilter['operator'],string> {
  const labels={in:t('In selected values'),not_in:t('Exclude selected values'),contains:t('Contains text'),not_contains:t('Does not contain text'),starts_with:t('Starts with'),ends_with:t('Ends with'),eq:t('Equals'),neq:t('Does not equal'),gt:t('Greater than'),gte:t('Greater than or equal'),lt:t('Less than'),lte:t('Less than or equal'),is_null:t('Is empty (null)'),not_null:t('Is not empty')};
  return kind==='date'||kind==='datetime'?{...labels,gt:t('After date'),gte:t('On or after'),lt:t('Before date'),lte:t('On or before')}:labels;
}
