import assert from 'node:assert/strict';
import test from 'node:test';
import {readFile} from 'node:fs/promises';
import ts from 'typescript';

const source=await readFile(new URL('../../src/features/dashboards/chartFilters.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {dashboardChartQuery,interactiveChartFilters}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));

const east={column:'region',operator:'in',values:['East']};
const product={column:'product',operator:'in',values:['A']};
const stored={kind:'bar',x:'product',y:'sales',aggregation:'sum',cross_filters:[east]};
test('owner chart retains the saved population before, during, and after interaction',()=>{
 const noSelection=interactiveChartFilters([],[],8);
 const selection=interactiveChartFilters([product],[],8);
 for(const [scope,expected] of [[noSelection,[east]],[selection,[east,product]],[noSelection,[east]]]){
   const {query,issue}=dashboardChartQuery(stored,scope);
   assert.deepEqual(query.cross_filters,expected);
   assert.equal(issue,undefined);
 }
 assert.deepEqual(selection.cross_filters,[product],'the guest request and chat scope carry only interactive conditions');
 assert.deepEqual(stored.cross_filters,[east],'placing the chart never modifies the saved configuration');
});

test('saved relationship filters retain their revision; mixed graph revisions and combined limits fail',()=>{
 const saved={dataset_id:'territories',filters:[east]},active={dataset_id:'products',filters:[product]};
 const config={...stored,metric:{id:'count',version:2},related_filters:[saved],relationship_revision:5};
 const alone=dashboardChartQuery(config,interactiveChartFilters([],[],6));
 assert.deepEqual(alone.query.related_filters,[saved]);
 assert.equal(alone.query.relationship_revision,5,'the server revalidates a saved filter against its recorded graph');
 const combined=dashboardChartQuery(config,interactiveChartFilters([],[active],5));
 assert.equal(combined.issue,undefined);
 assert.deepEqual(combined.query.related_filters,[saved,active]);
 assert.deepEqual(combined.query.metric,config.metric,'pinned metric stays bound separately');
 assert.ok(dashboardChartQuery(config,interactiveChartFilters([],[active],6)).issue);
 assert.ok(dashboardChartQuery(config,interactiveChartFilters([],[active])).issue);
 assert.ok(dashboardChartQuery({...stored,cross_filters:Array(100).fill(east)},interactiveChartFilters([product],[])).issue);
 assert.ok(dashboardChartQuery({...config,related_filters:Array(20).fill(saved)},interactiveChartFilters([],[active],5)).issue);
});
