"use strict";
const numbers = { streams: "streams", cushion: "cushion", rewind: "rewind", mbit: "mbit", refresh_hours: "hours", port: "port", keep_free: "keep_free", before: "before", after: "after" };
const checks = { convert: "convert", network: "network", manage_from_network: "manage", stay_awake: "stay_awake", guide_channel: "guide_channel", guide_picture: "guide_picture" };
const lists = { guides: "guides", groups: "groups" };
let kept = null, mark = "";

const lines = text => text.split("\n").map(s => s.trim()).filter(Boolean);

const two = n => String(n).padStart(2, "0"), onClock = m => `${two(Math.floor(m / 60) % 24)}:${two(m % 60)}`, minutes = t => +t.slice(0, 2) * 60 + +t.slice(3);
const dayName = new Intl.DateTimeFormat(undefined, { weekday: "short" }), WEEK = [...Array(7)].map((_, k) => new Date(2024, 0, 1 + k));

/** A list to choose from, with a value that isn't in it, too, if someone wrote that into the file. */
function choice(id, options, value) {
  const e = make("select", { id });
  if (!options.some(o => o[0] === value)) options = [...options, [value, `${value} min`]];
  e.append(...options.map(([v, text]) => make("option", { value: v, text })));
  e.value = value; return e;
}
/** Something with a time of its own. */
function slot(list, t = { show: "", days: 127, start: 1200, length: 0, only: true }) {
  const n = slot.count = (slot.count || 0) + 1, box = make("fieldset", { class: "slot" });
  const show = make("input", { id: `show${n}`, list, autocomplete: "off", placeholder: "Whatever is next" }); show.value = t.show;
  const from = make("input", { type: "time", id: `from${n}`, required: true }); from.value = onClock(t.start);
  const to = make("input", { type: "time", id: `to${n}` }); to.value = t.length ? onClock(t.start + t.length) : "";
  const only = make("input", { type: "checkbox" }); only.checked = t.only;
  const days = WEEK.map((d, k) => { const e = make("input", { type: "checkbox", value: 1 << k }); e.checked = !!(t.days >> k & 1); return e; });
  const day = () => days.reduce((s, e) => s + (e.checked ? +e.value : 0), 0);
  const check = () => days[0].setCustomValidity(day() ? "" : "Choose at least one day.");
  box.append(make("legend", { text: t.show || "New time" }), make("label", { for: show.id, text: "Show or folder" }), show,
    make("div", { class: "days", role: "group", "aria-label": "Days" }, ...days.map((e, k) => make("label", {}, e, make("span", { text: dayName.format(WEEK[k]) })))),
    make("div", { class: "times" }, make("label", {}, document.createTextNode("From "), from), make("label", {}, document.createTextNode("Until "), to)),
    make("p", { text: "Without an end it's one film or episode. With one, it's as many as fit, for a marathon." }),
    make("label", { class: "check" }, only, document.createTextNode(" Only at its times")),
    make("button", { type: "button", text: "Remove this time", onclick: () => { const next = box.parentNode.nextElementSibling; box.remove(); changed(); next.focus(); } }));
  box.addEventListener("input", check);
  box.value = () => ({ show: show.value.trim(), days: day(), start: minutes(from.value || "00:00"), length: to.value ? (minutes(to.value) - minutes(from.value || "00:00") + 1440) % 1440 || 1440 : 0, only: only.checked });
  return box;
}

/** The fields of one folder with films. */
function folder(f = { path: "", name: "", shuffle: false, number: 0, every: 0, trailers: "", breaks: 0, break_length: 2, more: [], slots: [], logo: "", corner: false }) {
  const n = folder.count = (folder.count || 0) + 1, box = make("fieldset", { class: "folder" });
  const path = make("input", { id: `path${n}`, autocomplete: "off", autocapitalize: "none", spellcheck: "false", placeholder: "~/Movies/Films", required: true }); path.value = f.path;
  const name = make("input", { id: `name${n}`, autocomplete: "off", placeholder: "The folder's name" }); name.value = f.name;
  const shuffle = make("input", { type: "checkbox", id: `shuffle${n}` }); shuffle.checked = f.shuffle;
  const legend = make("legend", { text: f.name || "New folder" });
  box.append(legend, make("label", { for: path.id, text: "Folder" }), path, make("label", { for: name.id, text: "Name of the channel" }), name,
    make("label", { class: "check" }, shuffle, document.createTextNode(" In no particular order, instead of by name")), make("p", { class: "state", role: "status" }));
  const more = make("textarea", { id: `more${n}`, rows: Math.min(8, Math.max(2, f.more.length + 1)), autocapitalize: "none", spellcheck: "false", placeholder: "~/Movies/Another show" }); more.value = f.more.join("\n");
  const names = make("datalist", { id: `names${n}` }), times = make("div", { class: "slots" }, ...f.slots.map(t => slot(names.id, t)));
  const every = choice(`every${n}`, [[0, "Right after the one before"], [5, "Every 5 minutes"], [10, "Every 10 minutes"], [15, "Every quarter of an hour"], [30, "On the hour and half hour"], [60, "On the hour"]], f.every);
  const ads = make("input", { id: `ads${n}`, autocomplete: "off", autocapitalize: "none", spellcheck: "false", placeholder: "~/Movies/Retro ads" }); ads.value = f.trailers;
  const breaks = choice(`breaks${n}`, [[0, "Never"], ...[8, 10, 12, 15, 20, 30, 45].map(x => [x, `About every ${x} minutes`])], f.breaks);
  const long = choice(`long${n}`, [1, 2, 3, 4, 5].map(x => [x, `Up to ${x} ${x === 1 ? "minute" : "minutes"}`]), f.break_length);
  const logo = make("input", { id: `logo${n}`, autocomplete: "off", autocapitalize: "none", spellcheck: "false", placeholder: "logo.png in the folder" }); logo.value = f.logo;
  const corner = make("input", { type: "checkbox" }); corner.checked = f.corner;
  const free = () => { breaks.disabled = !ads.value.trim(); long.disabled = breaks.disabled || breaks.value === "0"; };
  ads.addEventListener("input", free); breaks.addEventListener("input", free); free();
  box.append(
    make("details", { open: f.more.length > 0 }, make("summary", { text: "More folders" }), make("label", { for: more.id, text: "Folders that are shown on this channel, too" }), more, make("p", { text: "One on each line. With a folder for each show you choose what's on the channel." })),
    make("details", { open: f.slots.length > 0 || f.every > 0 }, make("summary", { text: "Schedule" }), make("label", { for: every.id, text: "Films and episodes begin" }), every,
      names, times, make("button", { type: "button", text: "Add a time", onclick: () => { const t = slot(names.id); times.append(t); t.querySelector("input").focus(); changed(); } }),
      make("p", { text: "Shows go on with the next episode each time. Around the times, the channel shows everything else." })),
    make("details", { open: f.trailers !== "" }, make("summary", { text: "Ads and trailers" }), make("label", { for: ads.id, text: "Folder with ads or trailers" }), ads, make("p", { text: "They fill the time until the next film when that begins at a set time." }),
      make("label", { for: breaks.id, text: "Interrupt films and episodes" }), breaks, make("label", { for: long.id, text: "Each break" }), long, make("p", { text: "It looks for a quiet, dark moment near each break." })),
    make("details", { open: f.logo !== "" || f.corner }, make("summary", { text: "Logo" }), make("label", { for: logo.id, text: "Picture file" }), logo, make("p", { text: "A PNG file. Without one it takes logo.png from the folder." }),
      make("label", { class: "check" }, corner, document.createTextNode(" Also in the corner of the picture"))),
    make("button", { type: "button", text: "Remove", "aria-label": `Remove ${f.name || "this folder"}`, onclick: () => { box.remove(); changed(); $("add").focus(); } }));
  box.value = () => ({ path: path.value.trim(), name: name.value.trim(), shuffle: shuffle.checked, number: f.number, every: +every.value, trailers: ads.value.trim(), breaks: ads.value.trim() ? +breaks.value : 0, break_length: +long.value, more: lines(more.value), slots: [...times.children].map(t => t.value()), logo: logo.value.trim(), corner: corner.checked });
  // Named once it's known what's in the folders.
  box.offer = r => { const all = [...r.shows, ...r.inside]; if (all.join("\n") !== names.all) { names.all = all.join("\n"); names.replaceChildren(...all.map(v => make("option", { value: v }))); } };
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
  $("manage").disabled = !$("network").checked; $("guide_music").disabled = $("guide_picture").disabled = !$("guide_channel").checked;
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
  box.parentNode.offer(f);
  const n = x => x.toLocaleString(), hours = Math.round(f.seconds / 3600), text = [];
  if (f.films) text.push(`${n(f.films)} ${f.films === 1 ? "film or episode" : "films and episodes"}, ${hours ? `${n(hours)} ${hours === 1 ? "hour" : "hours"}` : `${Math.max(1, Math.round(f.seconds / 60))} min`}.`);
  if (f.left) text.push(`${n(f.left)} more to look at.`);
  if (f.why) text.push(f.why[0].toUpperCase() + f.why.slice(1) + ".");
  if (f.others) text.push(`${n(f.others)} of a kind that can't be read, such as AVI or TS.`);
  if (f.extras) text.push(`${n(f.extras)} ${f.extras === 1 ? "ad or trailer" : "ads and trailers"}.`);
  text.push(...f.notes);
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
  const later = ["cushion", "rewind", "convert", "mbit", "guide_music", "guide_picture"].some(k => s[k] !== was[k]);
  say(later ? "Saved. A channel that's playing now changes when it's next started." : "Saved.");
}

$("form").addEventListener("input", changed);
$("add").addEventListener("click", () => { folder().focus(); changed(); });
$("form").addEventListener("submit", e => { e.preventDefault(); if (dirty()) save(); });
$("undo").addEventListener("click", () => fill(kept));
window.addEventListener("beforeunload", e => { if (dirty()) e.preventDefault(); });
load();
