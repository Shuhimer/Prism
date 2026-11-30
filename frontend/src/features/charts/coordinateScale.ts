/** Deterministic engineering coordinates for finite raw values; source predicates stay raw. */
export function coordinateDomain(values:readonly number[]){
 return coordinateDomainBy(values,value=>value);
}
export function coordinateDomainBy<T>(rows:readonly T[],coordinate:(row:T)=>number){
 let rawMin=Infinity,rawMax=-Infinity;
 for(const row of rows){
  const value=coordinate(row);
  if(Number.isFinite(value)){rawMin=Math.min(rawMin,value);rawMax=Math.max(rawMax,value);}
 }
 const magnitude=rawMin===Infinity?0:Math.max(Math.abs(rawMin),Math.abs(rawMax));
 const collapsedConstant=rawMin===rawMax&&magnitude>0&&(rawMin-.1===rawMin||rawMax+.1===rawMax);
 const factor=collapsedConstant||magnitude>1e150||magnitude>0&&magnitude<1e-150?10**Math.max(-323,Math.floor(Math.log10(magnitude))):1;
 const lower=Number.isFinite(rawMin)?rawMin/factor:0,upper=Number.isFinite(rawMax)?rawMax/factor:1;
 return {factor,min:lower===upper?lower-.1:lower,max:lower===upper?upper+.1:upper,rawMin:Number.isFinite(rawMin)?rawMin:0,rawMax:Number.isFinite(rawMax)?rawMax:0};
}
/** Offset only tight, nonconstant Float64 density axes; never an exact-decimal origin. */
export function densityCoordinateDomain(values:readonly number[]){
 const original=coordinateDomain(values),span=original.rawMax-original.rawMin;
 const sameSign=original.rawMin>0&&original.rawMax>0||original.rawMin<0&&original.rawMax<0;
 const origin=sameSign&&span>0&&Number.isFinite(span)&&Math.max(Math.abs(original.rawMin),Math.abs(original.rawMax))/span>1e6?original.rawMin:0;
 return {...coordinateDomain(values.map(value=>value-origin)),rawMin:original.rawMin,rawMax:original.rawMax,origin};
}
export function unscaleFinite(value:number,factor:number){
 const raw=value*factor;
 return Number.isFinite(raw)?raw:Math.sign(value)*Number.MAX_VALUE;
}
/** Invert the actual IEEE-754 projection, including rounding plateaus and empty intervals.
 * Two bounded 64-bit lower-bound searches; no floating-point nextUp walks. */
export function projectedInterval(values:readonly number[],factor:number,origin=0){
 const [lower,upper]=[...values].sort((a,b)=>a-b);
 const view=new DataView(new ArrayBuffer(8)),sign=1n<<63n,mask=(1n<<64n)-1n;
 const key=(value:number)=>{view.setFloat64(0,value);const bits=view.getBigUint64(0);return bits&sign?(~bits)&mask:bits|sign;};
 const raw=(ordered:bigint)=>{const bits=ordered&sign?ordered&~sign:(~ordered)&mask;view.setBigUint64(0,bits);return view.getFloat64(0);};
 const start=key(-Number.MAX_VALUE),end=key(Number.MAX_VALUE)+1n;
 const bound=(predicate:(value:number)=>boolean)=>{let left=start,right=end;while(left<right){const mid=(left+right)>>1n;if(predicate((raw(mid)-origin)/factor))right=mid;else left=mid+1n;}return left;};
 const first=bound(value=>value>=lower),after=bound(value=>value>upper);
 return first>=after?{lower:0,upper:0,upper_inclusive:false}:{lower:raw(first),upper:raw(after-1n)};
}

const aggregateXKinds=new Set(['line','area','bar','horizontal','stacked','grouped','percent_stacked','stacked_area','multi_line','combo','pareto','bullet','interval','waterfall']);
/** Only ordinary original numeric dimension axes; other projections own their coordinate contract. */
export function aggregateXDomain(kind:string|undefined,result:{x_axis_type?:string;coordinate_space?:string;distribution_summary?:unknown;data:readonly unknown[]}){
 if(!aggregateXKinds.has(kind||'')||result.x_axis_type!=='value'||result.coordinate_space||result.distribution_summary)return null;
 return coordinateDomain(result.data.flatMap(row=>{const value=(row as {x?:unknown})?.x;return typeof value==='number'?[value]:[];}));
}
