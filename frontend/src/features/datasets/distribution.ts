import type {Column} from '../../types';
export type DistributionColumnType='numeric'|'categorical'|'temporal'|'other';
export function distributionColumnType(column:Pick<Column,'numeric'|'dtype'>):DistributionColumnType {
  if(/(?:\[\s*\d*\s*\])+\s*$|^(?:LIST|ARRAY|STRUCT|MAP|UNION)\b/i.test(column.dtype.trim()))return 'other';
  if(/^(DATE|DATETIME|TIMESTAMP|TIME)(\b|\()/i.test(column.dtype))return 'temporal';
  if(column.numeric)return 'numeric';
  return /^(VARCHAR|CHAR|TEXT|STRING|UTF8|BOOLEAN|BOOL|CATEGORICAL|ENUM)(\b|\()/i.test(column.dtype)?'categorical':'other';
}
export function filterDistributionColumns(columns:Column[],query:string,type:DistributionColumnType|'all'){
 const needle=query.toLocaleLowerCase().trim();
 return columns.map((column,index)=>({column,index})).filter(({column})=>(type==='all'||distributionColumnType(column)===type)&&`${column.name} ${column.dtype}`.toLocaleLowerCase().includes(needle));
}
export function distributionMissingPercent(result:Pick<Distribution,'missing_count'|'denominator'>){return result.denominator>0?100*result.missing_count/result.denominator:null;}
export function defaultDistributionScope(rows:number):DistributionScope{return {mode:rows>100000?'random':'all',row_limit:10000};}
export type DistributionScope = {mode:'all'|'random'|'first'|'last';row_limit:number};
export function distributionBasis(result: {coverage:string;observation_basis?:string}){
  if(result.coverage==='full')return 'All rows';
  return result.observation_basis==='random'?'Random sample':result.observation_basis==='last'?'Last N rows':result.observation_basis==='cached_preview'?'First-row preview':'First N rows';
}
export type Distribution = {
  category_total?:number;category_offset?:number;has_more_categories?:boolean;
  dataset_id: string; version_id: string; column: string;
  observation_basis?: 'first_rows' | 'cached_preview' | 'all' | 'random' | 'first' | 'last';
  kind: 'numeric' | 'categorical'; status: 'ready' | 'unavailable'; reason?: string;
  total_rows: number | null; analyzed_rows: number; coverage: 'full' | 'first_rows_preview' | 'partial';
  denominator: number; missing_count: number; invalid_count: number; valid_count: number;
  bins: { lower: number; upper: number; count: number; upper_inclusive: boolean }[];
  categories: { value: string; count: number; percentage: number }[]; other_count: number;
};
export type DistributionRow = { label: string; count: number; percentage: number; role: 'value' | 'other' | 'missing' | 'invalid' };
const whitespaceMarker=(character:string)=>({ ' ':'␠','\t':'⇥','\n':'↵','\r':'␍','\f':'␌','\v':'␋','\u00a0':'⍽' } as Record<string,string>)[character]||'␠';
/** Make boundary whitespace visible while retaining a separate exact value for labels and filters. */
export function categoryValuePresentation(value:string){
 const characters=[...value];let start=0,end=characters.length;
 while(start<end&&/\s/u.test(characters[start]))start++;
 if(start<end)while(end>start&&/\s/u.test(characters[end-1]))end--;
 const leading=characters.slice(0,start),trailing=characters.slice(end);
 const markerCounts=(boundary:string[])=>{const counts=new Map<string,number>();for(const character of boundary){const marker=whitespaceMarker(character);counts.set(marker,(counts.get(marker)||0)+1);}return [...counts].map(([marker,count])=>`${marker}×${count}`).join('');};
 const core=characters.slice(start,end).join(''),hasBoundary=leading.length>0||trailing.length>0;
 const visible=[markerCounts(leading),core,markerCounts(trailing)].join('');
 return {display:hasBoundary?visible:value===''?'""':value,core,leadingCount:leading.length,trailingCount:trailing.length};
}
/** Percentages always use all analyzed rows, including missing/invalid values. */
export function distributionRows(result: Distribution): DistributionRow[] {
  const row = (label: string, count: number, role: DistributionRow['role'] = 'value'): DistributionRow => ({
    label, count, role, percentage: result.denominator > 0 ? count / result.denominator * 100 : 0,
  });
  const values = result.kind === 'numeric'
    ? result.bins.map(bin => row(`[${bin.lower}, ${bin.upper}${bin.upper_inclusive ? ']' : ')'}`, bin.count))
    : [...result.categories.map(category => row(category.value, category.count)), row('Other categories', result.other_count, 'other')];
  return [...values, row('Missing values', result.missing_count, 'missing'), row('Invalid values', result.invalid_count, 'invalid')];
}
