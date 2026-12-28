// Keep the synchronous grant lifetime while draining the child's pipes asynchronously.
import {workerData} from 'node:worker_threads';
import {spawn} from 'node:child_process';
import {createInterface} from 'node:readline';
import {fileURLToPath} from 'node:url';

const {port, signal} = workerData;
const send = line => {
    port.postMessage(line);
    Atomics.add(signal, 0, 1);
    Atomics.notify(signal, 0);
};
const path = name => fileURLToPath(new URL('../../build/history/' + name, import.meta.url));
const child = spawn(path('bridge'), [path('report.wsbc')], {env:{}, stdio:['pipe','pipe','inherit']});
const lines = createInterface({input:child.stdout});
lines.on('line', send);
child.stdin.on('error', () => send(null));
child.on('error', () => send(null));
child.on('close', () => { send(null); port.close(); });
port.on('message', line => child.stdin.write(line + '\n'));
port.on('close', () => child.kill());
