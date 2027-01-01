"use strict";
/* Stands between the board's own page (board.js, dvr.js, watch.js, all unchanged) and the simulated board in worker.js.
   What the page asks the board for goes to the worker; the rest goes its normal way. */
const SIM_BAR = 56, worker = new Worker(new URL("worker.js", document.baseURI), { type: "module" }), asked = new Map();
let serial = 0;
const sim = {
  ears: new Set(), onprogress() {}, onfail() {},
  ask: message => new Promise(done => { asked.set(++serial, done); worker.postMessage({ id: serial, ...message }); }),
  get: path => sim.ask({ path }),
  async set(what, body) {
    const r = await sim.ask({ path: `/api/admin/${what}`, body: JSON.stringify(body) }), found = JSON.parse(new TextDecoder().decode(r.made) || "{}");
    return r.code === 200 ? null : found.problem || "That did not work.";
  },
  about: async () => (await sim.ask({ about: true })).about,
};
worker.onmessage = ({ data }) => {
  if (data.progress !== undefined) return sim.onprogress(data.progress);
  if (data.failed) return sim.onfail(data.failed);
  if (data.heard) return sim.ears.forEach(e => e.onmessage && e.onmessage({ data: JSON.stringify(data.heard) }));
  asked.get(data.id)(data); asked.delete(data.id);
};
worker.onerror = e => sim.onfail(e.message || "The simulator could not start.");
const shape = () => worker.postMessage({ shape: [document.documentElement.clientWidth, tall()] });   // pictures for a phone get the shape of this one
document.addEventListener("visibilitychange", () => worker.postMessage({ hide: document.hidden }));

const wire = window.fetch.bind(window), OURS = /^\/?(api\/|screen\.jpg|card\.jpg|sign\.png|art\/|flags\/|qr\/)/, rooted = path => path.startsWith("/") ? path : "/" + path;
window.fetch = async (path, how = {}) => {
  if (typeof path !== "string" || !OURS.test(path)) return wire(path, how);
  const r = await sim.ask({ path: rooted(path), body: how.method === "POST" ? how.body : undefined });
  return new Response(r.made, { status: r.code, headers: { "Content-Type": r.kind, ...r.more } });
};
window.EventSource = class { constructor() { sim.ears.add(this); } close() { sim.ears.delete(this); } };

// Pictures: the same address always gives the same picture, so each is asked for once.
const made = new Map(), source = Object.getOwnPropertyDescriptor(HTMLImageElement.prototype, "src");
function picture(path) {
  if (!made.has(path)) {
    made.set(path, sim.get(rooted(path)).then(r => { if (r.code !== 200) { made.delete(path); return null; } return URL.createObjectURL(new Blob([r.made], { type: r.kind })); }));
    if (made.size > 400) made.delete(made.keys().next().value);
  }
  return made.get(path);
}
function load(img, path) {
  img.wanted = path;
  picture(path).then(link => { if (img.wanted === path) link ? source.set.call(img, link) : img.dispatchEvent(new Event("error")); });
}
Object.defineProperty(HTMLImageElement.prototype, "src", { ...source, set(path) { if (OURS.test(path)) load(this, String(path)); else { this.wanted = null; source.set.call(this, path); } } });
new MutationObserver(all => {   // pictures that arrive as part of a piece of HTML
  for (const { addedNodes } of all) for (const el of addedNodes) if (el.querySelectorAll) for (const img of [...(el.matches("img") ? [el] : []), ...el.querySelectorAll("img")]) {
    const path = img.getAttribute("src");
    if (path && OURS.test(path)) load(img, path);
  }
}).observe(document.documentElement, { childList: true, subtree: true });

// The simulator's own row of buttons takes the bottom of the window; the board gets the rest.
const tall = () => document.documentElement.clientHeight - SIM_BAR;
Object.defineProperty(window, "innerHeight", { configurable: true, get: tall });
addEventListener("resize", shape); shape();
history.pushState = () => {};   // the details of a flight close with their own button here
