"use strict";
const numbers = { streams: "streams", cushion: "cushion", rewind: "rewind", mbit: "mbit", refresh_hours: "hours", port: "port", keep_free: "keep_free", before: "before", after: "after" };
const checks = { convert: "convert", player_icons: "player_icons", network: "network", manage_from_network: "manage", tuner: "tuner", stay_awake: "stay_awake", guide_channel: "guide_channel", guide_picture: "guide_picture" };
const lists = { guides: "guides", groups: "groups" };
let kept = null, mark = "";

const lines = text => text.split("\n").map(s => s.trim()).filter(Boolean);

/** Covers the addresses in a field, as they often have a password, until someone presses Show. A new one can be seen until it's saved. */
function veil(field, what) {
  const has = () => field.value.includes("://"), button = make("button", { type: "button", "aria-controls": field.id, onclick: () => set(!field.classList.contains("covered")) });
  const set = on => { field.classList.toggle("covered", on); button.textContent = on ? "Show" : "Hide"; button.setAttribute("aria-label", `${on ? "Show" : "Hide"} ${what}`); button.hidden = !has(); };
  field.addEventListener("input", () => { if (has()) button.hidden = false; else set(false); });
  field.cover = () => set(has());
  const box = make("div", { class: "veil" }); field.replaceWith(box); box.append(field, button); field.cover();
  return box;
}

/** The fields for one more playlist. */
function another(p) {
  const n = another.count = (another.count || 0) + 1, area = (v, id) => { const t = make("textarea", { id, rows: Math.min(8, Math.max(2, v.length + 1)), autocomplete: "off", autocapitalize: "none", spellcheck: "false", "aria-describedby": `${id}help` }); t.value = v.join("\n"); return t; };
  const name = make("input", { id: `name${n}`, autocomplete: "off", maxlength: 100, value: p.name, placeholder: "Such as the provider's name" });
  const from = make("input", { id: `from${n}`, autocomplete: "off", autocapitalize: "none", spellcheck: "false", inputmode: "url", required: "", value: p.playlist });
  const guides = area(p.guides, `guides${n}`), groups = area(p.groups, `groups${n}`);
  const streams = make("input", { id: `streams${n}`, type: "number", min: 0, max: 1000, step: 1, required: "", value: p.streams, "aria-describedby": `streams${n}help` });
  const title = make("legend", { text: p.name || "Another playlist" });
  name.addEventListener("input", () => { title.textContent = name.value.trim() || "Another playlist"; });
  const box = make("fieldset", { class: "folder" }, title,
    make("label", { for: name.id, text: "Name" }), name,
    make("label", { for: from.id, text: "Playlist" }), veil(from, "the address of the playlist"),
    make("label", { for: guides.id, text: "TV guide" }), veil(guides, "the addresses of the guides"), make("p", { id: `${guides.id}help`, text: "Leave it empty to use the guide that this playlist names. What isn't in it is looked for in the other guides." }),
    make("label", { for: streams.id, text: "Channels at the same time" }), streams, make("p", { id: `${streams.id}help`, text: "Counted for this playlist alone. 0 means no limit." }),
    make("label", { for: groups.id, text: "Only these groups" }), groups, make("p", { id: `${groups.id}help`, text: "One on each line. Leave it empty for all of them." }),
    make("button", { type: "button", text: "Remove this playlist", onclick: () => { box.remove(); changed(); $("add").focus(); } }));
  box.what = () => ({ ...p, name: name.value.trim(), playlist: from.value.trim(), guides: lines(guides.value), groups: lines(groups.value), streams: streams.valueAsNumber });
  return box;
}

/** What's in the fields. */
function read() {
  // What has a page of its own stays as it is.
  const s = { ...kept, playlist: $("playlist").value.trim(), recordings: $("recordings").value.trim(), guide_music: $("guide_music").value.trim(), look: $("look").value, guide_look: $("guide_look").value, theme: $("theme").value };
  s.more_playlists = [...$("more").children].map(b => b.what());
  for (const [k, id] of Object.entries(lists)) s[k] = lines($(id).value);
  for (const [k, id] of Object.entries(numbers)) s[k] = $(id).valueAsNumber;
  for (const [k, id] of Object.entries(checks)) s[k] = $(id).checked;
  return s;
}
function fill(s) {
  $("playlist").value = s.playlist; $("recordings").value = s.recordings; $("guide_music").value = s.guide_music; $("look").value = s.look; $("guide_look").value = s.guide_look; $("theme").value = s.theme;
  $("more").replaceChildren(...s.more_playlists.map(another));
  for (const [k, id] of Object.entries(lists)) { $(id).value = s[k].join("\n"); $(id).rows = Math.min(8, Math.max(2, s[k].length + 1)); }
  $("playlist").cover(); $("guides").cover();
  for (const [k, id] of Object.entries(numbers)) $(id).value = s[k];
  for (const [k, id] of Object.entries(checks)) $(id).checked = s[k];
  changed();
}

veil($("playlist"), "the address of the playlist"); veil($("guides"), "the addresses of the guides");

const same = (a, b) => Object.keys(a).every(k => JSON.stringify(a[k]) === JSON.stringify(b[k]));
const dirty = () => kept !== null && !same(read(), kept);
function changed() {
  const d = dirty();
  if (kept) dress($("theme").value);
  $("save").disabled = $("undo").disabled = !d;
  $("groupsmore").hidden = !$("more").children.length;
  $("manage").disabled = !$("network").checked; $("guide_music").disabled = $("guide_picture").disabled = $("guide_look").disabled = !$("guide_channel").checked;
  if (d) say("");
}
function say(text, wrong) { $("says").textContent = text; $("says").classList.toggle("wrong", !!wrong); }

/** What this is and what it runs on. It's also what helps when something is wrong. */
function about(got) {
  const v = got.video, m = got.made, list = x => x.map(([name, version]) => `${name} ${version}`).join(", ");
  const and = x => x.length > 1 ? `${x.slice(0, -1).join(", ")} and ${x.at(-1)}` : x[0];
  // macOS does MPEG-2 itself, without the chip.
  const reads = got.on_mac ? v.decodes.filter(x => x !== "MPEG-2") : v.decodes;
  const rows = [["Heparin", got.version], ["Video chip", got.converts ? v.what || "The Mac\u2019s" : `None in use: ${v.what || "it isn\u2019t known why"}`]];
  if (v.driver) rows.push(["Its driver", v.driver]);
  if (reads.length) rows.push(["It decodes", and(reads)]);
  if (v.encodes.length) rows.push(["It encodes", and(v.encodes)]);
  rows.push(["Made with", `Blood ${m.blood}`], ["Blood packages", list(m.packages)], ["Parts of Heparin", list(m.parts)], ["Settings file", got.file]);
  $("about").replaceChildren(...rows.flatMap(([a, b]) => [make("dt", { text: a }), make("dd", { text: b })]));
}

async function load() {
  let got;
  try {
    const r = await fetch("/api/settings");
    if (r.status === 403) { closed($("locked")); return; }
    if (!r.ok) throw new Error(`the server said ${r.status}`);
    got = await r.json();
  } catch (e) { $("form").hidden = false; say(`The settings can't be loaded: ${e.message}`, true); setTimeout(load, 5000); return; }
  $("form").hidden = false;
  mark = got.mark; about(got);
  $("notes").hidden = !got.wrong;
  if (got.wrong) $("notes").replaceChildren(make("li", { text: `The file has a mistake: ${got.wrong}. These are the settings from before; saving puts them in its place.` }));
  // What doesn't matter here isn't shown, but the file keeps it.
  const has = { converts: got.converts, mac: got.on_mac, port: !got.contained };
  for (const e of document.querySelectorAll("[data-needs]")) e.hidden = !has[e.dataset.needs];
  if (got.vault) { $("recordings").placeholder = got.vault; $("recordingshelp").textContent = "Leave it empty for the usual one. Recordings that are there already stay where they are."; }
  $("leave").hidden = got.near || !got.locked;
  $("settingshelp").textContent = got.locked ? "That covers the Channels and Recordings pages. For Settings, they need the password." : "That covers the Channels and Recordings pages. Settings stay on this computer.";
  $("where").hidden = !(got.addresses || []).length;
  $("where").replaceChildren(document.createTextNode("In a browser on a phone, tablet or TV, open "), ...(got.addresses || []).flatMap((a, i) => [i ? document.createTextNode(" or ") : null, make("code", { text: a })]).filter(Boolean), document.createTextNode(". Other players take the playlist from the Channels page."));
  kept = got.settings; fill(kept); tuned(got); say("");
  if (!kept.playlist && !kept.more_playlists.length && !kept.folders.length) { $("result").textContent = `Put in your playlist to get your channels${got.converts ? ", or make channels of your own films under My channels" : ""}.`; $("playlist").focus(); } else follow();
}

/** What to put into Plex, once the tuner is on. */
function tuned(got) {
  $("tuned").hidden = !got.settings.tuner;
  if (!got.settings.tuner) return;
  // One that begins with 169.254 is only for a cable between two devices.
  const n = got.tuned, some = (got.addresses || []).filter(a => !a.startsWith("http://169.254.")), all = some.length ? some : [`http://127.0.0.1:${got.settings.port}`], codes = f => all.map(a => make("code", { text: f(a) }));
  $("tunedcount").classList.toggle("wrong", !n || n > MOST_FOR_PLEX);
  $("tunedcount").replaceChildren(document.createTextNode(!n ? "No channel is chosen for Plex yet. " : `Plex gets ${n.toLocaleString()} ${n === 1 ? "channel" : "channels"}, and can have ${got.tuners} on at once. ` + (n > MOST_FOR_PLEX ? `It's said to manage only about ${MOST_FOR_PLEX}, so choose fewer if some are missing. ` : "")), make("a", { href: "/channels", text: "Choose channels for Plex" }));
  $("tunedwhere").replaceChildren(make("dt", { text: all.length > 1 ? "The tuner, at one of these addresses" : "Address of the tuner" }), make("dd", {}, ...codes(a => a.replace(/^https?:\/\//, ""))), make("dt", { text: all.length > 1 ? "Its guide, at the same one" : "Address of its guide" }), make("dd", {}, ...codes(a => `${a}/tuner.xml`)));
  if (got.near && !got.settings.network) $("tunedwhere").append(make("dt", { text: "Only for this computer" }), make("dd", { text: "Other devices can\u2019t watch, so Plex has to run on this one." }));
}

/** Says what came of reading the playlist, and while it's at it. */
async function follow() {
  clearTimeout(follow.timer);
  let s;
  try { s = await get("/status"); } catch { follow.timer = setTimeout(follow, 2000); return; }
  const r = s.refresh, box = $("result"), n = x => x.toLocaleString();
  if (s.refreshing) box.replaceChildren(document.createTextNode(kept.playlist || kept.more_playlists.length ? "Reading playlists and guides\u2026" : "Looking at the folders\u2026"));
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
$("add").addEventListener("click", () => {
  const box = another({ name: "", playlist: "", guides: [], groups: [], streams: 0, tag: "" });
  $("more").append(box); changed(); box.querySelector("input").focus();
});
$("leave").addEventListener("click", async () => { try { await send("/api/enter", {}); kept = null; location.href = "/"; } catch (e) { say(e.message, true); } });
window.addEventListener("beforeunload", e => { if (dirty()) e.preventDefault(); });
load();
