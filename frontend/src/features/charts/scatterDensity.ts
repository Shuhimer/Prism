import type {ChartConfig,ChartSelection,CrossFilter,Dataset} from '../../types';
import {chartInputIssues} from './builderContract';

const MAX_CROSS_FILTERS=100;

function hasSingleCoordinatePair(config:ChartConfig){
 return !config.metric&&!config.group&&!config.size&&!config.measures?.length&&!config.dimensions?.length
  &&config.series_mode!=='group'&&(config.time_unit||'raw')==='raw';
}

export function scatterDensityConfig(config:ChartConfig,dataset:Dataset|null):ChartConfig|null {
 if(!dataset||config.kind!=='scatter'||!hasSingleCoordinatePair(config))return null;
 const next:ChartConfig={...config,kind:'density2d',point_mode:undefined,max_points:undefined};
 return chartInputIssues(next,dataset).length?null:next;
}

export function keepsDensityCell(previous:ChartConfig,next:ChartConfig){
 return next.kind==='scatter'&&next.x===previous.x&&next.y===previous.y&&hasSingleCoordinatePair(next);
}

export function canDrillDensityCell(config:ChartConfig){
 return config.kind==='density2d'&&hasSingleCoordinatePair(config)&&(config.cross_filters?.length||0)+2<=MAX_CROSS_FILTERS;
}

export function densityCellConditions(config:ChartConfig,selection:ChartSelection):CrossFilter[]|null {
 const {conditions}=selection;
 if(!canDrillDensityCell(config)||conditions.length!==2)return null;
 const columns=[config.x,config.y];
 return conditions.every((condition,index)=>condition.column===columns[index]&&condition.operator==='range'
  &&typeof condition.lower==='number'&&Number.isFinite(condition.lower)
  &&typeof condition.upper==='number'&&Number.isFinite(condition.upper)
  &&(condition.lower<condition.upper||condition.lower===condition.upper&&condition.upper_inclusive!==false))?conditions:null;
}

export function densityCellScatterConfig(config:ChartConfig,selection:ChartSelection):ChartConfig|null {
 const conditions=densityCellConditions(config,selection);
 if(!conditions)return null;
 return {...config,kind:'scatter',point_mode:'full',max_points:undefined,cross_filters:[...(config.cross_filters||[]),...conditions]};
}

export function withoutDensityCell(config:ChartConfig,conditions:CrossFilter[],previousFilters?:CrossFilter[]):ChartConfig {
 const filters=config.cross_filters?.filter(condition=>!conditions.includes(condition));
 return {...config,cross_filters:filters?.length||previousFilters?filters:undefined};
}

export function densityOverviewConfig(config:ChartConfig,selection:ChartSelection,previous:Pick<ChartConfig,'cross_filters'|'point_mode'|'max_points'>):ChartConfig {
 return {...withoutDensityCell(config,selection.conditions,previous.cross_filters),kind:'density2d',point_mode:previous.point_mode,max_points:previous.max_points};
}
