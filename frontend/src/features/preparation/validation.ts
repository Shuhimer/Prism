/** Preparation rules shared by the editor and execution controls; no React/API. */
export type PreparationStep={outlier_limit?:number|null;outlier_method?:string;value?:string;kind:string;column:string;output:string;expression:string;find:string;overwrite:boolean;date_format?:string};
export type PreparationNode={id:string;name:string;mode:string;parent:string;right_parent:string;dataset_id:string;source_version:string;left_keys:string[];right_keys:string[];concat_how:string;steps:PreparationStep[];code:string;timeout_seconds:number};
export function applyStepColumns(names:string[],steps:PreparationStep[]):string[]{
  for(const step of steps){
    const output=step.output.trim();
    if(step.kind==='drop')names=names.filter(name=>name!==step.column);
    else if(step.kind==='rename')names=names.map(name=>name===step.column?output:name);
    else if(!['treat_outliers','fill_mean','sort_asc','sort_desc','fill_median','drop_missing','outliers_to_null','filter','unique','infer','infer_all'].includes(step.kind)&&output&&!names.includes(output))names=[...names,output];
  }
  return names.filter(Boolean);
}
export function stepIssue(step:PreparationStep,names:string[]):string {
  if(!['calculate','filter','infer_all'].includes(step.kind)&&!names.includes(step.column))return 'Select an available input column.';
  if(['calculate','filter'].includes(step.kind)&&!step.expression.trim())return 'Build or enter an expression.';
  if(step.kind==='treat_outliers'){
    const n=step.outlier_limit===undefined?1.5:step.outlier_limit;
    if(n===null||!Number.isFinite(n)||n<=0||(step.outlier_method==='percentile'&&n>=50))return 'Enter a positive threshold; each percentile tail must be below 50%.';
  }
  if(step.kind==='fill_missing'&&!step.value?.trim())return 'Enter a replacement value.';
  const output=step.output.trim();
  if(['calculate','rename'].includes(step.kind)&&!output)return 'Enter a result column name.';
  if(step.kind==='replace'&&!step.find)return 'Enter the text to replace.';
  if(step.kind==='drop'&&names.length===1)return 'Keep at least one input column.';
  if(step.kind==='rename'&&output!==step.column&&names.includes(output))return 'The result column already exists. Choose another name.';
  if(!['treat_outliers','fill_mean','sort_asc','sort_desc','fill_median','drop_missing','outliers_to_null','drop','filter','unique','infer','infer_all','rename'].includes(step.kind)&&output&&names.includes(output)&&(step.kind==='calculate'||output!==step.column)&&!step.overwrite)return 'The result column already exists. Enable overwrite or choose another name.';
  return '';
}
export function nodeIssue(node:PreparationNode,columns:(id:string)=>string[],pythonEnabled=true,executing=false):string {
  if(!node.name.trim())return 'Enter a node name.';
  if(node.mode==='source')return node.dataset_id&&node.source_version?'':'Select a source dataset.';
  if(node.mode==='python'){
    if(!node.code.trim())return 'Enter Python code and assign the result to result.';
    if(!Number.isInteger(node.timeout_seconds)||node.timeout_seconds<1||node.timeout_seconds>3600)return 'Use a whole-number Python timeout from 1 to 3,600 seconds.';
    return executing&&!pythonEnabled?'Python isolation is unavailable. Ask an administrator to enable it.':'';
  }
  if(node.mode==='gui'){
    if(!node.steps.length)return 'Add at least one preparation step.';
    let names=columns(node.parent);
    for(const step of node.steps){const issue=stepIssue(step,names);if(issue)return issue;names=applyStepColumns(names,[step]);}
  }
  if(node.mode==='join'){
    if(!node.left_keys.length||node.left_keys.length!==node.right_keys.length)return 'Choose the same number of left and right Join keys.';
    const left=columns(node.parent),right=columns(node.right_parent);
    if(new Set(node.left_keys).size!==node.left_keys.length||new Set(node.right_keys).size!==node.right_keys.length)return 'Join keys must not be repeated.';
    if(node.left_keys.some(name=>!left.includes(name))||node.right_keys.some(name=>!right.includes(name)))return 'A Join key is missing from its input. Review the selected keys.';
  }
  if(node.mode==='concat'&&node.concat_how==='matching'){
    const left=columns(node.parent),right=columns(node.right_parent);
    if(left.length&&right.length&&(left.length!==right.length||left.some(name=>!right.includes(name))))return 'Concat inputs have different columns. Choose the union mode or prepare matching columns.';
  }
  return '';
}
export function boundedNodePosition(x:number,y:number){
  const bound=(value:number)=>Number.isFinite(value)?Math.max(-100000,Math.min(100000,value)):0;
  return {x:bound(x),y:bound(y)};
}
