"use strict";
/** What was saved, what the server says about each channel, and what's planned for it. */
let kept = null, mark = "", state = new Map(), plans = new Map(), view = "soon", library = null, kind = "", shownIdeas = 12;
const lines = text => text.split("\n").map(s => s.trim()).filter(Boolean);
const COLORS = 8, FRESH = { path: "", name: "", shuffle: false, turns: false, number: 0, every: 0, trailers: "", breaks: 0, break_length: 2, more: [], slots: [], logo: "", corner: false, tag: "" };
let nextColor = 0;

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

/** One channel: what it is in short, and its fields once it's opened. */
function folder(f = FRESH, open = false) {
  const n = folder.count = (folder.count || 0) + 1, box = make("fieldset", { class: "folder" }), card = make("article", { class: "own", "aria-labelledby": `title${n}` });
  card.color = nextColor++ % COLORS;
  const path = make("input", { id: `path${n}`, autocomplete: "off", autocapitalize: "none", spellcheck: "false", placeholder: "~/Movies/Films", required: true }); path.value = f.path;
  const name = make("input", { id: `name${n}`, autocomplete: "off", placeholder: "The folder's name", maxlength: 100 }); name.value = f.name;
  const order = make("select", { id: `order${n}` }, ...[["name", "One after the other, by name"], ["turns", "Shows take turns, an episode of each"], ["shuffle", "In no particular order"]].map(([v, text]) => make("option", { value: v, text }))); order.value = f.shuffle ? "shuffle" : f.turns ? "turns" : "name";
  const legend = make("legend", { text: "Channel" });
  box.append(legend, make("label", { for: path.id, text: "Folder" }), path, make("label", { for: name.id, text: "Name of the channel" }), name,
    make("label", { for: order.id, text: "Order" }), order);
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
    make("details", { open: f.more.length > 0 }, make("summary", { text: "More folders" }), make("label", { for: more.id, text: "Folders and films that are shown on this channel, too" }), more, make("p", { text: "One on each line. With a folder for each show you choose what's on the channel. It can also be a single film file." })),
    make("details", { open: f.slots.length > 0 || f.every > 0 }, make("summary", { text: "Schedule" }), make("label", { for: every.id, text: "Films and episodes begin" }), every,
      names, times, make("button", { type: "button", text: "Add a time", onclick: () => { const t = slot(names.id); times.append(t); t.querySelector("input").focus(); changed(); } }),
      make("p", { text: "Shows go on with the next episode each time. Around the times, the channel shows everything else." })),
    make("details", { open: f.trailers !== "" }, make("summary", { text: "Ads and trailers" }), make("label", { for: ads.id, text: "Folder with ads or trailers" }), ads, make("p", { text: "They fill the time until the next film when that begins at a set time." }),
      make("label", { for: breaks.id, text: "Interrupt films and episodes" }), breaks, make("label", { for: long.id, text: "Each break" }), long, make("p", { text: "It looks for a quiet, dark moment near each break." })),
    make("details", { open: f.logo !== "" || f.corner }, make("summary", { text: "Logo" }), make("label", { for: logo.id, text: "Picture file" }), logo, make("p", { text: "A PNG file. Without one it takes logo.png from the folder." }),
      make("label", { class: "check" }, corner, document.createTextNode(" Also in the corner of the picture"))),
    make("button", { type: "button", text: "Remove channel", "aria-label": `Remove ${f.name || "this channel"}`, onclick: () => { card.remove(); changed(); $("add").focus(); } }));
  card.value = () => ({ ...f, path: path.value.trim(), name: name.value.trim(), shuffle: order.value === "shuffle", turns: order.value === "turns", every: +every.value, trailers: ads.value.trim(), breaks: ads.value.trim() ? +breaks.value : 0, break_length: +long.value, more: lines(more.value), slots: [...times.children].map(t => t.value()), logo: logo.value.trim(), corner: corner.checked });
  // Named once it's known what's in the folders.
  card.offer = r => { const all = [...r.shows, ...r.inside]; if (all.join("\n") !== names.all) { names.all = all.join("\n"); names.replaceChildren(...all.map(v => make("option", { value: v }))); } };
  const title = make("h3", { id: `title${n}` }), when = make("p", { class: "when" }), now = make("p", { class: "now" });
  const edit = make("button", { type: "button", "aria-expanded": "false", "aria-controls": `fields${n}`, onclick: () => card.open(box.hidden) });
  box.id = `fields${n}`;
  card.open = (yes, k) => {
    box.hidden = !yes; edit.textContent = yes ? "Close" : "Edit"; edit.setAttribute("aria-expanded", yes); edit.setAttribute("aria-label", `${yes ? "Close" : "Edit"} ${title.textContent}`);
    if (yes && k !== undefined) { const t = times.children[k]; if (t) { t.closest("details").open = true; t.scrollIntoView({ block: "center" }); t.querySelector("input").focus({ preventScroll: true }); } }
  };
  /** Says what the channel is, by what's in the fields. */
  card.tell = () => {
    const v = card.value(), id = f.number ? idOf(v) : "", p = plans.get(id) || [], at = Date.now() / 1000, coming = p.filter(a => a[1] > at);
    title.textContent = v.name || last(v.path) || "New channel"; card.name = title.textContent;
    edit.setAttribute("aria-label", `${box.hidden ? "Edit" : "Close"} ${title.textContent}`);
    when.textContent = [v.slots.length ? v.slots.map(inWords).join("; ") + "." : v.turns ? "Shows take turns, day and night." : v.shuffle ? "In no particular order, day and night." : "One after the other, day and night.", v.breaks ? `Ads about every ${v.breaks} minutes.` : v.trailers ? "Ads between shows." : ""].filter(Boolean).join(" ");
    now.textContent = coming.length && coming[0][0] <= at ? `On now: ${called(coming[0])}, until ${time(coming[0][1])}.${coming[1] ? ` Then ${called(coming[1])}.` : ""}` : "";
    now.hidden = !now.textContent;
  };
  card.dataset.color = card.color; card.id_ = f.number ? idOf(f) : "";
  card.append(make("div", { class: "short" }, make("span", { class: "number", text: f.number || "New" }), make("div", { class: "sums" }, title, now, when, make("div", { class: "state", role: "status" })), edit), box);
  $("folders").append(card); card.tell(); card.open(open);
  card.first = path;
  return card;
}
const folders = () => [...$("folders").children];

/** Says what's in a folder. */
function films(card, f, busy) {
  const box = card.querySelector(".state");
  if (!f) { box.textContent = busy && card.id_ ? "Looking at its files\u2026" : ""; return; }
  card.offer(f);
  const n = x => x.toLocaleString(), hours = Math.round(f.seconds / 3600), text = [];
  if (f.films) text.push(`${n(f.films)} ${f.films === 1 ? "film or episode" : "films and episodes"}, ${hours ? `${n(hours)} ${hours === 1 ? "hour" : "hours"}` : `${Math.max(1, Math.round(f.seconds / 60))} min`}.`);
  if (f.left) text.push(`${n(f.left)} more to look at.`);
  if (f.why) text.push(f.why[0].toUpperCase() + f.why.slice(1) + ".");
  if (f.others) text.push(`${n(f.others)} of a kind that can't be read, such as AVI or TS.`);
  if (f.extras) text.push(`${n(f.extras)} ${f.extras === 1 ? "ad or trailer" : "ads and trailers"}.`);
  text.push(...f.notes);
  const open = !!box.querySelector("details[open]"), seen = f.films + f.outs, bar = f.left ? make("progress", { max: seen + f.left, value: seen, "aria-label": "Files looked at" }) : "";
  box.replaceChildren(make("span", { text: text.join(" ") }), bar, f.outs ? make("details", { open }, make("summary", { text: `${n(f.outs)} can't be shown` }), make("ul", {}, ...f.out.map(t => make("li", { text: t })), f.outs > f.out.length ? make("li", { text: `and ${n(f.outs - f.out.length)} more` }) : null)) : "");
}

const last = path => path.split("/").filter(Boolean).pop() || "";
const idOf = f => { const c = (kept ? kept.folders : []).findIndex(x => x.number === f.number); return c < 0 ? "" : ids[c] || ""; };
/** The channels' ids, in the order of the settings. */
let ids = [];
const called = a => a[5] ? `${a[2]} ${a[5]}` : a[2];

/** The days of a time, such as "Mon–Fri". */
function daysOf(t) {
  if (t.days === 127) return "Every day";
  if (t.days === 31) return `${dayName.format(WEEK[0])}\u2013${dayName.format(WEEK[4])}`;
  return WEEK.filter((_, k) => t.days >> k & 1).map(d => dayName.format(d)).join(", ") || "No day";
}
const atClock = m => clock.format(new Date(2024, 0, 1, Math.floor(m / 60) % 24, m % 60));
const nameOf = t => t.show.replace(/\/$/, "") || "Whatever is next";
const inWords = t => `${daysOf(t)} at ${atClock(t.start)}${t.length ? `\u2013${atClock(t.start + t.length)}` : ""}: ${nameOf(t)}`;

/** Which of the lanes next to each other each block gets, so that none hides another. */
function lanes(blocks) {
  blocks.sort((a, b) => a.from - b.from || b.to - a.to);
  let group = [], end = -1;
  const close = () => { for (const b of group) b.of = Math.max(...group.map(x => x.lane)) + 1; group = []; };
  for (const b of blocks) {
    if (b.from >= end) { close(); end = -1; }
    const used = new Set(group.filter(x => x.to > b.from).map(x => x.lane));
    b.lane = 0; while (used.has(b.lane)) b.lane++;
    group.push(b); end = Math.max(end, b.to);
  }
  close(); return blocks;
}

const TALL = 72;
/** The set times of all channels in a week, also those that aren't saved yet. */
function drawWeek() {
  const days = WEEK.map(() => []), today = (new Date().getDay() + 6) % 7;
  for (const card of folders()) for (const [k, t] of card.value().slots.entries()) for (let d = 0; d < 7; d++) if (t.days >> d & 1) {
    // How long one episode takes is only known if it's planned already.
    const real = (plans.get(card.id_) || []).find(a => { const x = new Date(a[0] * 1000); return (x.getDay() + 6) % 7 === d && x.getHours() * 60 + x.getMinutes() === t.start; });
    const long = t.length || (real ? Math.round((real[1] - real[0]) / 60) : 30), one = { card, k, t, long: t.length };
    // What goes on after midnight stays in the evening's column, as in a TV guide.
    days[d].push({ ...one, from: t.start, to: t.start + Math.max(30, long) });
  }
  const all = days.flat();
  if (!all.length) return make("p", { class: "empty", text: "No show has a time of its own yet. Add one under Edit \u2192 Schedule." });
  let first = Math.floor(Math.min(...all.map(b => b.from)) / 60), end = Math.ceil(Math.max(...all.map(b => b.to)) / 60);
  while (end - first < 8) { if (first > 0) first--; if (end - first < 8) end++; }
  const hours = make("div", { class: "hours", "aria-hidden": "true" }, ...[...Array(end - first)].map((_, k) => { const e = make("span", { text: atClock((first + k) * 60) }); e.style.top = `${k * TALL}px`; return e; }));
  const box = make("div", { class: "week" }, hours, ...days.map((list, d) => {
    const day = make("ol", { "aria-label": new Intl.DateTimeFormat(undefined, { weekday: "long" }).format(WEEK[d]) }, ...lanes(list).map(b => {
      const text = `${atClock(b.t.start)}${b.long ? `\u2013${atClock(b.t.start + b.long)}` : ""}`;
      const e = make("li", {}, make("button", { type: "button", class: b.to - b.from < 50 && "brief", "data-color": b.card.color, title: `${b.card.name}: ${inWords(b.t)}`, onclick: () => b.card.open(true, b.k) }, make("strong", { text: nameOf(b.t) }), make("span", { text }), make("span", { text: b.card.name })));
      e.style.setProperty("--from", `${(b.from - first * 60) / 60 * TALL}px`); e.style.setProperty("--long", `${(b.to - b.from) / 60 * TALL}px`);
      e.style.setProperty("--lane", b.lane); e.style.setProperty("--of", b.of); return e;
    }));
    return make("div", { class: d === today ? "day today" : "day" }, make("h3", { text: dayName.format(WEEK[d]) }), day);
  }));
  box.style.setProperty("--tall", `${(end - first) * TALL}px`);
  return box;
}

const PX = 4, HOURS = 24;
/** What's really planned on each channel for the next day. */
function drawSoon() {
  const now = Date.now() / 1000, from = Math.floor(now / 1800) * 1800, end = from + HOURS * 3600, x = t => (t - from) / 60 * PX;
  const cards = folders().filter(c => (plans.get(c.id_) || []).some(a => a[1] > now));
  if (!cards.length) return make("p", { class: "empty", text: folders().some(c => c.id_) ? "The plan isn't ready yet." : "What's on your channels appears here once there are some." });
  const width = `${x(end)}px`, scale = make("div", { class: "scale", "aria-hidden": "true" }, ...[...Array(HOURS * 2)].map((_, k) => { const e = make("span", { text: time(from + k * 1800) }); e.style.left = `${k * 30 * PX}px`; return e; }));
  scale.style.width = width;
  const line = make("i", { class: "at" }); line.style.left = `${x(now)}px`; scale.append(line);
  const rows = cards.map(c => {
    const row = make("ol", { "aria-label": c.name }, ...plans.get(c.id_).filter(a => a[1] > now && a[0] < end).map(a => {
      const e = make("li", { "data-color": c.color, title: `${time(a[0])}\u2013${time(a[1])} ${called(a)}${a[3] ? `: ${a[3]}` : ""}` }, make("strong", { text: a[2] }), make("span", { text: [time(a[0]), a[5]].filter(Boolean).join(" \u00b7 ") }));
      const l = Math.max(0, x(a[0])); e.style.left = `${l}px`; e.style.width = `${x(Math.min(end, a[1])) - l - 2}px`; return e;
    }));
    row.style.width = width; return row;
  });
  const names = make("div", { class: "names" }, make("span"), ...cards.map(c => make("button", { type: "button", "data-color": c.color, text: c.name, onclick: () => { c.open(true); c.scrollIntoView({ block: "start" }); } })));
  return make("div", { class: "soon" }, names, make("div", { class: "strip", tabindex: "0", role: "region", "aria-label": "The next 24 hours" }, scale, ...rows));
}

function draw() {
  const strip = $("view").querySelector(".strip"), at = strip ? strip.scrollLeft : 0;
  $("overview").hidden = !folders().length; $("none").hidden = !!folders().length; $("listhead").parentNode.hidden = !folders().length;
  $("soon").setAttribute("aria-pressed", view === "soon"); $("week").setAttribute("aria-pressed", view === "week");
  $("view").replaceChildren(view === "week" ? drawWeek() : drawSoon());
  const next = $("view").querySelector(".strip"); if (next) next.scrollLeft = at;
}

const KINDS = { genre: "Genres", both: "Genres by decade", network: "Networks", years: "Decades", list: "Collections and tags" };
/** How far looking is. It's below the places to look in, also when those are folded away. */
function drawProgress() {
  const busy = !!(library && library.busy); $("progress").hidden = !busy;
  if (!busy) return;
  $("bar").value = library.part; $("barsays").textContent = `${Math.floor(library.part / 10)}% \u00b7 ${library.at || "Starting"}`;
}
/** What some of the user's titles would make, as cards. */
function drawIdeas() {
  const found = library && library.found, all = found ? found.ideas : [], set = lines($("library").value).length || $("plex").value.trim() || kept.shared.length, text = [];
  $("seek").disabled = !library || library.busy || !(kept.library.length || kept.plex || kept.shared.length);
  if (library && library.busy) text.push("Looking through your films and shows\u2026");
  else if (found) {
    const n = found.titles.filter(t => t.show).length, m = found.titles.length - n, g = found.titles.filter(t => t.genres.length).length;
    text.push(`${n.toLocaleString()} ${n === 1 ? "show" : "shows"} and ${m.toLocaleString()} ${m === 1 ? "film" : "films"}, ${g.toLocaleString()} with a genre.`, ...found.notes);
    if (found.titles.length && !all.length) text.push("None of them go together yet.");
    else if (found.titles.length && !g) text.push("With genres there would be more: sign in with Plex below.");
  } else if (!set) text.push("Say where your films and shows are to get suggestions.");
  $("sought").textContent = text.join(" "); drawProgress();
  const kinds = Object.keys(KINDS).filter(k => all.some(i => i.kind === k));
  if (!kinds.includes(kind)) kind = "";
  $("filters").hidden = kinds.length < 2;
  $("filters").replaceChildren(...["", ...kinds].map(k => make("button", { type: "button", "aria-pressed": String(k === kind), text: k ? KINDS[k] : "All", onclick: () => { kind = k; shownIdeas = 12; drawIdeas(); $("filters").querySelector("[aria-pressed=true]").focus(); } })));
  const some = all.filter(i => !kind || i.kind === kind), made = folders().map(c => { const v = c.value(); return new Set([v.path, ...v.more]); });
  $("ideas").replaceChildren(...some.slice(0, shownIdeas).map((idea, n) => ideaCard(idea, found.titles, made, n)));
  $("moreideas").hidden = some.length <= shownIdeas;
}
function ideaCard(idea, titles, made, n) {
  const mine = idea.titles.map(i => titles[i]), name = idea.show ? idea.name : `${idea.name} films`, count = `${mine.length} ${idea.show ? "shows" : "films"}`;
  const here = new Set(mine.flatMap(t => t.paths)), there = made.some(m => m.size === here.size && [...here].every(p => m.has(p)));
  const boxes = mine.map(t => { const e = make("input", { type: "checkbox" }); e.checked = true; return e; });
  const go = make("button", { type: "button", text: there ? "Already a channel" : "Make channel", disabled: there, "aria-label": `${there ? "Already a channel" : "Make a channel"}: ${name}`, onclick: () => {
    const paths = [...new Set(mine.filter((_, k) => boxes[k].checked).flatMap(t => t.paths))].slice(0, 1001);
    if (!paths.length) return;
    // Shows take turns, as nobody wants all of one first. Films come in any order.
    const card = folder({ ...FRESH, path: paths[0], more: paths.slice(1), name, turns: idea.show, shuffle: !idea.show }, true);
    changed(); drawIdeas(); card.scrollIntoView({ block: "start" }); card.querySelector("input").focus({ preventScroll: true });
    say(`${name} is ready to save. Give it a schedule or ads if you like.`);
  } });
  const sync = () => { if (!there) go.disabled = !boxes.some(b => b.checked); };
  return make("article", { class: "idea", "aria-labelledby": `idea${n}` }, make("h3", { id: `idea${n}`, text: name }),
    make("p", { text: `${count}: ${mine.slice(0, 4).map(t => t.name).join(", ")}${mine.length > 4 ? "\u2026" : ""}` }),
    make("details", {}, make("summary", { text: "Choose which" }), make("ul", { onchange: sync }, ...mine.map((t, k) => make("li", {}, make("label", {}, boxes[k], make("span", { text: `${t.name}${t.year ? ` (${t.year})` : ""}${t.by ? ` \u00b7 shared by ${t.by}` : ""}` })))))), go);
}

/** What's in the fields. The other settings stay as they are. */
const read = () => ({ ...kept, folders: folders().map(c => c.value()), library: lines($("library").value), plex: $("plex").value.trim(), plex_token: $("plex_token").value.trim() });
// The server gives these in another order than the page.
const text = v => JSON.stringify(v, (_, x) => x && typeof x === "object" && !Array.isArray(x) ? Object.fromEntries(Object.entries(x).sort((a, b) => a[0] < b[0] ? -1 : 1)) : x);
const dirty = () => kept !== null && text(read()) !== text(kept);
function changed() {
  const d = dirty();
  $("save").disabled = $("undo").disabled = !d;
  if (d) say("");
  for (const c of folders()) c.tell();
  draw();
}
function say(t, wrong) { $("says").textContent = t; $("says").classList.toggle("wrong", !!wrong); }
function fill(s) {
  const open = new Set(folders().filter(c => c.id_ && !c.querySelector(".folder").hidden).map(c => c.id_));
  $("folders").replaceChildren(); nextColor = 0;
  for (const f of s.folders) folder(f, open.has(idOf(f)));
  $("library").value = s.library.join("\n"); $("library").rows = Math.min(8, Math.max(2, s.library.length + 1)); $("plex").value = s.plex; $("plex_token").value = s.plex_token;
  for (const c of folders()) films(c, state.get(c.id_), true);
  changed(); drawIdeas(); drawPlex();
}

async function load() {
  let got;
  try {
    const r = await fetch("/api/settings");
    if (r.status === 403) { $("locked").hidden = false; return; }
    if (!r.ok) throw new Error(`the server said ${r.status}`);
    got = await r.json();
  } catch (e) { $("form").hidden = false; say(`Your channels can't be loaded: ${e.message}`, true); setTimeout(load, 5000); return; }
  mark = got.mark; kept = got.settings; ids = got.own;
  $("form").hidden = false; $("notes").hidden = !got.wrong;
  if (got.wrong) $("notes").replaceChildren(make("li", { text: `The settings file has a mistake: ${got.wrong}. These are the settings from before; saving puts them in its place.` }));
  fill(kept); say("");
  $("sources").open = !kept.library.length && !kept.plex && !kept.shared.length;
  follow(); ideas(true);
  // Someone may have loaded this page again while signing in.
  if (!signing) try { const s = await get("/api/plex"); signing = s; heard(); if (s.busy) $("sources").open = true; } catch { /* Then it isn't shown. */ }
}

/** Says how reading the folders goes, and what's planned. */
async function follow() {
  clearTimeout(follow.timer);
  let busy = true;
  try {
    const s = await get("/status"); busy = s.refreshing;
    state = new Map((s.refresh.folders || []).map(f => [f.id, f]));
    const shows = await Promise.all(ids.map(id => get(`/api/shows/${id}`).catch(() => [])));
    const next = new Map(ids.map((id, k) => [id, shows[k]])), minute = Math.floor(Date.now() / 60000);
    for (const c of folders()) films(c, state.get(c.id_), busy);
    // Only what's new is drawn again, as someone may be at it.
    if (text([...next]) !== text([...plans]) || minute !== follow.minute) { plans = next; follow.minute = minute; for (const c of folders()) c.tell(); if (!$("view").contains(document.activeElement)) draw(); }
  } catch { /* It's tried again. */ }
  follow.timer = setTimeout(follow, busy ? 1000 : 10000);
}

/** Gets the ideas, and has new ones looked for when they're a day old. */
async function ideas(first) {
  clearTimeout(ideas.timer);
  const was = library && library.busy;
  try {
    // All there is can be a lot, so while it's looking only that is asked for.
    const now = library ? await get("/api/ideas?brief") : null;
    library = now && now.busy ? { ...library, ...now } : await get("/api/ideas");
  } catch { ideas.timer = setTimeout(ideas, 5000); return; }
  if (was && library.busy) drawProgress(); else drawIdeas();
  if (library.busy) ideas.timer = setTimeout(ideas, 500);
  else if (first && (kept.library.length || kept.plex || kept.shared.length) && (!library.found || library.found.at < Date.now() / 1000 - 86400)) seek();
}
async function seek() {
  $("seek").disabled = true;
  try { const r = await fetch("/api/ideas", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }); if (!r.ok) throw new Error(); } catch { $("sought").textContent = "That didn't work. Try again."; $("seek").disabled = false; return; }
  ideas();
}

/** How signing in to Plex goes. The program does it, and this page only shows it. */
let signing = null, page = null;
function drawPlex() {
  const s = signing || { busy: false, asking: "", done: false, why: "", url: "", servers: [] }, on = !!(kept && kept.plex), signs = s.busy && !s.asking;
  const own = signs ? [] : s.servers.filter(x => x.owned), away = own.filter(x => !x.there), there = own.filter(x => x.there), others = s.servers.some(x => !x.owned);
  let host = ""; try { host = new URL(kept.plex).hostname.replace(/^(\d+-\d+-\d+-\d+)\..*plex\.direct$/, (_, a) => a.replace(/-/g, ".")); } catch { /* It's written by hand. */ }
  $("plexsays").textContent = signs ? s.url ? "Say yes on Plex's page, in the other tab. This page goes on by itself." : "Asking Plex\u2026"
    : s.why ? `That didn't work: ${s.why}.`
    : there.length ? `Choose your server.${away.length ? ` ${away.map(x => x.name).join(" and ")} can't be reached from here.` : ""}`
    : away.length ? `You're signed in, but ${away.map(x => x.name).join(" and ")} can't be reached from here. Is it running?`
    : on ? `Connected to your Plex server at ${host}.${s.done || kept.shared.length ? "" : " To see what others share with you, sign in again."}`
    : s.done && !s.after ? `You're signed in, but this account has no Plex server of its own.${others ? " Choose from what others share with you below." : ""}` : "Not connected. With Plex, Heparin knows the genres of your films and shows, and can play what isn't in a folder on this computer.";
  $("plexsays").classList.toggle("wrong", !signs && !!s.why);
  $("signin").hidden = signs || !!there.length; $("signin").disabled = s.busy; $("signin").textContent = on ? "Sign in again" : "Sign in with Plex";
  $("signstop").hidden = !signs; $("signpage").hidden = !(signs && s.url); if (s.url) $("signpage").href = s.url;
  $("forget").hidden = !on || signs || !!there.length;
  $("servers").hidden = !there.length;
  $("servers").replaceChildren(...there.map(x => make("button", { type: "button", text: `Use ${x.name}`, onclick: () => plexDo({ what: "take", server: x.id }) })));
  drawLenders(s, signs);
}

/** The servers that others share: what's used of each, and what else there is once someone wants to know. */
let choosing = "";
function drawLenders(s, signs) {
  const used = new Map((kept ? kept.shared : []).map(x => [x.id, x])), known = new Map(s.servers.filter(x => !x.owned).map(x => [x.id, x]));
  const all = [...new Set([...used.keys(), ...known.keys()])];
  $("sharedbox").hidden = !all.length || signs;
  // What someone has ticked so far stays while something else is drawn.
  const ticked = new Map([...$("lenders").querySelectorAll("input")].map(e => [e.dataset.at, e.checked])), at = document.activeElement && document.activeElement.dataset.at;
  $("lenders").replaceChildren(...all.map(id => {
    const u = used.get(id), k = known.get(id), x = k || u, asks = s.busy && s.asking === id, name = `${x.name}${x.by ? `, shared by ${x.by}` : ""}`, pick = choosing === id && k && k.there && !asks;
    const says = asks ? "Asking what's on it\u2026" : k && k.why ? `That didn't work: ${k.why}.` : pick ? "Which libraries should Heparin use?" : u ? `Uses ${u.libraries.map(l => l.title).join(", ")}.` : "Not used.";
    const boxes = pick ? k.libraries.map(l => { const e = make("input", { type: "checkbox", "data-at": `${id} ${l.key}`, value: l.key }), was = ticked.get(`${id} ${l.key}`); e.checked = was === undefined ? !!u && u.libraries.some(o => o.key === l.key) : was; return e; }) : [];
    const chosen = () => boxes.filter(e => e.checked).map(e => e.value), use = pick && make("button", { type: "button", "data-at": `${id} use`, text: "Use these", onclick: () => { const l = chosen(); choosing = ""; plexDo({ what: "share", server: id, libraries: l }); } });
    const free = () => { if (use) use.disabled = !chosen().length; };
    const row = make("li", {}, make("strong", { text: name }), make("p", { role: "status", class: !asks && k && k.why && "wrong", text: says }),
      pick && make("div", { class: "ticks", role: "group", "aria-label": `Libraries of ${name}`, onchange: free }, ...boxes.map((e, n) => make("label", { class: "check" }, e, document.createTextNode(` ${k.libraries[n].title}`)))),
      make("div", { class: "buttons" }, use,
        pick ? make("button", { type: "button", "data-at": `${id} not`, text: "Cancel", onclick: () => { choosing = ""; drawPlex(); } })
          : make("button", { type: "button", "data-at": `${id} look`, disabled: s.busy, text: u ? "Change" : "Choose libraries", "aria-label": `${u ? "Change" : "Choose"} the libraries of ${name}`, onclick: () => { choosing = id; plexDo({ what: "look", server: id }); } }),
        u && !pick && make("button", { type: "button", "data-at": `${id} drop`, disabled: s.busy, text: "Stop using", "aria-label": `Stop using ${name}`, onclick: () => { choosing = ""; plexDo({ what: "share", server: id, libraries: [] }); } })));
    free(); return row;
  }));
  if (at) { const e = [...$("lenders").querySelectorAll("[data-at]")].find(e => e.dataset.at === at) || $("lenders").querySelector("input, button"); if (e) e.focus({ preventScroll: true }); }
}
async function plexDo(what) {
  clearTimeout(plexDo.timer);
  try {
    const r = await fetch("/api/plex", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(what) });
    if (!r.ok) throw new Error((await r.text()).trim() || `the server said ${r.status}`);
    signing = await r.json();
  } catch (e) { if (page) { page.close(); page = null; } signing = { busy: false, asking: "", done: true, url: "", servers: signing ? signing.servers.filter(x => !x.owned) : [], why: e.message }; drawPlex(); return; }
  await heard();
}
async function heard() {
  drawPlex();
  // The tab was opened when the button was pressed, as browsers don't let a page do that later.
  if (page && signing.url) { page.location.replace(signing.url); page = null; }
  if (!signing.busy && page) { page.close(); page = null; }
  if (signing.busy) { plexDo.timer = setTimeout(async () => { try { signing = await get("/api/plex"); } catch { /* It's asked again. */ } heard(); }, 1000); return; }
  if (!signing.after || mark !== signing.before) return;
  // Only this has changed. What else is in the fields stays, saved or not.
  try {
    const got = await get("/api/settings");
    mark = got.mark; kept = { ...kept, plex: got.settings.plex, plex_token: got.settings.plex_token, shared: got.settings.shared };
    $("plex").value = kept.plex; $("plex_token").value = kept.plex_token;
  } catch { return; }
  changed(); drawPlex(); ideas();
  if (kept.plex || kept.shared.length) $("sources").open = true;
}

async function save() {
  for (const e of $("form").elements) if (!e.checkValidity()) {
    // It could be in a part that's folded away.
    const c = e.closest(".own"); if (c) c.open(true);
    const d = e.closest("details"); if (d) d.open = true;
    e.reportValidity(); return;
  }
  const s = read();
  $("save").disabled = $("undo").disabled = true; say("Saving\u2026");
  try {
    const r = await fetch("/api/settings", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ mark, settings: s }) });
    if (!r.ok) throw new Error((await r.text()).trim() || `the server said ${r.status}`);
  } catch (e) { changed(); say(`Not saved: ${e.message}`, true); return; }
  await load(); say("Saved.");
}

$("add").addEventListener("click", () => { const c = folder(FRESH, true); changed(); c.first.focus(); c.scrollIntoView({ block: "start" }); });
$("soon").addEventListener("click", () => { view = "soon"; draw(); });
$("week").addEventListener("click", () => { view = "week"; draw(); });
$("moreideas").addEventListener("click", () => { shownIdeas += 24; drawIdeas(); });
$("seek").addEventListener("click", seek);
$("signin").addEventListener("click", () => { page = window.open("", "_blank"); if (page) page.opener = null; plexDo({ what: "sign" }); });
$("signstop").addEventListener("click", () => plexDo({ what: "stop" }));
$("forget").addEventListener("click", () => plexDo({ what: "forget" }));
$("form").addEventListener("input", e => { if (!e.target.closest(".idea, .lenders")) changed(); });
$("form").addEventListener("submit", e => { e.preventDefault(); if (dirty()) save(); });
$("undo").addEventListener("click", () => fill(kept));
window.addEventListener("beforeunload", e => { if (dirty()) e.preventDefault(); });
load();
