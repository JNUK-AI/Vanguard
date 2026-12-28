// Warspite 0.5
function $int(x) {
  if (typeof x !== "number") throw new TypeError("expected int");
  if (!Number.isInteger(x) || x < -2147483648 || x > 2147483647)
    throw new RangeError("int out of range");
  return x === 0 ? 0 : x;
}
function $i64(x) {
  if (typeof x !== "bigint") throw new TypeError("expected i64");
  if (x < -9223372036854775808n || x > 9223372036854775807n)
    throw new RangeError("i64 out of range");
  return x;
}
function $f64(x) {
  if (typeof x !== "number") throw new TypeError("expected f64");
  if (!Number.isFinite(x)) throw new RangeError("f64 out of range");
  return Object.is(x, -0) ? 0 : x;
}
function $Idiv(a, b) {
  if (b === 0 || (a === -2147483648 && b === -1)) throw new RangeError("int division");
  return $int(Math.trunc(a / b));
}
function $Irem(a, b) {
  if (b === 0 || (a === -2147483648 && b === -1)) throw new RangeError("int remainder");
  return $int(a % b);
}
function $I64div(a, b) {
  if (b === 0n || (a === -9223372036854775808n && b === -1n)) throw new RangeError("i64 division");
  return $i64(a / b);
}
function $I64rem(a, b) {
  if (b === 0n || (a === -9223372036854775808n && b === -1n)) throw new RangeError("i64 remainder");
  return $i64(a % b);
}
function $Near(a, b, tol) {
  if (tol < 0) throw new RangeError("negative tolerance");
  if (a === b) return true;
  const hi = a > b ? a : b, negLo = -(a > b ? b : a);
  const x = Math.abs(hi) >= Math.abs(negLo) ? hi : negLo;
  const y = Math.abs(hi) >= Math.abs(negLo) ? negLo : hi;
  const s = x + y;
  if (!Number.isFinite(s)) return false;
  const e = y - (s - x);
  return s < tol || (s === tol && e <= 0);
}
function $Rne(x) {
  const ax = Math.abs(x);
  if (ax >= 4503599627370496) return x === 0 ? 0 : x;
  const t = Math.trunc(ax), d = ax - t;
  const u = d < 0.5 ? t : (d > 0.5 ? t + 1 : (t % 2 === 0 ? t : t + 1));
  return u === 0 ? 0 : (x < 0 ? -u : u);
}
function $F2i(r) { return $int(r); }
function $F2i64(r) {
  if (!Number.isFinite(r) || r < -9223372036854775808.0 || r >= 9223372036854775808.0)
    throw new RangeError("i64 out of range");
  return BigInt(r === 0 ? 0 : r);
}
function $I64ToInt(x) {
  if (x < -2147483648n || x > 2147483647n) throw new RangeError("int out of range");
  return $int(Number(x));
}
function $Charge(b) {
  if (b.left === 0) throw new RangeError("budget exhausted");
  b.left -= 1;
}
function $ChargeN(b, n) {
  if (n > b.left) throw new RangeError("budget exhausted");
  b.left -= n;
}
let $Active = false, $Reentered = false;
const $TAProto = Object.getPrototypeOf(Uint8Array.prototype);
const $TABuf = Object.getOwnPropertyDescriptor($TAProto, "buffer").get;
const $TALen = Object.getOwnPropertyDescriptor($TAProto, "length").get;
const $TAKeys = $TAProto.keys;
const $TASet = $TAProto.set;
const $MapEntries = Map.prototype.entries;
function $Plain(x) {
  if (typeof x !== "object" || x === null || Array.isArray(x)) return false;
  const p = Object.getPrototypeOf(x);
  return p === Object.prototype || p === null;
}
function $Prop(x, k) {
  const d = Object.getOwnPropertyDescriptor(x, k);
  if (!d || !Object.hasOwn(d, "value") || !d.enumerable)
    throw new TypeError("expected own enumerable data property");
  return d.value;
}
function $CheckCap(b, x, capName) {
  const ops = $Caps[capName];
  if (!ops) throw new TypeError("unknown capability " + capName);
  if (!$Plain(x) || Reflect.ownKeys(x).length !== ops.length)
    throw new TypeError("expected " + capName);
  const out = Object.create(null);
  for (const k of ops) {
    $Charge(b);
    const d = Object.getOwnPropertyDescriptor(x, k);
    if (!d || !Object.hasOwn(d, "value") || !d.enumerable || typeof d.value !== "function")
      throw new TypeError("expected capability operation " + k);
    Object.defineProperty(out, k, {
      value: d.value, enumerable: true, configurable: true, writable: true
    });
  }
  return Object.freeze(out);
}
function $SplitPair(inner) {
  let depth = 0;
  for (let i = 0; i < inner.length; i++) {
    const ch = inner[i];
    if (ch === "<" || ch === "[") depth++;
    else if (ch === ">" || ch === "]") depth--;
    else if (ch === "," && depth === 0)
      return [inner.slice(0, i).trim(), inner.slice(i + 1).trim()];
  }
  throw new TypeError("invalid binary type");
}
function $CheckBytes(b, x) {
  if (typeof x !== "object" || x === null || Object.getPrototypeOf(x) !== Uint8Array.prototype)
    throw new TypeError("expected Uint8Array");
  $TAKeys.call(x);
  const buf = $TABuf.call(x);
  if (Object.getPrototypeOf(buf) !== ArrayBuffer.prototype)
    throw new TypeError("expected ArrayBuffer");
  const n = $TALen.call(x);
  $ChargeN(b, n);
  if (Reflect.ownKeys(x).length !== n)
    throw new TypeError("unexpected keys");
  const out = new Uint8Array(n);
  if (n > 0) $TASet.call(out, x);
  return out;
}
function $CheckMap(b, x, keyType, valType) {
  if (typeof x !== "object" || x === null || Object.getPrototypeOf(x) !== Map.prototype)
    throw new TypeError("expected Map");
  const it = $MapEntries.call(x);
  if (Reflect.ownKeys(x).length !== 0)
    throw new TypeError("unexpected keys");
  const pairs = [];
  for (const [rk, rv] of it) {
    $Charge(b);
    pairs.push([$Check(b, rk, keyType), $Check(b, rv, valType)]);
  }
  pairs.sort((p, q) => $CmpKeyRaw(p[0], q[0], keyType));
  for (let i = 1; i < pairs.length; i++) {
    if ($CmpKeyRaw(pairs[i - 1][0], pairs[i][0], keyType) === 0)
      throw new TypeError("duplicate map key");
  }
  for (let i = 0; i < pairs.length; i++) Object.freeze(pairs[i]);
  return Object.freeze(pairs);
}
function $CheckUnion(b, x, variants) {
  if (!$Plain(x)) throw new TypeError("expected union");
  $Charge(b);
  const tag = $Prop(x, "tag");
  if (typeof tag !== "string" || !Object.hasOwn(variants, tag))
    throw new TypeError("invalid tag");
  const pt = variants[tag];
  if (Reflect.ownKeys(x).length !== (pt === null ? 1 : 2))
    throw new TypeError("unexpected keys");
  if (pt === null) return Object.freeze({ tag });
  const val = $Prop(x, "value");
  return Object.freeze({ tag, value: $Check(b, val, pt) });
}
function $Check(b, x, type) {
  if (type[0] === "[") {
    if (!Array.isArray(x)) throw new TypeError("expected " + type);
    const copy = [], n = x.length;
    if (Reflect.ownKeys(x).length !== n + 1) throw new TypeError("unexpected keys");
    for (let i = 0; i < n; i++) {
      $Charge(b);
      const d = Object.getOwnPropertyDescriptor(x, i);
      if (!d || !Object.hasOwn(d, "value")) throw new TypeError("expected data element");
      if (!d.enumerable) throw new TypeError("expected enumerable element");
      copy.push($Check(b, d.value, type.slice(1,-1)));
    }
    return Object.freeze(copy);
  }
  if (type === "int") return $int(x);
  if (type === "i64") return $i64(x);
  if (type === "f64") return $f64(x);
  if (type === "text") return $text(x);
  if (type === "bytes") return $CheckBytes(b, x);
  if (type === "bool") {
    if (typeof x !== "boolean") throw new TypeError("expected bool");
    return x;
  }
  if (type.startsWith("Option<"))
    return $CheckUnion(b, x, { None: null, Some: type.slice(7, -1) });
  if (type.startsWith("Result<")) {
    const [okT, errT] = $SplitPair(type.slice(7, -1));
    return $CheckUnion(b, x, { Ok: okT, Err: errT });
  }
  if (type.startsWith("Map<")) {
    const [kt, vt] = $SplitPair(type.slice(4, -1));
    return $CheckMap(b, x, kt, vt);
  }
  const spec = $Types[type];
  if (!spec) throw new TypeError("unknown type " + type);
  if (spec.kind === "record") {
    if (!$Plain(x) || Reflect.ownKeys(x).length !== spec.fields.length)
      throw new TypeError("expected " + type);
    const out = {};
    for (const [k, ft] of spec.fields) {
      $Charge(b);
      const v = $Prop(x, k);
      Object.defineProperty(out, k, {
        value: $Check(b, v, ft), enumerable: true, configurable: true, writable: true
      });
    }
    return Object.freeze(out);
  }
  return $CheckUnion(b, x, spec.variants);
}
function $NeedsOut(type) {
  if (type === "bytes" || type.startsWith("Map<")) return true;
  if (type[0] === "[") return $NeedsOut(type.slice(1, -1));
  if (type.startsWith("Option<")) return $NeedsOut(type.slice(7, -1));
  if (type.startsWith("Result<")) {
    const [okT, errT] = $SplitPair(type.slice(7, -1));
    return $NeedsOut(okT) || $NeedsOut(errT);
  }
  const spec = $Types[type];
  return spec ? spec.clone : false;
}
function $Out(b, rootVal, rootType) {
  const stack = [];
  let val = rootVal, t = rootType, done = false;
  for (;;) {
    if (!done) {
      if (!$NeedsOut(t)) { done = true; continue; }
      if (t === "bytes") {
        const n = val.length;
        if (n > 0) $ChargeN(b, n);
        const copy = new Uint8Array(n);
        if (n > 0) copy.set(val, 0);
        val = copy;
        done = true;
        continue;
      }
      if (t[0] === "[") {
        stack.push({ kind: "list", src: val, dst: [], elem: t.slice(1, -1), i: 0 });
        done = true;
        val = null;
      } else if (t.startsWith("Map<")) {
        const [kt, vt] = $SplitPair(t.slice(4, -1));
        stack.push({ kind: "map", src: val, dst: new Map(), kt, vt, i: 0, pendingKey: null });
        done = true;
        val = null;
      } else if (t.startsWith("Option<")) {
        $Charge(b);
        if (val.tag === "None") { val = Object.freeze({ tag: "None" }); done = true; continue; }
        stack.push({ kind: "union", tag: "Some" });
        val = val.value;
        t = t.slice(7, -1);
        continue;
      } else if (t.startsWith("Result<")) {
        $Charge(b);
        const [okT, errT] = $SplitPair(t.slice(7, -1));
        const tag = val.tag;
        stack.push({ kind: "union", tag });
        val = val.value;
        t = tag === "Ok" ? okT : errT;
        continue;
      } else {
        const spec = $Types[t];
        if (spec.kind === "record") {
          stack.push({ kind: "record", src: val, dst: {}, fields: spec.fields, i: 0 });
          done = true;
          val = null;
        } else {
          $Charge(b);
          const tag = val.tag;
          const pt = spec.variants[tag];
          if (pt === null) { val = Object.freeze({ tag }); done = true; continue; }
          stack.push({ kind: "union", tag });
          val = val.value;
          t = pt;
          continue;
        }
      }
    }
    if (stack.length === 0) return val;
    const f = stack[stack.length - 1];
    if (f.kind === "union") {
      val = Object.freeze({ tag: f.tag, value: val });
      stack.pop();
      done = true;
      continue;
    }
    if (f.kind === "list") {
      if (f.i > 0 && val !== null) f.dst.push(val);
      if (f.i === f.src.length) {
        val = Object.freeze(f.dst);
        stack.pop();
        done = true;
        continue;
      }
      $Charge(b);
      val = f.src[f.i++];
      t = f.elem;
      done = false;
      continue;
    }
    if (f.kind === "map") {
      if (f.pendingKey !== null) {
        f.dst.set(f.pendingKey, val);
        f.pendingKey = null;
      }
      if (f.i === f.src.length) {
        val = f.dst;
        stack.pop();
        done = true;
        continue;
      }
      $Charge(b);
      const pair = f.src[f.i++];
      const rk = pair[0];
      if (f.kt === "bytes") {
        if (rk.length > 0) $ChargeN(b, rk.length);
        const kc = new Uint8Array(rk.length);
        if (rk.length > 0) kc.set(rk, 0);
        f.pendingKey = kc;
      } else {
        f.pendingKey = rk;
      }
      val = pair[1];
      t = f.vt;
      done = false;
      continue;
    }
    if (f.i > 0 && val !== null) {
      const prevName = f.fields[f.i - 1][0];
      Object.defineProperty(f.dst, prevName, {
        value: val, enumerable: true, configurable: true, writable: true
      });
    }
    if (f.i === f.fields.length) {
      val = Object.freeze(f.dst);
      stack.pop();
      done = true;
      continue;
    }
    $Charge(b);
    const [fn, ft] = f.fields[f.i++];
    val = f.src[fn];
    t = ft;
    done = false;
  }
}
function $CallCap(b, cap, op, args, argTypes, returnType) {
  $Charge(b);
  const outArgs = argTypes ? args.map((v, i) => argTypes[i] ? $Out(b, v, argTypes[i]) : v) : args;
  let raw;
  try {
    raw = Reflect.apply(cap[op], undefined, outArgs);
  } catch (_) {
    throw new TypeError($Reentered ? "reentrant call" : "capability trap");
  }
  if ($Reentered) throw new TypeError("reentrant call");
  return $Check(b, raw, returnType);
}
function $text(x) {
  if (typeof x !== "string") throw new TypeError("expected text");
  if (x.length > 2147483647) throw new RangeError("text out of range");
  return x;
}
function $List(b, items) {
  $ChargeN(b, items.length);
  return Object.freeze(items);
}
function $ListGet(xs, i) {
  if (i < 0 || i >= xs.length) return Object.freeze({ tag: "None" });
  return Object.freeze({ tag: "Some", value: xs[i] });
}
function $ListPush(b, xs, item) {
  $ChargeN(b, xs.length + 1);
  return Object.freeze([...xs, item]);
}
function $ListConcat(b, a, c) {
  $ChargeN(b, a.length + c.length);
  return Object.freeze(a.concat(c));
}
function $ListSlice(b, xs, s, e) {
  if (s < 0 || e < s || e > xs.length) return Object.freeze({ tag: "None" });
  $ChargeN(b, e - s);
  return Object.freeze({ tag: "Some", value: Object.freeze(xs.slice(s, e)) });
}
function $TextCodeAt(s, i) {
  if (i < 0 || i >= s.length) return Object.freeze({ tag: "None" });
  return Object.freeze({ tag: "Some", value: s.charCodeAt(i) });
}
function $TextConcat(b, a, c) {
  $ChargeN(b, a.length + c.length);
  return a + c;
}
function $TextSlice(b, s, a, e) {
  if (a < 0 || e < a || e > s.length) return Object.freeze({ tag: "None" });
  $ChargeN(b, e - a);
  return Object.freeze({ tag: "Some", value: s.slice(a, e) });
}
function $TextStarts(b, s, p) {
  if (p.length === 0) return true;
  if (p.length > s.length) return false;
  $ChargeN(b, p.length);
  return s.startsWith(p);
}
function $TextEnds(b, s, p) {
  if (p.length === 0) return true;
  if (p.length > s.length) return false;
  $ChargeN(b, p.length);
  return s.endsWith(p);
}
function $TextContains(b, s, p) {
  if (p.length === 0) return true;
  if (p.length > s.length) return false;
  $ChargeN(b, s.length);
  return s.includes(p);
}
function $Eq(b, left, right, type) {
  const stack = [];
  let a = left, c = right, t = type;
  for (;;) {
    let descend = true;
    if (t === "int" || t === "i64" || t === "bool" || t === "text") {
      if (a !== c) return false;
      descend = false;
    } else if (t === "bytes") {
      if (a.length !== c.length) return false;
      for (let i = 0; i < a.length; i++) {
        $Charge(b);
        if (a[i] !== c[i]) return false;
      }
      descend = false;
    } else if (t[0] === "[") {
      if (a.length !== c.length) return false;
      if (a.length > 0) {
        stack.push({ a, c, elem: t.slice(1, -1), keyType: null, fields: null, i: 0, len: a.length });
      }
      descend = false;
    } else if (t.startsWith("Map<")) {
      if (a.length !== c.length) return false;
      if (a.length > 0) {
        const [kt, vt] = $SplitPair(t.slice(4, -1));
        stack.push({ a, c, elem: vt, keyType: kt, fields: null, i: 0, len: a.length });
      }
      descend = false;
    } else if (t.startsWith("Option<")) {
      $Charge(b);
      if (a.tag !== c.tag) return false;
      if (a.tag === "Some") { a = a.value; c = c.value; t = t.slice(7, -1); }
      else descend = false;
    } else if (t.startsWith("Result<")) {
      $Charge(b);
      if (a.tag !== c.tag) return false;
      const [okT, errT] = $SplitPair(t.slice(7, -1));
      t = a.tag === "Ok" ? okT : errT;
      a = a.value; c = c.value;
    } else {
      const spec = $Types[t];
      if (spec.kind === "record") {
        stack.push({ a, c, elem: "", keyType: null, fields: spec.fields, i: 0, len: spec.fields.length });
        descend = false;
      } else {
        $Charge(b);
        if (a.tag !== c.tag) return false;
        const pt = spec.variants[a.tag];
        if (pt !== null) { a = a.value; c = c.value; t = pt; }
        else descend = false;
      }
    }
    if (descend) continue;
    for (;;) {
      if (stack.length === 0) return true;
      const f = stack[stack.length - 1];
      if (f.i === f.len) { stack.pop(); continue; }
      $Charge(b);
      const idx = f.i++;
      if (f.keyType !== null) {
        const ka = f.a[idx][0], kc = f.c[idx][0];
        if (f.keyType === "bytes") {
          if (ka.length !== kc.length) return false;
          for (let j = 0; j < ka.length; j++) {
            $Charge(b);
            if (ka[j] !== kc[j]) return false;
          }
        } else if (ka !== kc) return false;
        a = f.a[idx][1]; c = f.c[idx][1]; t = f.elem;
      } else if (f.fields === null) {
        a = f.a[idx]; c = f.c[idx]; t = f.elem;
      } else {
        const [k, ft] = f.fields[idx]; a = f.a[k]; c = f.c[k]; t = ft;
      }
      break;
    }
  }
}
function $CmpKeyRaw(a, c, keyType) {
  if (keyType === "bytes") {
    const n = a.length < c.length ? a.length : c.length;
    for (let i = 0; i < n; i++) {
      if (a[i] !== c[i]) return a[i] < c[i] ? -1 : 1;
    }
    return a.length === c.length ? 0 : (a.length < c.length ? -1 : 1);
  }
  if (keyType === "bool") return a === c ? 0 : (a ? 1 : -1);
  return a === c ? 0 : (a < c ? -1 : 1);
}
function $CmpKey(b, a, c, keyType) {
  if (keyType !== "bytes") return $CmpKeyRaw(a, c, keyType);
  const n = a.length < c.length ? a.length : c.length;
  for (let i = 0; i < n; i++) {
    $Charge(b);
    if (a[i] !== c[i]) return a[i] < c[i] ? -1 : 1;
  }
  return a.length === c.length ? 0 : (a.length < c.length ? -1 : 1);
}
function $BytesGet(bs, i) {
  if (i < 0 || i >= bs.length) return Object.freeze({ tag: "None" });
  return Object.freeze({ tag: "Some", value: bs[i] });
}
function $BytesPush(b, bs, v) {
  if (v < 0 || v > 255) return Object.freeze({ tag: "None" });
  $ChargeN(b, bs.length + 1);
  const out = new Uint8Array(bs.length + 1);
  if (bs.length > 0) out.set(bs, 0);
  out[bs.length] = v;
  return Object.freeze({ tag: "Some", value: out });
}
function $BytesFromList(b, xs) {
  const n = xs.length;
  if (n === 0) return Object.freeze({ tag: "Some", value: new Uint8Array(0) });
  $ChargeN(b, n);
  const out = new Uint8Array(n);
  for (let i = 0; i < n; i++) {
    const v = xs[i];
    if (v < 0 || v > 255) return Object.freeze({ tag: "None" });
    out[i] = v;
  }
  return Object.freeze({ tag: "Some", value: out });
}
function $BytesToList(b, bs) {
  const n = bs.length;
  if (n === 0) return Object.freeze([]);
  $ChargeN(b, n);
  const out = [];
  for (let i = 0; i < n; i++) out.push(bs[i]);
  return Object.freeze(out);
}
function $BytesConcat(b, a, c) {
  const n = a.length + c.length;
  if (n === 0) return new Uint8Array(0);
  $ChargeN(b, n);
  const out = new Uint8Array(n);
  if (a.length > 0) out.set(a, 0);
  if (c.length > 0) out.set(c, a.length);
  return out;
}
function $BytesSlice(b, bs, s, e) {
  if (s < 0 || e < s || e > bs.length) return Object.freeze({ tag: "None" });
  const n = e - s;
  if (n === 0) return Object.freeze({ tag: "Some", value: new Uint8Array(0) });
  $ChargeN(b, n);
  return Object.freeze({ tag: "Some", value: bs.slice(s, e) });
}
function $BytesFromUtf8(b, s) {
  const n = s.length;
  if (n === 0) return Object.freeze({ tag: "Some", value: new Uint8Array(0) });
  if (n > b.left) throw new RangeError("budget exhausted");
  let m = 0;
  for (let i = 0; i < n; i++) {
    const u = s.charCodeAt(i);
    if (u < 0x80) m += 1;
    else if (u < 0x800) m += 2;
    else if (u >= 0xD800 && u <= 0xDBFF) {
      if (i + 1 >= n) { $ChargeN(b, n); return Object.freeze({ tag: "None" }); }
      const lo = s.charCodeAt(i + 1);
      if (lo < 0xDC00 || lo > 0xDFFF) { $ChargeN(b, n); return Object.freeze({ tag: "None" }); }
      m += 4;
      i++;
    } else if (u >= 0xDC00 && u <= 0xDFFF) {
      $ChargeN(b, n);
      return Object.freeze({ tag: "None" });
    } else m += 3;
  }
  $ChargeN(b, m);
  const out = new Uint8Array(m);
  let j = 0;
  for (let i = 0; i < n; i++) {
    const u = s.charCodeAt(i);
    if (u < 0x80) out[j++] = u;
    else if (u < 0x800) {
      out[j++] = 0xC0 | (u >> 6);
      out[j++] = 0x80 | (u & 0x3F);
    } else if (u >= 0xD800 && u <= 0xDBFF) {
      const cp = 0x10000 + ((u - 0xD800) << 10) + (s.charCodeAt(++i) - 0xDC00);
      out[j++] = 0xF0 | (cp >> 18);
      out[j++] = 0x80 | ((cp >> 12) & 0x3F);
      out[j++] = 0x80 | ((cp >> 6) & 0x3F);
      out[j++] = 0x80 | (cp & 0x3F);
    } else {
      out[j++] = 0xE0 | (u >> 12);
      out[j++] = 0x80 | ((u >> 6) & 0x3F);
      out[j++] = 0x80 | (u & 0x3F);
    }
  }
  return Object.freeze({ tag: "Some", value: out });
}
function $BytesToUtf8(b, bs) {
  const n = bs.length;
  if (n === 0) return Object.freeze({ tag: "Some", value: "" });
  $ChargeN(b, n);
  let out = "";
  const chunk = [];
  let i = 0;
  while (i < n) {
    const b0 = bs[i++];
    let cp;
    if (b0 < 0x80) cp = b0;
    else if (b0 >= 0xC2 && b0 <= 0xDF) {
      if (i >= n) return Object.freeze({ tag: "None" });
      const b1 = bs[i++];
      if (b1 < 0x80 || b1 > 0xBF) return Object.freeze({ tag: "None" });
      cp = ((b0 & 0x1F) << 6) | (b1 & 0x3F);
    } else if (b0 >= 0xE0 && b0 <= 0xEF) {
      if (i + 1 >= n) return Object.freeze({ tag: "None" });
      const b1 = bs[i++], b2 = bs[i++];
      if (b1 < 0x80 || b1 > 0xBF || b2 < 0x80 || b2 > 0xBF) return Object.freeze({ tag: "None" });
      if (b0 === 0xE0 && b1 < 0xA0) return Object.freeze({ tag: "None" });
      if (b0 === 0xED && b1 >= 0xA0) return Object.freeze({ tag: "None" });
      cp = ((b0 & 0x0F) << 12) | ((b1 & 0x3F) << 6) | (b2 & 0x3F);
    } else if (b0 >= 0xF0 && b0 <= 0xF4) {
      if (i + 2 >= n) return Object.freeze({ tag: "None" });
      const b1 = bs[i++], b2 = bs[i++], b3 = bs[i++];
      if (b1 < 0x80 || b1 > 0xBF || b2 < 0x80 || b2 > 0xBF || b3 < 0x80 || b3 > 0xBF)
        return Object.freeze({ tag: "None" });
      if (b0 === 0xF0 && b1 < 0x90) return Object.freeze({ tag: "None" });
      if (b0 === 0xF4 && b1 >= 0x90) return Object.freeze({ tag: "None" });
      cp = ((b0 & 0x07) << 18) | ((b1 & 0x3F) << 12) | ((b2 & 0x3F) << 6) | (b3 & 0x3F);
    } else return Object.freeze({ tag: "None" });
    if (cp <= 0xFFFF) chunk.push(cp);
    else {
      const u = cp - 0x10000;
      chunk.push(0xD800 | (u >> 10), 0xDC00 | (u & 0x3FF));
    }
    if (chunk.length >= 2048) {
      out += String.fromCharCode.apply(null, chunk);
      chunk.length = 0;
    }
  }
  if (chunk.length > 0) out += String.fromCharCode.apply(null, chunk);
  return Object.freeze({ tag: "Some", value: out });
}
function $MapFind(b, m, key, keyType) {
  let lo = 0, hi = m.length;
  while (lo < hi) {
    const mid = (lo + hi) >>> 1;
    $Charge(b);
    const cmp = $CmpKey(b, m[mid][0], key, keyType);
    if (cmp === 0) return [true, mid];
    if (cmp < 0) lo = mid + 1;
    else hi = mid;
  }
  return [false, lo];
}
function $MapHas(b, m, key, keyType) {
  if (m.length === 0) return false;
  return $MapFind(b, m, key, keyType)[0];
}
function $MapGet(b, m, key, keyType) {
  if (m.length === 0) return Object.freeze({ tag: "None" });
  const [found, idx] = $MapFind(b, m, key, keyType);
  if (!found) return Object.freeze({ tag: "None" });
  return Object.freeze({ tag: "Some", value: m[idx][1] });
}
function $MapSet(b, m, key, val, keyType) {
  const [found, idx] = $MapFind(b, m, key, keyType);
  $ChargeN(b, found ? m.length : m.length + 1);
  const out = m.slice();
  const pair = Object.freeze([key, val]);
  if (found) out[idx] = pair;
  else out.splice(idx, 0, pair);
  return Object.freeze(out);
}
function $MapRemove(b, m, key, keyType) {
  if (m.length === 0) return m;
  const [found, idx] = $MapFind(b, m, key, keyType);
  if (!found) return m;
  $ChargeN(b, m.length - 1);
  const out = [];
  for (let i = 0; i < m.length; i++) {
    if (i !== idx) out.push(m[i]);
  }
  return Object.freeze(out);
}
function $MapKeys(b, m) {
  const n = m.length;
  if (n === 0) return Object.freeze([]);
  $ChargeN(b, n);
  const out = [];
  for (let i = 0; i < n; i++) out.push(m[i][0]);
  return Object.freeze(out);
}
function $MapValues(b, m) {
  const n = m.length;
  if (n === 0) return Object.freeze([]);
  $ChargeN(b, n);
  const out = [];
  for (let i = 0; i < n; i++) out.push(m[i][1]);
  return Object.freeze(out);
}
const $Types = {};
const $Caps = {
  Selection: ["select"],
  Visibility: ["filter"],
  Highlight: ["highlight"]
};
export { $$select as select };
function $$select(_host, _id) {
  if ($Active) {
    $Reentered = true;
    throw new TypeError("reentrant call");
  }
  $Active = true;
  try {
    if (arguments.length !== 2) throw new TypeError("argument count");
    const b = {left: 65536};
    return $select(b, $CheckCap(b, _host, "Selection"), $Check(b, _id, "int"));
  } finally {
    $Active = false;
    $Reentered = false;
  }
}
function $select(b, _host, _id) {
  $Charge(b);
  if (((_id < 0) || (_id > 4096))) {
    return false;
  }
  return $CallCap(b, _host, "select", [_id], null, "bool");
}
export { $$filter as filter };
function $$filter(_host, _mask) {
  if ($Active) {
    $Reentered = true;
    throw new TypeError("reentrant call");
  }
  $Active = true;
  try {
    if (arguments.length !== 2) throw new TypeError("argument count");
    const b = {left: 65536};
    return $filter(b, $CheckCap(b, _host, "Visibility"), $Check(b, _mask, "int"));
  } finally {
    $Active = false;
    $Reentered = false;
  }
}
function $filter(b, _host, _mask) {
  $Charge(b);
  if (((_mask < 0) || (_mask > 7))) {
    return false;
  }
  return $CallCap(b, _host, "filter", [_mask], null, "bool");
}
export { $$highlight as highlight };
function $$highlight(_host, _id) {
  if ($Active) {
    $Reentered = true;
    throw new TypeError("reentrant call");
  }
  $Active = true;
  try {
    if (arguments.length !== 2) throw new TypeError("argument count");
    const b = {left: 65536};
    return $highlight(b, $CheckCap(b, _host, "Highlight"), $Check(b, _id, "int"));
  } finally {
    $Active = false;
    $Reentered = false;
  }
}
function $highlight(b, _host, _id) {
  $Charge(b);
  if (((_id < 0) || (_id > 4096))) {
    return false;
  }
  return $CallCap(b, _host, "highlight", [_id], null, "bool");
}
