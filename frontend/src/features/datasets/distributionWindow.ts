export const DISTRIBUTION_ROW_HEIGHT=96;
export function distributionWindow(count:number,scrollTop:number,height:number,overscan=2){
  const first=Math.max(0,Math.min(Math.max(0,count-1),Math.floor(Math.max(0,scrollTop)/DISTRIBUTION_ROW_HEIGHT)));
  const end=Math.min(count,Math.ceil((Math.max(0,scrollTop)+Math.max(1,height))/DISTRIBUTION_ROW_HEIGHT));
  return {first,end,start:Math.max(0,first-overscan),stop:Math.min(count,end+overscan)};
}
