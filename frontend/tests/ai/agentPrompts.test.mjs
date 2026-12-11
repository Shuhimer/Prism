import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/ai/agentPrompts.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {modelPrompts,promptResult,promptContext,isPromptPilotScreen,insertPrompt,requestedPromptLanguage,promptRequestLanguage}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('only model prompts appear, with no fixed fallback',()=>{assert.deepEqual(modelPrompts(null),[]);assert.deepEqual(modelPrompts([]),[]);assert.deepEqual(modelPrompts(['Next analysis','Next analysis',' New chart ',7,'x'.repeat(241),'Filter','Fourth']),['Next analysis','New chart','Filter']);});
test('a relevant previously used suggestion can be returned again',()=>{assert.deepEqual(modelPrompts(['Create a chart']),modelPrompts(['Create a chart']));});

test('v2 preserves scoped item receipts and distinguishes empty from malformed',()=>{
 const item={id:'suggestion',action_id:'inspect_missing_values',target:{dataset_id:'dataset',column:'주문금액'},text:'주문금액의 결측값을 확인해 줘.'};
 assert.deepEqual(promptResult({status:'ready',items:[item,item],prompts:['Legacy text']}),{status:'ready',items:[item]});
 assert.deepEqual(promptResult({status:'empty',items:[],prompts:['Legacy text']}),{status:'empty',items:[]});
 assert.deepEqual(promptResult({prompts:['Legacy text']}),{status:'ready',items:[{id:'Legacy text',text:'Legacy text'}]});
 assert.throws(()=>promptResult({status:'ready',items:[{...item,action_id:null}]}),/Invalid prompt result/);
});

test('compact requests retain the selected wide column and exclude raw screen context',()=>{
 const context={page:'data',dataset_id:'data',dataset_version:'version',text:'long screen summary',board:{widgets:['large']},
  prompt_scene:{stage:'dataset_exploration',selection:'explicit',column:'1,000th column',exploration_tab:'distribution',exploration_scope:{mode:'first',row_limit:20}}};
 assert.deepEqual(JSON.parse(JSON.stringify(promptContext(context))),{
  stage:'dataset_exploration',selection:'explicit',column:'1,000th column',exploration_tab:'distribution',exploration_scope:{mode:'first',row_limit:20},
  context:{page:'data',dataset_id:'data',dataset_version:'version'},
 });
 assert.equal(promptContext({...context,prompt_scene:{...context.prompt_scene,waiting:true}}),undefined);
 assert.equal(isPromptPilotScreen({page:'data'}),true);
 assert.equal(isPromptPilotScreen({page:'statistics',analysis_category:'guide'}),false);
 assert.equal(isPromptPilotScreen({page:'builder'}),false);
});

test('insertion preserves all draft text and places the caret after the inserted question',()=>{
 assert.deepEqual(insertPrompt('Current context','Check the values',7,100),{text:'Current Check the values context',caret:24});
 assert.deepEqual(insertPrompt('','Check the values',0,100),{text:'Check the values',caret:16});
 assert.equal(insertPrompt('full','question',2,5),undefined);
});

test('only explicit response-language requests override the inferred language',()=>{
 assert.equal(requestedPromptLanguage('결측값을 확인하고 영어로 답변해 줘.'),'en');
 assert.equal(requestedPromptLanguage('Inspect this column and reply in Korean.'),'ko');
 assert.equal(requestedPromptLanguage('Inspect the English-language column.'),undefined);
 assert.equal(requestedPromptLanguage('Please respond in Simplified Chinese.'),'zh-CN');
 assert.equal(promptRequestLanguage('결측값을 확인해 줘.'),'ko');
 assert.equal(promptRequestLanguage('Please inspect 주문금액.'),'en');
});

test('analysis index zero and the effective widget query carry their scoped evidence',()=>{
 const analysis=promptContext({page:'statistics',dataset_id:'data',text:'raw results',visible_analysis:{job_id:'result',column_index:0},prompt_scene:{stage:'analysis_result',selection:'default'}});
 assert.deepEqual(analysis.context.visible_analysis,{job_id:'result',column_index:0});
 assert.equal(Object.hasOwn(analysis.context,'text'),false);
 const chartScope={board_id:'board',widget_id:'widget',dataset_id:'data',cross_filters:[{field:'a',values:['b']}],related_filters:[]};
 const dashboard=promptContext({page:'dashboard',board_id:'board',widget_id:'widget',dataset_id:'data',text:'raw screen',chart:{preview:['row']},chart_display_scope:chartScope,prompt_scene:{stage:'dashboard_chart',selection:'explicit',board_revision:2,chart_state:'ready',chart_receipt:'signed'}});
 assert.deepEqual(dashboard.context.chart_display_scope,chartScope);
 assert.equal(dashboard.chart_receipt,'signed');
 assert.equal(dashboard.board_revision,2);
 assert.equal(Object.hasOwn(dashboard.context,'chart'),false);
});
