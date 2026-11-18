export type CategoryLevel={token:string;label:string;type:string};
/** Preserve large integer/decimal category identities without converting through JS numbers. */
export function customCategoryToken(type:string,value:string):string|null{
 if(type==='string')return JSON.stringify([type,value]);
 if(type==='boolean')return ['true','false'].includes(value)?JSON.stringify([type,value]):null;
 if(type!=='number')return null;
 const match=/^([+-]?)(\d*)(?:\.(\d*))?(?:[eE]([+-]?\d+))?$/.exec(value.trim());
 if(!match||!(match[2]||match[3]))return null;
 const exponent=Number(match[4]||0);if(!Number.isSafeInteger(exponent)||Math.abs(exponent)>4000)return null;
 const digits=(match[2]||'')+(match[3]||''),point=(match[2]||'').length+exponent;
 let canonical=point<=0?'0.'+'0'.repeat(-point)+digits:point>=digits.length?digits+'0'.repeat(point-digits.length):digits.slice(0,point)+'.'+digits.slice(point);
 canonical=canonical.replace(/^0+(?=\d)/,'').replace(/(\.\d*?)0+$/,'$1').replace(/\.$/,'');
 if(!/[1-9]/.test(canonical))canonical='0';else if(match[1]==='-')canonical='-'+canonical;
 return canonical.length>8000?null:JSON.stringify([type,canonical]);
}
export function categoryTokenLabel(token:string):string{
 try{const pair=JSON.parse(token);return Array.isArray(pair)&&pair.length===2?`${pair[1]} (${pair[0]})`:token;}catch{return token;}
}
export function appendExpectedCategory(entries:{category_token:string;probability:number}[],token:string){
 return !token||entries.some(entry=>entry.category_token===token)||entries.length>=20?entries:[...entries,{category_token:token,probability:Number.NaN}];
}
/** Browser number inputs must never silently round a large integer reference. */
export function preciseNumericReference(value:number):number{
 return Number.isInteger(value)&&!Number.isSafeInteger(value)?Number.NaN:value;
}
/** A hypothesis stays bound to an unchanged ordered input selection. */
export function categoricalHypothesisReset(method:string,previous:readonly string[],next:readonly string[]){
 if(!['mcnemar','binomial_test','chi_square_gof'].includes(method)||previous.length===next.length&&previous.every((name,index)=>name===next[index]))return {};
 return {positive_category:'',gof_expected:[]};
}
