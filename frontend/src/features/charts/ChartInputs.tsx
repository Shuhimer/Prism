import {HelpTip} from '../inputs/HelpTip';
/** Shared by the builder and dashboard popup editor. */
import { t } from '../../i18n';
import { SelectField } from '../../components';
import { FeatureSelector } from '../../FeatureSelector';
import type { ChartConfig, Dataset } from '../../types';
export const timeKinds = new Set(['bullet','waterfall','line','area','bar','horizontal','stacked','scatter','bubble','grouped','percent_stacked','stacked_area','multi_line','combo','matrix_heatmap','density2d','interval','calendar','box','violin']);
const pointKinds = new Set(['scatter','bubble','density2d']);
const multiKinds = new Set(['line','area','grouped','percent_stacked','stacked_area','multi_line','combo']);
const noX = new Set(['histogram','kde','heatmap','sunburst','parallel','scatter_matrix']);
const noY = new Set(['heatmap','parallel','scatter_matrix']);
const distribution = new Set(['histogram','box','violin','kde']);
export const temporal = (dtype:string) => /^(DATE$|TIMESTAMP)/i.test(dtype);
export function chartDefaults(config:ChartConfig,kind:ChartConfig['kind'],dataset:Dataset|null):ChartConfig {
  const columns=dataset?.columns||[],numeric=columns.filter(c=>c.numeric).map(c=>c.name);
  const category=columns.find(c=>!c.numeric&&!temporal(c.dtype))?.name||columns[0]?.name||'';
  const time=columns.find(c=>temporal(c.dtype))?.name||'';
  let x=columns.some(c=>c.name===config.x)?config.x:category;
  if(pointKinds.has(kind)&&!columns.some(c=>c.name===x&&(c.numeric||temporal(c.dtype))))x=numeric[0]||time;
  if(kind==='geo')x=numeric.find(c=>/lon|lng/i.test(c))||numeric[0]||'';
  if(kind==='calendar')x=time;
  const y=kind==='geo'?(numeric.find(c=>/lat/i.test(c))||numeric[1]||''):numeric.includes(config.y)?config.y:numeric[0]||'';
  return {...config,kind,x,y,point_mode:'sample',group:['stacked','grouped','percent_stacked','stacked_area','multi_line','matrix_heatmap','sankey'].includes(kind)?columns.find(c=>!c.numeric&&c.name!==x&&!temporal(c.dtype))?.name||category:'',size:'',measures:[],dimensions:kind==='sunburst'?columns.filter(c=>!c.numeric).slice(0,2).map(c=>c.name):['heatmap','parallel','scatter_matrix'].includes(kind)?numeric.slice(0,kind==='heatmap'?20:3):[],secondary_y:numeric.find(c=>c!==y)||y,lower:'',upper:'',target:'',series_mode:'single',x_type:'auto',time_unit:kind==='calendar'?'day':'raw',sort_by:'x',sort_desc:false};
}
export function ChartInputs({dataset,config,setConfig}:{dataset:Dataset|null;config:ChartConfig;setConfig:(value:ChartConfig)=>void}) {
  const columns=dataset?.columns||[],kind=config.kind;
  const change=<K extends keyof ChartConfig>(key:K,value:ChartConfig[K])=>setConfig({...config,[key]:value});
  const options=(numeric=false,time=false)=>columns.filter(c=>!numeric||c.numeric||(time&&temporal(c.dtype))).map(c=>({value:c.name,label:`${c.numeric?'#':temporal(c.dtype)?'◷':'Aa'} ${c.name}`}));
  const select=(label:string,key:'x'|'y'|'group'|'size'|'secondary_y'|'lower'|'upper'|'target',numeric=false,time=false,empty?:string)=><SelectField searchable disabled={key==='y'&&!!config.metric} label={label} value={config[key]||''} options={options(numeric,time)} empty={empty} onChange={value=>key==='x'?setConfig({...config,x:value,x_type:'auto',time_unit:kind==='calendar'?'day':'raw'}):change(key,value)} />;
  const timeX=temporal(columns.find(c=>c.name===config.x)?.dtype||'')&&timeKinds.has(kind);
  const groupable=['stacked','grouped','percent_stacked','stacked_area','multi_line','scatter','bubble','matrix_heatmap','sankey','kde','line','area'].includes(kind);
  const aggregate=!pointKinds.has(kind)&&!distribution.has(kind)&&!noY.has(kind)&&kind!=='geo';
  return <>
    {!noX.has(kind)&&select(kind==='geo'?t('Longitude'):kind==='sankey'?t('Source node'):['box','violin'].includes(kind)?t('Group / time bucket (optional)'):t('X · category, numeric or time'),'x',pointKinds.has(kind)||kind==='geo',pointKinds.has(kind),t('컬럼을 선택하세요'))}
    {!noY.has(kind)&&select(kind==='geo'?t('Latitude'):t('Y · measure / coordinate'),'y',config.aggregation!=='count'||!aggregate,pointKinds.has(kind))}
    {groupable&&!config.measures?.length&&<>{select(kind==='sankey'?t('Target node'):kind==='matrix_heatmap'?t('Matrix row'):t('Series group'),'group',false,false,t('그룹 없음'))}{['line','area'].includes(kind)&&config.group&&<SelectField label={t('Series mode')} value={config.series_mode||'single'} options={[{value:'single',label:t('Single series')},{value:'group',label:t('Group series')}]} onChange={v=>change('series_mode',v as ChartConfig['series_mode'])}/>}</>}
    {multiKinds.has(kind)&&!config.metric&&<details><summary>{t('Multiple measures')}</summary><FeatureSelector label={t('Additional measures')} options={columns.filter(c=>c.numeric&&c.name!==config.y).map(c=>c.name)} value={config.measures||[]} limit={6} onChange={measures=>setConfig({...config,measures,group:measures.length?'':config.group})}/><p className="small-note">{t('Choose a series group or multiple measures with compatible units.')}</p></details>}
    {['heatmap','parallel','scatter_matrix','sunburst'].includes(kind)&&<FeatureSelector label={kind==='sunburst'?t('Hierarchy levels (selection order)'):t('Dimensions')} options={columns.filter(c=>kind==='sunburst'||c.numeric||(kind!=='heatmap'&&temporal(c.dtype))).map(c=>c.name)} value={config.dimensions||[]} limit={kind==='heatmap'?20:kind==='scatter_matrix'?5:kind==='sunburst'?4:8} onChange={v=>change('dimensions',v)}/>}
    {kind==='combo'&&select(t('Secondary Y (right axis)'),'secondary_y',true)}
    {kind==='interval'&&<>{select(t('Lower bound'),'lower',true)}{select(t('Upper bound'),'upper',true)}<p className="small-note">{t('Bounds are supplied data, not calculated confidence intervals.')}</p></>}
    {kind==='bullet'&&select(t('Target measure'),'target',true)}
    {['bubble','geo'].includes(kind)&&select(t('Point size'),'size',true,false,t('동일 크기'))}
    {aggregate&&<SelectField disabled={!!config.metric} label={t('집계 방식')} value={config.aggregation} options={['sum','mean','count','median','min','max'].map(value=>({value,label:value.toUpperCase()}))} onChange={v=>change('aggregation',v as ChartConfig['aggregation'])}/>}
    {timeKinds.has(kind)&&kind!=='calendar'&&<SelectField label={t('X axis interpretation')} value={config.x_type||'auto'} options={['auto',...(pointKinds.has(kind)?[]:['category']),...(columns.find(c=>c.name===config.x)?.numeric?['value']:[]),...(timeX?['time']:[])].map(value=>({value,label:({auto:t('Automatic'),category:t('Category'),value:t('Numeric'),time:t('Time')} as Record<string,string>)[value]}))} onChange={v=>setConfig({...config,x_type:v as ChartConfig['x_type'],time_unit:v==='category'?'raw':config.time_unit})}/>}
    {(timeX&&config.x_type!=='category'||pointKinds.has(kind)&&temporal(columns.find(c=>c.name===config.y)?.dtype||'')||['parallel','scatter_matrix'].includes(kind)&&config.dimensions?.some(name=>temporal(columns.find(c=>c.name===name)?.dtype||'')))&&<>
      {timeX&&!pointKinds.has(kind)&&<SelectField label={t('Time aggregation')} value={config.time_unit||'raw'} options={(kind==='calendar'?['day']:['raw','hour','day','week','month','quarter','year']).map(value=>({value,label:({raw:t('Original timestamps'),hour:t('Hour'),day:t('Day'),week:t('Week'),month:t('Month'),quarter:t('Quarter'),year:t('Year')} as Record<string,string>)[value]}))} onChange={v=>change('time_unit',v as ChartConfig['time_unit'])}/>}
      <label className="field"><span>{t('Time zone (IANA)')}<HelpTip label={t('Time zone (IANA)')}>{t('Typed dates and timestamps only. Naive timestamps use UTC; DATE values keep their calendar date. Bucket selections filter the actual time range.')}</HelpTip></span><input list="chart-time-zones" value={config.time_zone||'UTC'} onChange={e=>change('time_zone',e.target.value)}/><datalist id="chart-time-zones">{['UTC','Asia/Seoul','Asia/Tokyo','Asia/Shanghai','Europe/Berlin','Europe/London','America/New_York','America/Los_Angeles',Intl.DateTimeFormat().resolvedOptions().timeZone].filter((v,i,a)=>a.indexOf(v)===i).map(v=><option key={v} value={v}/>)}</datalist></label>

    </>}
    {['histogram','density2d'].includes(kind)&&<label className="field"><span>{t('구간 수')} · {config.bins}</span><input type="range" min="5" max="60" value={config.bins} onChange={e=>change('bins',+e.target.value)}/></label>}
    {['violin','kde'].includes(kind)&&<label className="field"><span>{t('Density bandwidth (0 = automatic)')}</span><input type="number" min="0" step="any" value={config.bandwidth||0} onChange={e=>change('bandwidth',+e.target.value)}/><small>{t('Binned Gaussian density estimate; at most 12 groups.')}</small></label>}
    {['scatter','bubble'].includes(kind)&&<><SelectField label={t('Point display mode')} value={config.point_mode||'sample'} options={[{value:'sample',label:t('Sample points')},{value:'full',label:t('All valid points')}]} onChange={v=>change('point_mode',v==='full'?'full':'sample')}/><p className="small-note">{t('All points uses every valid row after filtering. For very large datasets, use 2D density to show the full distribution without sampling.')}</p></>}
    {['scatter','bubble','parallel','scatter_matrix','geo'].includes(kind)&&config.point_mode!=='full'&&<label className="field"><span>{t('Maximum displayed points')}</span><input type="number" min="1" max="1000000000" step="1" value={config.max_points||(['parallel','scatter_matrix'].includes(kind)?1000:5000)} onChange={e=>{if(e.currentTarget.checkValidity()&&e.target.value)change('max_points',+e.target.value);}}/></label>}
    {aggregate&&!timeX&&!['sankey','sunburst','calendar'].includes(kind)&&<SelectField label={t('Category order')} value={`${config.sort_by||'x'}:${config.sort_desc?'desc':'asc'}`} options={[{value:'x:asc',label:t('Category ascending')},{value:'x:desc',label:t('Category descending')},{value:'value:desc',label:t('Value descending')},{value:'value:asc',label:t('Value ascending')}]} onChange={v=>setConfig({...config,sort_by:v.split(':')[0] as 'x'|'value',sort_desc:v.endsWith('desc')})}/>}
  </>;
}
