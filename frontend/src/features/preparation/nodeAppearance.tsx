import {ArrowDownAZ,ArrowUpAZ,CaseLower,CaseUpper,PaintBucket,Sigma,AlignCenter,ArrowLeftRight,Braces,Calculator,Code2,Database,Filter,FilterX,GitMerge,Layers,LetterText,Replace,Rows3,Scissors,SlidersHorizontal,Sparkles,Trash2,Type, type LucideIcon} from 'lucide-react';
import {t} from '../../i18n';

type Group='sources'|'transform'|'text'|'rows';
const operations:Record<string,{icon:LucideIcon;group:Group}>={
 source:{icon:Database,group:'sources'},join:{icon:GitMerge,group:'sources'},concat:{icon:Layers,group:'sources'},output:{icon:Database,group:'sources'},
 calculate:{icon:Calculator,group:'transform'},infer_all:{icon:Sparkles,group:'transform'},infer:{icon:Braces,group:'transform'},cast:{icon:ArrowLeftRight,group:'transform'},python:{icon:Code2,group:'transform'},
 replace:{icon:Replace,group:'text'},trim:{icon:Scissors,group:'text'},lower:{icon:CaseLower,group:'text'},upper:{icon:CaseUpper,group:'text'},rename:{icon:LetterText,group:'text'},
 treat_outliers:{icon:SlidersHorizontal,group:'rows'},fill_mean:{icon:Sigma,group:'rows'},fill_missing:{icon:PaintBucket,group:'rows'},sort_asc:{icon:ArrowDownAZ,group:'rows'},sort_desc:{icon:ArrowUpAZ,group:'rows'},fill_median:{icon:AlignCenter,group:'rows'},drop_missing:{icon:FilterX,group:'rows'},outliers_to_null:{icon:Filter,group:'rows'},fill_null:{icon:Type,group:'rows'},drop:{icon:Trash2,group:'rows'},filter:{icon:Filter,group:'rows'},unique:{icon:Rows3,group:'rows'},
};
export const nodeGroups:Group[]=['rows','transform','text','sources'];
export function nodeGroupLabel(group:Group){return t({sources:'Sources & joins',transform:'Calculate & convert',text:'Text & names',rows:'Rows & missing values'}[group]);}
const descriptions:Record<string,string>={
 drop_missing:"Exclude rows missing a value in the chosen column.",
 treat_outliers:"Detect extreme values and choose how to treat them.",
 fill_missing:"Replace missing values with a constant.",
 fill_mean:"Use the mean of finite observations.",
 fill_median:"Use the median of finite observations.",
 sort_asc:"Order rows from lowest to highest.",
 sort_desc:"Order rows from highest to lowest.",
 infer_all:"Infer data types across text columns.",
 infer:"Infer the type of one column.",
 calculate:"Create a column from an expression.",
 replace:"Replace matching text in a column.",
 trim:"Remove spaces around text.",
 lower:"Convert text to lowercase.",
 upper:"Convert text to uppercase.",
 cast:"Choose the data type explicitly.",
 rename:"Give a column a new name.",
 drop:"Remove a column from the output.",
 filter:"Keep rows that match an expression.",
 unique:"Keep the first row for each distinct key.",
 source:"Add another dataset as an input.",
 join:"Match rows using keys from two inputs.",
 concat:"Append rows from two inputs.",
 python:"Transform a dataset with Python code.",
};
export function nodeDescription(kind:string){return t(descriptions[kind]||kind);}
export function nodeAppearance(kind:string){return operations[kind]||{icon:SlidersHorizontal,group:'transform' as Group};}
export function NodeIcon({kind,size=18}:{kind:string;size?:number}){const {icon:Icon,group}=nodeAppearance(kind);return <span className={`prepare-node-icon tone-${group}`} aria-hidden="true"><Icon size={size}/></span>;}
