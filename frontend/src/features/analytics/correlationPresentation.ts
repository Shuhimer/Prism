import type {AnalysisResult,ChartResult,ResultTable} from '../../types';

export function correlationCellText(result:AnalysisResult,table:ResultTable,column:string,value:unknown,row:Record<string,unknown>,format:(value:unknown)=>string):string|undefined{
 if(result.method!=='correlation'||table.title!=='상관계수'&&table.title!=='Correlation coefficients'||column==='column')return;
 const counts=result.tables.find(item=>item.title==='Pairwise observation counts');
 const projected=(table as ResultTable&{pairwise_counts?:Record<string,Record<string,unknown>>}).pairwise_counts;
 const count=counts?.rows.find(item=>String(item.column)===String(row.column))?.[column]??projected?.[String(row.column)]?.[column];
 if(count==null)return;
 return `${value==null?'—':format(value)} (n=${String(count)})`;
}

export function correlationPlot(result:AnalysisResult):ChartResult|null{
 const plot=result.plot;
 if(!plot||result.method!=='correlation'||plot.kind!=='heatmap')return plot;
 const counts=result.tables.find(table=>table.title==='Pairwise observation counts');
 if(!counts)return plot;
 const rows=new Map(counts.rows.map(row=>[String(row.column),row]));
 const labels=plot.labels||[];
 return {...plot,correlation_matrix:true,data:plot.data.map(raw=>{
  if(!Array.isArray(raw)||raw.length<3)return raw;
  const [x,y,value,n]=raw as number[];
  if(n!=null)return raw;
  const a=labels[x],b=labels[y],count=rows.get(String(a))?.[String(b)];
  return [x,y,value,count??null];
 })};
}
