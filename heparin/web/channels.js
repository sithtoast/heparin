"use strict";
let channels = [], byId = new Map(), soon = {}, stations = null, shown = [], names = [], hiddenGroups = new Set(), version = 0;
const chosen = new Set();
let setUp = true, tuner = false, sources = new Map();
let last = -1, dragged = null;

// The channels that a provider's list didn't have, until they're hidden or numbered by hand. This browser keeps them.
let missing = new Set();
try { missing = new Set(JSON.parse(localStorage.missing || "[]")); } catch {}
function miss(ids) { missing = new Set(ids); try { localStorage.missing = JSON.stringify([...missing]); } catch {} }

/** Offers them as a choice of what to look at, as long as there are any. */
function offer() {
  const n = channels.filter(c => !c.hidden && missing.has(c.id)).length, there = $("which").querySelector("[value=missing]"), text = `Without a number from the list (${n.toLocaleString()})`;
  if (there) { if (n || $("which").value === "missing") there.textContent = text; else there.remove(); }
  else if (n) $("which").append(make("option", { value: "missing", text }));
}

/** Makes a change and shows what came of it. */
async function change(path, what, done) {
  try { await send(path, what); const dealt = path === "/api/move" ? [what.id] : path === "/api/count" ? what.ids : []; if (dealt.some(id => missing.has(id))) miss([...missing].filter(id => !dealt.includes(id))); await load(); if (done) toast(done); return true; }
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
    tuner && make("button", { class: "plex", "data-part": "plex", text: "Plex", title: c.plex ? "Plex gets it. Press to take it away" : "Press to give it to Plex", disabled: c.hidden, "aria-pressed": String(!!c.plex), "aria-label": `Plex gets ${c.name}`, onclick: () => change("/api/edit", { ids: [c.id], plex: !c.plex }) }),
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
  offer();
  const q = plain($("search").value.trim()), g = $("group").value, w = $("which").value, p = $("source").hidden ? "all" : $("source").value;
  shown = channels.filter(c => (!g || c.group === g) && (p === "all" || (!c.id.startsWith("own-") && c.id !== "heparin-guide" && (c.from || "") === p)) && (w === "all" || (w === "hidden") === !!c.hidden) && (w !== "plex" || c.plex) && (w !== "notplex" || !c.plex) && (w !== "noguide" || !c.guide) && (w !== "missing" || missing.has(c.id)) && (!q || c.plain.includes(q) || c.number === q));
  // What can't be seen shouldn't be changed along with the rest.
  const there = new Set(shown.map(c => c.id));
  for (const id of chosen) if (!there.has(id)) chosen.delete(id);
  last = -1;
  list.set(shown);
  if (!shown.length) list.inner.replaceChildren(make("p", { class: "none", text: w === "missing" && !q && !g && p === "all" ? "Nothing is left here. The hidden ones are under Hidden." : channels.length ? "No channel matches." : setUp ? "There are no channels yet." : "There are no channels yet. Put in your playlist or a folder with films in the settings first." }));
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
  $("work").hidden = !got.may_change; if (!got.may_change) closed($("locked"));
  $("settings").hidden = $("mine").hidden = $("log").hidden = !got.may_set && !got.locked;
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
  $("nback").hidden = !got.numbers_before; $("rback").hidden = !got.names_before;
  const notes = got.report.notes || [];
  $("notes").hidden = !notes.length; $("notes").replaceChildren(...notes.map(n => make("li", { text: n })));
  tuner = got.tuner; for (const e of document.querySelectorAll("[data-plex]")) e.hidden = !tuner;
  for (const [value, text] of [["plex", "For Plex"], ["notplex", "Shown, not for Plex"]]) {
    const there = $("which").querySelector(`[value=${value}]`);
    if (tuner && !there) $("which").append(make("option", { value, text })); else if (!tuner && there) there.remove();
  }
  const n = on.filter(c => c.plex).length;
  $("plexcount").hidden = !tuner; $("plexcount").classList.toggle("wrong", n > MOST_FOR_PLEX);
  $("plexcount").textContent = `, ${n ? n.toLocaleString() : "none"} for Plex` + (n > MOST_FOR_PLEX ? `. Plex is said to manage only about ${MOST_FOR_PLEX}` : "");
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

// Numbers from a list, such as a provider's PDF. The program reads it and finds the channels, and here they're checked.
let found = null, asked = 0;
const wait = ms => new Promise(r => setTimeout(r, ms));

/** Starts reading, and waits for what comes of it. Nothing if something newer was asked for in the meantime. */
async function reading(path, body, type) {
  const mine = ++asked;
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": type }, body });
  if (r.status === 413) throw new Error("the file is too big. 20 MB is the most");
  if (!r.ok) throw new Error((await r.text()).trim() || `the server said ${r.status}`);
  const { job } = await r.json();
  for (;;) {
    if (mine !== asked) return null;
    const got = await get(`/api/numbers?${job}`);
    if (mine !== asked) return null;
    if (!got.busy) { if (got.why) throw new Error(got.why); return got; }
    await wait(150);
  }
}

const listSays = (text, wrong) => { $("nsays").textContent = wrong ? "" : text; $("nwrong").textContent = wrong ? text : ""; };
function forget() { found = null; $("nresult").hidden = true; $("nsave").disabled = true; $("nsave").textContent = "Set the numbers"; }

async function takeFile() {
  const file = $("nfile").files[0]; if (!file) return;
  forget(); $("ntext").value = "";
  try {
    if (/\.pdf$/i.test(file.name) || file.type === "application/pdf") {
      if (file.size > 20971520) throw new Error("the file is too big. 20 MB is the most");
      listSays("Reading the file\u2026");
      const got = await reading("/api/numbers/pdf", file, "application/pdf"); if (!got) return;
      $("ntext").value = got.text;
    } else { if (file.size > 2097152) throw new Error("the file is too big for a list"); $("ntext").value = await file.text(); }
  } catch (e) { listSays(`${file.name} can't be read: ${e.message}`, true); return; }
  finally { $("nfile").value = ""; }
  $("nway").value = ""; $("npick").value = "0"; await match();
}

async function match() {
  forget();
  if (!$("ntext").value.trim()) { asked++; listSays(""); return; }
  listSays("Looking for your channels\u2026");
  let got;
  try { got = await reading("/api/numbers/find", JSON.stringify({ text: $("ntext").value, way: $("nway").value, pick: +$("npick").value || 0, from: $("nfrom").value }), "application/json"); }
  catch (e) { listSays(`That didn't work: ${e.message}`, true); return; }
  if (!got) return;
  const at = $("npick").value;
  $("npicklabel").hidden = got.several < 2;
  $("npick").replaceChildren(...["first", "second", "third", "fourth", "fifth", "sixth"].slice(0, Math.max(1, got.several)).map((w, i) => make("option", { value: i, text: `${w} number` })));
  $("npick").value = +at < got.several ? at : "0";
  if (!got.matches.length) { listSays(got.entries ? `None of its ${got.entries.toLocaleString()} names is like one of your channels. Another choice for where the number is may help.` : "There are no numbers with names in it.", true); return; }
  found = got; draw();
}

function draw() {
  const rows = found.matches.filter(m => byId.has(m.id)).map(m => ({ ...m, c: byId.get(m.id), done: byId.get(m.id).number === m.number })).map(m => ({ ...m, sure: m.sure || m.done })).sort((a, b) => a.sure - b.sure || parseFloat(a.number) - parseFloat(b.number));
  const unsure = rows.filter(m => !m.sure).length;
  listSays(`Found ${many(rows.length)}.` + (unsure === 1 ? " The first one's name is only like the one in the list: tick it if it's right." : unsure ? ` The names of the first ${unsure} are only like those in the list: tick the ones that are right.` : ""));
  $("nlist").replaceChildren(...rows.map(m => {
    const box = make("input", { type: "checkbox", "aria-label": `Set the number of ${m.c.name}`, onchange: count });
    const to = make("input", { class: "number", inputmode: "decimal", value: m.number, "aria-label": `New number of ${m.c.name}`, oninput: count });
    box.checked = m.sure;
    const li = make("li", { class: m.sure ? null : "unsure" }, box, to,
      make("span", { class: "words" }, make("span", { class: "name", text: m.c.name }), make("span", { class: "on", text: [m.done ? "Has this number now" : `${m.c.number} until now`, `\u201c${m.name}\u201d in the list`, m.c.from && sources.get(m.c.from)].filter(Boolean).join(" \u00b7 ") })),
      !m.sure && make("span", { class: "tag", text: "Check" }));
    li.what = () => box.checked ? { id: m.id, number: to.value.trim() } : null;
    return li;
  }));
  const there = new Set(rows.map(m => m.id)), rest = without(there);
  const fold = (id, title, all) => { $(id).hidden = !all.length; $(id).open = false; $(id).firstElementChild.textContent = title; $(id).lastElementChild.textContent = all.join(", "); };
  fold("nrest", `${many(rest.length)} of yours ${rest.length === 1 ? "isn't" : "aren't"} in the list`, rest.map(c => `${c.number} ${c.name}`));
  fold("nleft", `${found.left.length.toLocaleString()} in the list ${found.left.length === 1 ? "isn't" : "aren't"} among your channels`, found.left.map(l => `${l.number} ${l.name}`));
  $("nresult").hidden = false; count();
}

/** The shown channels that the list is for, without these. */
function without(these) {
  const from = $("nfrom").value;
  return channels.filter(c => !c.hidden && !these.has(c.id) && !c.id.startsWith("own-") && c.id !== "heparin-guide" && (from === "all" || (c.from || "") === from));
}
function lookAt() { $("search").value = $("group").value = ""; $("source").value = "all"; offer(); $("which").value = "missing"; sift(); }

/** What would be set now, and what that does to the others. */
function count() {
  const set = [...$("nlist").children].map(li => li.what()).filter(Boolean), these = new Set(set.map(x => x.id)), numbers = new Set(set.map(x => x.number));
  const moved = channels.filter(c => !c.hidden && !these.has(c.id) && numbers.has(c.number));
  $("nmoved").hidden = !moved.length;
  $("nmoved").textContent = `${moved.length === 1 ? "One other channel has" : `${many(moved.length)} have`} one of these numbers now, and will get another that's free: ${moved.slice(0, 12).map(c => `${c.number} ${c.name}`).join(", ")}${moved.length > 12 ? " and more" : ""}.`;
  const n = without(these).length;
  $("nlook").hidden = !n; $("nlook").textContent = `Show the ${n === 1 ? "channel" : many(n)} without a number from the list`;
  const twice = set.length !== numbers.size, bad = set.some(x => !/^\d+(\.\d+)?$/.test(x.number) || x.number.length > 8);
  $("nwrong").textContent = bad ? "A number is like 5 or 5.1, with 8 signs at most." : twice ? "Two channels can't have the same number." : "";
  $("nsave").disabled = !set.length || twice || bad;
  $("nsave").textContent = set.length ? `Set ${set.length === 1 ? "one number" : `${set.length.toLocaleString()} numbers`}` : "Set the numbers";
  return set;
}

$("fromlist").addEventListener("click", () => {
  const at = $("nfrom").options.length ? $("nfrom").value : "all";
  $("nfrom").replaceChildren(make("option", { value: "all", text: "all playlists" }), ...[...sources].map(([tag, name]) => make("option", { value: tag, text: name })));
  $("nfrom").value = sources.has(at) ? at : "all"; $("nfromlabel").hidden = sources.size < 2;
  $("numbers").showModal();
  if (found) match();
});
$("nfile").addEventListener("change", takeFile);
$("ntext").addEventListener("input", () => { clearTimeout(match.timer); forget(); match.timer = setTimeout(match, 600); });
for (const id of ["nway", "npick", "nfrom"]) $(id).addEventListener("change", match);
$("nlook").addEventListener("click", () => {
  miss(without(new Set([...$("nlist").children].map(li => li.what()).filter(Boolean).map(x => x.id))).map(c => c.id));
  $("numbers").close(); lookAt(); toast("Nothing was changed. The list is still there under Numbers from a list.");
});
$("ncancel").addEventListener("click", () => $("numbers").close());
$("nform").addEventListener("submit", async e => {
  e.preventDefault(); if ($("nsave").disabled) return;
  const set = count(); $("nsave").disabled = true;
  try { await send("/api/numbers", { numbers: set }); } catch (e) { count(); $("nwrong").textContent = `It wasn't saved: ${e.message}`; return; }
  const rest = without(new Set(set.map(x => x.id))); miss(rest.map(c => c.id));
  $("numbers").close(); $("ntext").value = ""; forget(); listSays(""); await load();
  toast(`${many(set.length)} got ${set.length === 1 ? "its number" : "their numbers"}.` + (rest.length ? ` To see the other ${rest.length === 1 ? "one" : rest.length.toLocaleString()}, choose \u201cWithout a number from the list\u201d above the channels.` : ""));
});
function sure(what, text, yes) {
  $("surewhat").textContent = what; $("suretext").textContent = text; $("sureyes").textContent = yes;
  const d = $("sure"); d.returnValue = ""; d.showModal();
  return new Promise(r => d.addEventListener("close", () => r(d.returnValue === "yes"), { once: true }));
}
$("nback").addEventListener("click", async () => { if (!await sure("Go back to the numbers from before the last list?", "Numbers that you changed since then go back, too. Everything else stays.", "Go back")) return; if (await change("/api/numbers/back", {}, "The numbers are as they were before the list")) $("numbers").close(); });

// A phrase in many names, changed together.
const MOST_ROWS = 500;
let renamed = [];

/** What a name becomes, or itself when the phrase isn't in it. Only whole words count, so `US` isn't in `USA`. */
function reworded(name, find, where, put) {
  const word = /[\p{L}\p{N}]/u, some = find.replace(/[.*+?^${}()|[\]\\/]/g, "\\$&").replace(/\s+/g, "\\s+"), chars = [...find];
  const what = `${word.test(chars[0]) ? "(?<![\\p{L}\\p{N}])" : ""}${some}${word.test(chars[chars.length - 1]) ? "(?![\\p{L}\\p{N}])" : ""}`;
  const at = new RegExp(where === "start" ? `^\\s*${what}` : where === "end" ? `${what}\\s*$` : what, where === "any" ? "giu" : "iu");
  if (!at.test(name)) return name;
  at.lastIndex = 0;
  let to = name.replace(at, () => put);
  // What stood between the phrase and the rest goes along with it, as in `US: News`.
  if (!put) to = to.replace(/\(\s*\)|\[\s*\]/g, "").replace(/^[\s:|\-\u2013\u2014\u2022\/.,]+/u, "").replace(/[\s:|\-\u2013\u2014\u2022\/,]+$/u, "");
  return to.replace(/\s+/g, " ").trim();
}

function reword() {
  const find = $("rfind").value.trim(), put = $("rput").value.trim(), from = chosen.size ? shown.filter(c => chosen.has(c.id)) : shown;
  $("rwhich").textContent = chosen.size ? `Looks at the ${many(chosen.size)} that you selected.` : shown.length === channels.length ? "Looks at all channels. To change only some, select them first." : `Looks at the ${many(shown.length)} listed now.`;
  renamed = !find ? [] : from.map(c => ({ c, to: reworded(c.name, find, $("rwhere").value, put), on: true })).filter(x => x.to && x.to !== x.c.name);
  const names = new Map(), now = new Map(renamed.map(x => [x.c.id, x.to]));
  for (const c of channels) if (!c.hidden) { const n = plain(now.get(c.id) || c.name); names.set(n, (names.get(n) || 0) + 1); }
  $("rlist").hidden = !renamed.length;
  $("rlist").replaceChildren(...renamed.slice(0, MOST_ROWS).map(x => {
    const box = make("input", { type: "checkbox", "aria-label": `Change ${x.c.name}`, onchange: e => { x.on = e.target.checked; tally(); } }); box.checked = true;
    return make("li", {}, box, make("span", { class: "words" }, make("span", { class: "name", text: x.to }), make("span", { class: "on", text: [`${x.c.name} until now`, x.c.hidden && "hidden"].filter(Boolean).join(" \u00b7 ") })),
      !x.c.hidden && names.get(plain(x.to)) > 1 && make("span", { class: "tag", text: "Another has this name" }));
  }), ...(renamed.length > MOST_ROWS ? [make("li", { text: `And ${many(renamed.length - MOST_ROWS)} more, which are changed as well.` })] : []));
  $("rsays").textContent = !find ? "" : renamed.length ? `${many(renamed.length)} would change:` : `No name has \u201c${find}\u201d ${{ start: "at the beginning", end: "at the end", any: "in it" }[$("rwhere").value]} as a word of its own.`;
  $("rwrong").textContent = ""; tally();
}
function tally() { const n = renamed.filter(x => x.on).length; $("rsave").disabled = !n; $("rsave").textContent = n ? `Change ${n === 1 ? "one name" : `${n.toLocaleString()} names`}` : "Change the names"; }

$("rename").addEventListener("click", () => { if ($("search").value.trim()) $("rfind").value = $("search").value.trim(); reword(); $("names").showModal(); $("rfind").focus(); });
for (const id of ["rfind", "rput"]) $(id).addEventListener("input", reword);
$("rwhere").addEventListener("change", reword);
$("rcancel").addEventListener("click", () => $("names").close());
$("rform").addEventListener("submit", async e => {
  e.preventDefault(); if ($("rsave").disabled) return;
  const set = renamed.filter(x => x.on).map(x => ({ id: x.c.id, name: x.to })); $("rsave").disabled = true;
  try { await send("/api/names", { names: set }); } catch (e) { tally(); $("rwrong").textContent = `It wasn't saved: ${e.message}`; return; }
  $("names").close(); if (plain($("search").value.trim()) === plain($("rfind").value.trim())) $("search").value = "";
  $("rfind").value = $("rput").value = ""; chosen.clear(); await load(); list.again();
  toast(`${many(set.length)} renamed`);
});
$("rback").addEventListener("click", async () => {
  if (!await sure("Go back to the names from before the last change?", "Names that you changed one by one since then go back, too. Everything else stays.", "Go back")) return;
  if (await change("/api/names/back", {}, "The names are as they were before")) $("names").close();
});

const ids = () => shown.filter(c => chosen.has(c.id)).map(c => c.id);
async function together(path, what, done) { if (await change(path, what, done)) { chosen.clear(); if (shown.length) list.again(); tell(); } }

$("search").addEventListener("input", sift);
$("group").addEventListener("change", sift);
$("which").addEventListener("change", sift);
$("source").addEventListener("change", sift);
$("every").addEventListener("change", e => { chosen.clear(); if (e.target.checked) for (const c of shown) chosen.add(c.id); list.again(); tell(); });
$("hide").addEventListener("click", () => together("/api/edit", { ids: ids(), hidden: true }, `${many(chosen.size)} hidden`));
$("show").addEventListener("click", () => together("/api/edit", { ids: ids(), hidden: false }, `${many(chosen.size)} shown`));
$("toplex").addEventListener("click", () => {
  const some = shown.filter(c => chosen.has(c.id) && !c.hidden).map(c => c.id);
  if (!some.length) toast("Plex can only have channels that are shown. Show them first.", true);
  else together("/api/edit", { ids: some, plex: true }, `Plex gets ${some.length === 1 ? "one more channel" : `these ${many(some.length)}`}`);
});
$("notplex").addEventListener("click", () => together("/api/edit", { ids: ids(), plex: false }, `Plex doesn\u2019t get ${chosen.size === 1 ? "it" : "them"} any more`));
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
