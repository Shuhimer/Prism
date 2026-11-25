import {ArrowDownAZ,ArrowUpAZ,ArrowLeftRight,Braces,Calculator,Code2,Database,Filter,GitMerge,Layers,LetterText,Replace,Rows3,Scissors,SlidersHorizontal,Sparkles,Trash2,Type, type LucideIcon} from 'lucide-react';
import {t} from '../../i18n';

type Group='sources'|'transform'|'text'|'rows';
const operations:Record<string,{icon:LucideIcon;group:Group}>={
 source:{icon:Database,group:'sources'},join:{icon:GitMerge,group:'sources'},concat:{icon:Layers,group:'sources'},output:{icon:Database,group:'sources'},
 calculate:{icon:Calculator,group:'transform'},infer_all:{icon:Sparkles,group:'transform'},infer:{icon:Braces,group:'transform'},cast:{icon:ArrowLeftRight,group:'transform'},python:{icon:Code2,group:'transform'},
 replace:{icon:Replace,group:'text'},trim:{icon:Scissors,group:'text'},lower:{icon:ArrowDownAZ,group:'text'},upper:{icon:ArrowUpAZ,group:'text'},rename:{icon:LetterText,group:'text'},
 treat_outliers:{icon:SlidersHorizontal,group:'rows'},fill_mean:{icon:Type,group:'rows'},fill_missing:{icon:Type,group:'rows'},sort_asc:{icon:ArrowDownAZ,group:'rows'},sort_desc:{icon:ArrowUpAZ,group:'rows'},fill_median:{icon:Type,group:'rows'},drop_missing:{icon:Filter,group:'rows'},outliers_to_null:{icon:Filter,group:'rows'},fill_null:{icon:Type,group:'rows'},drop:{icon:Trash2,group:'rows'},filter:{icon:Filter,group:'rows'},unique:{icon:Rows3,group:'rows'},
};
export const nodeGroups:Group[]=['rows','transform','text','sources'];
export function nodeGroupLabel(group:Group){return t({sources:'Sources & joins',transform:'Calculate & convert',text:'Text & names',rows:'Rows & missing values'}[group]);}
const searchTerms:Record<string,string>={
 treat_outliers:'outlier 이상치 극단값 iqr zscore mad winsorize clip',fill_mean:'mean average 평균 대치',fill_missing:'fillna 결측 상수 빈칸',drop_missing:'dropna 결측 누락 빈칸 빈값 null nan missing',fill_null:'fillna 대치 대체 결측 null impute',
 fill_median:'median 중앙값 중위수 대치 대체 impute fillna 결측',outliers_to_null:'outlier 이상치 극단값 iqr',
 unique:'distinct deduplicate duplicate 중복제거',sort_asc:'sort ascending 작은값 정렬 오름차순',sort_desc:'sort descending 큰값 정렬 내림차순',
 join:'merge 병합 결합 조인',concat:'append union 연결 합치기 행추가',calculate:'formula 파생 변수 계산',
 infer_all:'type 자료형 타입 자동 변환',cast:'type 자료형 타입 변환',filter:'where 조건 추출 필터',trim:'strip 공백 제거',
};
export function matchesNode(kind:string,label:string,query:string){
 const text=[kind,label,searchTerms[kind]||''].join(' ').toLocaleLowerCase();
 return query.trim().toLocaleLowerCase().split(/\s+/).every(word=>text.includes(word));
}
export function nodeAppearance(kind:string){return operations[kind]||{icon:SlidersHorizontal,group:'transform' as Group};}
export function NodeIcon({kind,size=18}:{kind:string;size?:number}){const {icon:Icon,group}=nodeAppearance(kind);return <span className={`prepare-node-icon tone-${group}`} aria-hidden="true"><Icon size={size}/></span>;}
