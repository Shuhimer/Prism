import {ArrowDownAZ,ArrowUpAZ,ArrowLeftRight,Braces,Calculator,Code2,Database,Filter,GitMerge,Layers,LetterText,Replace,Rows3,Scissors,SlidersHorizontal,Sparkles,Trash2,Type, type LucideIcon} from 'lucide-react';
import {t} from '../../i18n';

type Group='sources'|'transform'|'text'|'rows';
const operations:Record<string,{icon:LucideIcon;group:Group}>={
 source:{icon:Database,group:'sources'},join:{icon:GitMerge,group:'sources'},concat:{icon:Layers,group:'sources'},output:{icon:Database,group:'sources'},
 calculate:{icon:Calculator,group:'transform'},infer_all:{icon:Sparkles,group:'transform'},infer:{icon:Braces,group:'transform'},cast:{icon:ArrowLeftRight,group:'transform'},python:{icon:Code2,group:'transform'},
 replace:{icon:Replace,group:'text'},trim:{icon:Scissors,group:'text'},lower:{icon:ArrowDownAZ,group:'text'},upper:{icon:ArrowUpAZ,group:'text'},rename:{icon:LetterText,group:'text'},
 drop_missing:{icon:Filter,group:'rows'},outliers_to_null:{icon:Filter,group:'rows'},fill_null:{icon:Type,group:'rows'},drop:{icon:Trash2,group:'rows'},filter:{icon:Filter,group:'rows'},unique:{icon:Rows3,group:'rows'},
};
export const nodeGroups:Group[]=['sources','transform','text','rows'];
export function nodeGroupLabel(group:Group){return t({sources:'Sources & joins',transform:'Calculate & convert',text:'Text & names',rows:'Rows & missing values'}[group]);}
export function nodeAppearance(kind:string){return operations[kind]||{icon:SlidersHorizontal,group:'transform' as Group};}
export function NodeIcon({kind,size=18}:{kind:string;size?:number}){const {icon:Icon,group}=nodeAppearance(kind);return <span className={`prepare-node-icon tone-${group}`} aria-hidden="true"><Icon size={size}/></span>;}
