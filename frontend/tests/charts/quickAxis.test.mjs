import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {build} from 'esbuild';

const built=await build({entryPoints:[new URL('../../src/features/charts/QuickAxis.tsx',import.meta.url).pathname],bundle:true,write:false,format:'esm',platform:'node',loader:{'.css':'empty'},plugins:[{name:'translations',setup(build){build.onResolve({filter:/^\.\.\/\.\.\/i18n$/},()=>({path:'i18n',namespace:'test'}));build.onLoad({filter:/.*/,namespace:'test'},()=>({contents:'export const t = value => value;',loader:'js'}));}}]});
const {QuickAxis}=await import('data:text/javascript;base64,'+Buffer.from(built.outputFiles[0].text).toString('base64'));
const options=Array.from({length:10000},(_,i)=>({value:`column${i}`,label:`# column${i}`}));
const render=(value,extra={})=>QuickAxis({axis:'x',layout:'vertical',value,options,onChange:()=>{},...extra});

const list=group=>group.props.children[1];

test('quick axis bounds rendered candidates and traverses a wide schema',()=>{
 let chosen='';
 const group=render('column5000',{onChange:value=>chosen=value});
 const [previous,candidates,next]=list(group).props.children;
 assert.equal(candidates.props.children.length,5);
 assert.equal(group.props['aria-label'],'Quick X selection');
 assert.equal(candidates.props.children[2].props['aria-pressed'],true);
 candidates.props.children[2].props.onClick();assert.equal(chosen,'');
 previous.props.onClick();assert.equal(chosen,'column4999');
 next.props.onClick();assert.equal(chosen,'column5001');
 candidates.props.children[4].props.onClick();assert.equal(chosen,'column5002');
 assert.equal(list(render('column0')).props.children[0].props.disabled,true);
 assert.equal(list(render('column9999')).props.children[2].props.disabled,true);
 assert.equal(list(render('missing')).props.children[2].props.disabled,false);
});
test('layout toggle changes presentation without selecting another column',()=>{
 for(const layout of ['vertical','horizontal']){
  let toggled=false;
  const group=render('column20',{layout,onToggleLayout:()=>{toggled=true;},onChange:()=>assert.fail('Unexpected column change')});
  const toggle=group.props.children[0].props.children[1];
  assert.equal(list(group).props['data-layout'],layout);
  assert.equal(toggle.props['aria-pressed'],layout==='horizontal');
  toggle.props.onClick();assert.equal(toggled,true);
 }
 assert.equal(render('column20').props.children[0],undefined);
});
test('disabled and ineligible candidates cannot be selected',()=>{
 const group=render('a',{axis:'y',disabled:true,options:[{value:'a',label:'a'},{value:'b',label:'b',disabledReason:'ineligible'}]});
 assert.equal(group.props['aria-label'],'Quick Y selection');
 assert.equal(list(group).props.children[1].props.children.length,1);
 assert.equal(list(group).props.children[1].props.children[0].props.disabled,true);
 assert.equal(list(group).props.children[2].props.disabled,true);
});
test('main axis controls use the filtered picker options and preserve batch and metric handling',async()=>{
 const source=await readFile(new URL('../../src/features/charts/ChartInputs.tsx',import.meta.url),'utf8');
 assert.match(source,/chartColumnAllowed\(config,key,c\)/);
 assert.match(source,/<SelectField searchable disabled=\{disabled\}/);
 assert.match(source,/<QuickAxis axis=\{key\} value=\{config\[key\]\|\|''\}\s+options=\{options\(numeric,pointKinds.has\(kind\),key\)\}[\s\S]*?onChange=\{value=>change\(key,value\)\}/);
 assert.match(source,/!ySelection&&!config.metric&&quickAxis\('y',numericY\)/);
 assert.ok(source.indexOf('{ySelection?<FeatureSelector')<source.indexOf("{hasQuickX&&quickAxis('x'"));
 assert.match(source,/ySelection\?<FeatureSelector[^>]+>:yInput/);
 assert.match(source,/disabled=key==='y'&&!!config\.metric/);
});
