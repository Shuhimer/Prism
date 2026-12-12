import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/charts/tooltipPointerPolicy.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {pointerTooltipOption,hasEnterableTooltip,listenForTooltipDismissal}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);

test('pointer-safe tooltips keep data and formatter identities without mutating the option',()=>{
 const formatter=()=>'<source text>',data=[{value:10,linkedSelection:{conditions:[{column:'group',values:['A']}]}}];
 const option={tooltip:{renderMode:'richText',formatter,hideDelay:100},series:[{type:'bar',data}]};
 const safe=pointerTooltipOption(option);
 assert.equal(safe.tooltip.hideDelay,0);assert.equal(option.tooltip.hideDelay,100);
 assert.equal(safe.tooltip.formatter,formatter);assert.equal(safe.tooltip.renderMode,'richText');
 assert.equal(safe.series,option.series);assert.equal(safe.series[0].data,data);
 assert.equal(hasEnterableTooltip(option),false);
 assert.equal(pointerTooltipOption({}).tooltip.hideDelay,0);
});

test('intentionally enterable tooltip controls keep their lifetime and are not dismissed',()=>{
 const interactive={enterable:true,hideDelay:400},passive={enterable:false,hideDelay:100};
 const option={tooltip:[interactive,passive]},safe=pointerTooltipOption(option);
 assert.equal(safe.tooltip[0],interactive);assert.equal(safe.tooltip[1].hideDelay,0);
 assert.equal(hasEnterableTooltip(option),true);assert.equal(hasEnterableTooltip({}),false);
});

test('pointer dismissal flushes only hideTip, follows current permission, and cleans up its listener',()=>{
 const target=new EventTarget(),calls=[];let enabled=true;
 const dispose=listenForTooltipDismissal(target,{dispatchAction:(...args)=>calls.push(args),getOption:()=>{throw Error('Do not clone chart data on pointer input');},setOption:()=>{throw Error('Do not replay chart data on pointer input');}},()=>enabled);
 target.dispatchEvent(new Event('pointerdown'));
 assert.deepEqual(calls,[[{type:'hideTip'},{flush:true}]]);
 enabled=false;target.dispatchEvent(new Event('pointerdown'));assert.equal(calls.length,1);
 enabled=true;dispose();target.dispatchEvent(new Event('pointerdown'));assert.equal(calls.length,1);
});
