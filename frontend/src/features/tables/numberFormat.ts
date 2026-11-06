/** Human-readable magnitude without turning a finite nonzero value into zero. */
export function formatNumber(value:unknown,language:string):string {
  if(value===null||value===undefined)return '—';
  if(typeof value!=='number')return String(value);
  if(!Number.isFinite(value))return '—';
  if(value!==0&&Math.abs(value)<.001)return value.toLocaleString(language,{notation:'scientific',maximumSignificantDigits:6});
  return (Object.is(value,-0)?0:value).toLocaleString(language,{maximumFractionDigits:3});
}
