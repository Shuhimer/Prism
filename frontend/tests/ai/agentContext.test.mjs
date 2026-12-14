import {resolveI18n} from '../i18n-loader.mjs';
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source = await readFile(new URL('../../src/features/ai/agentContext.ts',import.meta.url),'utf8');
const canvasSource = await readFile(new URL('../../src/canvasLayout.ts',import.meta.url),'utf8');
const compilerOptions={module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022};
const canvasURL=`data:text/javascript;base64,${Buffer.from(ts.transpileModule(canvasSource,{compilerOptions}).outputText).toString('base64')}`;
const js=ts.transpileModule(source,{compilerOptions}).outputText.replace("from '../../canvasLayout'",`from '${canvasURL}'`);
const {agentScopeSummary,agentTaskMemory,mergeAgentProgress,sameActionContext,screenContext,proposalWidgets,boardFingerprint,boardSnapshot,assertProposalCurrent,patchBoardWidgets}=await import(`data:text/javascript;base64,${Buffer.from(resolveI18n(js)).toString('base64')}`);
const config={kind:'bar',title:'Revenue',x:'region',y:'revenue'};
const board={id:'board',name:'Report',revision:3,widgets:[{id:'chart',datasetId:'other',config,layout:{x:0,y:0,w:640,h:410,z:1}},{id:'secret-note',kind:'text',content:'secret document',config:{title:'Note'},datasetId:''}]};
const dataset={id:'data',name:'Sales',rows:2,columns:[{name:'revenue',dtype:'DOUBLE'}],preview:[{revenue:'raw-secret-row'}],token:'secret-token'};
const input={page:'dashboard',dataset,config,board,filters:[{datasetId:'other',conditions:[{column:'region',operator:'in',values:['West']}]}],analysis:null};
test('screen context excludes rows, note text, credentials and analysis table values',()=>{const actual=screenContext({...input,analysis:{method:'descriptive',tables:[{rows:[{secret:'private-result'}]}]}});const text=JSON.stringify(actual);for(const secret of ['raw-secret-row','secret-token','secret document','private-result'])assert.ok(!text.includes(secret));assert.equal(actual.board.revision,3);assert.equal(actual.board.widgets[0].id,'chart');});
test('builder context carries collection and active index without leaking dataset rows or credentials',()=>{
 const charts=[{...config,title:'Primary'},{kind:'scatter',title:'Secondary',x:'revenue',y:'other'}];
 const actual=screenContext({...input,page:'builder',dataset,builderCharts:charts,builderActiveIndex:1});
 assert.deepEqual(actual.builder_batch,{charts,active_index:1,mode:'template'});
 assert.equal(JSON.parse(actual.text).builder_batch.count,2);
 assert.ok(!actual.text.includes('secret'));
});
test('builder context snapshots the collection instead of aliasing mutable chart objects',()=>{
 const charts=[{...config,title:'Primary'},{...config,title:'Other'}];
 const actual=screenContext({...input,page:'builder',dataset,builderCharts:charts,builderActiveIndex:0});
 actual.builder_batch.charts[1].title='Mutated through context';
 assert.equal(charts[1].title,'Other');
});
test('chart scope takes dataset and active filters from chart, not sidebar selection',()=>{const actual=screenContext({...input,widgetId:'chart'});assert.equal(actual.dataset_id,'other');assert.equal(actual.widget_id,'chart');assert.equal(actual.chart.title,'Revenue');assert.equal(actual.filters[0].column,'region');});
test('chart source text agrees with scoped ID while another source is loaded',()=>{
 const actual=screenContext({...input,widgetId:'chart'}),text=JSON.parse(actual.text);
 assert.equal(text.dataset.id,actual.dataset_id);assert.equal(text.dataset.metadata_pending,true);
 assert.equal(text.dataset.name,undefined);assert.equal(text.dataset.columns,undefined);
 assert.deepEqual(text.chart,actual.chart);assert.ok(!actual.text.includes('Sales'));
 const loaded=screenContext({...input,widgetId:'chart',dataset:{...dataset,id:'other',name:'Costs'}});
 assert.equal(JSON.parse(loaded.text).dataset.name,'Costs');
});
test('composer target follows widget source and counts the full dashboard filter scope',()=>{
 const widget=screenContext({...input,widgetId:'chart'});
 assert.match(agentScopeSummary(widget),/Revenue/);assert.match(agentScopeSummary(widget),/other/);assert.ok(!agentScopeSummary(widget).includes('Sales'));
 assert.equal(agentScopeSummary(widget),'Chart: Revenue · Dataset: other · Active filters: 1');
 const full=screenContext({...input,filters:[...input.filters,{datasetId:'data',conditions:[{column:'revenue',operator:'gte',values:[10]}]}]});
 assert.match(agentScopeSummary(full),/2/);
 assert.doesNotThrow(()=>agentScopeSummary({...widget,text:'{old truncated'}));
 for(const text of ['null','[]','42','{"filters":[null,{}, {"conditions":4}]}'])assert.doesNotThrow(()=>agentScopeSummary({...widget,widget_id:undefined,board:full.board,text}));
});
test('screen text is bounded for wide schema',()=>{const actual=screenContext({...input,dataset:{...dataset,columns:Array.from({length:500},(_,i)=>({name:'x'.repeat(200)+i,dtype:'str'}))}});assert.ok(actual.text.length<=16000);});
test('wide context stays valid JSON with exact omitted counts and scope',()=>{
 const actual=screenContext({...input,dataset:{...dataset,columns:Array.from({length:500},(_,i)=>({name:'column_'+i+'_'.repeat(300),dtype:'str'}))}});
 const text=JSON.parse(actual.text);
 assert.ok(actual.text.length<=16000);assert.equal(text.dataset.id,'data');
 assert.equal(text.dataset.columns.length+text.omitted_columns,500);
 assert.equal(text.board.id,board.id);assert.deepEqual(text.filters,input.filters);
 assert.ok(text.metadata_tools.includes('dataset_metadata'));
});
test('oversized duplicated descriptions point to complete structured chart and filters',()=>{
 const configWithFilters={...config,cross_filters:[{column:'region',operator:'in',values:['x'.repeat(20000)]}]};
 const actual=screenContext({...input,page:'builder',config:configWithFilters}),text=JSON.parse(actual.text);
 assert.ok(actual.text.length<=16000);assert.equal(text.description_reduced,true);
 assert.equal(actual.filters[0].values[0].length,20000);assert.deepEqual(actual.chart,configWithFilters);
 assert.ok(text.details_in.includes('filters'));
});
test('new dashboard proposal gives independent IDs and separated rows',()=>{let n=0;const result=proposalWidgets({dataset_id:'data',charts:[config,config,config]},()=>String(++n),true);assert.deepEqual(result.map(w=>w.id),['1','2','3']);assert.ok(result[1].layout.x>=result[0].layout.x+result[0].layout.w);assert.ok(result[2].layout.y>=result[0].layout.y+result[0].layout.h);assert.notEqual(result[0].config,config);});
test('staged charts do not alter existing layout and board fingerprint detects edits',()=>{const staged=proposalWidgets({dataset_id:'data',charts:[config]},()=> 'new',false);assert.equal(staged[0].placed,false);assert.equal(staged[0].layout,undefined);assert.notEqual(boardFingerprint(board),boardFingerprint({...board,name:'Changed'}));});

test('agent additions account for legacy placements and give notes and tables their own rows',()=>{
 const report={dataset_id:'data',title:'Weekly report',charts:[config,config],analysis_widgets:[{job_id:'summary',config,view:'table'}],report_notes:['Read with the weekly totals.'],widget_layouts:[{h:520},null,null,null]};
 let index=0;
 const [first,second,table,note]=proposalWidgets(report,()=>String(++index),true,board.widgets);
 assert.ok(note.layout.y>=24+430+410);
 assert.ok(first.layout.y>=note.layout.y+note.layout.h);
 assert.equal(first.layout.h,520);
 assert.equal(second.layout.y,first.layout.y);
 assert.ok(second.layout.x>=first.layout.x+first.layout.w);
 assert.ok(table.layout.y>=first.layout.y+first.layout.h);
 assert.ok(table.layout.w>first.layout.w);
});

test('partial geometry preserves effective canvas bounds and auto-places fresh shelf widgets',()=>{
 const draft={...board.widgets[0],id:'draft',layout:undefined,placed:false};
 const widgets=patchBoardWidgets({...board,widgets:[...board.widgets,draft]},[
   {widget_id:'chart',layout:{x:75}},
   {widget_id:'secret-note',layout:{w:900}},
   {widget_id:'draft',placed:true,layout:{h:260}},
 ]);
 assert.deepEqual(widgets[0].layout,{x:75,y:0,w:640,h:410,z:1});
 assert.deepEqual(widgets[1].layout,{x:24,y:454,w:900,h:410,z:2});
 assert.equal(widgets[2].placed,true);
 assert.equal(widgets[2].layout.h,260);
 assert.ok(widgets[2].layout.y>=864);
});

test('explicit new positions are preserved when automatic widgets would overlap them',()=>{
 let index=0;
 const [first,second]=proposalWidgets({dataset_id:'data',charts:[config,config],widget_layouts:[{x:700,y:24},null]},()=>String(++index),true);
 assert.equal(first.layout.x,700);
 assert.equal(first.layout.y,24);
 assert.ok(second.layout.y>=first.layout.y+first.layout.h);
});

test('update guard rejects stale layout without a server revision change, wrong boards, and viewers',()=>{const current={board,page:'dashboard',datasetId:'data',config};const proposal={type:'update_dashboard',board_id:board.id,revision:board.revision,baseline:boardFingerprint(boardSnapshot(board))};assert.doesNotThrow(()=>assertProposalCurrent(proposal,current));assert.throws(()=>assertProposalCurrent(proposal,{...current,board:{...board,widgets:board.widgets.map((w,i)=>i? w:{...w,layout:{...w.layout,w:800}})}}));assert.throws(()=>assertProposalCurrent({...proposal,board_id:'wrong'},current));assert.throws(()=>assertProposalCurrent(proposal,{...current,board:{...board,role:'viewer'}}));});
test('builder update guard checks the captured chart and selected dataset',()=>{const proposal={type:'update_chart',dataset_id:'data',chartBaseline:JSON.stringify(config)};const current={board,page:'builder',datasetId:'data',config};assert.doesNotThrow(()=>assertProposalCurrent(proposal,current));assert.throws(()=>assertProposalCurrent(proposal,{...current,config:{...config,title:'edit while waiting'}}));assert.throws(()=>assertProposalCurrent(proposal,{...current,datasetId:'other'}));});
test('builder baseline rejects changed active index or another chart even when primary chart is unchanged',()=>{
 const charts=[config,{...config,title:'Second'}],builderBatch={charts,active_index:0};
 const proposal={type:'update_chart',dataset_id:'data',chartBaseline:JSON.stringify(config),builderBaseline:JSON.stringify(builderBatch)};
 const current={board,page:'builder',datasetId:'data',config,builderBatch};
 assert.doesNotThrow(()=>assertProposalCurrent(proposal,current));
 assert.throws(()=>assertProposalCurrent(proposal,{...current,builderBatch:{...builderBatch,active_index:1}}));
 assert.throws(()=>assertProposalCurrent(proposal,{...current,builderBatch:{...builderBatch,charts:[config,{...config,title:'Edited elsewhere'}]}}));
});
test('builder mode distinguishes shared-X multi-Y edits from independent collection edits',()=>{
 const charts=[{...config,x:'date',y:'revenue'},{...config,title:'Other',x:'date',y:'cost'}];
 const template=screenContext({...input,page:'builder',dataset,builderCharts:charts,builderActiveIndex:0,builderCollection:false});
 const collection=screenContext({...input,page:'builder',dataset,builderCharts:charts,builderActiveIndex:0,builderCollection:true});
 assert.equal(template.builder_batch.mode,'template');assert.equal(collection.builder_batch.mode,'collection');
 assert.equal(sameActionContext(template,collection),false);
 const proposal={type:'update_chart',dataset_id:'data',chartBaseline:JSON.stringify(config),builderBaseline:JSON.stringify(template.builder_batch)};
 assert.doesNotThrow(()=>assertProposalCurrent(proposal,{board,page:'builder',datasetId:'data',config,builderBatch:template.builder_batch}));
 assert.throws(()=>assertProposalCurrent(proposal,{board,page:'builder',datasetId:'data',config,builderBatch:collection.builder_batch}));
});
test('task memory does not carry references across builder collection or active chart changes',()=>{
 const context=screenContext({...input,page:'builder',dataset,builderCharts:[config,{...config,title:'Second'}],builderActiveIndex:0});
 const reply={task_references:{private:'old task'},task_summary:'old',analysis_jobs:[{id:'job',dataset_id:'data'}]};
 const turn={context,reply};
 assert.equal(agentTaskMemory([turn],context).task_summary,'old');
 const changed=screenContext({...input,page:'builder',dataset,builderCharts:[config,{...config,title:'Second'}],builderActiveIndex:1});
 assert.equal(agentTaskMemory([turn],changed).task_summary,undefined);
 const changedOther=screenContext({...input,page:'builder',dataset,builderCharts:[config,{...config,title:'Changed second'}],builderActiveIndex:0});
 assert.equal(agentTaskMemory([turn],changedOther).task_summary,undefined);
 const changedMode=screenContext({...input,page:'builder',dataset,builderCharts:[config,{...config,title:'Second'}],builderActiveIndex:0,builderCollection:true});
 assert.equal(agentTaskMemory([turn],changedMode).task_summary,undefined);
});
test('dashboard patch updates only named fields, preserves unrelated widgets and rejects deleted targets',()=>{const patched=patchBoardWidgets(board,[{widget_id:'chart',placed:false,layout:{x:50,y:60,w:700,h:410,z:2}}]);assert.equal(patched[0].placed,false);assert.equal(patched[0].datasetId,'other');assert.deepEqual(patched[0].config,config);assert.equal(patched[1],board.widgets[1]);assert.throws(()=>patchBoardWidgets(board,[{widget_id:'deleted',placed:false}]));});

test('board snapshot detects staged placement changes and null patches preserve fields',()=>{const original=boardFingerprint(boardSnapshot(board));const staged={...board,widgets:board.widgets.map((w,i)=>i ? w : {...w,placed:false})};assert.notEqual(original,boardFingerprint(boardSnapshot(staged)));const patched=patchBoardWidgets(staged,[{widget_id:'chart',config:null,layout:null,placed:null}]);assert.equal(patched[0].placed,false);assert.deepEqual(patched[0].layout,staged.widgets[0].layout);});

test('analysis context carries category and navigation without stale config on other screens',()=>{
 const analysisConfig={method:'ridge',features:['revenue']};
 const context=screenContext({...input,page:'statistics',analysisConfig,analysisCategory:'prediction',navigationPath:['Analysis','Regression & classification']});
 assert.equal(context.analysis_category,'prediction');
 assert.equal(context.analysis_config.method,'ridge');
 assert.deepEqual(context.navigation_path,['Analysis','Regression & classification']);
 assert.equal(screenContext({...input,page:'builder',analysisConfig}).analysis_config,undefined);
});

test('analysis guide sends only bounded copied identifiers and hides stale analysis state',()=>{
 const answers={goal:'compare',compare_outcome:'numeric'};
 const actual=screenContext({...input,page:'statistics',analysisCategory:'guide',analysisGuidance:{node_id:'compare_design',answers,raw_rows:['private row']},analysisConfig:{method:'ridge',features:['revenue']},analysis:{method:'ridge',parameters:{secret:'old result'}}});
 assert.deepEqual(actual.analysis_guidance,{node_id:'compare_design',answers});
 assert.deepEqual(JSON.parse(actual.text).analysis_guidance,actual.analysis_guidance);
 assert.equal(actual.analysis_config,undefined);assert.equal(JSON.parse(actual.text).analysis,undefined);
 assert.ok(!JSON.stringify(actual).includes('private row'));assert.ok(!actual.text.includes('old result'));
 answers.goal='modeling';assert.equal(actual.analysis_guidance.answers.goal,'compare');
 assert.equal(screenContext({...input,page:'builder',analysisGuidance:actual.analysis_guidance}).analysis_guidance,undefined);
 assert.deepEqual(screenContext({...input,page:'statistics',analysisCategory:'testing',analysisGuidance:actual.analysis_guidance}).analysis_guidance,actual.analysis_guidance);
 for(const value of [{node_id:'x'.repeat(81),answers:{}},{node_id:'goal',answers:{goal:'x'.repeat(81)}},{node_id:'goal',answers:Object.fromEntries(Array.from({length:13},(_,i)=>['node'+i,'option']))}]) {
  assert.equal(screenContext({...input,page:'statistics',analysisCategory:'guide',analysisGuidance:value}).analysis_guidance,undefined);
 }
});

test('guide decisions invalidate automatic application and unrelated task memory',()=>{
 const context=screenContext({...input,page:'statistics',analysisCategory:'guide',analysisGuidance:{node_id:'compare_design',answers:{goal:'compare',compare_outcome:'numeric'}}});
 const turn={context,reply:{task_summary:'Earlier inference',analysis_jobs:[{id:'old-analysis',dataset_id:'data'}]}};
 const reordered={...context,analysis_guidance:{node_id:'compare_design',answers:{compare_outcome:'numeric',goal:'compare'}}};
 assert.equal(sameActionContext(context,reordered),true);assert.equal(agentTaskMemory([turn],reordered).task_summary,'Earlier inference');
 for(const changed of [{...context,analysis_guidance:{...context.analysis_guidance,node_id:'different_question'}},{...context,analysis_guidance:{...context.analysis_guidance,answers:{goal:'modeling'}}}]) {
  assert.equal(sameActionContext(context,changed),false);assert.equal(agentTaskMemory([turn],changed).task_summary,undefined);assert.deepEqual(agentTaskMemory([turn],changed).analysis_job_ids,[]);
 }
});

test('dashboard filters are not silently applied to analysis or preparation screens',()=>{
 const context=screenContext({...input,page:'statistics',filters:[{datasetId:'data',conditions:[{column:'region',operator:'in',values:['West']}]}]});
 assert.deepEqual(context.filters,[]);
});

test('automatic actions reject navigation, dataset, filter and chart changes',()=>{const sent=screenContext({...input,page:'builder'});assert.equal(sameActionContext(sent,{...sent}),true);for(const changed of [{...sent,page:'dashboard'},{...sent,dataset_id:'other'},{...sent,chart:{...sent.chart,title:'User changed'}},{...sent,filters:[{column:'region',operator:'in',values:['West']}]}])assert.equal(sameActionContext(sent,changed),false);});
test('automatic actions reject analysis category, parameters and preprocessing edits',()=>{
 const sent=screenContext({...input,page:'statistics',analysisCategory:'prediction',analysisConfig:{method:'ridge',features:['revenue'],alpha:1}});
 assert.equal(sameActionContext(sent,{...sent,analysis_category:'testing'}),false);
 assert.equal(sameActionContext(sent,{...sent,analysis_config:{...sent.analysis_config,alpha:2}}),false);
 assert.equal(sameActionContext(sent,{...sent,analysis_config:{...sent.analysis_config,features:['cost']}}),false);
 const prep={...sent,page:'modeler',preparation:{recipe:{mode:'gui',steps:[]},selected_node:'source'}};
 assert.equal(sameActionContext(prep,{...prep,preparation:{recipe:{mode:'gui',steps:[{type:'cast'}]},selected_node:'cast'}}),false);
 assert.equal(sameActionContext(prep,JSON.parse(JSON.stringify(prep))),true);
});

test('follow-up history records actual application rather than trusting model prose',async()=>{
 const {agentHistory}=await import(`data:text/javascript;base64,${Buffer.from(resolveI18n(js)).toString('base64')}`);
 const history=agentHistory([{role:'assistant',content:'Done',reply:{proposals:[{type:'chart',title:'Draft'},{type:'chart',title:'Applied',applied:true},{type:'chart',title:'Failed',application_error:'private error'}]}}]);
 assert.match(history[0].content,/not_applied/);assert.match(history[0].content,/"status":"applied"/);assert.match(history[0].content,/"status":"failed"/);assert.ok(!history[0].content.includes('private error'));
 assert.ok(agentHistory([{role:'user',content:'x'.repeat(9000)}])[0].content.length<=8000);
 assert.deepEqual(agentHistory([{role:'assistant',content:'local transport error',error:true},{role:'user',content:'Retry'}]),[{role:'user',content:'Retry'}]);
});
test('follow-up history preserves successful service writes even if UI refresh failed',async()=>{
 const {agentHistory}=await import(`data:text/javascript;base64,${Buffer.from(resolveI18n(js)).toString('base64')}`);
 const history=agentHistory([{role:'assistant',content:'Saved',reply:{proposals:[],service_changes:['profile.update'],ui_refresh_error:true}}]);
 assert.match(history[0].content,/Saved service operation receipts: \["profile.update"\]/);
});
test('execution memory stays in its source, filter, analysis and board scope',async()=>{
 const {agentTaskMemory}=await import(`data:text/javascript;base64,${Buffer.from(resolveI18n(js)).toString('base64')}`);
 const context=screenContext({...input,page:'builder'});
 const reply={task_summary:'Computed source data',task_references:{schema_version:1,references:[]},analysis_jobs:[{id:'real',dataset_id:'data'},{id:'unrelated',dataset_id:'other'}]};
 const turns=[{context,reply}];assert.deepEqual(agentTaskMemory(turns,context).analysis_job_ids,['real']);
 assert.equal(agentTaskMemory(turns,{...context,dataset_id:'other'}).task_summary,undefined);
 assert.equal(agentTaskMemory(turns,{...context,filters:[{column:'revenue',operator:'gte',values:[10]}]}).task_references,undefined);
 assert.deepEqual(agentTaskMemory([{reply}],context).analysis_job_ids,[]);
 assert.deepEqual(agentTaskMemory([{context,reply,error:true}],context).analysis_job_ids,[]);
 assert.equal(agentTaskMemory(turns,{...context,dataset_version:'refreshed'}).task_summary,undefined);
});
test('answering an older question selects its task instead of the latest question',async()=>{
 const {pendingAgentQuestion}=await import(`data:text/javascript;base64,${Buffer.from(resolveI18n(js)).toString('base64')}`);
 const first={resume:{model_id:'first-model'},reply:{run_id:'first-run',question:{id:'first',question:'Audience?'}}};
 const second={resume:{model_id:'second-model'},reply:{run_id:'second-run',question:{id:'second',question:'Period?'}}};
 assert.equal(pendingAgentQuestion([first,second]),second);
 assert.equal(pendingAgentQuestion([first,second],'first'),first);
 assert.equal(pendingAgentQuestion([first,second],'missing'),undefined);
 for(const patch of [{task_state:'cancelled'},{observation_lost:true},{question:{...first.reply.question,answered:'Done'}},{question:{...first.reply.question,dismissed:true}}])assert.equal(pendingAgentQuestion([{...first,reply:{...first.reply,...patch}},second],'first'),undefined);
});
test('source refresh and edits after the first 100 widgets invalidate old actions',()=>{
 const large={...board,widgets:Array.from({length:120},(_,index)=>({...board.widgets[0],id:'widget-'+index}))};
 const before=screenContext({...input,board:large});
 const after=screenContext({...input,board:{...large,widgets:large.widgets.map((widget,index)=>index===115?{...widget,placed:false}:widget)}});
 assert.equal(before.board.widgets.length,100);assert.equal(sameActionContext(before,after),false);
 assert.equal(sameActionContext(before,{...before,dataset_version:'new-version'}),false);
 assert.ok(before.board.ui_fingerprint.length<80);
});


test('autosave revision changes alone do not invalidate an otherwise identical UI action',()=>{
 const proposal={type:'update_dashboard',board_id:board.id,revision:board.revision,baseline:boardFingerprint(boardSnapshot(board))};
 const current={board:{...board,revision:4},page:'dashboard',datasetId:'data',config};
 assert.doesNotThrow(()=>assertProposalCurrent(proposal,current));
 assert.throws(()=>assertProposalCurrent(proposal,{...current,board:{...current.board,name:'User renamed'}}));
});

test('automatic report places charts and real analysis references in separate cells',()=>{
 let id=0;const widgets=proposalWidgets({dataset_id:'data',charts:[config,config],analysis_widgets:[{job_id:'computed-run',title:'Statistics',view:'table',table_index:0,config}]},()=>String(++id),true);
 assert.equal(widgets[2].kind,'analysis');assert.equal(widgets[2].runId,'computed-run');assert.equal(widgets[2].view,'table');assert.equal(widgets[2].tableIndex,0);assert.ok(widgets.every(w=>w.placed));assert.ok(widgets[2].layout.y>=widgets[0].layout.y+widgets[0].layout.h);
});
test('agent-created analysis widgets retain the selected column result',()=>{
 const widgets=proposalWidgets({dataset_id:'data',charts:[],analysis_widgets:[{job_id:'run',title:'Column Q-Q',view:'plot',table_index:0,column_index:2,config}]},()=> 'column-widget',false);
 assert.equal(widgets[0].columnIndex,2);assert.equal(widgets[0].runId,'run');assert.equal(widgets[0].view,'plot');
});

test('builder analysis scope includes chart filters without dashboard filters',()=>{
 const filters=[{column:'region',operator:'in',values:['West']}];
 assert.deepEqual(screenContext({...input,page:'builder',config:{...config,cross_filters:filters}}).filters,filters);
});
test('continuation progress retains jobs and proposals when the next request fails or is cancelled',()=>{
 const prior={message:'Analysis completed',model:'model',tools:[{name:'run_analysis'}],proposals:[{type:'chart'}],analysis_jobs:[{id:'completed'}]};
 const updated=mergeAgentProgress(prior,[{id:'next',phase:'model',summary:'Continuing'}]);
 assert.deepEqual(updated.analysis_jobs,prior.analysis_jobs);
 assert.deepEqual(updated.proposals,prior.proposals);
 assert.equal(updated.message,prior.message);
 assert.equal(updated.progress[0].id,'next');
});

test('report widgets retain each authorized source and explanatory notes',()=>{
 let n=0;
 const widgets=proposalWidgets({dataset_id:'first',title:'Report',charts:[config,config],chart_dataset_ids:['first','second'],analysis_widgets:[{dataset_id:'third',job_id:'run',title:'Statistics',view:'summary',config}],report_notes:['Verified source limitations']},()=>String(++n),true);
 assert.deepEqual(widgets.slice(0,3).map(w=>w.datasetId),['first','second','third']);
 assert.equal(widgets[3].kind,'markdown');
 assert.equal(widgets[3].content,'Verified source limitations');
 assert.equal(new Set(widgets.map(w=>w.id)).size,4);
});


test('history keeps all turns since the latest newly generated compact summary',async()=>{
 const {agentHistory}=await import(`data:text/javascript;base64,${Buffer.from(resolveI18n(js)).toString('base64')}`);
 const turns=[{role:'user',content:'old'},{role:'assistant',content:'checkpoint',reply:{task_summary:'summary',proposals:[]}},...Array.from({length:20},(_,i)=>({role:'user',content:`answer ${i}`})),{role:'assistant',content:'later',reply:{task_summary:'summary',proposals:[]}}];
 const history=agentHistory(turns,"summary");
 assert.equal(history.length,22);assert.match(history[0].content,/checkpoint/);
 assert.equal(history[1].content,'answer 0');
});

test('restored action context tolerates transport key order and absent optional IDs',()=>{
 const original=screenContext({...input,page:'builder'});
 const sorted=JSON.parse(JSON.stringify(original,(_key,item)=>item&&typeof item==='object'&&!Array.isArray(item)?Object.fromEntries(Object.keys(item).sort().map(key=>[key,item[key]])):item));
 const restored={...sorted,board_id:null,widget_id:null,board:null};
 assert.equal(sameActionContext(restored,original),true);
 assert.equal(sameActionContext(restored,{...original,dataset_id:'changed'}),false);
 assert.equal(sameActionContext(restored,{...original,chart:{...original.chart,title:'Changed while waiting'}}),false);
 assert.equal(sameActionContext(restored,{...original,page:'dashboard'}),false);
 const proposal={type:'update_chart',dataset_id:'data',chartBaseline:JSON.stringify(sorted.chart)};
 assert.doesNotThrow(()=>assertProposalCurrent(proposal,{board,page:'builder',datasetId:'data',config}));
 assert.throws(()=>assertProposalCurrent(proposal,{board,page:'builder',datasetId:'data',config:{...config,title:'Changed'}}));
});
test('restored board fingerprints ignore property order but preserve widget and content changes',()=>{
 const original=screenContext(input);
 const sorted=JSON.parse(JSON.stringify(original,(_key,item)=>item&&typeof item==='object'&&!Array.isArray(item)?Object.fromEntries(Object.keys(item).sort().map(key=>[key,item[key]])):item));
 assert.equal(sameActionContext(sorted,original),true);
 assert.notEqual(boardFingerprint(sorted.board),boardFingerprint({...original.board,widgets:[...original.board.widgets].reverse()}));
 assert.equal(sameActionContext(sorted,{...original,board:{...original.board,name:'Edited'}}),false);
});

test('task memories do not cross chart mapping or preparation recipe changes',async()=>{
 const {agentTaskMemory}=await import(`data:text/javascript;base64,${Buffer.from(resolveI18n(js)).toString('base64')}`);
 const context={page:'builder',dataset_id:'data',text:'',chart:config};
 const reply={task_summary:'Prior chart findings',task_references:{references:[]},analysis_jobs:[{id:'prior',dataset_id:'data'}]};
 assert.equal(agentTaskMemory([{context,reply}],context).task_summary,reply.task_summary);
 assert.equal(agentTaskMemory([{context,reply}],{...context,chart:{...config,y:'other'}}).task_summary,undefined);
 const preparation={...context,page:'modeler',preparation:{recipe:{nodes:[]},selected_node:'source'}};
 assert.equal(agentTaskMemory([{context:preparation,reply}],{...preparation,preparation:{...preparation.preparation,recipe:{nodes:[{id:'changed'}]}}}).task_summary,undefined);
});


test('selected analysis carries guided answers, current configuration and result summary together',()=>{
 const analysisGuidance={node_id:'single_proportion',answers:{goal:'diagnostics',reference_question:'proportion'}};
 const analysisConfig={method:'binomial_test',features:['category'],null_probability:.5};
 const analysis={method:'binomial_test',parameters:analysisConfig,source_rows:40,used_rows:38,tables:[{secret:'never serialize'}]};
 const actual=screenContext({...input,page:'statistics',analysisCategory:'testing',analysisGuidance,analysisConfig,analysis});
 assert.deepEqual(actual.analysis_guidance,analysisGuidance);
 assert.deepEqual(actual.analysis_config,analysisConfig);
 assert.deepEqual(JSON.parse(actual.text).analysis,{method:'binomial_test',parameters:analysisConfig,source_rows:40,used_rows:38});
 assert.ok(!actual.text.includes('never serialize'));
});

test('an analyst can refer to the exact open result without sending rows or inheriting a previous result',()=>{
 const analysis={method:'descriptive',parameters:{},dataset_id:'data',tables:[{rows:[{'private':'value must stay local'}]}],used_rows:2};
 const context=screenContext({...input,page:'statistics',analysis,analysisCategory:'descriptive',
   currentResult:{datasetId:'data',reference:{job_id:'manual',column_index:1}}});
 assert.deepEqual(context.visible_analysis,{job_id:'manual',column_index:1});
 assert.deepEqual(agentTaskMemory([],context).analysis_job_ids,['manual']);
 assert.ok(!JSON.stringify(context).includes('value must stay local'));
 const other={...context,visible_analysis:{job_id:'another'}};
 assert.equal(sameActionContext(context,other),false);
 assert.deepEqual(agentTaskMemory([{context,reply:{task_summary:'old',analysis_jobs:[]}}],other).task_summary,undefined);
 for(const [page,category,source] of [['builder',undefined,'data'],['statistics','guide','data'],['statistics','history','data'],['statistics','descriptive','another']]){
  const hidden=screenContext({...input,page,analysisCategory:category,analysis,currentResult:{datasetId:source,reference:{job_id:'manual'}}});
  assert.equal(hidden.visible_analysis,undefined);
  assert.equal(JSON.parse(hidden.text).analysis,undefined);
 }
 const clicked=screenContext({...input,board:{...board,widgets:[{id:'saved',datasetId:'other',kind:'analysis',config,runId:'board-run',diagnosticKey:'roc'}]},widgetId:'saved'});
 assert.deepEqual(clicked.visible_analysis,{job_id:'board-run',diagnostic_key:'roc'});
});


test('screen changes keep the original question when scoped task memory is unavailable',async()=>{
 const {agentHistory}=await import(`data:text/javascript;base64,${Buffer.from(resolveI18n(js)).toString('base64')}`);
 const longGoal='x'.repeat(6000)+' Show revenue by region';
 const turns=[{role:'user',content:longGoal},{role:'assistant',content:'Ready',reply:{task_summary:'Analysis on screen one',proposals:[]}}, {role:'user',content:'Now make a dashboard'}];
 assert.equal(agentHistory(turns)[0].content,longGoal);
 assert.equal(agentHistory(turns,'different checkpoint')[0].content,longGoal);
 assert.equal(agentHistory(turns,'Analysis on screen one').length,2);
});

test('subsequent turns receive saved dashboard IDs from the acknowledgment',async()=>{
 const {agentHistory}=await import(`data:text/javascript;base64,${Buffer.from(resolveI18n(js)).toString('base64')}`);
 const reply={proposals:[],applied_assets:[{kind:'dashboard',id:'agent-board-13',revision:2}]};
 const [turn]=agentHistory([{role:'assistant',content:'x'.repeat(8000),reply}]);
 assert.equal(turn.content.length,8000);
 assert.match(turn.content,/Saved dashboard receipts: .*agent-board-13.*revision":2/);
});

test('a model diagnostic remains the selected artifact when the agent adds it to a board',()=>{
 const [widget]=proposalWidgets({dataset_id:'data',charts:[],analysis_widgets:[{job_id:'run',diagnostic_key:'roc',title:'ROC',view:'plot',table_index:0,config}]},()=> 'diagnostic-widget',true);
 assert.equal(widget.runId,'run');
 assert.equal(widget.diagnosticKey,'roc');
});

test('reopening an authorized historical run restores its instruction and decisions exactly once',async()=>{
 const {agentHistory,restoredConversationInput}=await import(`data:text/javascript;base64,${Buffer.from(resolveI18n(js)).toString('base64')}`);
 const run={id:'r',request:{message:'Build a comparison',history:[{role:'user',content:'Show only verified revenue.'}],user_answers:[{question:'Which region?',answer:'West'}]}};
 const input=restoredConversationInput([],run);
 assert.deepEqual(input.map(t=>t.content),['Build a comparison','Which region?','West']);
 const reopened=[...input,{role:'assistant',content:'Report ready.',restored:true,reply:{run_id:'r',proposals:[],task_summary:'Old summary.'}}];
 const wire=agentHistory(reopened,'Old summary.');
 assert.deepEqual(wire.slice(0,4).map(t=>t.content),['Show only verified revenue.','Build a comparison','Which region?','West']);
 assert.deepEqual(restoredConversationInput(reopened,run),[]);
});

test('agent follows the selected chart display scope and a title-only update retains its analytical settings',()=>{
 const cross=[{column:'region',operator:'in',values:['South']}];
 const display={board_id:'board',widget_id:'chart',dataset_id:'other',cross_filters:cross,related_filters:[],relationship_revision:3};
 const input={page:'dashboard',dataset,config,board,widgetId:'chart',filters:[],analysis:null,chartDisplayScope:display};
 const context=screenContext(input);
 assert.deepEqual(context.chart_display_scope,display);
 assert.equal(screenContext({...input,chartDisplayScope:{...display,board_id:'stale'}}).chart_display_scope,undefined);
 assert.equal(sameActionContext(context,{...context,chart_display_scope:{...display,cross_filters:[]}}),false);
 const turns=[{context,reply:{task_summary:'Previous population',task_references:{datasets:['other']},analysis_jobs:[{id:'old-fit',dataset_id:'other'}]}}];
 assert.deepEqual(agentTaskMemory(turns,context).analysis_job_ids,['old-fit']);
 for(const scope of [undefined,{...display,relationship_revision:4},
  {...display,related_filters:[{dataset_id:'dimension',filters:cross}]},
  {...display,cross_filters:[]}]){
  assert.deepEqual(agentTaskMemory(turns,{...context,chart_display_scope:scope}),
    {task_references:undefined,task_summary:undefined,analysis_job_ids:[]});
 }
 const widgets=patchBoardWidgets(board,[{widget_id:'chart',title:'Regional sales'},{widget_id:'secret-note',text:'South had the highest total.'}]);
 assert.deepEqual(widgets[0].config,{...config,title:'Regional sales',auto_title:false});
 assert.equal(widgets[1].content,'South had the highest total.');
 assert.equal(board.widgets[0].config.title,'Revenue');
});

test('workspace chat follows navigation while another workspace, owner or chart starts a separate thread',async()=>{
 const {conversationKey}=await import(`data:text/javascript;base64,${Buffer.from(resolveI18n(js)).toString('base64')}`);
 const key=conversationKey('west','alice','one',null);
 assert.equal(conversationKey('west','alice','two',null),key);
 assert.notEqual(conversationKey('west','bob','one',null),key);
 assert.notEqual(conversationKey('east','alice','one',null),key);
 assert.notEqual(conversationKey('west','alice','one','chart'),conversationKey('west','alice','two','chart'));
 assert.notEqual(conversationKey('a:b','c','one',null),conversationKey('a','b:c','one',null));
});

test('prompt focus follows the selected dataset and retains a late column without rows',()=>{
 const focus={datasetId:'data',tab:'distribution',selection:'explicit',column:'column_1000',scope:{mode:'first',row_limit:50}};
 const scene=screenContext({...input,page:'data',selectedDatasetId:'data',explorationFocus:focus}).prompt_scene;
 assert.equal(scene.column,'column_1000');assert.equal(scene.selection,'explicit');assert.deepEqual(scene.exploration_scope,focus.scope);
 assert.equal(screenContext({...input,page:'data',selectedDatasetId:'other',dataset:null,explorationFocus:focus}).prompt_scene.waiting,true);
 assert.equal(screenContext({...input,page:'data',selectedDatasetId:'data',explorationFocus:{...focus,datasetId:'old'}}).prompt_scene.column,undefined);
});
test('chart receipt is used only for the currently displayed query and configuration',()=>{
 const scope={board_id:'board',widget_id:'chart',dataset_id:'other',cross_filters:[],related_filters:[],relationship_revision:3};
 const evidence={board_id:'board',widget_id:'chart',dataset_id:'other',scope:JSON.stringify(scope),config:JSON.stringify(config),state:'ready',receipt:'verified'};
 const args={...input,widgetId:'chart',chartDisplayScope:scope,chartPromptEvidence:evidence};
 assert.equal(screenContext(args).prompt_scene.chart_receipt,'verified');
 assert.equal(screenContext({...args,chartDisplayScope:{...scope,cross_filters:[{column:'x'}]}}).prompt_scene.chart_receipt,undefined);
 assert.equal(screenContext({...args,chartPromptEvidence:{...evidence,config:'stale'}}).prompt_scene.waiting,true);
});

test('upload recommendation is limited to its workspace, page, selected dataset, and version',()=>{
 const uploadFocus={workspace:'team',datasetId:'data',version:'v1',page:'management'};
 const loaded={...dataset,managed_source:{current_version_id:'v1'}};
 const args={...input,page:'management',workspace:'team',selectedDatasetId:'data',dataset:loaded,uploadFocus};
 assert.equal(screenContext(args).prompt_scene.stage,'dataset_exploration');
 assert.equal(screenContext({...args,dataset:null}).prompt_scene.waiting,true);
 for(const change of [{workspace:'other'},{selectedDatasetId:'other'},{page:'builder'},{dataset:{...loaded,managed_source:{current_version_id:'v2'}}}])assert.equal(screenContext({...args,...change}).prompt_scene,undefined);
 assert.equal(screenContext({...args,uploadFocus:undefined}).prompt_scene,undefined);
});
