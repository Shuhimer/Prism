export type SqlParameter={source:'literal'|'today'|'now'|'relative';type:'text'|'integer'|'number'|'boolean'|'date'|'datetime';value:string;offset_days:number;format:'native'|'iso'|'compact_date'|'compact_datetime'};
export function parameterNames(sql:string):string[]{const code=sql.replace(/\$([a-zA-Z_]\w*)?\$[\s\S]*?\$\1\$|'(?:''|[^'])*'|"(?:""|[^"])*"|`[^`]*`|--[^\n]*|\/\*[\s\S]*?\*\//g,' ');return [...new Set([...code.matchAll(/(?<!:):([A-Za-z_][A-Za-z0-9_]*)/g)].map(m=>m[1]))];}
export function defaultParameter(name:string):SqlParameter{return {source:/^(dt|dt_start|dt_end|today)$/.test(name)?'today':name==='now'?'now':'literal',type:'text',value:'',offset_days:name==='dt_end'?1:0,format:'native'};}

/** Keep the input grammar and resource bound aligned with the server recipe parser. */
export function validRelativeDate(value:string):boolean{
 if(value.length>256||!/^\s*(today|now)\s*((?:[+-]\s*\d+\s*[wdhms]\s*)*)$/i.test(value))return false;
 const terms=[...value.matchAll(/([+-])\s*(\d+)\s*([wdhms])/gi)];
 const scales:Record<string,number>={w:604800,d:86400,h:3600,m:60,s:1};
 return terms.length<=16&&terms.reduce((sum,term)=>sum+Number(term[2])*scales[term[3].toLowerCase()],0)<=36600*86400;
}
