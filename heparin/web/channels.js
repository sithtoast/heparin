"use strict";
let channels = [], byId = new Map(), soon = {}, stations = null, shown = [], names = [], hiddenGroups = new Set(), version = 0;
const chosen = new Set();
let setUp = true, sources = new Map();
let last = -1, dragged = null;

/** Makes a change and shows what came of it. */
async function change(path, what, done) {
  try { await send(path, what); await load(); if (done) toast(done); return true; }
  catch (e) { await load(); toast(`That didn't work: ${e.message}`, true); return false; }
}

const many = n => `${n.toLocaleString()} ${n === 1 ? "channel" : "channels"}`;

const list = new Rows($("list"), 56, c => {
  const on = current(soon[c.guide])[0];
  const row = make("div", { class: "channel" + (c.hidden ? " off" : "") },
    make("input", { type: "checkbox", "data-part": "pick", "aria-label": `Select ${c.name}`, onclick: e => pick(c, e) }),
    make("span", { class: "grip", title: "Drag to move", draggable: c.hidden ? null : "true", "aria-hidden": "true", text: "\u2261",
      ondragstart: e => { dragged = c; e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", c.name); },
      ondragend: () => { dragged = null; mark(null); } }),
    make("input", { class: "number", "data-part": "number", inputmode: "decimal", value: c.number, disabled: c.hidden, "aria-label": `Number of ${c.name}`,
      onkeydown: e => { if (e.key === "Enter") e.target.blur(); if (e.key === "Escape") { e.target.value = c.number; e.target.blur(); } },
      onchange: e => { const n = e.target.value.trim(); if (n !== c.number) change("/api/move", { id: c.id, number: n }, `${c.name} is now number ${n}`); } }),
    logo(c),
    make("span", { class: "words" }, make("span", { class: "name", text: c.name }), make("span", { class: "on", text: [c.group, c.from && sources.get(c.from), c.was && `was ${c.was}`].filter(Boolean).join(" \u00b7 ") })),
    make("span", { class: "guide" + (c.guide ? "" : " lacks"), text: c.guide ? (on ? on[2] : c.hidden ? "" : "In the guide, nothing listed now") : "No guide" }),
    c.backups && make("span", { class: "tag", text: c.backups.length === 1 ? "1 backup" : `${c.backups.length} backups` }),
    make("button", { "data-part": "hide", text: c.hidden ? "Show" : "Hide", "aria-label": `${c.hidden ? "Show" : "Hide"} ${c.name}`, onclick: () => change("/api/edit", { ids: [c.id], hidden: !c.hidden }) }),
    make("button", { "data-part": "edit", text: "Edit", "aria-label": `Edit ${c.name}`, onclick: () => open(c) }));
  row.firstChild.checked = chosen.has(c.id);
  row.addEventListener("dragover", e => { if (dragged && dragged !== c && !c.hidden) { e.preventDefault(); mark(row); } });
  row.addEventListener("drop", e => {
    e.preventDefault(); const d = dragged; mark(null);
    if (d && d !== c) change("/api/move", { id: d.id, number: c.number }, `${d.name} is now number ${c.number}`);
  });
  return row;
});
const mark = row => { for (const e of list.inner.querySelectorAll(".target")) e.classList.remove("target"); if (row) row.classList.add("target"); };

function pick(c, e) {
  const at = shown.indexOf(c), on = e.target.checked;
  // With Shift, all from the last one.
  const [a, b] = e.shiftKey && last >= 0 ? [Math.min(at, last), Math.max(at, last)] : [at, at];
  for (let i = a; i <= b && i < shown.length; i++) if (on) chosen.add(shown[i].id); else chosen.delete(shown[i].id);
  last = at;
  if (a !== b) list.again();
  tell();
}

function tell() {
  const n = chosen.size;
  $("chosen").textContent = n ? `${many(n)} selected` : "Select all";
  $("actions").hidden = !n;
  $("every").checked = n > 0 && shown.every(c => chosen.has(c.id));
  $("every").indeterminate = n > 0 && !$("every").checked;
}

function sift() {
  const q = plain($("search").value.trim()), g = $("group").value, w = $("which").value, p = $("source").hidden ? "all" : $("source").value;
  shown = channels.filter(c => (!g || c.group === g) && (p === "all" || (!c.id.startsWith("own-") && c.id !== "heparin-guide" && (c.from || "") === p)) && (w === "all" || (w === "hidden") === !!c.hidden) && (w !== "noguide" || !c.guide) && (!q || c.plain.includes(q) || c.number === q));
  // What can't be seen shouldn't be changed along with the rest.
  const there = new Set(shown.map(c => c.id));
  for (const id of chosen) if (!there.has(id)) chosen.delete(id);
  last = -1;
  list.set(shown);
  if (!shown.length) list.inner.replaceChildren(make("p", { class: "none", text: channels.length ? "No channel matches." : setUp ? "There are no channels yet." : "There are no channels yet. Put in your playlist or a folder with films in the settings first." }));
  tell();
}

function showGroups() {
  const count = new Map();
  for (const c of channels) { const n = count.get(c.group) || [0, 0]; n[c.hidden ? 1 : 0]++; count.set(c.group, n); }
  $("groups").hidden = names.length === 0;
  $("groupcount").textContent = `(${names.length})`;
  $("grouplist").replaceChildren(...names.map(g => {
    const [on, off] = count.get(g), box = make("input", { type: "checkbox", onchange: e => change("/api/groups", { groups: [g], hidden: !e.target.checked }, `${g}: ${e.target.checked ? "shown" : "hidden"}`) });
    box.checked = on > 0; box.indeterminate = on > 0 && off > 0;
    return make("li", {}, make("label", {}, box, make("span", { text: g }), make("span", { class: "of", text: off && on ? `${on} of ${on + off}` : `${on + off}` })));
  }));
}

async function load() {
  let got;
  try { got = await get("/api/channels?all"); } catch (e) { toast(`The channels can't be loaded: ${e.message}`, true); setTimeout(load, 5000); return; }
  $("locked").hidden = got.may_change; $("work").hidden = !got.may_change;
  $("settings").hidden = $("mine").hidden = $("log").hidden = !got.may_set;
  if (!got.may_change) return;
  setUp = got.set_up; channels = got.channels; version = got.version; hiddenGroups = new Set(got.hidden_groups);
  byId = new Map(channels.map(c => [c.id, c]));
  for (const c of channels) c.plain = plain(c.was ? `${c.name} ${c.was}` : c.name);
  names = groups($("group"), channels);
  sources = new Map(got.playlists);
  const at = $("source").value;
  $("source").replaceChildren(make("option", { value: "all", text: "All playlists" }), ...got.playlists.map(([tag, name]) => make("option", { value: tag, text: name })));
  $("source").value = sources.has(at) && !$("source").hidden ? at : "all"; $("source").hidden = sources.size < 2;
  const on = channels.filter(c => !c.hidden), without = on.filter(c => !c.guide).length;
  $("counts").textContent = `${many(on.length)} shown, ${(channels.length - on.length).toLocaleString()} hidden` + (without ? `, ${without.toLocaleString()} without a guide` : "");
  $("refresh").disabled = got.reading; $("refresh").textContent = got.reading ? "Reading\u2026" : "Read again";
  const notes = got.report.notes || [];
  $("notes").hidden = !notes.length; $("notes").replaceChildren(...notes.map(n => make("li", { text: n })));
  showGroups(); sift();
  if (got.reading) { clearTimeout(load.timer); load.timer = setTimeout(async () => { await load(); shows(); }, 1500); }
  else { clearTimeout(shows.timer); shows.timer = setTimeout(shows, 3000); }
}
async function shows() { try { soon = await get("/api/soon"); if (shown.length) list.again(); } catch {} }

// The dialog for one channel.
let open_ = null, guide = null, backups = [];

const stationName = id => { const s = stations && stations.find(x => x[0] === id); return s ? s[1] : id; };

function drawGuide() {
  const id = guide === null ? open_.guide : guide, set = guide === null ? open_.guide_set : true;
  const on = id && current(soon[id])[0];
  $("gnow").textContent = guide === "\u0000" ? "It will be matched by its name." : !id ? (set ? "It has no guide." : "Nothing in the guide matches its name.")
    : `${stationName(id)}${set ? "" : ", matched by itself"}${on ? `. Now: ${on[2]}` : ""}`;
}
function findGuide() {
  const q = plain($("gsearch").value.trim());
  const some = !q || !stations ? [] : stations.filter(s => s.plain.includes(q)).slice(0, 30);
  $("gfound").replaceChildren(...some.map(s => make("li", {}, make("button", { type: "button", onclick: () => { guide = s[0]; $("gsearch").value = ""; findGuide(); drawGuide(); } }, make("span", { text: s[1] }), make("small", { text: s[0] })))));
  if (q && !some.length) $("gfound").replaceChildren(make("li", { text: stations ? "Nothing in the guide matches." : "Loading the guide\u2026" }));
}

/** A name without what says how sharp the picture is. */
const core = s => plain(s).replace(/\b(uhd|fhd|hd|sd|4k|hevc|h265|1080p|720p|50fps|60fps)\b/g, "").replace(/[^\p{L}\p{N}+]/gu, "");
function findBackups() {
  const q = plain($("bsearch").value.trim()), own = core(open_.was || open_.name);
  const free = c => c.id !== open_.id && !backups.includes(c.id);
  const some = q ? channels.filter(c => free(c) && c.plain.includes(q)).slice(0, 30) : channels.filter(c => free(c) && own && core(c.was || c.name) === own).slice(0, 5);
  $("bfound").replaceChildren(...some.map(c => make("li", {}, make("button", { type: "button", onclick: () => { backups.push(c.id); $("bsearch").value = ""; drawBackups(); } }, make("span", { text: `Add ${c.name}` }), make("small", { text: [q ? "" : "Same name", c.group, c.from && sources.get(c.from), c.hidden && "hidden"].filter(Boolean).join(" \u00b7 ") })))));
  if (q && !some.length) $("bfound").replaceChildren(make("li", { text: "No channel matches." }));
}
function drawBackups() {
  $("blist").replaceChildren(...backups.map((id, i) => {
    const c = byId.get(id);
    return make("li", {}, make("span", { text: c ? c.name : "A channel that's gone" }),
      i > 0 && make("button", { type: "button", text: "Earlier", onclick: () => { backups.splice(i - 1, 2, id, backups[i - 1]); drawBackups(); } }),
      make("button", { type: "button", text: "Remove", onclick: () => { backups.splice(i, 1); drawBackups(); } }));
  }));
  findBackups();
}

async function open(c) {
  open_ = c; guide = null; backups = (c.backups || []).filter(id => byId.has(id));
  $("edittitle").textContent = c.was ? `${c.name} (was ${c.was})` : c.name;
  $("ename").value = c.name; $("egroup").value = c.group; $("elogo").value = c.logo;
  $("allgroupnames").replaceChildren(...names.map(g => make("option", { value: g })));
  $("ewrong").textContent = $("gsearch").value = $("bsearch").value = "";
  findGuide(); drawGuide(); drawBackups();
  $("edit").showModal();
  if (!stations) { try { const s = await get("/api/guide"); for (const x of s) x.plain = plain(x[1] + " " + x[0]); stations = s; drawGuide(); findGuide(); } catch {} }
}

async function save() {
  const c = open_, what = { ids: [c.id] }, v = id => $(id).value.trim();
  // An empty field goes back to what the provider says.
  if (v("ename") !== c.name) what.name = v("ename");
  if (v("egroup") !== c.group) what.group = v("egroup");
  if (v("elogo") !== c.logo) what.logo = v("elogo");
  if (guide === "\u0000") what.find_guide = true; else if (guide !== null) what.guide = guide;
  if (JSON.stringify(backups) !== JSON.stringify(c.backups || [])) what.backups = backups;
  if (Object.keys(what).length === 1) { $("edit").close(); return; }
  $("esave").disabled = true;
  try { await send("/api/edit", what); $("edit").close(); await load(); toast("Saved"); } catch (e) { $("ewrong").textContent = `It wasn't saved: ${e.message}`; }
  $("esave").disabled = false;
}

const ids = () => shown.filter(c => chosen.has(c.id)).map(c => c.id);
async function together(path, what, done) { if (await change(path, what, done)) { chosen.clear(); list.again(); tell(); } }

$("search").addEventListener("input", sift);
$("group").addEventListener("change", sift);
$("which").addEventListener("change", sift);
$("source").addEventListener("change", sift);
$("every").addEventListener("change", e => { chosen.clear(); if (e.target.checked) for (const c of shown) chosen.add(c.id); list.again(); tell(); });
$("hide").addEventListener("click", () => together("/api/edit", { ids: ids(), hidden: true }, `${many(chosen.size)} hidden`));
$("show").addEventListener("click", () => together("/api/edit", { ids: ids(), hidden: false }, `${many(chosen.size)} shown`));
$("count").addEventListener("click", () => {
  const some = shown.filter(c => chosen.has(c.id) && !c.hidden).map(c => c.id), from = parseInt($("from").value, 10);
  if (!some.length) toast("Hidden channels have no numbers. Show them first.", true);
  else if (!(from > 0)) toast("The first number has to be 1 or more.", true);
  else together("/api/count", { ids: some, from }, `${many(some.length)} numbered from ${from}`);
});
$("allgroups").addEventListener("click", () => change("/api/groups", { groups: names, hidden: false }, "All groups are shown"));
$("nogroups").addEventListener("click", () => change("/api/groups", { groups: names, hidden: true }, "All groups are hidden"));
$("refresh").addEventListener("click", async () => { stations = null; await change("/api/refresh", {}); $("refresh").disabled = true; $("refresh").textContent = "Reading\u2026"; setTimeout(async () => { await load(); shows(); }, 700); });
$("gsearch").addEventListener("input", findGuide);
$("bsearch").addEventListener("input", findBackups);
$("gfind").addEventListener("click", () => { guide = "\u0000"; drawGuide(); });
$("gnone").addEventListener("click", () => { guide = ""; drawGuide(); });
$("esave").addEventListener("click", save);
$("form").addEventListener("keydown", e => { if (e.key === "Enter" && e.target.tagName === "INPUT") { e.preventDefault(); if (e.target.type !== "search") save(); } });
$("playlist").textContent = `${location.origin}/playlist.m3u`;
$("hls").textContent = `${location.origin}/hls.m3u`;
$("guide").textContent = `${location.origin}/guide.xml`;
for (const b of document.querySelectorAll("[data-copy]")) b.addEventListener("click", async () => {
  const from = $(b.dataset.copy);
  // Browsers only let secure pages write to the clipboard, so elsewhere it's selected instead.
  try { await navigator.clipboard.writeText(from.textContent); toast("Copied"); } catch { getSelection().selectAllChildren(from); toast("Selected: copy it with the keyboard"); }
});
load(); shows();
setInterval(() => { if (!document.hidden && !$("edit").open) shows(); }, 60000);
