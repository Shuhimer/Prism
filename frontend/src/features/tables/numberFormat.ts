// A bounded set of locale/style formatters, shared by visible numeric cells.
const formatters=new Map<string,Intl.NumberFormat>();
function formatter(language:string,scientific:boolean) {
  const key=`${language}:${scientific}`;
  let value=formatters.get(key);
  if(!value){
    value=new Intl.NumberFormat(language,scientific?{notation:'scientific',maximumSignificantDigits:6}:{maximumFractionDigits:3});
    if(formatters.size>=32)formatters.delete(formatters.keys().next().value!);
    formatters.set(key,value);
  }
  return value;
}
/** Human-readable magnitude without turning a finite nonzero value into zero. */
export function formatNumber(value:unknown,language:string):string {
  if(value===null||value===undefined)return '—';
  if(typeof value!=='number')return String(value);
  if(!Number.isFinite(value))return '—';
  if(value!==0&&Math.abs(value)<.001)return formatter(language,true).format(value);
  return formatter(language,false).format(Object.is(value,-0)?0:value);
}
