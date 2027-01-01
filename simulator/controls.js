"use strict";
{
  /* The simulator's buttons. Every choice goes through the same settings as on a real board. */
  const $ = id => document.getElementById(id), set = $("sim-set"), KEEP = "flight-board-simulator";
  const VIEWS = [["list", "List"], ["radar", "Radar"], ["airspace", "3D"], ["airport", "Airport"], ["stats", "Stats"]];
  const PLACES = [["Atlanta", 33.6407, -84.4277], ["New York", 40.7128, -74.006], ["Los Angeles", 34.0522, -118.2437], ["Chicago", 41.8781, -87.6298], ["London", 51.5074, -.1278], ["Tokyo", 35.6762, 139.6503]];
  const PICKS = ["style", "mode", "palette", "light", "distance_unit", "altitude_unit", "speed_unit", "temperature_unit"];
  const KEPT = ["view", ...PICKS];
  let now = null, kept = {};
  try { kept = JSON.parse(localStorage.getItem(KEEP)) || {}; } catch (e) { /* this browser keeps nothing */ }
  const tell = (id, words) => { $(id).textContent = words || ""; };

  async function change(body, where = "sim-told") {
    const problem = await sim.set("settings", body);
    tell(where, problem);
    await learn();
    if (!problem) {
      const l = now.location;
      kept = { ...Object.fromEntries(KEPT.map(k => [k, now.look[k]])), latitude: l.lat, longitude: l.lon, area_miles: l.area_mi || "auto" };
      try { localStorage.setItem(KEEP, JSON.stringify(kept)); } catch (e) { /* as above */ }
    }
    return !problem;
  }
  async function learn() {
    now = await sim.about();
    const { look, location: l, choices } = now;
    $("sim-views").querySelectorAll("[data-view]").forEach(b => { b.hidden = b.dataset.view === "airport" && now.home !== "ATL"; b.setAttribute("aria-pressed", String(b.dataset.view === look.view)); });
    $("sim-places").querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", String(Number(b.dataset.lat) === l.lat && Number(b.dataset.lon) === l.lon)));
    if (!set.contains(document.activeElement) || document.activeElement.tagName !== "INPUT") { $("sim-lat").value = l.lat; $("sim-lon").value = l.lon; }
    $("sim-area").value = String(l.area_mi || "auto");
    for (const k of PICKS) {
      const el = $(`sim-${k}`), list = k === "palette" ? now.palettes[look.style].map((name, i) => [String(i + 1), name]) : choices[k][1], key = JSON.stringify(list);
      if (el.dataset.key !== key) { el.dataset.key = key; el.replaceChildren(...list.map(([v, words]) => new Option(words, v))); }
      el.value = look[k];
    }
    $("sim-drill").textContent = now.practice ? "End the practice emergency" : "Practice emergency";
  }

  $("sim-views").insertAdjacentHTML("afterbegin", VIEWS.map(([k, words]) => `<button id="sim-view-${k}" data-view="${k}" aria-pressed="false">${words}</button>`).join(""));
  $("sim-places").innerHTML = PLACES.map(([name, lat, lon]) => `<button data-lat="${lat}" data-lon="${lon}" aria-pressed="false">${name}</button>`).join("");
  $("sim-picks").innerHTML = [["style", "Style"], ["palette", "Colors"], ["mode", "Amount of detail"], ["light", "Day or night"], ["distance_unit", "Distance"], ["altitude_unit", "Altitude"], ["speed_unit", "Speed"], ["temperature_unit", "Temperature"]]
    .map(([k, words]) => `<label>${words}<select id="sim-${k}" data-pick="${k}"></select></label>`).join("");
  $("sim-views").onclick = e => { const b = e.target.closest("[data-view]"); if (b) { change({ view: b.dataset.view }); scrollTo(0, 0); } };
  // board.js and watch.js open the recorder when the mouse rests at the bottom edge. This row is not that edge.
  $("sim-views").addEventListener("mousemove", e => { e.stopPropagation(); away(); });
  $("sim-open").onclick = () => set.showModal();
  $("sim-close").onclick = () => set.close();
  set.onclick = e => { if (e.target === set) set.close(); };
  $("sim-places").onclick = e => { const b = e.target.closest("button"); if (b) { $("sim-lat").blur(); change({ latitude: b.dataset.lat, longitude: b.dataset.lon }, "sim-placed"); } };
  $("sim-where").onsubmit = e => { e.preventDefault(); document.activeElement.blur(); change({ latitude: $("sim-lat").value, longitude: $("sim-lon").value, area_miles: $("sim-area").value }, "sim-placed").then(ok => { if (ok) set.close(); }); };
  $("sim-area").onchange = () => change({ area_miles: $("sim-area").value }, "sim-placed");
  $("sim-picks").onchange = e => change({ [e.target.dataset.pick]: e.target.value });
  $("sim-drill").onclick = async () => { tell("sim-told", await sim.set("drill", { end: now.practice })); await learn(); if (now.practice) set.close(); };

  sim.onprogress = p => { $("sim-bar").value = p; if (p === 1) $("sim-step").textContent = "Starting the board"; };
  sim.onfail = words => { $("sim-step").textContent = `The simulator could not start in this browser. Reload the page to try again. (${words})`; $("sim-bar").hidden = true; };
  (async () => {
    await learn();
    const wanted = Object.fromEntries(Object.entries(kept).filter(([k]) => [...KEPT, "latitude", "longitude", "area_miles"].includes(k)));
    if (Object.keys(wanted).length) await change(wanted);
    $("sim-wait").remove();
  })();
}
