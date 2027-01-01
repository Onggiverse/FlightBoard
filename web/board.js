"use strict";
const $ = id => document.getElementById(id);
const boardEl = $("board"), slots = new Map();   // hex -> the row showing it
let look = {};   // the choices made under Display on the admin page
const phone = matchMedia("(max-width: 640px)");
const POINTS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"];
const ARROW = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M10 0 18 20 10 15.5 2 20Z"/></svg>';

// Used only when there is no picture for a type.
const SHAPES = {
  jet: '<path d="M14 62Q22 50 52 48H232L262 14H284L274 50Q284 54 282 60Q262 74 200 76H60Q22 76 14 62Z"/><path d="M120 66H176L236 96H214Z" opacity=".75"/><rect x="128" y="76" width="36" height="16" rx="8" opacity=".75"/>',
  light: '<path d="M40 58Q48 44 90 44L112 26H158L184 46 250 50 262 24H278L276 60Q200 74 120 74H60Q40 74 40 58Z"/><rect x="96" y="20" width="88" height="7" rx="3" opacity=".75"/><rect x="33" y="34" width="5" height="50" rx="2" opacity=".75"/>',
  helicopter: '<path d="M60 58Q64 34 112 34H150Q166 36 172 46L262 44 270 26H280L276 54 172 62Q160 78 116 78 60 78 60 58Z"/><rect x="36" y="20" width="180" height="5" rx="2" opacity=".75"/><rect x="122" y="22" width="6" height="14"/><rect x="72" y="88" width="104" height="5" rx="2" opacity=".75"/>',
};

function sky(feet) {
  // From #2f6da8 near the ground to #06163a at 40,000 ft; white text stays readable on all of it.
  // Most of the change is below 15,000 ft, where airport traffic is.
  const f = Math.max(0, feet), t = f < 15000 ? .7 * f / 15000 : Math.min(1, .7 + .3 * (f - 15000) / 25000);
  const mix = (a, b) => Math.round(a + (b - a) * t);
  return `rgb(${mix(47, 6)} ${mix(109, 22)} ${mix(168, 58)})`;
}

function set(el, text) { if (el.textContent !== text) el.textContent = text; }

function drawPicture(el, p) {
  const key = p.picture || p.shape;
  if (el.dataset.key === key) return;
  el.dataset.key = key;
  const drawn = () => { el.innerHTML = `<svg viewBox="0 0 300 100" fill="#e9f1fa">${SHAPES[p.shape] || SHAPES.jet}</svg>`; };
  if (!p.picture) return drawn();
  const img = new Image();
  img.alt = "";
  img.onerror = drawn;
  img.src = p.picture;
  el.replaceChildren(img);
}

function drawRoute(el, p) {
  const key = JSON.stringify([p.route, p.route_state, p.airport]);
  if (el.dataset.key === key) return;
  el.dataset.key = key;
  el.replaceChildren();
  if (!p.route && p.airport) {
    const line = make("div");
    line.append(make("i", "", p.airport.way === "to" ? "Landing at" : "Took off from"), make("b", "home", p.airport.code), make("span", "", p.airport.name));
    return el.append(line);
  }
  if (!p.route) {
    const note = document.createElement("p");
    note.textContent = { waiting: "Finding route…", private: "Private flight, no published route",
      military: "Military flight, no published route", police: "Police flight, no published route" }[p.route_state] || "Route not confirmed";
    return el.append(note);
  }
  for (const [word, a] of [["From", p.route.origin], ["To", p.route.destination]]) {
    const line = document.createElement("div");
    for (const [tag, text] of [["i", word], ["b", a.code], ["span", a.city]]) {
      const part = document.createElement(tag);
      part.textContent = text;
      if (tag === "b" && a.home) part.className = "home";
      if (tag === "span" && a.flag) {
        const flag = new Image();
        flag.src = `flags/${a.flag}.png`; flag.alt = ""; flag.className = "flag";
        part.prepend(flag);
      }
      line.append(part);
    }
    el.append(line);
  }
}

// A poster style on a phone: the board draws each flight's picture once, and the numbers under it are written here.
let theme = null;
function drawCard(slot, p) {
  if (slot.dataset.hex !== p.hex || !slot.querySelector(".poster")) {
    slot.replaceChildren($("poster").content.cloneNode(true));
    slot.dataset.hex = p.hex;
  }
  const c = p.card, img = slot.querySelector(".still");
  if (img.dataset.key !== c.key) {
    img.dataset.key = c.key;
    const next = new Image();   // the old picture stays until the new one is here
    next.onload = () => { if (img.dataset.key === c.key) { img.src = next.src; img.alt = `${p.flight}, ${p.type_name}`; } };
    next.onerror = () => { if (img.dataset.key === c.key) delete img.dataset.key; };   // asked again at the next update
    next.src = `card.jpg?key=${c.key}`;
  }
  slot.querySelectorAll(".ends > div").forEach((el, i) => {
    const [name, large, small, flag, mine] = c.ends[i], place = el.querySelector("span"), key = [small, flag, mine].join("|");
    set(el.querySelector("i"), name); set(el.querySelector("b"), large);
    el.querySelector("b").classList.toggle("home", large === mine);
    if (place.dataset.key === key) return;
    place.dataset.key = key;
    if (mine && large !== mine && small.endsWith(mine)) place.replaceChildren(small.slice(0, -mine.length), make("b", "home", mine));
    else place.textContent = small;
    if (flag) { const art = new Image(); art.src = `flags/${flag}.png`; art.alt = ""; art.className = "flag"; place.prepend(art); }
  });
  slot.querySelectorAll(".tiles > div").forEach((el, i) => {
    const [[value, unit], name] = c.stats[i];
    set(el.querySelector("b"), value); set(el.querySelector("u"), unit); set(el.querySelector("i"), name);
    const best = { Nearest: "", Farthest: "", Fastest: "rabbit", Slowest: "turtle" }[name];
    el.querySelector("i").className = best === undefined ? "" : `nearest ${best}`;
  });
  const more = slot.querySelector(".details");
  while (more.children.length > c.details.length) more.lastChild.remove();
  c.details.forEach(([name, value], i) => {
    const el = more.children[i] || more.appendChild(make("div"));
    if (!el.firstChild) el.append(make("b"), make("i"));
    set(el.children[0], value); set(el.children[1], name);
  });
  set(slot.querySelector(".fine span"), c.small);
  radioSign(slot.querySelector(".bars"), (c.signs || {}).bars);
}

// ---- signs of the radio. The board draws them, so they match its style; each has a picture at rest and one with a transmission.
function radioSign(img, pair) {
  img.hidden = !pair;
  if (!pair || img.pair && img.pair[1] === pair[1]) return;
  img.pair = pair; img.src = pair[0];
  new Image().src = pair[1];   // ready for the first flash
}
const signLink = (level, beat) => `sign.png?v=2&kind=bars&style=classic&mode=elegant&palette=1&night=0&level=${level}&beat=${beat}&h=48`;
const FLASH_MS = 200;
let lamps = [], ears = null;
function heard(names) {
  for (const name of names) {
    const slot = slots.get(name);
    if (slot) for (const img of slot.querySelectorAll(".bars")) {
      if (img.hidden || !img.pair) continue;
      img.src = img.pair[1];
      clearTimeout(img.rest); img.rest = setTimeout(() => { img.src = img.pair[0]; }, FLASH_MS);
    }
  }
  if (!$("painted").hidden) for (const el of lamps) if (names.includes(el.name)) {
    el.getAnimations().forEach(a => a.cancel());
    el.animate([{ opacity: 1 }, { opacity: 1, offset: .5 }, { opacity: .45, offset: .51 }, { opacity: .45 }], 340);
  }
}
function listen() {   // only while somebody looks at the page and wants the signs
  const wanted = !document.hidden && look.radio_signs !== "off";
  if (wanted && !ears) {
    ears = new EventSource("api/live");
    ears.onmessage = e => heard(JSON.parse(e.data));
  } else if (!wanted && ears) { ears.close(); ears = null; }
}
document.addEventListener("visibilitychange", listen);

function drawAlarm(a) {   // where the board's own picture is shown, the alert is in it
  $("alarm").hidden = !a;
  if (!a) return;
  set($("alarm").children[0], `${a.title}  ${a.name}`);
  set($("alarm").children[1], [a.what, a.note].filter(Boolean).join(".  "));
}

function wear(t) {
  const key = JSON.stringify(t || null), root = document.documentElement;
  theme = t;
  if (root.dataset.theme === key) return;
  root.dataset.theme = key;
  document.body.classList.toggle("themed", !!t);
  document.body.classList.toggle("tiled", !!(t && t.tiles));
  document.body.classList.toggle("plain", !!(t && t.plain));
  if (!t) return;
  for (const k of ["paper", "ink", "sub", "accent", "back", "well", "case", "art"]) root.style.setProperty(`--${k}`, t[k]);
  root.style.setProperty("--back-ink", t.back_ink); root.style.setProperty("--tile-ink", t.tile_ink); root.style.setProperty("--tile-sub", t.tile_sub);
 
  root.style.setProperty("--stripes", `linear-gradient(90deg, ${t.stripes.map((c, i) => `${c} ${100 * i / t.stripes.length}% ${100 * (i + 1) / t.stripes.length}%`).join(", ")})`);
  root.style.setProperty("--big", t.num[0] === "bowlby" ? "4.3vw" : "5.6vw");   // that lettering is wide
  (t.tiles || []).forEach((c, i) => root.style.setProperty(`--tile${i}`, c));
  for (const k of ["num", "small"]) { root.style.setProperty(`--${k}`, t[k][0]); root.style.setProperty(`--${k}-weight`, t[k][1]); }
}

function drawRow(slot, p) {
  slot.dataset.quiet = p.quiet || 0;
  slot.classList.toggle("alert", !!p.alert);
  slot.classList.toggle("drill", p.alert === "drill");
  slot.classList.toggle("homebound", !!p.homebound);
  if (theme && p.card) return drawCard(slot, p);
  if (slot.dataset.hex !== p.hex || slot.querySelector(".poster")) {
    slot.replaceChildren($("row").content.cloneNode(true));
    slot.dataset.hex = p.hex;
    slot.querySelector(".dir").innerHTML = ARROW + "<span></span>";
  }
  const q = s => slot.querySelector(s);
  q("article").style.setProperty("--sky", sky(p.altitude));
  q("figcaption .pill").hidden = !p.new || look.new_pill === "off";
  const kind = q(".airline .pill");
  kind.hidden = !p.kind || look.kind_pill === "off";
  kind.className = "pill " + (p.kind || "");
  set(kind, p.kind || "");
  drawPicture(q(".art"), p);
  set(q(".name"), p.type_name);
  const mark = q(".pill.homebound");
  mark.hidden = !p.homebound && !p.outbound;
  mark.classList.toggle("outbound", !p.homebound);
  set(mark, p.homebound ? "Homebound" : `From ${p.outbound}`);
  radioSign(q(".bars"), p.bars ? [signLink(p.bars, 0), signLink(p.bars, 1)] : null);
  const apart = p.turned ? { mi: "km", km: "mi", nm: "mi" }[look.distance_unit] : look.distance_unit, quick = p.turned ? { kt: "mph", mph: "kt", "km/h": "kt" }[look.speed_unit] : look.speed_unit;   // as PARTNER in board/look.py
  const metric = (look.altitude_unit === "m") !== !!p.turned, speeds = { kt: [1, "knots"], mph: [1.15078, "mph"], "km/h": [1.852, "km/h"] }[quick] || [1, "knots"];
  set(q(".alt"), Math.round(p.altitude * (metric ? .3048 : 1)).toLocaleString("en-US"));
  set(q(".trend"), (metric ? "meters, " : "feet, ") + (p.rate > 300 ? "climbing" : p.rate < -300 ? "descending" : "level"));
  const hasTrack = p.track !== null;
  q(".dir svg").style.display = hasTrack ? "" : "none";
  q(".dir svg").style.transform = `rotate(${p.track || 0}deg)`;
  set(q(".dir span"), hasTrack ? POINTS[Math.round(p.track / 45) % 8] : "–");
  set(q(".deg"), hasTrack ? `${Math.round(p.track) % 360}°` : "");
  set(q(".kind"), p.speed_kind === "airspeed" ? "Airspeed" : "Ground speed");
  set(q(".spd"), p.speed === null ? "–" : String(Math.round(p.speed * speeds[0])));
  set(q(".unit"), speeds[1] + (p.fastest ? ", fastest" : p.slowest ? ", slowest" : ""));
  q(".spd").className = "spd" + (p.fastest ? " rabbit" : p.slowest ? " turtle" : "");
  const far = p.distance * ({ km: 1.609344, nm: .868976 }[apart] || 1);
  set(q(".away"), far < 100 ? far.toFixed(1) : String(Math.round(far)));
  set(q(".unit2"), p.nearest || p.farthest ? `${apart || "mi"}, ${p.nearest ? "nearest" : "farthest"}` : { km: "km away", nm: "naut. miles away" }[apart] || "miles away");
  set(q("h2"), p.flight);
  set(q(".who"), p.airline || (p.registration !== p.flight && p.registration || ""));
  drawRoute(q(".route"), p);
}

function message(title, detail) {
  let el = boardEl.querySelector(".message");
  if (!title) { if (el) el.remove(); return; }
  if (!el) { el = document.createElement("div"); el.className = "message"; el.innerHTML = "<div></div><small></small>"; boardEl.append(el); }
  set(el.children[0], title);
  set(el.children[1], detail);
}

// Names come over the radio from strangers, so text is only ever set as text.
function make(tag, name, text) {
  const el = document.createElement(tag);
  if (name) el.className = name;
  if (text !== undefined) el.textContent = text;
  return el;
}

function drawLogbook(page) {
  const el = $("logbook"), key = JSON.stringify(page || null);
  boardEl.hidden = !!page;
  el.hidden = !page;
  if (!page || el.dataset.key === key) return;
  el.dataset.key = key;
  const top = make("header"), title = make("h1", "", page.title);
  if (page.new) title.append(make("span", "pill", "New"));
  if (page.kind) title.append(make("span", "pill " + page.kind, page.kind));
  top.append(title, make("p", "", page.note));
  el.replaceChildren(top);
  if (page.facts) {
    const box = make("div", "facts"), art = make("div", "art"), list = make("dl");
    drawPicture(art, page);
    for (const [name, value] of page.facts.slice(0, 12)) {
      const one = make("div");
      one.append(make("dt", "", name), make("dd", "", value));
      list.append(one);
    }
    box.append(art, list);
    el.append(box);
  }
  const table = make("table", page.facts ? "" : "lanes"), pictured = page.rows.some(r => r.picture), head = make("tr");
  if (pictured) head.append(make("th", "thumb"));
  page.heads.forEach(h => head.append(make("th", "", h)));
  table.append(head);
  for (const r of page.rows) {
    const line = make("tr");
    if (pictured) { const cell = make("td", "thumb"), art = make("div", "art"); drawPicture(art, r); cell.append(art); line.append(cell); }
    r.cells.forEach((c, i) => { const cell = make("td", "", c); cell.dataset.head = page.heads[i]; if (!i && r.new) cell.append(make("span", "pill", "New")); line.append(cell); });
    table.append(line);
  }
  el.append(table);
}

// The newest or the nearest flight is at the top, as chosen. Others move as the order changes.
const still = matchMedia("(prefers-reduced-motion: reduce)");
function move(el, from, to) {
  const at = ([x, y]) => ({ transform: `translate(${x}px, ${y}px)` });
  return el.animate([at(from), at(to)], { duration: still.matches ? 0 : 1200, easing: "ease-in-out" });
}
let lastPage = 1;
// Every flight travels, by the same rules as paths() in direct.py: before all that stay, at the top; after them, at the bottom;
// in between, in from the right and out at the left. With nothing in common the whole page moves on or back.
function drawRows(rows, page = 1) {
  const old = [...slots.keys()], names = rows.map(p => p.hex), before = new Map([...slots].map(([hex, el]) => [hex, el.offsetTop]));
  const both = new Set(names.filter(hex => slots.has(hex))), tall = boardEl.offsetHeight, wide = boardEl.offsetWidth, ahead = page >= lastPage;
  lastPage = page;
  const away = (list, hex, coming, high) => {
    const k = list.indexOf(hex), first = list.findIndex(n => both.has(n)), last = list.findLastIndex(n => both.has(n));
    if (!both.size) return [0, ahead === coming ? tall : -tall];
    if (k < first) return [0, -first * high];
    if (k > last) return [0, (Math.max(1, Math.round(tall / high)) - 1 - last) * high];
    return [coming ? wide : -wide, 0];
  };
  for (const [hex, el] of slots) {
    if (both.has(hex)) continue;
    slots.delete(hex);
    const high = el.offsetHeight;
    el.style.cssText = `position: absolute; left: 0; right: 0; top: ${before.get(hex)}px; height: ${high}px`;
    move(el, [0, 0], away(old, hex, false, high)).onfinish = () => el.remove();
  }
  const kept = new Map(slots);
  slots.clear();
  let place = boardEl.firstChild;
  for (const p of rows) {
    const el = kept.get(p.hex) || document.createElement("div");
    if (el === place) place = place.nextSibling; else boardEl.insertBefore(el, place);
    slots.set(p.hex, el);
    el.dataset.flight = p.hex; el.tabIndex = 0; el.setAttribute("role", "link"); el.setAttribute("aria-label", `Details of ${p.flight}`);
    drawRow(el, p);
  }
  if (!before.size) return;
  for (const [hex, el] of slots) {
    const from = before.has(hex) ? [0, before.get(hex) - el.offsetTop] : away(names, hex, true, el.offsetHeight);
    if (from[0] || from[1]) move(el, from, [0, 0]);
  }
}

function draw(s) {
  drawLogbook(phone.matches ? null : s.logbook);   // the logbook is laid out for the main screen; phones have their own
  document.documentElement.style.setProperty("--rows", s.rows.length);
  wear(phone.matches ? s.theme : null);
  drawRows(s.rows.filter(Boolean), s.page);
  if (s.status === "starting") message("Starting up", "Flights appear in a few seconds.");
  else if (s.status === "settings") message("Set your location", s.problem
    || "Choose Admin at the bottom of this page.");
  else if (s.status === "no_data" && s.view !== "airport") message("No aircraft data", s.problem ? s.problem : s.feeder ? (s.feeder === "here" ? "The receiver software on this Pi has stopped sending data." : `The receiver at ${s.feeder} is not answering. Check that it is on.`)
    : s.mode === "receiver"
    ? "Check that the USB receiver is plugged in, then restart it: sudo systemctl restart readsb"
    : "The receiver and the online backup are both silent. Check the USB receiver and the Wi-Fi.");
  else if (!s.rows.some(Boolean)) {
    const n = s.panel.tracking;
    message(n ? `Hearing ${n} aircraft` : "Clear skies", !n ? "No aircraft heard right now." : s.show === "overhead"
      ? `None is within ${s.radius_mi} miles. To list them all, open Admin, then Display.` : "None has sent a position and height to list yet.");
  }
  else message();
  $("more").classList.toggle("code", !!s.notice);
  $("version").hidden = !!s.notice;   // on a narrow screen the pairing code needs its place
  set($("more"), s.notice ? s.notice : !s.extra ? "" : (s.turning ? `Page ${s.page} of ${s.pages}, ${s.order || "nearest"} first` : `${s.extra} more`) + (s.show === "overhead" ? ` within ${s.radius_mi} miles` : ""));
  set($("source"), s.status !== "ok" || !s.source || s.source === "receiver" ? "" : s.source === "demo" ? "Demo: invented flights" : `Online data from ${s.source}`);
  if (s.view === "airport" && s.source !== "demo") set($("source"), s.airport_online ? `Online data from ${s.airport_online}` : "");
  const byRadio = s.source !== "demo" && !["demo", "online", "flightradar24"].includes(s.mode);   // the same rule as frame() in board/direct.py
  const byEar = (!phone.matches && s.logbook || s.view === "stats" ? byRadio : s.view === "airport" ? s.airport_radio && s.source === "receiver" : s.status === "ok" && s.source === "receiver");
  $("radio").toggleAttribute("hidden", !byEar);
  $("live").hidden = !byEar || !!s.recorded;
}

function drawPanel(p) {
  set($("tracking"), String(p.tracking));
  set($("new-types"), String(p.new_types));
  const list = document.querySelector("footer dl"), counts = p.counts || [];
  while (list.children.length > 3 + counts.length) list.lastChild.remove();
  counts.forEach(([name, now, day], i) => {   // now, and in the last 24 hours
    const el = list.children[3 + i] || list.appendChild(make("div"));
    if (!el.firstChild) el.append(make("dt"), make("dd"), make("dd", "past"));
    set(el.children[0], name); set(el.children[1], now); set(el.children[2], `${day} in 24 h`);
  });
  list.style.setProperty("--counts", counts.map(([name]) => name.includes("/") ? "20fr" : "15fr").join(" ") || "0fr");
  $("codes").hidden = !p.codes || look.qr_codes === "off";
  set($("version"), p.version ? "v" + p.version : "");
  $("version").classList.toggle("aside", !$("codes").hidden && p.showing.length > 0);
  $("codes").classList.toggle("turns", look.qr_codes === "timed");
  for (const name of ["admin", "live"]) {
    $("qr-" + name).closest("figure").style.visibility = p.showing.includes(name) ? "" : "hidden";
    const el = $("qr-" + name), link = p.codes ? p.codes[name] : "";
    if (link && el.dataset.link !== link) { el.dataset.link = link; el.src = `qr/${name}.svg?${encodeURIComponent(link)}`; }
  }
}

// The decade styles are painted by the board itself. Wide screens show that picture; phones keep their own layout.
let painting = false;
function drawPainted(s) {
  const img = $("painted"), scope = s.view && s.view !== "list", on = s.picture && (scope || !phone.matches);
  drawAlarm(on ? null : s.alert);
  if (!on) { img.hidden = $("beam").hidden = true; drawLamps(null); return; }
  $("pairing").hidden = !s.notice;
  set($("pairing"), s.notice || "");
  if (painting) return;
  painting = true;
  fetch(`screen.jpg?${innerHeight > innerWidth ? (phone.matches ? "phone" : innerHeight < innerWidth * 1.55 ? "tablet" : "tall") : "wide"}&${Date.now()}`, { cache: "no-store" }).then(async r => {
    if (!r.ok) throw new Error(r.status);
    const beam = JSON.parse(r.headers.get("X-Beam") || "null"), live = JSON.parse(r.headers.get("X-Live") || "null"), was = img.src, next = new Image();
    next.src = URL.createObjectURL(await r.blob());
    await next.decode();
    if (live && !img.hidden) travel(live, img, next);
    img.src = next.src;
    await img.decode();
    if (was.startsWith("blob:")) URL.revokeObjectURL(was);
    img.hidden = false; drawBeam(beam); drawLamps(live);
  }).catch(() => { img.hidden = $("beam").hidden = true; drawLamps(null); }).finally(() => { painting = false; });
}

let foot = 0;     // the share of the picture that the panel along the bottom takes
let touch = [];   // where each flight is in the picture. watch.js opens them

// Where the picture is on the page: it is as large as fits, in the middle.
function room(img) {
  const k = Math.min(innerWidth / img.naturalWidth, innerHeight / img.naturalHeight), w = img.naturalWidth * k, h = img.naturalHeight * k;
  return { w, h, x: (innerWidth - w) / 2, y: (innerHeight - h) / 2 };
}
// The signs of the radio lie over the picture and show at the moment something comes in.
function drawLamps(live) {
  touch = live ? live.touch : []; foot = live ? live.foot : 0;
  const all = live ? live.signs : [], at = live && room($("painted"));
  while (lamps.length > all.length) lamps.pop().remove();
  all.forEach(([name, x, y, w, h, src], i) => {
    const el = lamps[i] || (lamps[i] = $("lamps").appendChild(new Image()));
    el.alt = ""; el.name = name;
    if (el.dataset.src !== src) el.src = el.dataset.src = src;
    el.style.cssText = `left:${at.x + x * at.w}px;top:${at.y + y * at.h}px;width:${w * at.w}px;height:${h * at.h}px`;
  });
  drawSpots();
}
// When flights change places in the picture, each one travels there, as on the display.
let moved = null, size = 0;
function travel(live, was, next) {
  const first = moved === null || size !== next.naturalWidth || was.naturalWidth !== next.naturalWidth, same = moved === live.moved;
  moved = live.moved; size = next.naturalWidth;
  if (first || same || still.matches || !live.moves.length) return;
  const at = room(next), W = next.naturalWidth, H = next.naturalHeight, layer = $("moving"), low = Math.max(...live.moves.map(([, y, , to, , h]) => Math.max(y < 1 ? y + h : 0, to < 1 ? to + h : 0)));
  layer.replaceChildren();
  layer.style.cssText = `left:${at.x}px;top:${at.y}px;width:${at.w}px;height:${Math.min(1, low) * at.h}px;background:${live.back}`;
  layer.hidden = false;
  const runs = live.moves.map(([x, y, tox, toy, w, h, stays]) => {
    const cut = document.createElement("canvas"), from = stays ? [tox, toy] : [x, y];
    cut.width = Math.round(w * W); cut.height = Math.round(h * H);
    cut.getContext("2d").drawImage(stays ? next : was, from[0] * W, from[1] * H, w * W, h * H, 0, 0, cut.width, cut.height);
    cut.style.cssText = `width:${w * at.w}px;height:${h * at.h}px`;
    layer.append(cut);
    return move(cut, [x * at.w, y * at.h], [tox * at.w, toy * at.h]).finished;
  });
  Promise.allSettled(runs).then(() => { layer.hidden = true; layer.replaceChildren(); });
}

// The picture comes once a second, so the browser turns the radar's beam itself.
function drawBeam(b) {
  const el = $("beam"), img = $("painted");
  el.hidden = !b;
  if (!b) return;
  const k = Math.min(innerWidth / img.naturalWidth, innerHeight / img.naturalHeight), w = img.naturalWidth * k, h = img.naturalHeight * k;
  const r = b.r * w, [red, green, blue] = b.color, tone = a => `rgb(${red} ${green} ${blue} / ${a})`;
  el.style.cssText = `left:${(innerWidth - w) / 2 + b.x * w - r}px;top:${(innerHeight - h) / 2 + b.y * h - r}px;width:${2 * r}px;height:${2 * r}px`;
  el.style.background = `conic-gradient(${tone(0)} ${360 - b.tail * 2}deg, ${tone(.12)} ${360 - b.tail}deg, ${tone(.42)} 360deg)`;
  if (!el.getAnimations().length) el.animate([{ rotate: "0deg" }, { rotate: "360deg" }], { duration: b.turn_s * 1000, iterations: Infinity }).startTime = document.timeline.currentTime - Date.now() % (b.turn_s * 1000);
}

let misses = 0;
async function tick() {
  try {
    const r = await fetch("api/board", { cache: "no-store" });
    if (!r.ok) throw new Error(r.status);
    const s = await r.json();
    look = s.look || {};
    draw(s);
    drawPanel(s.panel);
    listen();
    drawPainted(s);
    misses = 0;
  } catch (e) {
    if (++misses === 10) {
      drawRows([]);
      message("The board program has stopped", "It restarts by itself. If this stays, run: sudo systemctl restart flight-board");
    }
  }
  const now = new Date();
  set($("clock"), now.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit", hourCycle: look.clock_hours === "24" ? "h23" : "h12" }));
  set($("date"), now.toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric" }));
  setTimeout(tick, 1000);
}
addEventListener("DOMContentLoaded", tick);   // once watch.js is there too
