// REQ-VG-031-04. The trusted caller supplies an independent WS-02 request.
import {fileURLToPath} from 'node:url';
import {readFileSync} from 'node:fs';
import {historyCodec, runHistory} from '../../build/history/history-host.mjs';
const {report} = await import(process.env.WARSPITE_HISTORY_BACKEND === 'js' ? '../../build/history/report.mjs' : './native.mjs');

const codec = historyCodec(fileURLToPath(new URL('../../build/history/history-json', import.meta.url)));
const integer = n => {
    const value = Number(n);
    if (!Number.isSafeInteger(value)) throw new RangeError('inexact JSON integer');
    return value;
};

// Project WS-001 options and signed integers into the external JSON schema.
function project(_, value) {
    if (typeof value === 'bigint') return integer(value);
    if (value?.tag === 'None') return null;
    if (value?.tag === 'Some') return value.value;
    return value;
}

const format = {
    decimal: String,
    trim: text => text.trim(),
    canonical(fields) {
        const ordered = [...fields].sort((a,b) => a.key < b.key ? -1 : Number(a.key > b.key));
        return JSON.stringify(ordered, (_, value) => typeof value === 'bigint' ? String(value) : value);
    },
    diagnostic(bytes, error) {
        const source = new TextDecoder('utf-8', {fatal:true, ignoreBOM:true}).decode(bytes);
        const before = [...source].slice(0, error.position).join('').split('\n');
        const column = [...before.at(-1)].length + 1;
        let reason = error.reason;
        if (error.reason === 'Unexpected end of JSON input' && /[0-9"\]}]$/.test(source.trimEnd()))
            reason = "Expecting ',' delimiter";
        if (error.reason === 'Unexpected character in JSON input' && [...source][error.position] === ',')
            reason = 'Illegal trailing comma before end of object';
        return reason + ': line ' + before.length + ' column ' + column + ' (char ' + error.position + ')';
    }
};

let grant;
try { grant = JSON.parse(process.env.WARSPITE_HISTORY_GRANT); } catch { /* fail closed */ }
let args = process.argv.slice(2);
try {
    new TextDecoder('utf-8', {fatal:true}).decode(readFileSync('/proc/self/cmdline'));
} catch {
    args = [];
}
const json = args[0] === '--json';
if (json) args.shift();
const entry = (argv, history) => {
    const outcome = report(argv, history, codec, format);
    if (json) {
        const summary = outcome.report.value ?? {observation_count:0, metrics:{}};
        process.stdout.write(JSON.stringify(summary, project) + '\n');
        if (!outcome.reply.status) return {status:0, line:''};
    }
    return outcome.reply;
};
process.exitCode = runHistory(entry, grant, args);
