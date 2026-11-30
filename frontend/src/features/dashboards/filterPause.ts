/** Pausing keeps the complete source selection available for restoration. */
export function toggleFilterPause<T extends {widgetId:string;paused?:boolean}>(selections:T[],widgetId:string):T[]{
  return selections.map(item=>item.widgetId===widgetId?{...item,paused:!item.paused}:item);
}
export function enabledFilterSelections<T extends {paused?:boolean}>(selections:T[]):T[]{
  return selections.filter(item=>!item.paused);
}
