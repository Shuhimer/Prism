/** Numeric source text stays exact while the shared Decimal comparator supplies sorting/filtering. */
export const forestColumnTypes={'Supplied estimate':'DECIMAL','Supplied lower bound':'DECIMAL','Supplied upper bound':'DECIMAL'};
export function evidenceColumns(kind:string|undefined,view:string){
 if(view==='groups')return kind==='box'?['Group','Total outliers','Displayed outliers','Omitted outliers','Lower outliers','Upper outliers','Valid rows','Excluded rows']:['Group','Valid rows','Excluded rows','Applied bandwidth','Bandwidth status'];
 return ['Label','Series','Value','Value text','Numeric status','Contributing rows','Source rows','Excluded rows'];
}
export function evidenceColumnTypes(kind:string|undefined,view:string):Record<string,string>{
 if(view==='groups')return kind==='box'?{}:{'Applied bandwidth':'DECIMAL'};
 return kind==='box'?{}:{'Value text':'DECIMAL'};
}

/** Constant axes naturally have one bin; only nonconstant merging denotes precision limits. */
export function densityBinsMerged(receipt:{bins_requested?:number;bins_actual?:{x:number;y:number};constant_axes:{x?:number;y?:number}}){
 return receipt.bins_requested!=null&&!!receipt.bins_actual&&(['x','y'] as const).some(axis=>!Object.hasOwn(receipt.constant_axes,axis)&&receipt.bins_actual![axis]<receipt.bins_requested!);
}
