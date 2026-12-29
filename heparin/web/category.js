"use strict";
/** All titles, the tags that those on the page have in common, and which ones are ticked. */
let titles = [], tags = [], ticked = new Set(), shown = 120, found = [], moreTags = false, settings = null;
const SOME = 120, words = (n, one, more) => `${n.toLocaleString()} ${n === 1 ? one : more}`;
const nouns = list => { const s = list.filter(t => t.show).length, f = list.length - s; return [s && words(s, "show", "shows"), f && words(f, "film", "films")].filter(Boolean).join(" and ") || "Nothing"; };

/** What's in the address: shows, films or all, and then the tags. */
function read() {
  const [kind, ...rest] = location.hash.slice(1).split("/").filter(Boolean).map(x => { try { return decodeURIComponent(x); } catch { return x; } });
  $("kind").value = ["shows", "films"].includes(kind) ? kind : "all"; tags = rest;
}
/** Goes to other tags or another kind. The browser's way back leads to those from before. */
function go(next, kind = $("kind").value) {
  history.pushState(null, "", pageOf(next, kind === "all" ? undefined : kind === "shows")); read(); shown = SOME; draw();
}
const nameOf = () => tags.map((t, k) => k && !/^\d/.test(tags[k - 1]) ? `& ${t}` : t).join(" ");
/** The kinds of files that are chosen. */
const kindsNow = () => Object.keys(FILE_KINDS).map(x => $(x).value).filter(Boolean);
/** Offers the kinds that there are, with how many titles have each. */
function drawKinds() {
  const n = new Map(); for (const t of titles) for (const k of new Set(filesOf(t).flatMap(v => v.kinds))) n.set(k, (n.get(k) || 0) + 1);
  for (const [x, all] of Object.entries({ video: "Any video", sound: "Any sound", file: "Any file" })) {
    const e = $(x), was = e.value, some = FILE_KINDS[x].filter(k => n.has(k) || k === was);
    e.replaceChildren(make("option", { value: "", text: all }), ...some.map(k => make("option", { value: k, text: `${kindText(k)}: ${(n.get(k) || 0).toLocaleString()}` })));
    e.value = was; e.hidden = !some.length;
  }
  $("kinds").hidden = !n.size;
}
/** Those that the buttons are for: the ticked ones, or all that are found. */
const meant = () => ticked.size ? titles.filter(t => ticked.has(t)) : found;

function draw() {
  const q = plain($("search").value.trim()), kind = $("kind").value, whose = $("whose").value, sort = $("sort").value;
  const kinds = kindsNow(), some = titles.filter(t => (kind === "all" || t.show === (kind === "shows")) && (!whose || !!t.by === (whose === "shared")) && tags.every(x => tagsOf(t).has(low(x))));
  const fits = some.filter(t => isOf(t, kinds));
  // Of what's only in folders, and of others' shows, no more than a film's ending is known here.
  const may = (v, k) => v.kinds.includes(k) || !Object.values(FILE_KINDS).find(all => all.includes(k)).some(x => v.kinds.includes(x));
  const unsure = kinds.length ? some.filter(t => !isOf(t, kinds) && (!filesOf(t).length || filesOf(t).some(v => kinds.every(k => may(v, k)))) && (!q || plain(t.name).includes(q))).length : 0;
  $("unsure").hidden = !unsure;
  $("unsure").textContent = `Of ${words(unsure, "more title", "more titles")} the kind isn\u2019t known yet, as Plex doesn\u2019t say it here. A channel can still pick the right files out of ${unsure === 1 ? "it" : "them"}: My channels, Edit, Kinds of files.`;
  found = q ? fits.filter(t => plain(t.name).includes(q)) : fits;
  const byName = (a, b) => a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: "base" });
  found.sort(sort === "new" ? (a, b) => b.year - a.year || byName(a, b) : sort === "old" ? (a, b) => (a.year || 9999) - (b.year || 9999) || byName(a, b) : byName);
  const name = [nameOf(), kindsInWords(kinds)].filter(Boolean).join(" in ") || "All films and shows";
  $("name").textContent = name; document.title = `${name} \u2013 Heparin`;
  $("count").textContent = `${nouns(found)}.`;
  $("into").hidden = tags.length !== 1 || /^\d+s$/.test(tags[0]);
  $("into").textContent = `Add something to ${tags[0] || ""}`;
  drawTags(fits);
  $("posters").replaceChildren(...found.slice(0, shown).map(card));
  $("more").hidden = found.length <= shown; $("nothing").hidden = !!found.length;
  $("nothing").textContent = titles.length ? "Nothing fits all of that. Take a tag away, or search for something else." : "Nothing is known about your films and shows yet. Say where they are under My channels.";
  acts();
}

/** The tags to go on with, those that most have first. */
function drawTags(fits) {
  const all = new Map(), on = new Set(tags.map(low));
  for (const t of fits) for (const [k, x] of tagsOf(t)) if (!on.has(k)) { const e = all.get(k) || { ...x, n: 0 }; e.n++; all.set(k, e); }
  const list = [...all.values()].filter(x => x.n < fits.length || x.kind === "tag").sort((a, b) => (b.kind === "tag") - (a.kind === "tag") || b.n - a.n), at = document.activeElement && document.activeElement.dataset.tag;
  const some = moreTags ? list : list.slice(0, 14);
  $("tags").replaceChildren(
    ...tags.map(t => make("button", { type: "button", "aria-pressed": "true", "data-tag": low(t), "aria-label": `${t}, take away`, onclick: () => go(tags.filter(x => x !== t)) }, make("span", { text: t }), make("span", { class: "x", "aria-hidden": "true", text: "\u00d7" }))),
    ...some.map(x => make("button", { type: "button", "aria-pressed": "false", "data-tag": low(x.text), "aria-label": `Only those with ${x.text}, ${x.n}`, onclick: () => go([...tags, x.text]) }, make("span", { text: x.text }), make("small", { text: x.n.toLocaleString() }))),
    list.length > 14 && make("button", { type: "button", class: "plain", "data-tag": "/more", "aria-expanded": String(moreTags), text: moreTags ? "Fewer tags" : `${list.length - 14} more tags`, onclick: () => { moreTags = !moreTags; draw(); } }) || "");
  if (at) { const e = [...$("tags").children].find(e => e.dataset.tag === at) || $("tags").firstElementChild; if (e) e.focus({ preventScroll: true }); }
}

function card(t) {
  const tick = make("input", { type: "checkbox", "aria-label": `Choose ${t.name}`, onchange: () => { if (tick.checked) ticked.add(t); else ticked.delete(t); acts(); } }); tick.checked = ticked.has(t);
  return make("li", {}, make("label", { class: "tickbox" }, tick), make("button", { type: "button", "aria-label": `About ${t.name}`, onclick: () => about(t) }, poster(t), make("strong", { text: t.name }), make("small", { text: [t.year || "", t.by && `shared by ${t.by}`].filter(Boolean).join(" \u00b7 ") })));
}

function acts() {
  const m = meant();
  $("chosen").textContent = ticked.size ? `${nouns(m)} chosen` : `All ${words(found.length, "title", "titles")}. Tick some to choose only those.`;
  $("none").hidden = !ticked.size; $("acts").hidden = !m.length;
}

/** Shows a window with some fields. `done` does the work when its button is pressed, and says what to tell. */
function ask(title, button, inside, done) {
  const wrong = make("p", { class: "wrong", role: "alert" }), ok = button && make("button", { class: "main", text: button });
  $("onename").textContent = title;
  $("oneform").replaceChildren(...inside, wrong, make("div", { class: "buttons" }, make("button", { type: "button", text: button ? "Cancel" : "Close", onclick: () => $("one").close() }), ok));
  $("oneform").onsubmit = async e => {
    e.preventDefault(); if (!ok || ok.disabled) return;
    ok.disabled = true; wrong.textContent = "";
    try { const said = await done(); $("one").close(); if (said) toast(said); } catch (x) { wrong.textContent = x.message[0].toUpperCase() + x.message.slice(1); ok.disabled = false; }
  };
  $("one").showModal();
}
const field = (id, label, input, help) => { input.id = id; return make("label", { for: id }, document.createTextNode(label), input, help && make("small", { text: help })); };

/** The tags of some titles, as buttons that take one away, and a field for a new one. */
function tagger(list) {
  const known = [...new Map(titles.flatMap(t => [...tagsOf(t)]).filter(x => x[1].kind !== "years").map(([k, x]) => [k, x.text])).values()].sort((a, b) => a.localeCompare(b));
  const add = new Map(), not = new Map(), box = make("div", { class: "tagbar" }), fresh = make("input", { autocomplete: "off", maxlength: 100, list: "knowntags", placeholder: "Animation, Saturday morning\u2026" });
  const drawBox = () => {
    // Of several, only what all of them have can be taken away here.
    const has = [...tagsOf(list[0]).values()].filter(x => x.kind !== "years" && list.every(t => tagsOf(t).has(low(x.text))) && !not.has(low(x.text))).map(x => x.text);
    const all = [...has, ...[...add.values()].filter(x => !has.some(y => low(y) === low(x)))];
    box.replaceChildren(...all.map(x => make("button", { type: "button", "aria-label": `Take ${x} away`, onclick: () => { if (!add.delete(low(x))) not.set(low(x), x); drawBox(); fresh.focus(); } }, make("span", { text: x }), make("span", { class: "x", "aria-hidden": "true", text: "\u00d7" }))));
    if (!all.length) box.append(make("p", { text: list.length > 1 ? "They have no tag in common." : "It has no tags yet." }));
  };
  const take = () => { for (const x of fresh.value.split(",").map(s => s.trim()).filter(Boolean)) { not.delete(low(x)); add.set(low(x), x); } fresh.value = ""; drawBox(); };
  fresh.addEventListener("keydown", e => { if (e.key === "Enter" && fresh.value.trim()) { e.preventDefault(); take(); } });
  drawBox();
  return { parts: [box, make("datalist", { id: "knowntags" }, ...known.map(x => make("option", { value: x }))), make("div", { class: "withbutton" }, field("newtag", "New tag", fresh), make("button", { type: "button", text: "Add", onclick: () => { take(); fresh.focus(); } }))], save: () => { take(); return retag(list.map(t => t.paths[0]), [...add.values()], [...not.values()]); } };
}
/** Notes that all in `paths` get some tags and lose others. */
async function retag(paths, add, not) {
  if (!add.length && !not.length) return;
  await change(s => {
    const at = new Map(s.tags.map(t => [t.path, t]));
    for (const p of paths) {
      let t = at.get(p); if (!t) { t = { path: p, add: [], not: [] }; at.set(p, t); s.tags.push(t); }
      const without = (l, x) => l.filter(y => !x.some(z => low(z) === low(y)));
      t.add = [...without(t.add, [...add, ...not]), ...add]; t.not = [...without(t.not, [...add, ...not]), ...not];
    }
  });
  await load();
}

function about(t) {
  const g = tagger([t]), facts = [t.show ? "Show" : "Film", t.year || "", t.show && t.network, t.by && `shared by ${t.by}`].filter(Boolean).join(" \u00b7 ");
  ask(t.name, "Save tags", [make("div", { class: "facts" }, poster(t), make("div", {}, make("p", { text: facts }), make("p", { text: t.about || "" }), t.paths.some(p => !p.startsWith("plex:")) && make("p", { class: "path", text: t.paths.filter(p => !p.startsWith("plex:")).join(", ") }))), ...g.parts],
    async () => { await g.save(); return "Saved."; });
}

$("tagthem").addEventListener("click", () => { const m = meant(), g = tagger(m); ask(`Tags of ${m.length === 1 ? m[0].name : nouns(m)}`, "Save tags", g.parts, async () => { await g.save(); return "Saved."; }); });
$("into").addEventListener("click", () => {
  const tag = tags[0], title = make("input", { autocomplete: "off", list: "names", placeholder: "One that's known already" }), path = make("input", { autocomplete: "off", autocapitalize: "none", spellcheck: "false", placeholder: "~/Movies/Cartoons" });
  const called = t => `${t.name}${t.year ? ` (${t.year})` : ""}`, rest = titles.filter(t => !tagsOf(t).has(low(tag)));
  ask(`Add to ${tag}`, "Add", [field("title", "A film or show", title), make("datalist", { id: "names" }, ...rest.map(t => make("option", { value: called(t) }))), field("folder", "Or a folder or film file on this computer", path, "Everything in the folder gets the tag. A folder that's new here counts as one show.")], async () => {
    const name = title.value.trim(), p = path.value.trim();
    if (!name && !p) throw new Error("name a film, a show or a folder");
    const one = name && (rest.find(t => called(t) === name) || rest.find(t => low(t.name) === low(name)));
    if (name && !one) throw new Error(`there's nothing called \u201c${name}\u201d that isn't in ${tag} already`);
    if (p && !p.startsWith("/") && !p.startsWith("~/")) throw new Error("the folder has to be a whole path that begins with / or ~/");
    await retag([one && one.paths[0], p].filter(Boolean), [tag], []); return `It's in ${tag} now.`;
  });
});
$("make").addEventListener("click", () => {
  const m = meant(), kinds = kindsNow(), name = make("input", { autocomplete: "off", maxlength: 100, required: true }); name.value = `${nameOf() || (kinds.length ? "" : "My channel")}${kinds.length ? ` ${kinds.join(" ")}` : ""}${m.length && m.every(t => !t.show) ? " films" : ""}`.trim();
  ask("Make a channel", "Make channel", [make("p", { text: `With ${nouns(m)}. ${m.some(t => t.show) ? "Shows take turns, an episode of each." : "The films come in no particular order."}${kinds.length ? ` It only shows what\u2019s in ${kindsInWords(kinds)}, so of a show only those episodes.` : ""} You can change that, and give it a schedule or ads, afterwards.` }), field("channelname", "Name", name)], async () => {
    if (!name.value.trim()) throw new Error("the channel needs a name");
    const got = await change(s => { s.folders.push(channelOf(m, name.value.trim(), kinds)); });
    location.href = `/mine#channel=${got.settings.folders[got.settings.folders.length - 1].number}`;
  });
  name.select();
});
$("addto").addEventListener("click", async () => {
  try { settings = (await get("/api/settings")).settings; } catch (e) { toast(e.message, true); return; }
  if (!settings.folders.length) { $("make").click(); return; }
  const m = meant(), which = make("select", {}, ...settings.folders.map(f => make("option", { value: f.number, text: `${f.number} ${f.name}` })));
  ask("Add to a channel", "Add", [make("p", { text: `${nouns(m)} will be shown there, too.${kindsNow().length && m.some(t => t.show) ? " Of shows, that\u2019s all episodes of any kind, unless the channel itself is limited to some." : ""}` }), field("whichchannel", "Channel", which)], async () => {
    let n = 0, name = "";
    await change(s => { const f = s.folders.find(f => f.number === +which.value); if (!f) throw new Error("that channel isn't there any more"); name = f.name; const has = new Set([f.path, ...f.more]), add = [...new Set(m.flatMap(t => pathsOf(t, kindsNow())))].filter(p => !has.has(p)); n = add.length; f.more.push(...add); if (f.more.length > 1000) throw new Error("a channel can't have more than 1001 folders and films"); });
    ticked.clear(); draw(); return n ? `${words(n, "title is", "titles are")} new on ${name}.` : `${name} has all of them already.`;
  });
});
$("none").addEventListener("click", () => { ticked.clear(); draw(); });
$("more").addEventListener("click", () => { shown += SOME; draw(); });
$("search").addEventListener("input", () => { shown = SOME; draw(); });
$("kind").addEventListener("change", () => go(tags, $("kind").value));
for (const id of ["whose", "sort", "video", "sound", "file"]) $(id).addEventListener("change", () => { shown = SOME; draw(); });
for (const e of ["popstate", "hashchange"]) window.addEventListener(e, () => { read(); shown = SOME; draw(); });

async function load() {
  let got;
  try {
    const r = await fetch("/api/ideas");
    if (r.status === 403) { closed($("locked")); return; }
    if (!r.ok) throw new Error(`the server said ${r.status}`);
    got = await r.json();
  } catch (e) { $("all").hidden = false; $("count").textContent = `Your films and shows can't be loaded: ${e.message}`; setTimeout(load, 5000); return; }
  const was = new Set([...ticked].map(t => t.paths[0]));
  titles = got.found ? got.found.titles.filter(t => t.paths.length) : [];
  ticked = new Set(titles.filter(t => was.has(t.paths[0])));
  $("all").hidden = false; drawKinds(); draw();
}
read(); load();
