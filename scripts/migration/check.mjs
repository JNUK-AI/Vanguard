import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {commands} from './run.mjs';
import {accept as previous} from '../../build/migration/decision.reference.mjs';

const load = name => JSON.parse(readFileSync('data/migration/v1/'+name+'.json','utf8'));
const input = load('inputs'), expected = load('expected');
for (const key of ['scores','ratios','decision'])
    assert.deepEqual(input[key].map(commands[key]),expected[key],key);
assert.deepEqual(commands.ratios({syscall_getticks:1,vdso_clock_gettime:16}), {vdso_vs_syscall_x:0.062});
assert.deepEqual(commands.totals(input.totals),expected.totals);
const features = commands.rims(input.rims);
assert.equal(features.length,expected.rims.length);
for (const [i,feature] of features.entries()) {
    const ref = expected.rims[i];
    assert.equal(feature.id,ref.id);
    assert.equal(feature.points.length,ref.points.length);
    for (const [j,point] of feature.points.entries()) {
        assert.equal(point.length,2);
        point.forEach((n,k) => assert.ok(Math.abs(n-ref.points[j][k])<=1e-9));
    }
}
function qualify(candidate) {
    const decisions = input.decision.map(({exists,same_revision,passed}) => candidate(exists,same_revision,passed));
    assert.deepEqual(decisions,expected.decision);
}
assert.equal(commands.decision({passed:true,same_revision:true}),false);
assert.throws(() => qualify((exists,current,passed) => !exists || (current && passed)),assert.AssertionError);
qualify(previous);
console.log('Matched scores, ratios, rims, totals and evidence. Rejected mutant and recovered prior decision.');
