/** JSON turns NaN into null; retain the distinction from a deliberate API auto/null value. */
export function hasIncompleteNumbers(value:unknown):boolean {
 if(typeof value==='number')return !Number.isFinite(value);
 if(Array.isArray(value))return value.some(hasIncompleteNumbers);
 return !!value&&typeof value==='object'&&Object.values(value).some(hasIncompleteNumbers);
}
export function analysisValidationToken(datasetId:string|undefined,value:unknown){
 return JSON.stringify([datasetId,value,hasIncompleteNumbers(value)]);
}

/** Revalidate a refreshed logical dataset even when its ID is unchanged. */
export function analysisDatasetToken(dataset:{id:string;rows:number;managed_source?:{current_version_id?:string|null};columns:{name:string;dtype:string;numeric:boolean;missing:number;unique:number}[]}|null){
 return dataset?JSON.stringify([dataset.id,dataset.managed_source?.current_version_id,dataset.rows,dataset.columns.map(c=>[c.name,c.dtype,c.numeric,c.missing,c.unique])]):undefined;
}
