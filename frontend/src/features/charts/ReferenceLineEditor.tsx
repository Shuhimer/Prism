import {useState} from 'react';
import type {EChartsOption} from 'echarts';
import {t} from '../../i18n';
import type {ChartReferenceLine} from '../../types';
import type {AxisDimension,PlotAxes,PlotLimits} from '../analytics/analysisAxisLimits';
import {outsideReferenceBounds,referenceCoordinate} from './chartPresentation';

type Props={
 axes:PlotAxes;option:EChartsOption|null;line?:ChartReferenceLine|null;limits?:PlotLimits;
 onChange:(line?:ChartReferenceLine)=>void;
};

export function ReferenceLineEditor({axes,option,line,limits,onChange}:Props){
 const [draftAxis,setDraftAxis]=useState<AxisDimension>();
 const [draftValue,setDraftValue]=useState<string>();
 const [draftLabel,setDraftLabel]=useState<string>();
 if(!axes.x&&!axes.y)return null;
 const preferred=draftAxis??line?.axis;
 const axis=preferred&&axes[preferred]?preferred:axes.y?'y':'x';
 const value=draftValue??(line?String(line.value):''),label=draftLabel??line?.label??'';
 const coordinateAxis=option?.[`${axis}Axis`];
 const point={axis,value:Number(value)};
 const exceeds=value!==''&&(!Number.isFinite(point.value)||coordinateAxis&&!Array.isArray(coordinateAxis)&&referenceCoordinate(coordinateAxis,point.value)===undefined);
 const outside=value!==''&&outsideReferenceBounds(point,limits?.[axis]);
 function commit(next?:ChartReferenceLine){
  setDraftAxis(undefined);setDraftValue(undefined);setDraftLabel(undefined);onChange(next);
 }
 return <details className="analysis-axis-limits chart-reference-line"><summary>{t('Reference line')}{line&&axes[line.axis]?` · ${line.axis.toUpperCase()} = ${line.value}`:''}</summary>
  <form onSubmit={event=>{event.preventDefault();if(value!==''&&!exceeds)commit({...point,label:label.trim()||undefined});}}>
   {axes.x&&axes.y&&<label className="field"><span>{t('Axis')}</span><select value={axis} onChange={event=>setDraftAxis(event.target.value as AxisDimension)}>
    <option value="x">X</option><option value="y">Y</option>
   </select></label>}
   <div className="analysis-axis-limit-fields">
    <label className="field"><span>{t('Reference value')} ({axis.toUpperCase()})</span><input required type="number" step="any" value={value} onChange={event=>setDraftValue(event.target.value)}/></label>
    <label className="field"><span>{t('Label (optional)')}</span><input maxLength={80} value={label} onChange={event=>setDraftLabel(event.target.value)}/></label>
   </div>
   {exceeds&&<p className="small-note" role="status">{t('This value exceeds the precision of this axis.')}</p>}
   {!exceeds&&outside&&<p className="small-note" role="status">{t('The line is outside the manual axis range.')}</p>}
   <div className="button-row"><button type="submit" className="button" disabled={value===''||!!exceeds}>{t('Apply')}</button>
    {line&&<button type="button" className="text-button" onClick={()=>commit()}>{t('Remove reference line')}</button>}
   </div>
  </form>
 </details>;
}
