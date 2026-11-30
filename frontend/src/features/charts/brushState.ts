type Bounds = [[number, number], [number, number]];
type Area = {brushType?:string; xAxisIndex?:number; yAxisIndex?:number; coordRange?:number[][]};
type Brush = {brushOption?:{brushType?:unknown;brushMode?:string};areas?:Area[]};

// A brush action schedules an ECharts update even when the live state already matches.
function needsUpdate(chart:unknown, changed:(brush:Brush)=>boolean) {
  const model=(chart as {getModel?:()=>{eachComponent?:(type:string,visit:(brush:Brush)=>void)=>void}}).getModel?.();
  if(typeof model?.eachComponent!=='function')return true;
  let dirty=false;
  model.eachComponent('brush',brush=>{if(changed(brush))dirty=true;});
  return dirty;
}

export function brushCursorNeedsUpdate(chart:unknown, type:string|false) {
  return needsUpdate(chart,({brushOption})=>!brushOption || (type
    ? brushOption.brushType!==type || brushOption.brushMode!=='single'
    : Boolean(brushOption.brushType)));
}

export function brushAreasNeedUpdate(chart:unknown, bounds?:Bounds) {
  return needsUpdate(chart,({areas})=>{
    if(!Array.isArray(areas))return true;
    if(!bounds)return areas.length>0;
    const area=areas[0];
    return areas.length!==1 || area.brushType!=='rect' || area.xAxisIndex!==0 || area.yAxisIndex!==0 ||
      !bounds.every((axis,i)=>axis.every((value,j)=>value===area.coordRange?.[i]?.[j]));
  });
}
