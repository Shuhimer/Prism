export type IncrementalDraft={enabled:boolean;key:string;watermark:string;overlap:string;every:string;confirmed:boolean;maxRows:string;maxAgeDays:string;timeColumn:string};
export const freshIncremental=():IncrementalDraft=>({enabled:false,key:'',watermark:'',overlap:'0',every:'24',confirmed:false,maxRows:'1000000',maxAgeDays:'',timeColumn:''});
export function incrementalConfig(value:IncrementalDraft){return value.enabled?{mode:'append_only',key:value.key,watermark:value.watermark,overlap:Number(value.overlap),full_refresh_every:Number(value.every),append_only_confirmed:value.confirmed,retention:{max_rows:value.maxRows?Number(value.maxRows):null,max_age_days:value.maxAgeDays?Number(value.maxAgeDays):null,time_column:value.maxAgeDays?value.timeColumn:null}}:null;}
export const positive=(raw:string,max:number)=>!!raw.trim()&&Number.isSafeInteger(+raw)&&+raw>=1&&+raw<=max;
export function validIncremental(value:IncrementalDraft){
 const retention=!!(value.maxRows||value.maxAgeDays)&&(!value.maxRows||positive(value.maxRows,100000000))&&(!value.maxAgeDays||(positive(value.maxAgeDays,36600)&&!!value.timeColumn));
 return !value.enabled||(!!value.key&&!!value.watermark&&value.confirmed&&Number.isSafeInteger(Number(value.overlap))&&Number(value.overlap)>=0&&Number.isInteger(Number(value.every))&&Number(value.every)>=1&&Number(value.every)<=10000&&retention);
}

export function simpleIncrementalSql(sql:string){return /^\s*SELECT\s+\*\s+FROM\s+(?:[\p{L}_][\p{L}\p{N}_$]*|"(?:[^"]|"")+")\.(?:[\p{L}_][\p{L}\p{N}_$]*|"(?:[^"]|"")+")\s*;?\s*$/iu.test(sql);}
