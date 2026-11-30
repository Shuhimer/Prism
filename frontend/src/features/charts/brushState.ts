// Both brush actions trigger ECharts updates even when they only clear empty state.
// Read the live component so toolbox actions and gestures are also accounted for.
export function brushNeedsReset(chart:unknown, part:'cursor'|'areas'):boolean {
  type Brush = {brushOption?:{brushType?:unknown};areas?:unknown[]};
  const model=(chart as {getModel?:()=>{eachComponent?:(type:string,visit:(component:Brush)=>void)=>void}}).getModel?.();
  if(typeof model?.eachComponent!=='function')return true;
  let needsReset=false;
  model.eachComponent('brush',component=>{
    if(part==='areas'){
      if(!Array.isArray(component.areas)||component.areas.length)needsReset=true;
    }else if(!component.brushOption||component.brushOption.brushType)needsReset=true;
  });
  return needsReset;
}
