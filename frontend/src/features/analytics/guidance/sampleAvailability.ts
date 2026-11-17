export type SampleRequirement={minimum_rows:number;unit:'dataset_rows';reason:string;min_per_group?:number;minimum_groups?:number;dynamic_notes?:string[]};
export type SampleIssue={minimum:number;available:number;reason:string};
/** Dataset row count is only an upper bound for valid, grouped or paired rows.
 * Unknown metadata and adjustable parameter defaults cannot prove impossibility. */
export function sampleIssue(rows:unknown,requirement:SampleRequirement|undefined):SampleIssue|null {
  if(typeof rows!=='number'||!Number.isFinite(rows)||rows<0||!Number.isInteger(rows)||!requirement||requirement.unit!=='dataset_rows')return null;
  const minimum=requirement.minimum_rows;
  if(!Number.isInteger(minimum)||minimum<1||rows>=minimum)return null;
  return {minimum,available:rows,reason:requirement.reason};
}
