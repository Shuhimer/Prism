import type {EChartsOption} from 'echarts';
import {SelectField} from '../../components';
import {t} from '../../i18n';
import type {ChartConfig,ChartPresentation,Dataset} from '../../types';
import {ReferenceLineEditor} from './ReferenceLineEditor';
import {AxisLimitsEditor} from '../analytics/AxisLimitsEditor';
import {chartXAxis,temporal} from './builderContract';
import {batchChartKinds} from './batchCharts';
import {measurementAxes,presentationControls} from './chartPresentation';

type Props={config:ChartConfig;dataset:Dataset|null;preview:EChartsOption|null;batch:boolean;onChange:(value:ChartConfig)=>void};

export function ChartPresentationControls({config,dataset,preview,batch,onChange}:Props){
 // A multi-chart preview loads only visible cards. Its shared controls must
 // never request chart data simply to discover the available fields.
 const batched=batch&&batchChartKinds.has(config.kind);
 if(!preview&&!batched)return null;
 const controls=preview?presentationControls(preview):{
  grid:true,
  category:config.kind!=='horizontal'&&!['scatter','bubble','density2d'].includes(config.kind)&&chartXAxis(config,dataset)==='category',
  legend:['stacked','grouped','percent_stacked','stacked_area','multi_line','scatter','bubble'].includes(config.kind)
    ||(['line','area'].includes(config.kind)&&!!(config.measures?.length||config.group&&config.series_mode==='group')),
 };
 if(!controls.grid&&!controls.legend)return null;
 const xType=chartXAxis(config,dataset);
 const yType=['scatter','bubble'].includes(config.kind)&&temporal(dataset?.columns.find(field=>field.name===config.y)?.dtype||'')?'time':'value';
 const horizontal=config.kind==='horizontal';
 const axes=measurementAxes(config.kind,preview??{grid:{},xAxis:{type:horizontal?yType:xType},yAxis:{type:horizontal?xType:yType}});
 const settings=config.presentation||{};
 const update=(patch:ChartPresentation)=>{
  const next={...settings,...patch};
  onChange({...config,presentation:next.category_label_angle!=null||next.hide_gridlines||next.hide_legend||next.axis_limits||next.reference_line?next:undefined});
 };
 return <div className="config-section chart-presentation-controls">
  <span className="config-label">{t('Chart display')}</span>
  {controls.category&&<SelectField label={t('Category label angle')} value={String(settings.category_label_angle??'')} empty={t('Automatic')}
   options={[{value:'0',label:'0°'},{value:'45',label:'45°'},{value:'90',label:'90°'}]}
   onChange={value=>update({category_label_angle:['0','45','90'].includes(value)?Number(value) as 0|45|90:undefined})}/>}
  {controls.legend&&<label><input type="checkbox" checked={!settings.hide_legend} onChange={event=>update({hide_legend:event.target.checked?undefined:true})}/>{t('Show chart legend')}</label>}
  {controls.grid&&<label><input type="checkbox" checked={!settings.hide_gridlines} onChange={event=>update({hide_gridlines:event.target.checked?undefined:true})}/>{t('Show chart gridlines')}</label>}
  <ReferenceLineEditor key={JSON.stringify(['reference',dataset?.id,config.kind,config.x,config.y,axes.x,axes.y])}
   axes={axes} option={preview} line={settings.reference_line} limits={settings.axis_limits} onChange={line=>update({reference_line:line})}/>
  <AxisLimitsEditor key={JSON.stringify([dataset?.id,config.kind,config.x,config.y,axes.x,axes.y])} axes={axes} limits={settings.axis_limits??{}}
   onChange={limits=>update({axis_limits:Object.keys(limits).length?limits:undefined})}/>
 </div>;
}
