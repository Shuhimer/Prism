import {initialChart, type ChartConfig, type Column} from '../../types';
import {refreshAutomaticTitle} from '../charts/chartTitle';
import {distributionColumnType} from './distribution';

export function distributionChart(column:Column):ChartConfig|null {
  const type=distributionColumnType(column);
  if(type==='other') return null;
  const config:ChartConfig=type==='numeric'
    ? {...initialChart,kind:'histogram',y:column.name,auto_title:true}
    : {...initialChart,kind:'bar',x:column.name,y:column.name,aggregation:'count',auto_title:true,
       time_unit:'raw',sort_by:type==='temporal'?'x':'value',sort_desc:type!=='temporal'};
  return refreshAutomaticTitle(config);
}
