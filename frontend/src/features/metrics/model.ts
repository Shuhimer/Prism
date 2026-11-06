import type {ChartConfig,CrossFilter,Column} from '../../types';
export type MetricDefinition={data_policy:'snapshot';name:string;description:string;unit:string;dataset_id:string;physical_version_id?:string;calculation?:'aggregate'|'distinct_count'|'ratio';denominator?:string;denominator_aggregation?:'sum'|'count';measure:string;aggregation:ChartConfig['aggregation'];filters:CrossFilter[];filter_column:string;filter_op:ChartConfig['filter_op'];filter_value:string;grain_columns:string[];relationship_ids:string[]};
export type MetricVersion=MetricDefinition&{id:string;version:number;latest_version:number;physical_version_id:string;created_at:string;created_by:string;can_edit:boolean;columns?:Column[];rows?:number};
export type MetricImpact={assets:{board_id:string;name:string;widget_id:string;metric_version:number}[];total:number};
export const metricChartKinds=new Set(['line','area','bar','horizontal','stacked','pie','donut','radar','funnel','treemap','waterfall','grouped','percent_stacked','stacked_area','multi_line','matrix_heatmap','pareto','calendar','sankey']);
export function metricDraft(datasetId:string,config:ChartConfig):MetricDefinition{return {data_policy:'snapshot',name:config.title||'',description:'',unit:'',dataset_id:datasetId,measure:config.y,aggregation:config.aggregation,filters:config.cross_filters||[],filter_column:config.filter_column,filter_op:config.filter_op,filter_value:config.filter_value,grain_columns:[],relationship_ids:[]};}
/** Applying a version is explicit; interactive filters remain additional conditions. */
export function useMetricVersion(config:ChartConfig,metric:MetricVersion):ChartConfig{return {...config,metric:{id:metric.id,version:metric.version},y:metric.measure,aggregation:metric.calculation==='distinct_count'?'count':metric.aggregation,filter_column:metric.filter_column,filter_op:metric.filter_op,filter_value:metric.filter_value,measures:[]};}
export function detachMetric(config:ChartConfig,definition?:MetricVersion|null):ChartConfig{const {metric,...plain}=config;if(definition&&metric?.id===definition.id&&metric.version===definition.version){plain.cross_filters=[...new Map([...definition.filters,...(config.cross_filters||[])].map(filter=>[JSON.stringify(filter),filter])).values()];}return plain;}

export function editableMetricDefinition(metric:MetricVersion):MetricDefinition{const {data_policy,name,description,unit,dataset_id,measure,aggregation,filters,filter_column,filter_op,filter_value,grain_columns,relationship_ids,calculation,denominator,denominator_aggregation}=metric;return {data_policy,name,description,unit,dataset_id,measure,aggregation,filters,filter_column,filter_op,filter_value,grain_columns,relationship_ids,calculation,denominator,denominator_aggregation};}

/** Display the stored calculation, including distinct counts and ratio order. */
export function metricExpression(value:Pick<MetricDefinition,'calculation'|'measure'|'aggregation'|'denominator'|'denominator_aggregation'>):string {
 const term=(kind:string,column:string)=>`${kind.toUpperCase()}(${column||'…'})`;
 if(value.calculation==='distinct_count')return `COUNT DISTINCT(${value.measure||'…'})`;
 const numerator=term(value.aggregation,value.measure);
 return value.calculation==='ratio'?`${numerator} ÷ ${term(value.denominator_aggregation||'sum',value.denominator||'')}`:numerator;
}
