import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {mkdirSync,writeFileSync,readFileSync,existsSync,readdirSync} from 'node:fs';

const read = name => JSON.parse(readFileSync('data/assurance-history/v1/'+name+'.json','utf8'));
const expected = read('expected');
for (const [name,rows] of Object.entries(read('inputs'))) {
    const history = '/tmp/'+name;
    if (rows !== null) {
        mkdirSync(history);
        rows.forEach((text,i) => writeFileSync(history+'/'+i+'.json',text));
    }
    const grant = {source:'.',build:'',config:'',history};
    for (const json of [false,true]) {
        const args = ['scripts/history/run.mjs',...(json ? ['--json'] : []),'.','--history-dir',history];
        const result = spawnSync(process.execPath,args,{encoding:'utf8',timeout:10000,
            env:{WARSPITE_HISTORY_GRANT:JSON.stringify(grant),WARSPITE_HISTORY_BACKEND:process.env.WARSPITE_HISTORY_BACKEND}});
        const ref = expected[name];
        assert.equal(result.status,ref.process.exit,name);
        assert.equal(result.stderr,ref.process.stderr,name);
        if (json) assert.deepEqual(JSON.parse(result.stdout),ref.report,name);
        else assert.equal(result.stdout,ref.process.stdout,name);
    }
    assert.equal(existsSync(history),rows !== null);
    if (rows !== null) {
        assert.equal(readdirSync(history).length,rows.length);
        rows.forEach((text,i) => assert.equal(readFileSync(history+'/'+i+'.json','utf8'),text));
    }
}
console.log('Eight history cases matched, including diagnostics, JSON and read-only access.');
