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

/** Validate before making a query request; the server remains authoritative. */
export function parameterProblem(parameter:SqlParameter):string{
 if(parameter.value.length>4096)return 'Parameter values must be at most 4096 characters.';
 if(!Number.isInteger(parameter.offset_days)||Math.abs(parameter.offset_days)>36600)return 'Day offset must be a whole number between -36600 and 36600.';
 if(parameter.source==='relative')return validRelativeDate(parameter.value)?'':'Enter a relative date such as today -10d.';
 if(parameter.source!=='literal')return '';
 const value=parameter.value.trim();
 if(parameter.type==='integer'&&!/^[+-]?\d+$/.test(value))return 'Enter a whole number.';
 if(parameter.type==='number'&&(!/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(value)||!Number.isFinite(Number(value))))return 'Enter a finite number.';
 if(parameter.type==='boolean'&&!/^(true|false)$/i.test(value))return 'Enter true or false.';
 if(['date','datetime'].includes(parameter.type)){
  const date=value.slice(0,10),match=/^(\d{4})-(\d{2})-(\d{2})$/.exec(date);
  if(!match||+match[1]<1||!Number.isFinite(Date.parse(`${date}T00:00:00Z`))||new Date(`${date}T00:00:00Z`).toISOString().slice(0,10)!==date)return 'Enter a valid date in YYYY-MM-DD format.';
  if(parameter.type==='date'&&value!==date)return 'Enter a valid date in YYYY-MM-DD format.';
  if(parameter.type==='datetime'&&!Number.isFinite(Date.parse(value)))return 'Enter a valid date and time.';
 }
 return '';
}
export function sqlFormProblem(name:string,sql:string,parameters:Record<string,SqlParameter>,zone:string,timeout:number,interval:string,scheduled:boolean):string{
 if(!name.trim()||name.length>120)return 'Enter a dataset name of up to 120 characters.';
 if(!sql.trim()||sql.length>50000)return 'Enter SQL of up to 50000 characters.';
 if(Object.keys(parameters).length>64)return 'Use at most 64 SQL parameters.';
 if(!Number.isInteger(timeout)||timeout<1||timeout>3600)return 'Timeout must be between 1 and 3600 seconds.';
 try{new Intl.DateTimeFormat('en',{timeZone:zone});}catch{return 'Enter a valid time zone, such as Asia/Seoul.';}
 if(scheduled&&interval&&(!Number.isInteger(+interval)||+interval<1||+interval>43200))return 'Enter an integer refresh interval from 1 to 43,200 minutes, or leave it empty to disable scheduling.';
 for(const [name,parameter] of Object.entries(parameters)){const problem=parameterProblem(parameter);if(problem)return `:${name}: ${problem}`;}
 return '';
}
