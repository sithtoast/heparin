"use strict";
const numbers = { streams: "streams", cushion: "cushion", rewind: "rewind", mbit: "mbit", refresh_hours: "hours", port: "port", keep_free: "keep_free", before: "before", after: "after" };
const checks = { convert: "convert", network: "network", manage_from_network: "manage", stay_awake: "stay_awake", guide_channel: "guide_channel" };
const lists = { guides: "guides", groups: "groups" };
let kept = null, mark = "";

const lines = text => text.split("\n").map(s => s.trim()).filter(Boolean);

/** The fields of one folder with films. */
function folder(f = { path: "", name: "", shuffle: false, number: 0 }) {
  const n = folder.count = (folder.count || 0) + 1, box = make("fieldset", { class: "folder" });
  const path = make("input", { id: `path${n}`, autocomplete: "off", autocapitalize: "none", spellcheck: "false", placeholder: "~/Movies/Films", required: true }); path.value = f.path;
  const name = make("input", { id: `name${n}`, autocomplete: "off", placeholder: "The folder's name" }); name.value = f.name;
  const shuffle = make("input", { type: "checkbox", id: `shuffle${n}` }); shuffle.checked = f.shuffle;
  const legend = make("legend", { text: f.name || "New folder" });
  box.append(legend, make("label", { for: path.id, text: "Folder" }), path, make("label", { for: name.id, text: "Name of the channel" }), name,
    make("label", { class: "check" }, shuffle, document.createTextNode(" In no particular order, instead of by name")), make("p", { class: "state", role: "status" }),
    make("button", { type: "button", text: "Remove", "aria-label": `Remove ${f.name || "this folder"}`, onclick: () => { box.remove(); changed(); $("add").focus(); } }));
  box.value = () => ({ path: path.value.trim(), name: name.value.trim(), shuffle: shuffle.checked, number: f.number });
  box.path = f.path; $("folders").append(box);
  return path;
}
const folders = () => [...$("folders").children];

/** What's in the fields. */
function read() {
  const s = { playlist: $("playlist").value.trim(), recordings: $("recordings").value.trim(), guide_music: $("guide_music").value.trim() };
  for (const [k, id] of Object.entries(lists)) s[k] = lines($(id).value);
  for (const [k, id] of Object.entries(numbers)) s[k] = $(id).valueAsNumber;
  for (const [k, id] of Object.entries(checks)) s[k] = $(id).checked;
  s.folders = folders().map(f => f.value());
  return s;
}
function fill(s) {
  $("playlist").value = s.playlist; $("recordings").value = s.recordings; $("guide_music").value = s.guide_music;
  for (const [k, id] of Object.entries(lists)) { $(id).value = s[k].join("\n"); $(id).rows = Math.min(8, Math.max(2, s[k].length + 1)); }
  for (const [k, id] of Object.entries(numbers)) $(id).value = s[k];
  for (const [k, id] of Object.entries(checks)) $(id).checked = s[k];
  $("folders").replaceChildren(); for (const f of s.folders) folder(f);
  changed();
}

const same = (a, b) => Object.keys(a).every(k => JSON.stringify(a[k]) === JSON.stringify(b[k]));
const dirty = () => kept !== null && !same(read(), kept);
function changed() {
  const d = dirty();
  $("save").disabled = $("undo").disabled = !d;
  $("manage").disabled = !$("network").checked; $("guide_music").disabled = !$("guide_channel").checked;
  if (d) say("");
}
function say(text, wrong) { $("says").textContent = text; $("says").classList.toggle("wrong", !!wrong); }

async function load() {
  let got;
  try {
    const r = await fetch("/api/settings");
    if (r.status === 403) { $("locked").hidden = false; return; }
    if (!r.ok) throw new Error(`the server said ${r.status}`);
    got = await r.json();
  } catch (e) { $("form").hidden = false; say(`The settings can't be loaded: ${e.message}`, true); setTimeout(load, 5000); return; }
  $("form").hidden = false;
  mark = got.mark; $("file").textContent = got.file; $("version").textContent = got.version;
  $("notes").hidden = !got.wrong;
  if (got.wrong) $("notes").replaceChildren(make("li", { text: `The file has a mistake: ${got.wrong}. These are the settings from before; saving puts them in its place.` }));
  $("where").hidden = !(got.addresses || []).length;
  $("where").replaceChildren(document.createTextNode("In a browser on a phone, tablet or TV, open "), ...(got.addresses || []).flatMap((a, i) => [i ? document.createTextNode(" or ") : null, make("code", { text: a })]).filter(Boolean), document.createTextNode(". Other players take the playlist from the Channels page."));
  kept = got.settings; fill(kept); say("");
  if (!kept.playlist && !kept.folders.length) { $("result").textContent = "Put in your playlist to get your channels, or add a folder with films below."; $("playlist").focus(); } else follow();
}

/** Says what came of reading the playlist, and while it's at it. */
async function follow() {
  clearTimeout(follow.timer);
  let s;
  try { s = await get("/status"); } catch { follow.timer = setTimeout(follow, 2000); return; }
  const r = s.refresh, box = $("result"), n = x => x.toLocaleString();
  for (const f of folders()) films(f.querySelector(".state"), f.path && (r.folders || []).find(x => x.path === f.path), s.refreshing);
  if (s.refreshing) box.replaceChildren(document.createTextNode(kept.playlist ? "Reading the playlist and the guide\u2026" : "Looking at the folders\u2026"));
  else {
    const all = [];
    if (r.ok) all.push(make("span", { text: `${n(r.channels + r.hidden)} channels, ${n(r.with_guide)} of the ${n(r.channels)} shown have a guide. ` }), make("a", { href: "/channels", text: "Choose channels" }));
    for (const t of r.notes) all.push(make("span", { class: "note", text: t[0].toUpperCase() + t.slice(1) + "." }));
    box.replaceChildren(...all);
  }
  follow.timer = setTimeout(follow, s.refreshing ? 700 : 15000);
}

/** Says what's in a folder. */
function films(box, f, busy) {
  if (!f) { box.textContent = busy && box.parentNode.path ? "Looking at its files\u2026" : ""; return; }
  const n = x => x.toLocaleString(), hours = Math.round(f.seconds / 3600), text = [];
  if (f.films) text.push(`${n(f.films)} ${f.films === 1 ? "film or episode" : "films and episodes"}, ${hours ? `${n(hours)} ${hours === 1 ? "hour" : "hours"}` : `${Math.max(1, Math.round(f.seconds / 60))} min`}.`);
  if (f.left) text.push(`${n(f.left)} more to look at.`);
  if (f.why) text.push(f.why[0].toUpperCase() + f.why.slice(1) + ".");
  if (f.others) text.push(`${n(f.others)} of a kind that can't be read, such as AVI or TS.`);
  const open = !!box.querySelector("details[open]");
  box.replaceChildren(make("span", { text: text.join(" ") }), f.outs ? make("details", { open }, make("summary", { text: `${n(f.outs)} can't be shown` }), make("ul", {}, ...f.out.map(t => make("li", { text: t })), f.outs > f.out.length ? make("li", { text: `and ${n(f.outs - f.out.length)} more` }) : null)) : "");
}

async function save() {
  for (const e of $("form").elements) if (!e.checkValidity()) {
    // It could be in the part that's folded away.
    const d = e.closest("details"); if (d) d.open = true;
    e.reportValidity(); return;
  }
  const s = read(), was = kept;
  $("save").disabled = $("undo").disabled = true; say("Saving\u2026");
  try {
    const r = await fetch("/api/settings", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ mark, settings: s }) });
    if (!r.ok) throw new Error((await r.text()).trim() || `the server said ${r.status}`);
  } catch (e) { changed(); say(`Not saved: ${e.message}`, true); return; }
  kept = s;
  if (s.port !== was.port) {
    say(`Saved. This page moves to port ${s.port}\u2026`);
    setTimeout(() => { location.href = `http://${location.hostname}:${s.port}/settings`; }, 1500);
    return;
  }
  await load();
  const later = ["cushion", "rewind", "convert", "mbit", "guide_music"].some(k => s[k] !== was[k]);
  say(later ? "Saved. A channel that's playing now changes when it's next started." : "Saved.");
}

$("form").addEventListener("input", changed);
$("add").addEventListener("click", () => { folder().focus(); changed(); });
$("form").addEventListener("submit", e => { e.preventDefault(); if (dirty()) save(); });
$("undo").addEventListener("click", () => fill(kept));
window.addEventListener("beforeunload", e => { if (dirty()) e.preventDefault(); });
load();
