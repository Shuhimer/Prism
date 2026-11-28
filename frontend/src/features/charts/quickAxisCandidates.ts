/** Keep a small window around the current selection while allowing traversal of all options. */
export function quickAxisCandidates<T extends {value:string}>(options:readonly T[], value:string, limit=5) {
  const index=options.findIndex(option=>option.value===value);
  const start=Math.max(0,Math.min(index<0?0:index-Math.floor(limit/2),options.length-limit));
  return {visible:options.slice(start,start+limit), previous:index>0?options[index-1]:undefined, next:index<0?options[0]:options[index+1]};
}
