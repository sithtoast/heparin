"use strict";
/** What was saved, what the server says about each channel, and what's planned for it. */
let kept = null, mark = "", state = new Map(), plans = new Map(), view = "soon", swaps = [], library = null, kind = "", shownIdeas = 12;
const lines = text => text.split("\n").map(s => s.trim()).filter(Boolean);
const COLORS = 8;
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
/** The orders that shows can come in. The first is only for a whole channel. */
const ORDERS = [["name", "One after the other, by name"], ["turns", "Shows take turns"], ["mixed", "Shows take turns, in another order each round"], ["shuffle", "In no particular order"]];
const orders = id => make("select", { id }, ...ORDERS.map(([v, text]) => make("option", { value: v, text })));
/** How many episodes of a show come in a row. It only matters when shows take turns. */
function rows(id, value, order) {
  const e = make("input", { type: "number", id, min: 1, max: 50, required: true }), box = make("div", { class: "rows" }, make("label", { for: id, text: "Episodes of each show in a row" }), e); e.value = value;
  const see = () => { box.hidden = !order.value || !["turns", "mixed"].includes(order.value); }; order.addEventListener("input", see); see();
  box.count = () => box.hidden ? 1 : Math.min(50, Math.max(1, Math.round(+e.value) || 1)); box.see = see; return box;
}
/** A programming block: some shows with a time of their own. `card` is the channel that it's on. */
function slot(card, list, t = { show: "", shows: [], name: "", order: "", run: 1, days: 127, start: 1200, length: 120, only: true }) {
  const n = slot.count = (slot.count || 0) + 1, box = make("fieldset", { class: "slot" }), picked = [...(t.shows.length ? t.shows : t.show ? [t.show] : [])];
  const name = make("input", { id: `block${n}`, autocomplete: "off", maxlength: 100, placeholder: "Saturday morning cartoons" }); name.value = t.name;
  const show = make("input", { id: `show${n}`, list, autocomplete: "off", placeholder: "Add a show or folder" }), chips = make("div", { class: "tagbar", role: "group", "aria-label": "Shows in this block" });
  const byTag = make("select", { id: `bytag${n}`, "aria-label": "Add all with a tag" });
  const from = make("input", { type: "time", id: `from${n}`, required: true }); from.value = onClock(t.start);
  const to = make("input", { type: "time", id: `to${n}` }); to.value = t.length ? onClock(t.start + t.length) : "";
  const only = make("input", { type: "checkbox" }); only.checked = t.only;
  const order = orders(`blockorder${n}`); order.value = t.order || "turns"; const run = rows(`blockrun${n}`, t.run, order);
  const days = WEEK.map((d, k) => { const e = make("input", { type: "checkbox", value: 1 << k }); e.checked = !!(t.days >> k & 1); return e; });
  const day = () => days.reduce((s, e) => s + (e.checked ? +e.value : 0), 0);
  const check = () => days[0].setCustomValidity(day() ? "" : "Choose at least one day.");
  const legend = make("legend"), several = make("div", { class: "several" }, make("label", { for: order.id, text: "Order" }), order, run);
  const drawChips = () => {
    chips.replaceChildren(...picked.map(x => make("button", { type: "button", "aria-label": `Take ${x.replace(/\/$/, "")} out`, onclick: () => { picked.splice(picked.indexOf(x), 1); drawChips(); changed(); show.focus(); } }, make("span", { text: x.replace(/\/$/, "") }), make("span", { class: "x", "aria-hidden": "true", text: "\u00d7" }))));
    if (!picked.length) chips.append(make("p", { text: "Whatever is next on the channel." }));
    several.hidden = picked.length < 2; legend.textContent = nameOf(box.value());
  };
  const take = () => { const v = show.value.trim(); if (!v) return false; if (!picked.includes(v)) picked.push(v); show.value = ""; drawChips(); changed(); return true; };
  show.addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); take(); } });
  // Choosing one from the list is enough.
  show.addEventListener("input", e => { if (card.knows(show.value) && (!e.inputType || e.inputType === "insertReplacementText")) take(); });
  show.addEventListener("change", take);
  box.tags = () => {
    const all = card.tags(), was = byTag.value;
    byTag.replaceChildren(make("option", { value: "", text: "Add all with a tag\u2026" }), ...all.map(([k, x]) => make("option", { value: k, text: `${x.text} (${x.names.length})` }))); byTag.value = was; byTag.hidden = !all.length;
  };
  byTag.addEventListener("input", e => { e.stopPropagation(); const x = card.tags().find(x => x[0] === byTag.value); if (!x) return; for (const v of x[1].names) if (!picked.includes(v)) picked.push(v); if (!name.value.trim()) name.value = x[1].text; byTag.value = ""; drawChips(); changed(); });
  box.append(legend, make("label", { for: name.id, text: "Name of the block" }), name, make("label", { for: show.id, text: "What's in it" }), chips, make("div", { class: "adds" }, show, byTag), several,
    make("div", { class: "days", role: "group", "aria-label": "Days" }, ...days.map((e, k) => make("label", {}, e, make("span", { text: dayName.format(WEEK[k]) })))),
    make("div", { class: "times" }, make("label", {}, document.createTextNode("From "), from), make("label", {}, document.createTextNode("Until "), to)),
    make("p", { text: "With an end it's as many episodes as fit. Without one it's a single film or episode." }),
    make("label", { class: "check" }, only, document.createTextNode(" Only at its times, and not in between")),
    make("button", { type: "button", text: "Remove this block", onclick: () => { const next = box.parentNode.nextElementSibling; box.remove(); changed(); next.focus(); } }));
  box.addEventListener("input", check);
  box.value = () => {
    const left = show.value.trim(), all = left && !picked.includes(left) ? [...picked, left] : picked, title = name.value.trim(), single = all.length < 2 && !(title && all.length);
    return { show: single ? all[0] || "" : "", shows: single ? [] : [...all], name: title, order: all.length > 1 ? order.value : "", run: all.length > 1 ? run.count() : 1, days: day(), start: minutes(from.value || "00:00"), length: to.value ? (minutes(to.value) - minutes(from.value || "00:00") + 1440) % 1440 || 1440 : 0, only: only.checked };
  };
  drawChips(); box.tags(); return box;
}

/** One channel: what it is in short, and its fields once it's opened. */
function folder(f = FRESH, open = false, instead = null) {
  const n = folder.count = (folder.count || 0) + 1, box = make("fieldset", { class: "folder" }), card = make("article", { class: "own", "aria-labelledby": `title${n}` });
  card.color = instead ? instead.color : nextColor++ % COLORS;
  const path = make("input", { id: `path${n}`, autocomplete: "off", autocapitalize: "none", spellcheck: "false", placeholder: "~/Movies/Films", required: true }); path.value = f.path;
  const name = make("input", { id: `name${n}`, autocomplete: "off", placeholder: "The folder's name", maxlength: 100 }); name.value = f.name;
  const order = orders(`order${n}`); order.value = f.turns ? f.shuffle ? "mixed" : "turns" : f.shuffle ? "shuffle" : "name";
  const run = rows(`run${n}`, f.run, order);
  const legend = make("legend", { text: "Channel" });
  box.append(legend, make("label", { for: path.id, text: "Folder" }), path, !f.number && byPath().size ? make("p", {}, document.createTextNode("Or "), make("a", { href: "/category#all", text: "tick what you want among all your films and shows" }), document.createTextNode(" and make a channel of that.")) : "", make("label", { for: name.id, text: "Name of the channel" }), name,
    make("label", { for: order.id, text: "Order" }), order, run);
  const more = make("textarea", { id: `more${n}`, rows: Math.min(8, Math.max(2, f.more.length + 1)), autocapitalize: "none", spellcheck: "false", placeholder: "~/Movies/Another show" }); more.value = f.more.join("\n");
  const names = make("datalist", { id: `names${n}` }), times = make("div", { class: "slots" }, );
  card.knows = v => !!names.known && names.known.has(v);
  /** The tags of the shows on this channel, each with what they're called here. */
  card.tags = () => {
    const all = new Map(), paths = [path.value.trim(), ...lines(more.value)], at = byPath();
    for (const [k, p] of paths.entries()) { const t = at.get(p); if (!t || !t.show) continue; for (const [low, x] of tagsOf(t)) { const e = all.get(low) || { text: x.text, names: [] }; e.names.push(k ? `${last(p)}/` : t.name); all.set(low, e); } }
    return [...all].filter(x => x[1].names.length > 1 || x[1].names.length === paths.length).sort((a, b) => b[1].names.length - a[1].names.length || a[1].text.localeCompare(b[1].text));
  };
  const every = choice(`every${n}`, [[0, "Right after the one before"], [5, "Every 5 minutes"], [10, "Every 10 minutes"], [15, "Every quarter of an hour"], [30, "On the hour and half hour"], [60, "On the hour"]], f.every);
  const ads = make("input", { id: `ads${n}`, autocomplete: "off", autocapitalize: "none", spellcheck: "false", placeholder: "~/Movies/Retro ads" }); ads.value = f.trailers;
  const breaks = choice(`breaks${n}`, [[0, "Never"], ...[8, 10, 12, 15, 20, 30, 45].map(x => [x, `About every ${x} minutes`])], f.breaks);
  const long = choice(`long${n}`, [1, 2, 3, 4, 5].map(x => [x, `Up to ${x} ${x === 1 ? "minute" : "minutes"}`]), f.break_length);
  const logo = make("input", { id: `logo${n}`, autocomplete: "off", autocapitalize: "none", spellcheck: "false", placeholder: "logo.png in the folder" }); logo.value = f.logo;
  const corner = make("input", { type: "checkbox" }); corner.checked = f.corner;
  const kinds = Object.fromEntries(Object.entries(FILE_KINDS).map(([x, all]) => [x, all.map(k => { const e = make("input", { type: "checkbox", value: k }); e.checked = f.kinds.includes(k); return e; })]));
  const chosen = () => { const on = Object.values(kinds).flat().filter(e => e.checked).map(e => e.value); return [...f.kinds.filter(k => on.includes(k)), ...on.filter(k => !f.kinds.includes(k))]; };
  const free = () => { breaks.disabled = !ads.value.trim(); long.disabled = breaks.disabled || breaks.value === "0"; };
  ads.addEventListener("input", free); breaks.addEventListener("input", free); free();
  box.append(
    make("details", { open: f.more.length > 0 }, make("summary", { text: "More folders" }), make("label", { for: more.id, text: "Folders and films that are shown on this channel, too" }), more, make("p", { text: "One on each line. With a folder for each show you choose what's on the channel. It can also be a single film file." })),
    make("details", { open: f.slots.length > 0 || f.every > 0 }, make("summary", { text: "Schedule and blocks" }), make("label", { for: every.id, text: "Films and episodes begin" }), every,
      names, times, make("button", { type: "button", text: "Add a programming block", onclick: () => { const t = slot(card, names.id); times.append(t); t.querySelector("input").focus(); changed(); } }),
      make("p", { text: "Shows go on with the next episode each time. Around its blocks, the channel shows everything else." })),
    make("details", { open: f.kinds.length > 0 }, make("summary", { text: "Kinds of files" }), make("p", { text: "To show only files of some kinds, tick them. Where nothing is ticked, all kinds are shown." }),
      ...[["video", "Video"], ["sound", "Sound"], ["file", "Files"]].map(([x, text]) => make("div", { class: "kinds", role: "group", "aria-label": text }, make("strong", { "aria-hidden": "true", text }), make("div", { class: "days" }, ...kinds[x].map(e => make("label", {}, e, make("span", { text: kindText(e.value) }))))))),
    make("details", { open: f.trailers !== "" }, make("summary", { text: "Ads and trailers" }), make("label", { for: ads.id, text: "Folder with ads or trailers" }), ads, make("p", { text: "They fill the time until the next film when that begins at a set time." }),
      make("label", { for: breaks.id, text: "Interrupt films and episodes" }), breaks, make("label", { for: long.id, text: "Each break" }), long, make("p", { text: "It looks for a quiet, dark moment near each break." })),
    make("details", { open: f.logo !== "" || f.corner }, make("summary", { text: "Logo" }), make("label", { for: logo.id, text: "Picture file" }), logo, make("p", { text: "A PNG file. Without one it takes logo.png from the folder." }),
      make("label", { class: "check" }, corner, document.createTextNode(" Also in the corner of the picture"))),
    make("div", { class: "fieldsend" }, make("button", { type: "button", class: "main", text: "Save channel", onclick: () => saveOne(card) }), make("button", { type: "button", text: "Cancel", onclick: () => { if (f.number) { const c = folder(f, false, card); films(c, state.get(c.id_), true); c.querySelector(".short button").focus(); } else { card.remove(); $("add").focus(); } changed(); } }),
      make("button", { type: "button", text: "Remove channel", "aria-label": `Remove ${f.name || "this channel"}`, onclick: () => { card.remove(); changed(); say(f.number ? `${card.name} is taken away once you save.` : ""); $("add").focus(); } }), make("p", { class: "wrong", role: "alert" })));
  card.number = f.number;
  card.value = () => ({ ...f, path: path.value.trim(), name: name.value.trim(), shuffle: ["shuffle", "mixed"].includes(order.value), turns: ["turns", "mixed"].includes(order.value), run: run.count(), every: +every.value, trailers: ads.value.trim(), breaks: ads.value.trim() ? +breaks.value : 0, break_length: +long.value, more: lines(more.value), slots: [...times.children].map(t => t.value()), logo: logo.value.trim(), corner: corner.checked, kinds: chosen() });
  // Named once it's known what's in the folders.
  card.offer = r => { const all = [...r.shows, ...r.inside]; if (all.join("\n") !== names.all) { names.all = all.join("\n"); names.known = new Set(all); names.replaceChildren(...all.map(v => make("option", { value: v }))); } };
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
    when.textContent = [v.slots.length ? v.slots.map(inWords).join("; ") + "." : v.turns ? `Shows take turns${v.run > 1 ? `, ${v.run} episodes of each` : ""}, day and night.` : v.shuffle ? "In no particular order, day and night." : "One after the other, day and night.", v.breaks ? `Ads about every ${v.breaks} minutes.` : v.trailers ? "Ads between shows." : "", v.kinds.length && `Only ${kindsInWords(v.kinds)}.`].filter(Boolean).join(" ");
    now.textContent = coming.length && coming[0][0] <= at ? `On now: ${called(coming[0])}, until ${time(coming[0][1])}.${coming[1] ? ` Then ${called(coming[1])}.` : ""}` : "";
    now.hidden = !now.textContent;
  };
  card.dataset.color = card.color; card.id_ = f.number ? idOf(f) : "";
  card.append(make("div", { class: "short" }, make("span", { class: "number", text: f.number || "New" }), make("div", { class: "sums" }, title, now, when, make("div", { class: "state", role: "status" })), edit), box);
  times.append(...f.slots.map(t => slot(card, names.id, t)));
  card.retag = () => { for (const t of times.children) t.tags(); };
  more.addEventListener("change", card.retag); path.addEventListener("change", card.retag);
  if (instead) instead.replaceWith(card); else $("folders").append(card);
  card.tell(); card.open(open);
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
  if (f.left) text.push(f.films ? `It's on already, while ${n(f.left)} ${f.left === 1 ? "is" : "are"} still being checked.` : `${n(f.left)} to look at.`);
  if (f.why) text.push(f.why[0].toUpperCase() + f.why.slice(1) + ".");
  if (f.apart) text.push(`${n(f.apart)} of other kinds ${f.apart === 1 ? "is" : "are"} left out${f.others_are.length < 4 ? `: ${f.others_are.map(x => f.apart > 1 ? `${n(x.n)} in ${x.why}` : x.why).join("; ")}` : ""}.`);
  if (f.others) text.push(`${n(f.others)} of a kind that can't be read, such as AVI or TS.`);
  if (f.extras) text.push(`${n(f.extras)} ${f.extras === 1 ? "ad or trailer" : "ads and trailers"}.`);
  text.push(...f.notes);
  const open = [...box.querySelectorAll("details")].map(d => d.open), bar = f.left ? make("progress", { max: Math.max(f.all, f.left), value: Math.max(0, f.all - f.left), "aria-label": "Files checked" }) : "";
  // The reasons come first, as there can be thousands of files.
  const why = x => { const t = x.why.replace(/, which can't be (shown|played) yet$/, ", which Heparin can't $1 yet"); return `${n(x.n)}: ${t}`; };
  box.replaceChildren(make("span", { text: text.join(" ") }), bar, f.outs ? make("details", { open: open[0] }, make("summary", { text: `${n(f.outs)} can't be shown` }), make("ul", {}, ...[...f.whys].sort((a, b) => b.n - a.n).map(x => make("li", { text: why(x) }))),
    make("details", { open: open[1] }, make("summary", { text: "Which files" }), make("ul", {}, ...f.out.map(t => make("li", { text: t })), f.outs > f.out.length ? make("li", { text: `and ${n(f.outs - f.out.length)} more` }) : null))) : "");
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
const nameOf = t => { const all = t.shows.length ? t.shows : t.show ? [t.show] : []; return t.name || (all.length ? all.slice(0, 2).map(x => x.replace(/\/$/, "")).join(", ") + (all.length > 2 ? ` and ${all.length - 2} more` : "") : "Whatever is next"); };
/** Which title each folder or film is. */
function byPath() {
  const found = library && library.found; if (!found) return new Map();
  if (!found.at_) found.at_ = new Map(found.titles.flatMap(t => t.paths.map(p => [p, t])));
  return found.at_;
}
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
  if (!all.length) return make("p", { class: "empty", text: "There are no programming blocks yet. Add one under Edit \u2192 Schedule and blocks." });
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

/** What was shown instead of what was planned, and why, with the newest first. */
function drawSwaps() {
  if (!swaps.length) return make("p", { class: "empty", text: "Everything has been shown as planned. When a film or an episode can\u2019t be played, this says what was on instead, and why." });
  const out = [], day = new Intl.DateTimeFormat(undefined, { weekday: "long", day: "numeric", month: "long" });
  let last = "";
  for (const s of swaps) {
    const d = day.format(new Date(s.at * 1000)), with_ = (t, e) => [make("strong", { text: t }), e && make("span", { text: ` ${e}` })].filter(Boolean);
    if (d !== last) { last = d; out.push(make("li", { class: "date", text: d })); }
    // The plan of the last days still says what came instead of what was taken out of it.
    const then = s.early && (plans.get(s.id) || []).find(a => a[0] <= s.at && a[1] > s.at);
    out.push(make("li", {}, make("time", { text: `${time(s.at)}\u2013${time(s.to)}` }), make("div", {},
      make("p", {}, ...with_(s.title, s.episode), make("small", { text: ` on ${s.name}` })),
      make("p", { class: "why", text: `${s.why[0].toUpperCase()}${s.why.slice(1).replace(/\.$/, "")}.` }),
      make("p", {}, ...(s.instead ? [document.createTextNode("Instead: "), ...with_(s.instead, s.instead_episode)] : then ? [document.createTextNode("Instead: "), ...with_(then[2], then[5])] : [document.createTextNode(s.early ? "Heparin found out before its time and planned something else." : "Instead: a card that says so")])))));
  }
  return make("ol", { class: "swaps" }, ...out);
}

function draw() {
  const strip = $("view").querySelector(".strip"), at = strip ? strip.scrollLeft : 0;
  $("overview").hidden = !folders().length; $("none").hidden = !!folders().length;
  $("soon").setAttribute("aria-pressed", view === "soon"); $("week").setAttribute("aria-pressed", view === "week"); $("replaced").setAttribute("aria-pressed", view === "replaced");
  const recent = swaps.filter(s => s.at > Date.now() / 1000 - 86400).length;
  $("replaced").textContent = recent ? `Replaced (${recent})` : "Replaced"; $("replaced").title = recent ? `${recent} in the last day` : "";
  $("view").replaceChildren(view === "week" ? drawWeek() : view === "replaced" ? drawSwaps() : drawSoon());
  const next = $("view").querySelector(".strip"); if (next) next.scrollLeft = at;
}

const KINDS = { genre: "Genres", both: "Genres by decade", network: "Networks", years: "Decades", list: "Collections and tags", tag: "Your tags" };
/** How far looking is. It's below the places to look in, also when those are folded away. */
function drawProgress() {
  const busy = !!(library && library.busy); $("progress").hidden = !busy;
  if (!busy) return;
  $("bar").value = library.part; $("barsays").textContent = `${Math.floor(library.part / 10)}% \u00b7 ${library.at || "Starting"}`;
}
/** What some of the user's titles would make, as cards. */
function drawIdeas() {
  const found = library && library.found, all = found ? found.ideas : [], set = kept.library.length || kept.plex || kept.shared.length, text = [], q = plain($("findidea").value.trim());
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
  $("findbar").hidden = !found || !found.titles.length;
  const some = all.filter(i => (!kind || i.kind === kind) && (!q || plain(i.name).includes(q))), made = folders().map(c => c.value()).filter(v => !v.kinds.length).map(v => { return new Set([v.path, ...v.more]); });
  $("ideas").replaceChildren(...some.slice(0, shownIdeas).map((idea, n) => ideaCard(idea, found.titles, made, n)));
  $("moreideas").hidden = some.length <= shownIdeas;
}
function ideaCard(idea, titles, made, n) {
  const mine = idea.titles.map(i => titles[i]), name = idea.show ? idea.name : `${idea.name} films`, count = `${mine.length} ${idea.show ? "show" : "film"}${mine.length === 1 ? "" : "s"}`;
  const here = new Set(mine.flatMap(t => t.paths)), there = made.some(m => m.size === here.size && [...here].every(p => m.has(p)));
  const go = make("button", { type: "button", text: there ? "Already a channel" : "Make channel", disabled: there, "aria-label": `${there ? "Already a channel" : "Make a channel"}: ${name}`, onclick: async () => {
    go.disabled = true;
    // It's on at once. What's in other fields stays as it is.
    let card; try { await apply(s => { s.folders.push(channelOf(mine, name)); }); card = addNew(); } catch (e) { toast(`That didn't work: ${e.message}`, true); go.disabled = false; return; }
    drawIdeas(); card.scrollIntoView({ block: "start" }); card.querySelector(".short button").focus({ preventScroll: true }); toast(`${name} is channel ${card.number}.`);
  } });
  // Those with a picture say more.
  const faces = [...mine.filter(t => t.art), ...mine.filter(t => !t.art)].slice(0, 4), to = pageOf(tagsIn(idea), idea.show);
  return make("article", { class: "idea", "aria-labelledby": `idea${n}` }, make("a", { class: "faces", href: to, tabindex: "-1", "aria-hidden": "true" }, ...faces.map(poster)), make("h3", { id: `idea${n}` }, make("a", { href: to, text: name })),
    make("p", { text: `${count}: ${mine.slice(0, 3).map(t => t.name).join(", ")}${mine.length > 3 ? "\u2026" : ""}` }), make("div", { class: "buttons" }, make("a", { class: "button", href: to, text: "Open", "aria-label": `Open ${name}` }), go));
}

/** Saves one thing at once, and leaves everything that's still in the fields alone. */
async function apply(how) {
  const got = await change(how);
  mark = got.mark; kept = got.settings; ids = got.own; changed(); drawPlaces(); return got;
}
/** Shows a channel that was just saved for the first time. */
function addNew(instead) {
  const f = kept.folders[kept.folders.length - 1], card = folder(f, false, instead);
  films(card, null, true); changed(); follow(); return card;
}
/** The first field that isn't right, brought in sight, or nothing. */
function wrongIn(box) {
  for (const e of box.querySelectorAll("input, select, textarea")) if (!e.checkValidity()) {
    // It could be in a part that's folded away.
    const c = e.closest(".own"); if (c) c.open(true);
    for (let d = e.closest("details"); d; d = d.parentNode.closest("details")) d.open = true;
    e.reportValidity(); return e;
  }
  return null;
}
async function saveOne(card) {
  if (wrongIn(card)) return;
  const v = card.value(), buttons = card.querySelectorAll(".fieldsend button"), wrong = card.querySelector(".fieldsend .wrong");
  for (const b of buttons) b.disabled = true; wrong.textContent = "";
  try { await apply(s => { const k = s.folders.findIndex(f => f.number === v.number); if (v.number && k < 0) throw new Error("the channel isn't there any more"); if (v.number) s.folders[k] = v; else s.folders.push(v); }); }
  catch (e) { wrong.textContent = `Not saved: ${e.message}`; for (const b of buttons) b.disabled = false; return; }
  const f = v.number ? kept.folders.find(f => f.number === v.number) : null, next = f ? folder(f, false, card) : addNew(card);
  if (f) films(next, state.get(next.id_), true);
  changed(); drawIdeas(); follow(); next.querySelector(".short button").focus(); toast(`${next.name} is saved.`);
}

/** The folders to look in for suggestions. */
function drawPlaces() {
  $("library").replaceChildren(...kept.library.map(p => make("li", {}, make("span", { text: p }), make("button", { type: "button", text: "Remove", "aria-label": `Don't look in ${p}`, onclick: async e => {
    e.target.disabled = true; try { await apply(s => { s.library = s.library.filter(x => x !== p); }); ideas(); $("newplace").focus(); } catch (x) { $("placewrong").textContent = `That didn't work: ${x.message}.`; e.target.disabled = false; }
  } }))));
}
async function lookThere() {
  const p = $("newplace").value.trim(); if (!p) { $("newplace").focus(); return; }
  $("lookthere").disabled = true; $("placewrong").textContent = "";
  try { await apply(s => { if (!s.library.includes(p)) s.library.push(p); }); $("newplace").value = ""; ideas(); } catch (e) { $("placewrong").textContent = `That didn't work: ${e.message}.`; }
  $("lookthere").disabled = false;
}
async function connect() {
  $("connect").disabled = true; $("connectwrong").textContent = "";
  try { await apply(s => { s.plex = $("plex").value.trim(); s.plex_token = $("plex_token").value.trim(); }); drawPlex(); ideas(); } catch (e) { $("connectwrong").textContent = `That didn't work: ${e.message}.`; }
  $("connect").disabled = false;
}

/** What's in the fields. The other settings stay as they are. */
const read = () => ({ ...kept, folders: folders().map(c => c.value()) });
// The server gives these in another order than the page.
const text = v => JSON.stringify(v, (_, x) => x && typeof x === "object" && !Array.isArray(x) ? Object.fromEntries(Object.entries(x).sort((a, b) => a[0] < b[0] ? -1 : 1)) : x);
const dirty = () => kept !== null && text(read()) !== text(kept);
function changed() {
  const d = dirty();
  $("savebar").hidden = !d;
  if (d) say("There are changes that aren't saved yet.");
  for (const c of folders()) c.tell();
  draw();
}
function say(t, wrong) { $("says").textContent = t; $("says").classList.toggle("wrong", !!wrong); }
function fill(s) {
  const open = new Set(folders().filter(c => c.id_ && !c.querySelector(".folder").hidden).map(c => c.id_));
  $("folders").replaceChildren(); nextColor = 0;
  for (const f of s.folders) folder(f, open.has(idOf(f)));
  drawPlaces(); $("plex").value = s.plex; $("plex_token").value = s.plex_token;
  for (const c of folders()) films(c, state.get(c.id_), true);
  changed(); drawIdeas(); drawPlex();
}

async function load() {
  let got;
  try {
    const r = await fetch("/api/settings");
    if (r.status === 403) { closed($("locked")); return; }
    if (!r.ok) throw new Error(`the server said ${r.status}`);
    got = await r.json();
  } catch (e) { $("form").hidden = false; $("savebar").hidden = false; $("save").hidden = $("undo").hidden = true; say(`Your channels can't be loaded: ${e.message}`, true); setTimeout(load, 5000); return; }
  mark = got.mark; kept = got.settings; ids = got.own;
  $("save").hidden = $("undo").hidden = false; $("form").hidden = false; $("notes").hidden = !got.wrong;
  if (got.wrong) $("notes").replaceChildren(make("li", { text: `The settings file has a mistake: ${got.wrong}. These are the settings from before; saving puts them in its place.` }));
  if (!got.converts) { $("notes").hidden = false; $("notes").append(make("li", { text: `Heparin can\u2019t make channels of your own films here, as that needs a video chip${got.chip ? ` (${got.chip})` : ""}. What you set up here is kept, but such channels don\u2019t show up.` })); }
  fill(kept);
  const at = /^#channel=(\d+)$/.exec(location.hash), card = at && folders().find(c => c.number === +at[1]);
  if (card) { history.replaceState(null, "", "/mine"); card.open(true); card.scrollIntoView({ block: "start" }); }
  $("sources").open = !kept.library.length && !kept.plex && !kept.shared.length;
  follow(); ideas(true); links(true);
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
    const others = (await get("/api/replaced").catch(() => ({ all: swaps }))).all.sort((a, b) => b.at - a.at), more = text(others) !== text(swaps); swaps = others;
    const next = new Map(ids.map((id, k) => [id, shows[k]])), minute = Math.floor(Date.now() / 60000);
    for (const c of folders()) films(c, state.get(c.id_), busy);
    // Only what's new is drawn again, as someone may be at it.
    if (more || text([...next]) !== text([...plans]) || minute !== follow.minute) { plans = next; follow.minute = minute; for (const c of folders()) c.tell(); if (!$("view").contains(document.activeElement)) draw(); }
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
  if (was && library.busy) drawProgress(); else { drawIdeas(); for (const c of folders()) c.retag(); }
  if (library.busy) ideas.timer = setTimeout(ideas, 500);
  else if (first && (kept.library.length || kept.plex || kept.shared.length) && (!library.found || library.found.at < Date.now() / 1000 - 86400 || library.found.form < 4)) seek();
}
async function seek() {
  $("seek").disabled = true;
  try { const r = await fetch("/api/ideas", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }); if (!r.ok) throw new Error(); } catch { $("sought").textContent = "That didn't work. Try again."; $("seek").disabled = false; return; }
  ideas();
}

/** The Plex servers in use. They're only asked when the page opens or someone presses the button; what's playing the program knows by itself. */
async function links(ask) {
  clearTimeout(links.timer);
  let wait = 5000;
  try {
    if (ask) await fetch("/api/plex", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ what: "check" }) });
    if (!document.hidden || ask) { const s = await get("/api/connections"); if (s.busy) wait = 500; if (text(s) !== links.was) { links.was = text(s); drawLinks(s); } }
  } catch { /* It's tried again. */ }
  links.timer = setTimeout(links, wait);
}
function drawLinks(s) {
  $("links").hidden = !s.servers.length; $("relink").disabled = s.busy;
  $("linklist").replaceChildren(...s.servers.map(x => {
    const a = x.answer, plays = x.plays.map(p => p.title ? `Playing ${p.title} on ${p.channel}.` : `Getting something ready for ${p.channel}.`);
    return make("li", {}, make("strong", { text: x.id ? `${x.name}${x.by ? `, shared by ${x.by}` : ""}` : "Your own Plex server" }),
      make("p", { class: a && a.why && "wrong", text: a ? a.why ? `It doesn't work right now: ${a.why}.` : `It answers, in ${a.ms < 1000 ? `${a.ms} ms` : `${(a.ms / 1000).toFixed(1)} s`}.` : s.busy ? "Asking it\u2026" : "Not asked yet." }),
      ...(plays.length ? plays : ["Nothing is playing from it."]).map(t => make("p", { text: t })));
  }));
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
    links(true);
  } catch { return; }
  changed(); drawPlex(); ideas();
  if (kept.plex || kept.shared.length) $("sources").open = true;
}

async function save() {
  if (wrongIn($("form"))) return;
  const s = read();
  $("save").disabled = $("undo").disabled = true; say("Saving\u2026");
  try {
    const r = await fetch("/api/settings", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ mark, settings: s }) });
    if (!r.ok) throw new Error((await r.text()).trim() || `the server said ${r.status}`);
  } catch (e) { say(`Not saved: ${e.message}`, true); return; } finally { $("save").disabled = $("undo").disabled = false; }
  await load(); toast("Saved.");
}

$("add").addEventListener("click", () => { const c = folder(FRESH, true); changed(); c.first.focus(); c.scrollIntoView({ block: "start" }); });
$("soon").addEventListener("click", () => { view = "soon"; draw(); });
$("week").addEventListener("click", () => { view = "week"; draw(); });
$("replaced").addEventListener("click", () => { view = "replaced"; draw(); });
$("moreideas").addEventListener("click", () => { shownIdeas += 24; drawIdeas(); });
$("seek").addEventListener("click", seek);
$("relink").addEventListener("click", () => links(true));
$("signin").addEventListener("click", () => { page = window.open("", "_blank"); if (page) page.opener = null; plexDo({ what: "sign" }); });
$("signstop").addEventListener("click", () => plexDo({ what: "stop" }));
$("forget").addEventListener("click", () => plexDo({ what: "forget" }));
$("form").addEventListener("input", e => { if (e.target.closest(".own")) changed(); });
$("form").addEventListener("submit", e => { e.preventDefault(); if (dirty()) save(); });
$("undo").addEventListener("click", () => fill(kept));
$("lookthere").addEventListener("click", lookThere);
$("newplace").addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); lookThere(); } });
$("connect").addEventListener("click", connect);
$("findidea").addEventListener("input", () => { shownIdeas = 12; drawIdeas(); });
// Channels can be made on a category's page in the meantime.
window.addEventListener("focus", async () => { if (!kept || dirty()) return; try { const got = await get("/api/settings"); if (got.mark !== mark && !dirty()) load(); } catch { /* It's noticed when saving. */ } });
window.addEventListener("beforeunload", e => { if (dirty()) e.preventDefault(); });
load();
