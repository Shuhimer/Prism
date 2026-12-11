import assert from 'node:assert/strict';
import test from 'node:test';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';

const source=await readFile(new URL('../../src/features/ai/insightScope.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {sameInsightScope}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
const current={columns:['amount'],prompt:'Explain',filters:[{column:'region',operator:'in',values:['east']}],related_filters:[{dataset_id:'region-dim',filters:[{column:'active',operator:'range',lower:1}]}],relationship_revision:7};

test('fresh saved insight matches semantically equivalent filter defaults and ordering',()=>{
 assert.equal(sameInsightScope(current,['amount'],'Explain',[{column:'region',operator:'in',values:['east'],lower:null,upper:null,upper_inclusive:true}],[{dataset_id:'region-dim',filters:[{column:'active',operator:'range',lower:1,upper:null,upper_inclusive:true}]}],7),true);
});

test('direct, related, and relationship revision changes mark the saved insight stale',()=>{
 assert.equal(sameInsightScope(current,['amount'],'Explain',[{column:'region',operator:'in',values:['west']}],current.related_filters,7),false);
 assert.equal(sameInsightScope(current,['amount'],'Explain',current.filters,[{dataset_id:'region-dim',filters:[{column:'active',operator:'range',lower:2}]}],7),false);
 assert.equal(sameInsightScope(current,['amount'],'Explain',current.filters,current.related_filters,8),false);
});
