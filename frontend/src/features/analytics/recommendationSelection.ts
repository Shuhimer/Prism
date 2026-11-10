/** Backend-selected order includes method-specific joint screening. Never promote excluded candidates. */
export function recommendedSelection(recommended:string[],current:string[],minimum:number,maximum:number,keepCurrent:boolean,count?:number){
 if(!recommended.length||!Number.isFinite(maximum)||maximum<Math.max(1,minimum))return null;
 if(count!=null&&(!Number.isInteger(count)||count<Math.max(1,minimum)||count>recommended.length))return null;
 const limit=Math.max(0,Math.floor(maximum));
 const requested=count==null?recommended.length:Math.max(minimum,Math.min(recommended.length,Math.floor(count)));
 const ranked=[...new Set(recommended)].slice(0,Number.isFinite(requested)?requested:recommended.length);
 const names=keepCurrent?[...new Set([...current,...ranked])].slice(0,limit):ranked.slice(0,limit);
 return names.length>=minimum?names:null;
}
