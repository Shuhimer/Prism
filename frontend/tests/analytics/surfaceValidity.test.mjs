import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/analytics/surfaceValidity.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText;
const {validSurfaceBounds}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
const grid={x:'x',y:'y',x_lower:0,x_upper:2,y_lower:-1,y_upper:1,points:11};
test('surface grid accepts the inclusive prediction-budget boundaries',()=>{
 for(const points of [2,11,21])assert.equal(validSurfaceBounds({...grid,points}),true);
});
test('unfinished, inverted, overflowing and noninteger grids never become a request',()=>{
 for(const patch of [{x_lower:NaN},{y_upper:Infinity},{x_lower:2},{x_lower:3},{y_lower:1},{x_lower:-1e308,x_upper:1e308},{points:NaN},{points:1},{points:22},{points:2.5},{x:'y'},{y:''}])assert.equal(validSurfaceBounds({...grid,...patch}),false,JSON.stringify(patch));
 assert.equal(validSurfaceBounds(grid),true);
});
