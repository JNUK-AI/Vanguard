// Read one workflow's JSON input on stdin. The host handles grouping and presentation.
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {score} from '../../build/migration/scores.mjs';
import {compare} from '../../build/migration/benchmark-ratios.mjs';
import {cut,interpolate} from '../../build/migration/Rim.mjs';
import {totals} from '../../build/migration/conformance-totals.mjs';
import {accept} from '../../build/migration/decision.mjs';

function scores(records) {
    const groups = new Map();
    for (const row of records) {
        const key = JSON.stringify([row.task_id,row.target ?? 'ws']);
        if (!groups.has(key)) groups.set(key,[]);
        groups.get(key).push(row);
    }
    const attempts = [...groups.values()].map(group => group.sort((a,b) => a.attempt-b.attempt)
        .map(({outcome,compile_ok,public_ok,lexer_tokens}) => ({outcome,compile_ok,public_ok,lexer_tokens})));
    const m = score(attempts);
    const fraction = m.gated ? thousandths(m.silent/m.gated) : 'n/a';
    return ['| Metric | Value |','| --- | --- |',
        '| pass_at_1 | '+m.first+'/'+m.tasks+' |','| pass_at_k | '+m.last+'/'+m.tasks+' |',
        '| post_gate_swa | '+m.silent+'/'+m.gated+' ('+fraction+') |',
        '| repair_lexer_tokens_to_pass | '+m.repairs+' |',''].join('\n');
}

const fields = ['syscall_getticks','vdso_clock_gettime','syscall_gettid','ipc_posix_getuid',
    'ipc_vfs_stat','calib_alu_loop','ipc_parallel_4proc_getuid','ipc_parallel_4proc_vfs_stat'];
function ratios(samples) {
    const cycles = Object.fromEntries(fields.map(key => [key,Math.trunc(samples[key] ?? 0)]));
    const results = {};
    for (const [key,r] of Object.entries(compare(cycles))) {
        if (r.tag === 'Some') results[key] = Number(thousandths(r.value));
    }
    return results;
}

// Exact binary half ties at three decimal places use the even last digit.
function thousandths(n) {
    if (Number.isSafeInteger(n*16) && n*16%4 === 1) return (n-0.0005).toFixed(3);
    return n.toFixed(3);
}

function rim({id,points}) {
    const result = [points[0]];
    for (let i=1; i<points.length; ++i) {
        const [x,y] = points[i-1], [u,v] = points[i];
        const cuts = new Set([1]);
        for (const [a,b] of [[x,u],[y,v],[x-y,u-v]]) {
            if (![a,b].every(Number.isFinite) || Math.max(Math.abs(a),Math.abs(b))>1e6)
                throw new RangeError('outside grid');
            for (let k=Math.floor(Math.min(a,b))+1;k<Math.ceil(Math.max(a,b));++k) {
                const t = cut(a,b,k);
                if (t.tag === 'Some') cuts.add(t.value);
            }
        }
        for (const t of [...cuts].sort((a,b) => a-b)) {
            const p = interpolate({x,y},{x:u,y:v},t);
            result.push([p.x,p.y]);
        }
    }
    return {id,points:result};
}

export const commands = {
    scores,ratios,rims:features => features.map(rim),
    totals:suites => totals(Object.values(suites).map(({evaluated,passed,crashes,regressions}) =>
        ({evaluated,passed,crashes,regressions}))),
    decision:({exists,same_revision,passed}) => accept(exists === true,same_revision === true,passed === true)
};
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
    const name = process.argv[2];
    if (!Object.hasOwn(commands,name)) throw new Error('unknown report');
    const result = commands[name](JSON.parse(readFileSync(0,'utf8')));
    process.stdout.write(name === 'scores' ? result : JSON.stringify(result)+'\n');
}
