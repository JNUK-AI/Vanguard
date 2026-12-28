import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {createScene} from '../vanguard/workbench_assets/explorer.mjs';

const bytes = readFileSync('vanguard/workbench_assets/scene.wasm');
const fixture = name => JSON.parse(readFileSync('data/workbench/v1/'+name+'.json'));
const graph = fixture('centurion');
const scene = await createScene(graph,bytes);
const reference = fixture('reference');
assert.equal(scene.nodes.size,1245);
for(const {id} of graph.nodes) assert.equal(scene.search(id)[0],id);
const leaf='REQ-CPP23-15-01-L01', parent='REQ-CPP23-15-01';
const header='include/compiler/lex/Preprocessor.hpp';
const test='tests/unit/test_preprocessor.cpp';
for(const id of [parent,leaf,header,leaf,test,leaf,parent]){
  scene.focus(id);
  const expected=reference.edges.filter(([a,,b])=>a===id||b===id);
  assert.deepEqual(scene.links(id).map(({source,kind,target})=>[source,kind,target]),expected);
}
assert.ok(!scene.impact(parent).includes(header));
assert.ok(!scene.impact(parent).includes(leaf));
assert.equal(scene.api.activeId(1),scene.nodes.get(parent).index);
assert.equal(scene.api.activeId(4),scene.nodes.get(parent).index);
const cycle=await createScene(fixture('cycle'),bytes);
assert.deepEqual(cycle.impact('a'),['c']);
const isolated=await createScene(fixture('isolated'),bytes);
isolated.focus('c');
assert.deepEqual(isolated.links('c'),[]);
const dangling=await createScene(fixture('dangling'),bytes);
assert.deepEqual(dangling.unresolved,['x']);
console.log('PASS all 1245 identifiers and bidirectional preprocessing trace');
