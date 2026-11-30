import type {EChartsOption} from 'echarts';
import {useId} from 'react';
import {SelectField} from '../../components';
import {t} from '../../i18n';
import type {ChartConfig,ChartPresentation,Dataset} from '../../types';
import {ReferenceLineEditor} from './ReferenceLineEditor';
import {AxisLimitsEditor} from '../analytics/AxisLimitsEditor';
import {chartXAxis,temporal} from './builderContract';
import {batchChartKinds} from './batchCharts';
import {barValueLabelKinds,outsideBarValueLabelKinds,measurementAxes,supportsBarAverage,presentationControls,updateChartPresentation} from './chartPresentation';

type Props={config:ChartConfig;dataset:Dataset|null;preview:EChartsOption|null;batch:boolean;onChange:(value:ChartConfig)=>void};

export function ScatterLineControl({config,onChange}:Pick<Props,'config'|'onChange'>){
 const noteId=useId();
 if(config.kind!=='scatter')return null;
 return <div className="chart-presentation-controls">
  <label><input type="checkbox" aria-describedby={noteId} checked={config.presentation?.scatter_line==='x_mean'}
   onChange={event=>onChange(updateChartPresentation(config,{scatter_line:event.target.checked?'x_mean':undefined}))}/>{t('Connect mean Y at each X')}</label>
  <p id={noteId} className="small-note">{t('The line uses only displayed points, including when sampling is enabled.')}</p>
 </div>;
}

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
 const axesOption=preview??{grid:{},xAxis:{type:horizontal?yType:xType},yAxis:{type:horizontal?xType:yType}};
 const axes=measurementAxes(config.kind,axesOption);
 const settings=config.presentation||{};
 const update=(patch:ChartPresentation)=>onChange(updateChartPresentation(config,patch));
 return <div className="config-section chart-presentation-controls">
  <span className="config-label">{t('Chart display')}</span>
  {controls.category&&<SelectField label={t('Category label angle')} value={String(settings.category_label_angle??'')} empty={t('Automatic')}
   options={[{value:'0',label:'0°'},{value:'45',label:'45°'},{value:'90',label:'90°'}]}
   onChange={value=>update({category_label_angle:['0','45','90'].includes(value)?Number(value) as 0|45|90:undefined})}/>}
  {controls.legend&&<label><input type="checkbox" checked={!settings.hide_legend} onChange={event=>update({hide_legend:event.target.checked?undefined:true})}/>{t('Show chart legend')}</label>}
  {barValueLabelKinds.has(config.kind)&&<label><input type="checkbox" checked={!!settings.show_bar_values} onChange={event=>update({show_bar_values:event.target.checked?true:undefined})}/>{t('Show bar values')}</label>}
  {settings.show_bar_values&&outsideBarValueLabelKinds.has(config.kind)&&<SelectField label={t('Bar value position')} value={settings.bar_value_position||'inside'}
   options={[{value:'inside',label:t('Inside bars')},{value:'outside',label:t('Outside bar ends')}]}
   onChange={value=>update({bar_value_position:value==='outside'?'outside':undefined})}/>}
  {controls.grid&&<label><input type="checkbox" checked={!settings.hide_gridlines} onChange={event=>update({hide_gridlines:event.target.checked?undefined:true})}/>{t('Show chart gridlines')}</label>}
  {supportsBarAverage(config.kind,axesOption)&&<div>
   <label><input type="checkbox" checked={!!settings.bar_average_line} onChange={event=>update({bar_average_line:event.target.checked?true:undefined})}/>{t('Show average reference line')}</label>
   <p className="small-note">{t('Arithmetic mean of displayed finite bar values; each category has equal weight.')}</p>
  </div>}
  <ReferenceLineEditor key={JSON.stringify(['reference',dataset?.id,config.kind,config.x,config.y,axes.x,axes.y])}
   axes={axes} option={preview} line={settings.reference_line} limits={settings.axis_limits} onChange={line=>update({reference_line:line})}/>
  <AxisLimitsEditor key={JSON.stringify([dataset?.id,config.kind,config.x,config.y,axes.x,axes.y])} axes={axes} limits={settings.axis_limits??{}}
   onChange={limits=>update({axis_limits:Object.keys(limits).length?limits:undefined})}/>
 </div>;
}
