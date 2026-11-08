/** Deterministic engineering coordinates for finite raw values; source predicates stay raw. */
export function coordinateDomain(values:readonly number[]){
 let magnitude=0,rawMin=Infinity,rawMax=-Infinity;
 for(const value of values)if(Number.isFinite(value)){magnitude=Math.max(magnitude,Math.abs(value));rawMin=Math.min(rawMin,value);rawMax=Math.max(rawMax,value);}
 const factor=magnitude>1e150||magnitude>0&&magnitude<1e-150?10**Math.max(-323,Math.floor(Math.log10(magnitude))):1;
 const lower=Number.isFinite(rawMin)?rawMin/factor:0,upper=Number.isFinite(rawMax)?rawMax/factor:1;
 return {factor,min:lower===upper?lower-.1:lower,max:lower===upper?upper+.1:upper,rawMin:Number.isFinite(rawMin)?rawMin:0,rawMax:Number.isFinite(rawMax)?rawMax:0};
}
export function unscaleFinite(value:number,factor:number){
 const raw=value*factor;
 return Number.isFinite(raw)?raw:Math.sign(value)*Number.MAX_VALUE;
}
/** Invert the actual IEEE-754 projection, including rounding plateaus and empty intervals.
 * Two bounded 64-bit lower-bound searches; no floating-point nextUp walks. */
export function projectedInterval(values:readonly number[],factor:number){
 const [lower,upper]=[...values].sort((a,b)=>a-b);
 const view=new DataView(new ArrayBuffer(8)),sign=1n<<63n,mask=(1n<<64n)-1n;
 const key=(value:number)=>{view.setFloat64(0,value);const bits=view.getBigUint64(0);return bits&sign?(~bits)&mask:bits|sign;};
 const raw=(ordered:bigint)=>{const bits=ordered&sign?ordered&~sign:(~ordered)&mask;view.setBigUint64(0,bits);return view.getFloat64(0);};
 const start=key(-Number.MAX_VALUE),end=key(Number.MAX_VALUE)+1n;
 const bound=(predicate:(value:number)=>boolean)=>{let left=start,right=end;while(left<right){const mid=(left+right)>>1n;if(predicate(raw(mid)/factor))right=mid;else left=mid+1n;}return left;};
 const first=bound(value=>value>=lower),after=bound(value=>value>upper);
 return first>=after?{lower:0,upper:0,upper_inclusive:false}:{lower:raw(first),upper:raw(after-1n)};
}
