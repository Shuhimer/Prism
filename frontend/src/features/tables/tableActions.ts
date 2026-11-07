import {MAX_SORT_COLUMNS, emptyTableView, setTableSort, tableSorts, type TableCell, type TableColumnKind, type TableView, type TableFilter} from './tableView';
export type TableAction = {label:string; run:()=>void|Promise<void>; disabled?:boolean; separator?:boolean};
export type TableActionContext = {
  view:TableView; column:string; change:(view:TableView)=>void;
  filter:()=>void; copy:(text:string)=>void|Promise<void>; t:(key:string)=>string;
};
/** UI-independent action descriptions; host provides translation, clipboard and state. */
export function columnActions({view,column,change,filter,copy,t}:TableActionContext):TableAction[] {
  const sorts=tableSorts(view), full=sorts.length>=MAX_SORT_COLUMNS&&!sorts.some(item=>item.column===column);
  return [
    {label:t('Ascending'),disabled:full,run:()=>change(setTableSort(view,column,'asc'))},
    {label:t('Descending'),disabled:full,run:()=>change(setTableSort(view,column,'desc'))},
    {label:t('Clear column sort'),disabled:!sorts.some(item=>item.column===column),run:()=>change(setTableSort(view,column,null))},
    {label:t('Filter column'),separator:true,run:filter},
    {label:t('Clear column filters'),disabled:!view.table_filters.some(item=>item.column===column),run:()=>change({...view,table_filters:view.table_filters.filter(item=>item.column!==column)})},
    {label:t('Copy column name'),separator:true,run:()=>copy(column)},
    {label:t('Reset table view'),disabled:!sorts.length&&!view.table_filters.length,run:()=>change(emptyTableView)},
  ];
}
export function cellActions(context:TableActionContext, value:TableCell, kind:TableColumnKind):TableAction[] {
  const {view,column,change,copy,t}=context;
  const add=(label:string,operator:TableFilter['operator'],separator=false):TableAction=>({label,separator,disabled:view.table_filters.length>=100,run:()=>change({...view,table_filters:[...view.table_filters,{column,operator,value:String(value??'')}]})});
  return [
    {label:t('Copy cell value'),run:()=>copy(String(value??''))},
    add(t('Filter to this value'),value==null?'is_null':'eq',true),
    add(t('Exclude this value'),value==null?'not_null':'neq'),
    ...(value!=null&&['numeric','date','datetime'].includes(kind)?[add(kind==='numeric'?t('Greater than this value'):t('After this value'),'gt'),add(kind==='numeric'?t('Less than this value'):t('Before this value'),'lt')]:value!=null&&kind==='text'?[add(t('Contains this text'),'contains'),add(t('Does not contain this text'),'not_contains')]:[]),
    ...columnActions(context),
  ];
}
