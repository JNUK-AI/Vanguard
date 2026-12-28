// REQ-VG-036. No generic host RPC. Only declared operations have grants.
import {MessageChannel, Worker, receiveMessageOnPort} from 'node:worker_threads';

function encode(value, tag) {
    if (typeof value === 'string')
        return {t:'text',u16:Array.from({length:value.length}, (_,i) => value.charCodeAt(i))};
    if (typeof value === 'bigint') return {t:'i64',v:String(value)};
    if (typeof value === 'boolean') return {t:'bool',v:value};
    if (typeof value === 'number') return {t:tag === 'Decimal' ? 'f64' : 'int',v:value};
    if (value instanceof Uint8Array) return {t:'bytes',hex:Buffer.from(value).toString('hex')};
    if (Array.isArray(value)) return {t:'list',v:value.map(item => encode(item))};
    if (value.tag) return {t:'union',tag:value.tag,value:'value' in value ? encode(value.value,value.tag) : undefined};
    return {t:'record',fields:Object.entries(value).map(([key,v]) => [key,encode(v)])};
}

function decode(value) {
    switch (value.t) {
    case 'text': return value.u16.map(n => String.fromCharCode(n)).join('');
    case 'bytes': return new Uint8Array(Buffer.from(value.hex,'hex'));
    case 'i64': return BigInt(value.v);
    case 'int': case 'bool': case 'f64': return value.v;
    case 'record': return Object.fromEntries(value.fields.map(([key,v]) => [key,decode(v)]));
    case 'union': return 'value' in value ? {tag:value.tag,value:decode(value.value)} : {tag:value.tag};
    case 'list': return value.v.map(decode);
    default: throw new TypeError('invalid WSBC value');
    }
}

function next(port, signal, deadline) {
    for (;;) {
        const observed = Atomics.load(signal,0);
        const packet = receiveMessageOnPort(port);
        if (packet) {
            if (!packet.message) throw new Error('bridge closed');
            return JSON.parse(packet.message);
        }
        const remaining = deadline - performance.now();
        if (remaining <= 0) throw new RangeError('budget exhausted');
        Atomics.wait(signal,0,observed,remaining);
    }
}

export function report(argv, History, Codec, Format) {
    const grants = {History,Codec,Format};
    const {port1,port2} = new MessageChannel();
    const signal = new Int32Array(new SharedArrayBuffer(4));
    const worker = new Worker(new URL('./relay.mjs',import.meta.url),
        {workerData:{port:port2,signal},transferList:[port2]});
    const deadline = performance.now() + 30000;
    try {
        let response = argv;
        for (;;) {
            port1.postMessage(JSON.stringify(encode(response)));
            const request = next(port1,signal,deadline);
            if (request.done) return decode(request.done);
            if (request.error === 'budget_exhausted') throw new RangeError('budget exhausted');
            if (!Object.hasOwn(grants,request.cap) || !Object.hasOwn(grants[request.cap],request.op))
                throw new Error('unavailable operation');
            response = grants[request.cap][request.op](...request.args.map(decode));
        }
    } finally {
        port1.close();
        worker.unref();
    }
}
