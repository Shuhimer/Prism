import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from '@typescript/typescript6';

const source = await readFile(new URL('../../src/canvasLayout.ts', import.meta.url), 'utf8');
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { alignRect, swapRectPositions, snapRect, widgetRect, canvasBounds, fitCanvas, fitCanvasWidth, fitCanvasViewport, nextPlacement, planShelfGrid, placementUnchanged } = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);

test('legacy widgets have distinct canvas positions', () => {
  const first = widgetRect({ wide: true }, 0);
  const second = widgetRect({ wide: false }, 1);
  assert.ok(second.y >= first.y + first.h);
});

test('moving snaps nearby edges and gaps while distant items stay free', () => {
  const other = { x: 100, y: 100, w: 300, h: 200, z: 1 };
  const close = snapRect({ x: 408, y: 104, w: 180, h: 100, z: 2 }, [other], 'move');
  assert.equal(close.x, 400);
  assert.equal(close.y, 100);
  assert.equal(snapRect({ x: 800, y: 600, w: 180, h: 100, z: 2 }, [other], 'move').x, 800);
});

test('resizing snaps right and bottom edges to nearby object sizes', () => {
  const other = { x: 400, y: 300, w: 300, h: 200, z: 1 };
  const actual = snapRect({ x: 100, y: 100, w: 592, h: 393, z: 2 }, [other], 'resize');
  assert.equal(actual.w, 600);
  assert.equal(actual.h, 400);
});

test('alignment controls match each selected edge and dimension to a reference widget',()=>{
  const selected={x:20,y:40,w:180,h:100,z:3},reference={x:300,y:200,w:420,h:260,z:1};
  assert.deepEqual(alignRect(selected,reference,'left'),{...selected,x:300});
  assert.deepEqual(alignRect(selected,reference,'right'),{...selected,x:540});
  assert.deepEqual(alignRect(selected,reference,'top'),{...selected,y:200});
  assert.deepEqual(alignRect(selected,reference,'bottom'),{...selected,y:360});
  assert.deepEqual(alignRect(selected,reference,'width'),{...selected,w:420});
  assert.deepEqual(alignRect(selected,reference,'height'),{...selected,h:260});
  assert.equal(alignRect(selected,{...reference,x:1000100},'left').x,1000000);
});

test('swapping positions preserves each widget dimensions and layer',()=>{
  const first={x:12,y:34,w:180,h:100,z:2},second={x:500,y:-80,w:420,h:260,z:9};
  const [a,b]=swapRectPositions(first,second);
  assert.deepEqual(a,{x:500,y:-80,w:180,h:100,z:2});
  assert.deepEqual(b,{x:12,y:34,w:420,h:260,z:9});
});


test('report bounds fit distant positive coordinates without including the origin', () => {
  const bounds = canvasBounds([{ placed: true, layout: { x: 100000, y: 90000, w: 640, h: 410, z: 1 } }]);
  assert.deepEqual(bounds, { x: 99976, y: 89976, w: 688, h: 458 });
  assert.equal(fitCanvas(bounds, 1200, 800).zoom, 1);
});

test('fit contains all negative and positive objects and excludes unplaced objects', () => {
  const widgets = [
    { layout: { x: -900, y: -400, w: 640, h: 410, z: 1 } },
    { layout: { x: 350, y: 200, w: 700, h: 500, z: 2 } },
    { placed: false, layout: { x: 1e8, y: 1e8, w: 800, h: 500, z: 3 } },
  ];
  const bounds = canvasBounds(widgets);
  assert.deepEqual(bounds, { x: -924, y: -424, w: 1998, h: 1148 });
  const view = fitCanvas(bounds, 900, 600);
  for (const [index, widget] of widgets.slice(0, 2).entries()) {
    const rect = widgetRect(widget, index);
    assert.ok(rect.x * view.zoom + view.pan.x >= 0);
    assert.ok(rect.y * view.zoom + view.pan.y >= 0);
    assert.ok((rect.x + rect.w) * view.zoom + view.pan.x <= 900);
    assert.ok((rect.y + rect.h) * view.zoom + view.pan.y <= 600);
  }
});

test('empty board and tiny viewports produce finite fit values', () => {
  const bounds = canvasBounds([]);
  const view = fitCanvas(bounds, 0, 0);
  assert.ok(view.zoom > 0 && Number.isFinite(view.pan.x) && Number.isFinite(view.pan.y));
});


test('automatic placement stays below negative coordinates and ignores shelf and background', () => {
  assert.deepEqual(nextPlacement([]), { x: 24, y: 24 });
  assert.deepEqual(nextPlacement([
    { layout: { x: -300, y: -400, w: 640, h: 200, z: 1 } },
    { layout: { x: 40, y: 20, w: 640, h: 300, z: 2 } },
    { placed: false, layout: { x: -9999, y: 9999, w: 640, h: 400, z: 3 } },
    { kind: 'background', layout: { x: -9999, y: 9999, w: 640, h: 400, z: -1 } },
  ]), { x: -300, y: 336 });
});

// Width fit must not depend on a tall report's height or center it horizontally.
test('report width fit fills the viewport and preserves negative coordinates',()=>{
 const short=fitCanvasWidth({x:-100,y:-40,w:1500,h:800},1200);
 const tall=fitCanvasWidth({x:-100,y:-40,w:1500,h:8000},1200);
 assert.deepEqual(short,tall);assert.equal(tall.zoom,.8);assert.equal(tall.pan.x,80);assert.equal(tall.pan.y,32);
 assert.equal(fitCanvasWidth({x:0,y:0,w:400,h:300},1200).zoom,3);
});

test('fit all contains all four report rows within the measured editor viewport',()=>{
 const widgets=Array.from({length:12},(_,index)=>({layout:{x:index%3*380,y:Math.floor(index/3)*300,w:360,h:280,z:index}}));
 const bounds=canvasBounds(widgets);
 const viewport={clientWidth:1132,clientHeight:735};
 const estimated=fitCanvas(bounds,viewport.clientWidth,1050-235);
 assert.ok((900+280)*estimated.zoom+estimated.pan.y>viewport.clientHeight,'window height estimate reproduces the clipped bottom row');
 for(const measured of [viewport,{clientWidth:900,clientHeight:470}]){
  const view=fitCanvasViewport(bounds,measured,'all');
  for(const widget of widgets){
   const {x,y,w,h}=widget.layout;
   assert.ok(x*view.zoom+view.pan.x>=0);
   assert.ok(y*view.zoom+view.pan.y>=0);
   assert.ok((x+w)*view.zoom+view.pan.x<=measured.clientWidth);
   assert.ok((y+h)*view.zoom+view.pan.y<=measured.clientHeight);
  }
 }
 assert.deepEqual(fitCanvasViewport(bounds,viewport,'width'),fitCanvasViewport(bounds,{...viewport,clientHeight:470},'width'));
});

test('reading order is a non-mutating projection with decorations and shelf excluded', async()=>{
  const {readingOrder}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
  const widgets=[
    {id:'right',layout:{x:600,y:0,w:300,h:300,z:2}},
    {id:'lower',layout:{x:0,y:400,w:300,h:300,z:3}},
    {id:'left',layout:{x:0,y:0,w:300,h:300,z:1}},
    {id:'hidden',placed:false,layout:{x:0,y:-900,w:300,h:300,z:4}},
    {id:'background',kind:'background',layout:{x:0,y:-1000,w:300,h:300,z:0}},
  ];
  const before=JSON.stringify(widgets);
  assert.deepEqual(readingOrder(widgets).map(widget=>widget.id),['left','right','lower']);
  assert.equal(JSON.stringify(widgets),before);
  assert.deepEqual(readingOrder([{id:'legacy1'},{id:'legacy2'}]).map(widget=>widget.id),['legacy1','legacy2']);
});

test('pointer, drop and keyboard rectangles stay within the persistence limits',async()=>{
 const {boundedRect}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
 assert.deepEqual(boundedRect({x:1000010,y:-1000020,w:20010,h:30000,z:10001}),{x:1000000,y:-1000000,w:20000,h:20000,z:10000});
 const value={x:-2.5,y:4,w:400,h:200,z:-1};assert.deepEqual(boundedRect(value),value);
 assert.deepEqual(boundedRect({x:NaN,y:Infinity,w:-2,h:0,z:NaN}),{x:0,y:0,w:180,h:100,z:0});
});
test('layer changes preserve order and stay bounded at the maximum stored z',async()=>{
 const {changeLayer}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
 const widgets=[{id:'a',layout:{x:0,y:0,w:300,h:200,z:9999}},{id:'b',layout:{x:0,y:0,w:300,h:200,z:10000}},{id:'shelf',placed:false}];
 const before=JSON.stringify(widgets);let moved=changeLayer(widgets,'a',1);
 assert.ok(moved[0].layout.z>moved[1].layout.z);assert.equal(moved[0].layout.x,0);
 for(let i=0;i<100;i++)moved=changeLayer(moved,'a',i%2?1:-1);
 assert.ok(moved.every(widget=>!widget.layout||Math.abs(widget.layout.z)<=10000));
 assert.equal(JSON.stringify(widgets),before);assert.deepEqual(moved[2],widgets[2]);
});

test('auto-place lays out filtered drafts in creation order, under existing content', () => {
  const board = [
    {id:'background',kind:'background',layout:{x:-50,y:0,w:1300,h:900,z:-1}},
    {id:'manual',layout:{x:-20,y:16,w:500,h:180,z:5}},
    {id:'chart',placed:false},
    {id:'measure',kind:'analysis',placed:false,layout:{x:0,y:0,w:520,h:300,z:1}},
    {id:'table',kind:'table',placed:false},
    {id:'outside-filter',placed:false},
    {id:'empty-background',kind:'background',placed:false},
  ];
  const before = JSON.stringify(board);
  const changes = planShelfGrid(board, new Set(['table','chart','chart','measure','manual','empty-background']));
  assert.deepEqual(changes.map(change => change.id), ['chart','measure','table']);
  const [first, second, table] = changes.map(change => change.after);
  assert.deepEqual(first, {x:-20,y:212,w:640,h:410,z:6});
  assert.deepEqual(second, {x:636,y:212,w:520,h:300,z:7});
  assert.deepEqual(table, {x:-20,y:638,w:1296,h:430,z:8});
  assert.deepEqual(changes[1].before, board[3].layout);
  assert.equal(JSON.stringify(board), before);
  const placed = board.map(widget => {
    const placement = changes.find(change => change.id === widget.id);
    return placement ? {...widget,placed:true,layout:placement.after} : widget;
  });
  assert.equal(placementUnchanged(placed,changes),true);
  assert.equal(placementUnchanged(placed.map(widget => widget.id === 'measure'
    ? {...widget,layout:{...widget.layout,x:300}} : widget),changes),false);
  assert.equal(placementUnchanged(placed.filter(widget => widget.id !== 'table'),changes),false);
});

test('bulk placement respects the save bounds at the far corner and does not clip old layouts', () => {
  const wall={id:'a',layout:{x:1000000,y:1000000,z:10000,w:600,h:400}};
  const drafts=[{id:'b',placed:false},{id:'c',placed:false}];
  const ids=new Set(['b','c']);
  const changes=planShelfGrid([wall,...drafts],ids);
  assert.equal(changes.length,2);
  assert.ok(changes.every(({after}) => after.x<=1000000 && after.y+after.h < wall.layout.y && after.z<=10000));
  const bottom={id:'bottom',layout:{x:0,y:-1000000,w:1000,h:400,z:2}};
  const between=planShelfGrid([wall,bottom,...drafts],ids);
  assert.equal(between.length,2);
  assert.ok(between.every(({after}) => after.y>bottom.layout.y+bottom.layout.h && after.y+after.h<wall.layout.y));
  assert.deepEqual(planShelfGrid(drafts,new Set(['b'])),[]);
});
