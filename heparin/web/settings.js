"use strict";
const numbers = { streams: "streams", cushion: "cushion", rewind: "rewind", mbit: "mbit", refresh_hours: "hours", port: "port", keep_free: "keep_free", before: "before", after: "after" };
const checks = { convert: "convert", network: "network", manage_from_network: "manage", stay_awake: "stay_awake", guide_channel: "guide_channel", guide_picture: "guide_picture" };
const lists = { guides: "guides", groups: "groups" };
let kept = null, mark = "";

const lines = text => text.split("\n").map(s => s.trim()).filter(Boolean);

/** What's in the fields. */
function read() {
  // What has a page of its own stays as it is.
  const s = { ...kept, playlist: $("playlist").value.trim(), recordings: $("recordings").value.trim(), guide_music: $("guide_music").value.trim(), look: $("look").value, guide_look: $("guide_look").value, theme: $("theme").value };
  for (const [k, id] of Object.entries(lists)) s[k] = lines($(id).value);
  for (const [k, id] of Object.entries(numbers)) s[k] = $(id).valueAsNumber;
  for (const [k, id] of Object.entries(checks)) s[k] = $(id).checked;
  return s;
}
function fill(s) {
  $("playlist").value = s.playlist; $("recordings").value = s.recordings; $("guide_music").value = s.guide_music; $("look").value = s.look; $("guide_look").value = s.guide_look; $("theme").value = s.theme;
  for (const [k, id] of Object.entries(lists)) { $(id).value = s[k].join("\n"); $(id).rows = Math.min(8, Math.max(2, s[k].length + 1)); }
  for (const [k, id] of Object.entries(numbers)) $(id).value = s[k];
  for (const [k, id] of Object.entries(checks)) $(id).checked = s[k];
  changed();
}

const same = (a, b) => Object.keys(a).every(k => JSON.stringify(a[k]) === JSON.stringify(b[k]));
const dirty = () => kept !== null && !same(read(), kept);
function changed() {
  const d = dirty();
  if (kept) dress($("theme").value);
  $("save").disabled = $("undo").disabled = !d;
  $("manage").disabled = !$("network").checked; $("guide_music").disabled = $("guide_picture").disabled = $("guide_look").disabled = !$("guide_channel").checked;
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
  if (!kept.playlist && !kept.folders.length) { $("result").textContent = "Put in your playlist to get your channels, or make channels of your own films under My channels."; $("playlist").focus(); } else follow();
}

/** Says what came of reading the playlist, and while it's at it. */
async function follow() {
  clearTimeout(follow.timer);
  let s;
  try { s = await get("/status"); } catch { follow.timer = setTimeout(follow, 2000); return; }
  const r = s.refresh, box = $("result"), n = x => x.toLocaleString();
  if (s.refreshing) box.replaceChildren(document.createTextNode(kept.playlist ? "Reading the playlist and the guide\u2026" : "Looking at the folders\u2026"));
  else {
    const all = [];
    if (r.ok) all.push(make("span", { text: `${n(r.channels + r.hidden)} channels, ${n(r.with_guide)} of the ${n(r.channels)} shown have a guide. ` }), make("a", { href: "/channels", text: "Choose channels" }));
    for (const t of r.notes) all.push(make("span", { class: "note", text: t[0].toUpperCase() + t.slice(1) + "." }));
    box.replaceChildren(...all);
  }
  follow.timer = setTimeout(follow, s.refreshing ? 700 : 15000);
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
  const later = ["cushion", "rewind", "convert", "mbit", "guide_music", "guide_picture"].some(k => s[k] !== was[k]);
  say(later ? "Saved. A channel that's playing now changes when it's next started." : "Saved.");
}

$("form").addEventListener("input", changed);
$("form").addEventListener("submit", e => { e.preventDefault(); if (dirty()) save(); });
$("undo").addEventListener("click", () => fill(kept));
window.addEventListener("beforeunload", e => { if (dirty()) e.preventDefault(); });
load();
