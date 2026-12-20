/// <reference types="vite/client" />
import { useSyncExternalStore,type ReactNode } from 'react';
import english from './locales/en.json';
const fallback:Record<string,string>=english;
export const languages=[{value:'ko',label:'한국어'},{value:'en',label:'English'},{value:'ja',label:'日本語'},{value:'zh-CN',label:'简体中文'},{value:'de',label:'Deutsch'},{value:'es',label:'Español'},{value:'fr',label:'Français'},{value:'pt',label:'Português'},{value:'ru',label:'Русский'},{value:'ar',label:'العربية'},{value:'hi',label:'हिन्दी'},{value:'it',label:'Italiano'}] as const;
export type Language=typeof languages[number]['value'];
export type LanguageChoice=Language|'system'|'default';
export type LanguagePolicy={language:Language|'system';revision:number;timezone?:string};
const packs=import.meta.glob<{default:Record<string,string>}>(['./locales/*.json','!./locales/en.json']);
const listeners=new Set<()=>void>();
let current:Language='en',dictionary:Record<string,string>=fallback,choice:LanguageChoice='default',policy:LanguagePolicy={language:'system',revision:0},generation=0,userTimezone='default',currentTimezone='UTC';
const cache=new Map<Language,Record<string,string>>([['en',fallback]]);
export function matchLanguage(value:string):Language|null {
 const tag=value.trim().replaceAll('_','-').toLowerCase();
 if(tag==='zh'||tag.startsWith('zh-'))return 'zh-CN';
 return languages.find(item=>item.value===tag||item.value===tag.split('-')[0])?.value||null;
}
export function resolveLanguage(user:LanguageChoice,workspace:LanguagePolicy['language'],system:readonly string[]):Language {
 const selected=user==='default'?workspace:user;
 if(selected!=='system')return selected;
 return system.map(matchLanguage).find((value):value is Language=>value!==null)||'en';
}
export const locale=()=>current;
export const timezone=()=>currentTimezone;
export function useLocale(){useSyncExternalStore(callback=>{listeners.add(callback);return()=>listeners.delete(callback);},()=>current+':'+currentTimezone,()=> 'en:UTC');return current;}
export async function configureLanguage(user:LanguageChoice='default',workspace:LanguagePolicy=policy,preferredTimezone=userTimezone){
 userTimezone=preferredTimezone;choice=user;policy=workspace;const pending=++generation;
 const next=resolveLanguage(user,workspace.language,typeof navigator==='undefined'?['en']:navigator.languages||[navigator.language]);
 let messages=cache.get(next);
 if(!messages){const loader=packs[`./locales/${next}.json`];try{messages=loader?(await loader()).default:next==='ko'?{}:fallback;cache.set(next,messages);}catch{messages=fallback;}}
 if(pending!==generation)return;
 current=next;dictionary=messages;currentTimezone=resolveTimezone(userTimezone,workspace.timezone||'system',Intl.DateTimeFormat().resolvedOptions().timeZone);
 try{localStorage.setItem('prism.timezone',currentTimezone);}catch{/* No browser storage. */}
 document.documentElement.lang=next;document.documentElement.dir=next==='ar'?'rtl':'ltr';
 try{localStorage.setItem('prism.language',JSON.stringify({user,workspace,userTimezone}));}catch{/* Private browser storage may be unavailable. */}
 listeners.forEach(callback=>callback());
 window.dispatchEvent(new Event('prism-language-change'));
}
export function setLanguagePolicy(workspace:LanguagePolicy){return configureLanguage(choice,workspace);}
export async function initializeLanguage(){
 try{const stored=JSON.parse(localStorage.getItem('prism.language')||'null');if(stored&&['default','system',...languages.map(l=>l.value)].includes(stored.user)&&['system',...languages.map(l=>l.value)].includes(stored.workspace?.language)){choice=stored.user;policy=stored.workspace;userTimezone=typeof stored.userTimezone==='string'?stored.userTimezone:'default';}}catch{/* Use system language. */}
 await configureLanguage(choice,policy);
 window.addEventListener('languagechange',()=>{void configureLanguage(choice,policy);});
}
// Keep legacy catalog keys available while UI labels migrate.
const legacyLabels = new Map([
 ['Send to dashboard','대시보드로 보내기'],
 ['Destination dashboard','보낼 대시보드'],
 ['Search columns','컬럼 검색'],
]);
export function translateLabel(key:string,language:Language,messages:Record<string,string>):string {
 const localized=(candidate:string)=>{
  const value=Object.hasOwn(messages,candidate)?messages[candidate]:undefined;
  return value&&(language==='ko'||!/[가-힣]/.test(value))?value:undefined;
 };
 const alias=legacyLabels.get(key);
 return localized(key)??(alias?localized(alias):undefined)??(language==='ko'?alias??key:Object.hasOwn(fallback,key)?fallback[key]:key);
}
export function t(key:string):string{return translateLabel(key,current,dictionary);}

export function tr(parts:TemplateStringsArray,...values:unknown[]):string {
 const key=parts.reduce((text,part,index)=>text+(index?`{${index-1}}`:'')+part,'');
 return t(key).replace(/\{(\d+)\}/g,(_,index)=>String(values[Number(index)]??''));
}
export function tx(key:string,values:ReactNode[]):ReactNode[] {
 return t(key).split(/(\{\d+\})/g).map(part=>/^\{\d+\}$/.test(part)?values[Number(part.slice(1,-1))]:part);
}
/** Module-level UI catalogs keep stable keys but read translated labels on demand. */
export function live<T extends object>(value:T):T {
 return new Proxy(value,{get(target,key,receiver){const item=Reflect.get(target,key,receiver);return typeof item==='string'?t(item):item&&typeof item==='object'?live(item):item;}});
}

export function sourceLabel(value:string):string {if(current==='ko')return value;return Object.keys(dictionary).find(key=>dictionary[key]===value)||Object.keys(fallback).find(key=>fallback[key]===value)||value;}

export function resolveTimezone(user:string,workspace:string,system:string):string {
 const choice=user==='default'?workspace:user;const value=choice==='system'?system:choice;
 try{new Intl.DateTimeFormat('en',{timeZone:value}).format();return value;}catch{return 'UTC';}
}

// Exact evidence-bearing messages from the analysis input validator.
const analysisMessagePatterns: [RegExp,string][] = [
 [/^The candidate OLS training design is rank deficient \((\d+) of (\d+) predictor terms\)\. Coefficients for dependent terms may not be uniquely identifiable\.$/, 'Only {0} of {1} predictor terms are linearly independent. The data cannot uniquely determine each coefficient.'],
 [/^The candidate OLS training design has strong collinearity \(standardized condition number ([\d.e+-]+)\)\. Coefficients may be unstable\.$/, 'The predictors overlap strongly (standardized condition number {0}). Individual coefficients can change substantially with small changes to the data.'],
 [/^The configured OLS design requires at least (\d+) complete training rows; (\d+) are available\.$/, 'This model needs {0} complete training rows; it has {1}. Reduce predictor terms or review missing values.'],
 [/^(.+) requires at least (\d+) finite measurements in each group\. The smallest group has (\d+)\.$/, '{0} needs {1} valid measurements per group. The smallest group has {2}.'],
];

/** Only for service-owned messages; never apply to user data or code. */
export function translateMessage(message:string):string {
 const exact=t(message);if(exact!==message)return exact;
 for(const [pattern,key] of analysisMessagePatterns){
  const match=pattern.exec(message);
  if(match)return tx(key,match.slice(1)).join('');
 }
 if(current==='ko')return exact;
 for(const key of Object.keys(fallback)){
  const tokens=key.split(/(\{\d+\})/g),indexes=tokens.filter(v=>/^\{\d+\}$/.test(v));
  if(!indexes.length||indexes.length>8||tokens.filter(v=>!/^\{\d+\}$/.test(v)).join('').length<6)continue;
  let position=0,valid=true;const values=new Map<string,string>();
  for(let index=0;index<tokens.length;index++){
   const token=tokens[index];
   if(/^\{\d+\}$/.test(token)){
    const delimiter=tokens[index+1]||'';const end=delimiter?message.indexOf(delimiter,position):message.length;
    if(end<position){valid=false;break;}
    values.set(token,message.slice(position,end));position=end;
   }else{if(!message.startsWith(token,position)){valid=false;break;}position+=token.length;}
  }
  if(!valid||position!==message.length)continue;
  return t(key).replace(/\{\d+\}/g,token=>values.get(token)??token);
 }
 return message;
}
