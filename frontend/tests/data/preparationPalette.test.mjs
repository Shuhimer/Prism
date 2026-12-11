import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';

const source=await readFile(new URL('../../src/preparationPalette.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {readPreparationPaletteWidths,preparationPaletteBounds,preparationPaletteWidth,resizePreparationPalette}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);

test('only valid per-mode saved width preferences are restored',()=>{
  assert.deepEqual(readPreparationPaletteWidths('{"grid":248,"list":352,"icons":100}'),{grid:248,list:352});
  for(const saved of ['no json','null','{"grid":"200","list":-20}','{"grid":1e999}']) assert.deepEqual(readPreparationPaletteWidths(saved),{});
});

test('each rich mode keeps a usable canvas across narrow and large available widths',()=>{
  for(const mode of ['grid','list']) for(const available of [0,80,240,320,480,700,1200,2000]) {
    const {min,max}=preparationPaletteBounds(mode,available);
    assert.ok(min<=max);
    for(const preferred of [1,200,500,2000]) {
      const width=preparationPaletteWidth(mode,available,{[mode]:preferred});
      assert.ok(width>=Math.floor(min)&&width<=Math.ceil(max));
      if(available>=240) assert.ok(available-width-8>=Math.min(320,Math.max(120,available*.45))-1);
    }
  }
});

test('temporary space constraints do not replace mode-specific width preferences',()=>{
  const widths={grid:260,list:410};
  assert.equal(preparationPaletteWidth('grid',1200,widths),260);
  assert.equal(preparationPaletteWidth('list',1200,widths),410);
  assert.ok(preparationPaletteWidth('list',320,widths)<410);
  assert.equal(preparationPaletteWidth('list',1200,widths),410);
  assert.deepEqual(widths,{grid:260,list:410});
  assert.equal(preparationPaletteWidth('icons',1200,widths),64);
});

test('keyboard resizing supports steps, larger shift steps, and range endpoints',()=>{
  assert.equal(resizePreparationPalette('grid',1200,200,'ArrowLeft'),192);
  assert.equal(resizePreparationPalette('grid',1200,200,'ArrowRight',true),232);
  const {min,max}=preparationPaletteBounds('list',480);
  assert.equal(resizePreparationPalette('list',480,200,'Home'),min);
  assert.equal(resizePreparationPalette('list',480,200,'End'),max);
  assert.equal(resizePreparationPalette('list',480,max,'ArrowRight'),max);
  assert.equal(resizePreparationPalette('list',480,min,'ArrowLeft'),min);
});

 test('physical arrow keys follow the splitter edge in right-to-left layouts',()=>{
  assert.equal(resizePreparationPalette('grid',1200,200,'ArrowLeft',false,true),208);
  assert.equal(resizePreparationPalette('grid',1200,200,'ArrowRight',true,true),168);
  const {min,max}=preparationPaletteBounds('grid',1200);
  assert.equal(resizePreparationPalette('grid',1200,200,'Home',false,true),min);
  assert.equal(resizePreparationPalette('grid',1200,200,'End',false,true),max);
});
