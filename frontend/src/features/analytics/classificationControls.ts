export type ClassLevel={label:string;count:number};
export const legacyClassOption='__legacy_class__';
/** JSON string encoding separates an actual blank/string label from automatic null. */
export function encodePositiveClass(value:string|null|undefined){return value==null?legacyClassOption:JSON.stringify(value);}
export function decodePositiveClass(value:string):string|null{if(value===legacyClassOption)return null;const parsed:unknown=JSON.parse(value);if(typeof parsed!=='string')throw new Error('Positive class must be an actual class label.');return parsed;}
export function positiveClassOptions(levels:ClassLevel[],current:string|null|undefined,t:(text:string)=>string){const selectable=levels.length===2?levels:[];return [{value:legacyClassOption,label:t('Legacy class order (automatic)')},...selectable.map(level=>({value:encodePositiveClass(level.label),label:`${level.label===''?'""':level.label} · n=${level.count}`})),...(current!=null&&!selectable.some(level=>level.label===current)?[{value:encodePositiveClass(current),label:`${current} · ${t('Unavailable')}`}]:[])];}
