/** JSON turns NaN into null; retain the distinction from a deliberate API auto/null value. */
export function hasIncompleteNumbers(value:unknown):boolean {
 if(typeof value==='number')return !Number.isFinite(value);
 if(Array.isArray(value))return value.some(hasIncompleteNumbers);
 return !!value&&typeof value==='object'&&Object.values(value).some(hasIncompleteNumbers);
}
export function analysisValidationToken(datasetId:string|undefined,value:unknown){
 return JSON.stringify([datasetId,value,hasIncompleteNumbers(value)]);
}
