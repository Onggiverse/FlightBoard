// Runs the board's own Python code (sim.py) away from the page, so the page never waits for a drawing.
import { loadPyodide } from "./pyodide/pyodide.mjs";

let sim, hidden = false;
const text = new TextDecoder();

async function bytes(name, told) {   // one file, with its progress
  const r = await fetch(new URL(name, import.meta.url));
  if (!r.ok) throw new Error(`${name}: ${r.status}`);
  const parts = [], reader = r.body.getReader();
  let size = 0;
  for (let part; !(part = await reader.read()).done;) { parts.push(part.value); size += part.value.length; told(part.value.length); }
  const all = new Uint8Array(size);
  let at = 0;
  for (const p of parts) { all.set(p, at); at += p.length; }
  return all;
}

// Python wants its own library as one zip file, so it is put together here: every file as it is, not made smaller.
const TABLE = Uint32Array.from({ length: 256 }, (_, n) => { for (let i = 0; i < 8; i++) n = n & 1 ? n >>> 1 ^ 0xEDB88320 : n >>> 1; return n; });
function zip(files) {
  const parts = [], list = [], words = new TextEncoder();
  let at = 0, listed = 0;
  for (const [name, body] of Object.entries(files)) {
    const path = words.encode(name), data = words.encode(body);
    let sum = -1;
    for (const b of data) sum = TABLE[(sum ^ b) & 255] ^ sum >>> 8;
    const facts = [[0, 2], [0, 2], [0, 2], [0x5C21, 2], [(sum ^ -1) >>> 0, 4], [data.length, 4], [data.length, 4], [path.length, 2], [0, 2]];
    const head = (...all) => { const v = new DataView(new ArrayBuffer(all.reduce((n, [, s]) => n + s, 0))); let i = 0; for (const [n, s] of all) { s === 4 ? v.setUint32(i, n, true) : v.setUint16(i, n, true); i += s; } return new Uint8Array(v.buffer); };
    zip.head = head;
    const local = head([0x04034B50, 4], [20, 2], ...facts);
    parts.push(local, path, data);
    const entry = head([0x02014B50, 4], [20, 2], [20, 2], ...facts, [0, 2], [0, 2], [0, 2], [0, 4], [at, 4]);
    list.push(entry, path);
    at += local.length + path.length + data.length; listed += entry.length + path.length;
  }
  const count = list.length / 2;
  return new Blob([...parts, ...list, zip.head([0x06054B50, 4], [0, 2], [0, 2], [count, 2], [count, 2], [listed, 4], [at, 4], [0, 2])]);
}

async function start() {
  const files = JSON.parse(text.decode(await bytes("files.json", () => {})));
  let got = 0;
  const told = n => { got += n; postMessage({ progress: Math.min(1, got / files.size) }); };
  const read = async name => JSON.parse(text.decode(await bytes(name, told)));
  const engine = (async () => {   // the library arrives as readable text
    const library = zip(await read(files.python)), wire = self.fetch.bind(self);
    self.fetch = (what, how) => String(what.url || what).endsWith("python_stdlib.zip") ? Promise.resolve(new Response(library)) : wire(what, how);
    return loadPyodide({ indexURL: new URL("./pyodide/", import.meta.url).href });
  })();
  const some = list => Promise.all(list.map(async ([to, from]) => [to, await bytes(from, told)]));
  const [py, pillow, board, map, libraries, web] = await Promise.all([engine, read(files.pillow), read(files.board), bytes(files.map, told), some(Object.entries(files.libraries)), some(files.web.map(f => [`web/${f}`, f]))]);
  postMessage({ progress: 1 });
  const site = py.runPython("import site; site.getsitepackages()[0]");
  const keep = (folder, pairs) => { for (const [name, data] of pairs) { const path = `${folder}/${name}`; py.FS.mkdirTree(path.slice(0, path.lastIndexOf("/"))); py.FS.writeFile(path, data); } };
  keep(site, Object.entries(pillow)); keep(site, libraries); keep("/app", Object.entries(board)); keep("/app", web); keep("/app", [["web/map.json", map]]);
  sim = py.runPython("import sys; sys.path.insert(0, '/app/simulator'); import sim; sim.Simulator()");
  setInterval(() => { if (!hidden) sim.step(); }, 1000);
  (function beat() {
    if (!hidden) postMessage({ heard: JSON.parse(sim.beat()) });
    setTimeout(beat, 60 + Math.random() * 260);
  })();
}
const ready = start().catch(e => { postMessage({ failed: String(e.message || e).slice(-400) }); throw e; });

onmessage = async ({ data: { id, path, body, hide, about, shape } }) => {
  if (hide !== undefined) { hidden = hide; return; }
  await ready;
  if (shape) { sim.shape(...shape); return; }
  try {
    if (about) return postMessage({ id, about: JSON.parse(sim.about()) });
    const answer = body === undefined ? sim.get(path) : sim.post(path, body);
    const [code, kind, more, made] = answer.toJs();
    answer.destroy();
    postMessage({ id, code, kind, more: JSON.parse(more), made }, [made.buffer]);
  } catch (e) {
    console.warn(String(e.message).slice(-600));
    postMessage({ id, code: 500, kind: "text/plain", more: {}, made: new Uint8Array() });
  }
};
