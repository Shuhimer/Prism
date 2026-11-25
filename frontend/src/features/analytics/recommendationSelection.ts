/** Reserve a future role without changing the cohort used to assess candidates. */
export function excludeRecommendationColumn<Candidate extends {column:string;eligible:boolean;reasons:string[]}>(
 value:{selected:string[];candidates:Candidate[]},excludedColumn?:string,
){
 if(!excludedColumn)return value;
 const candidates=value.candidates.map(candidate=>candidate.column===excludedColumn
  ? {...candidate,eligible:false,reasons:[...candidate.reasons,'role_column']}
  : candidate);
 const selected=value.selected.includes(excludedColumn)
  ? [...new Set([...value.selected.filter(name=>name!==excludedColumn),...candidates.filter(candidate=>candidate.eligible).map(candidate=>candidate.column)])].slice(0,value.selected.length)
  : value.selected;
 return {candidates,selected};
}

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

/** Try smaller complete-case cohorts while preserving backend screening and explicit choices. */
export function validationChoices(first:string[], ranked:string[], minimumFeatures:number, allowFallback:boolean){
 const choices=[first];
 if(!allowFallback)return choices;
 const minimum=Math.max(1,minimumFeatures);
 for(let size=first.length;size>minimum;){
  size=Math.max(minimum,Math.floor(size/2));
  choices.push(first.slice(0,size));
 }
 for(let start=0;start+minimum<=ranked.length&&choices.length<10;start++){
  const alternative=ranked.slice(start,start+minimum);
  if(!choices.some(names=>names.length===alternative.length&&names.every((name,i)=>name===alternative[i])))choices.push(alternative);
 }
 return choices;
}
