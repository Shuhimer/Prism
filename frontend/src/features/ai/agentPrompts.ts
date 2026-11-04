/** Display only model-provided suggestions; there is no fixed fallback or used-item blacklist. */
export function modelPrompts(value:unknown):string[] {
  if(!Array.isArray(value))return [];
  return [...new Set(value.filter((item):item is string=>typeof item==='string'&&item.trim().length>0&&item.length<=240).map(item=>item.trim()))].slice(0,3);
}
