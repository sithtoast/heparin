"use strict";
const HALF = 1800, DAYS = 14, TALL = 60;
let channels = [], soon = {}, shelf = null, from = 0, follows = true, open = null;
/** What the guide has for each channel, by its ID: `{ at, shows }`. It's asked for when its row comes in sight. */
const full = new Map(), waits = [];
let asking = 0;

const now = () => Date.now() / 1000;
const half = t => Math.floor(t / HALF) * HALF;
const span = () => { const w = $("list").clientWidth || window.innerWidth; return HALF * (w < 560 ? 3 : w < 900 ? 4 : w < 1300 ? 6 : 8); };
const dayName = new Intl.DateTimeFormat(undefined, { weekday: "long", day: "numeric", month: "short" });
/** The same clock time some days later, also where the clocks change in between. */
const plus = (t, n) => { const d = new Date(t * 1000); d.setDate(d.getDate() + n); return d.getTime() / 1000; };
const apart = (a, b) => Math.round((new Date(a * 1000).setHours(0, 0, 0, 0) - new Date(b * 1000).setHours(0, 0, 0, 0)) / 86400000);
const dayOf = t => ({ 0: "Today", 1: "Tomorrow" })[apart(t, now())] || dayName.format(new Date(t * 1000));
const listing = c => { const f = full.get(c.id); return f && f.shows || soon[c.guide] || []; };
const first = s => s && s[0].toUpperCase() + s.slice(1);

/** What's planned for a show, or being recorded: `{ item, tape, rule, part }`. */
function plan(c, s) {
  if (!shelf) return {};
  const all = shelf.planned.filter(i => i.channel === c.id && i.from === s[0] && i.title === s[2]), item = all.find(i => !i.why) || all[0];
  const tape = shelf.tapes.find(t => t.state === "recording" && t.channel === c.id && t.from <= s[0] + 60 && t.ends >= s[1] && t.title === s[2]);
  const rule = shelf.rules.find(r => !r.timed && (!r.channel || r.channel === c.id) && plain(r.title) === plain(s[2]));
  // One by time covers what's on then.
  const part = shelf.planned.find(i => !i.why && i !== item && i.channel === c.id && i.from <= s[0] && i.to >= s[1]);
  return { item, tape, rule, part };
}
const kindOfPlan = p => p.tape ? "taping" : (p.item && !p.item.why) || p.part ? "planned" : "";

/* The rows */
function fill(box, c) {
  const to = from + span(), list = listing(c).filter(s => s[1] > from && s[0] < to), t = now(), loaded = full.has(c.id) && full.get(c.id).shows;
  if (!list.length) { box.replaceChildren(make("p", { text: loaded || !c.guide ? "No listings" : "Loading\u2026" })); return; }
  box.replaceChildren(...list.map(s => {
    const a = Math.max(s[0], from), b = Math.min(s[1], to), is = kindOfPlan(plan(c, s)), what = which(s);
    const e = make("button", { type: "button", "data-part": `s${s[0]}`, class: [s[0] <= t && s[1] > t && "airing", is, s[0] < from && "early", s[1] > to && "late"].filter(Boolean).join(" "), title: s[2],
      "aria-label": [s[2], what, `${time(s[0])} to ${time(s[1])}`, is === "taping" ? "being recorded" : is ? "will be recorded" : ""].filter(Boolean).join(", "), onclick: () => show(c, s) }, make("b", { text: s[2] }), what && make("small", { text: what }));
    e.style.left = (a - from) / (to - from) * 100 + "%"; e.style.width = (b - a) / (to - from) * 100 + "%";
    return e;
  }));
  if (t > from && t < to) { const line = make("i", { class: "at" }); line.style.left = (t - from) / (to - from) * 100 + "%"; box.append(line); }
}
const rows = new Rows($("list"), TALL, c => {
  const box = make("div", { class: "airs" }), e = make("div", { class: "line", role: "group", "aria-label": `${c.number} ${c.name}` },
    make("a", { class: "who", href: `/#${c.id}`, title: `Watch ${c.name}` }, logo(c), make("span", { class: "words" }, make("span", { class: "number", text: c.number }), make("span", { text: c.name }))), box);
  fill(box, c); want(c, e);
  return e;
});
/** Asks for all that the guide has for a channel, if that isn't there yet or is old. What went out of sight meanwhile waits. */
function want(c, e) {
  const f = full.get(c.id);
  if (!c.guide || (f && (f.busy || Date.now() - f.at < 600000))) return;
  waits.push([c, e]); queueMicrotask(ask);
}
function ask() {
  while (asking < 4 && waits.length) {
    const [c, e] = waits.pop();
    if (e.isConnected) fetchShows(c);
  }
}
async function fetchShows(c) {
  const f = full.get(c.id);
  if (f && (f.busy || Date.now() - f.at < 600000)) return f.busy;
  const one = { at: Date.now(), shows: f && f.shows };
  full.set(c.id, one); asking++;
  one.busy = get(`/api/shows/${c.id}`).then(l => { one.shows = l.sort((a, b) => a[0] - b[0]); }, () => { one.at = Date.now() - 590000; }).then(() => {
    one.busy = null; asking--;
    if (full.size > 600) for (const k of [...full.keys()].slice(0, 200)) if (k !== c.id) full.delete(k);
    const e = [...$("list").querySelectorAll(".line")].find(x => x.dataset.key === c.id);
    if (e) keepFocus(e, () => fill(e.querySelector(".airs"), c));
    ask();
  });
  return one.busy;
}
/** Does something that makes the shows of a row anew, and leaves the keyboard on the same one. */
function keepFocus(e, does) {
  const at = e.contains(document.activeElement) && document.activeElement.dataset.part;
  does();
  const b = at && e.querySelector(`[data-part="${at}"]`); if (b) b.focus({ preventScroll: true });
}

/** The times above, the days, and all rows. */
function draw() {
  if (follows) from = half(now());
  const to = from + span(), n = (to - from) / HALF;
  $("ticks").replaceChildren(...[...Array(n)].map((_, k) => make("span", { text: time(from + k * HALF) })));
  const t = now(), day = apart(from, t);
  $("day").replaceChildren(...[...Array(DAYS)].map((_, k) => make("option", { value: k, text: dayOf(plus(t, k)) }))); $("day").value = day;
  $("earlier").disabled = from <= half(t); $("later").disabled = apart(to, t) >= DAYS; $("today").disabled = from === half(t);
  rows.again();
}
/** Goes to another time, but not back to what's over. */
function go(t) { const first = half(now()); from = Math.max(first, half(t)); follows = from === first; draw(); }

/** Which channels are there, and what the search finds. */
function sift() {
  const q = plain($("search").value.trim()), g = $("group").value, listed = c => (soon[c.guide] || []).length > 0, some = channels.some(listed);
  $("bare").hidden = !some || channels.every(listed);
  const of = channels.filter(c => !g || c.group === g), mine = of.filter(c => (!some || $("all").checked || listed(c)) && (!q || c.plain.includes(q) || c.number === q));
  $("hits").hidden = !q;
  if (q) {
    const t = now(), all = of.flatMap(c => listing(c).filter(s => s[1] > t && plain(`${s[2]} ${s[3] || ""}`).includes(q)).map(s => [c, s])).sort((a, b) => a[1][0] - b[1][0]);
    $("found").replaceChildren(...all.slice(0, 40).map(([c, s]) => {
      const is = kindOfPlan(plan(c, s));
      return make("li", {}, make("div", { class: "words" }, make("span", { class: "name", text: s[2] }), which(s) && make("span", { class: "sub", text: which(s) }), make("span", { class: "on", text: `${c.name} \u00b7 ${dayOf(s[0])}, ${time(s[0])} to ${time(s[1])}${is === "taping" ? " \u00b7 being recorded" : is ? " \u00b7 will be recorded" : ""}` })),
        make("button", { type: "button", text: "Details", "aria-label": `Details of ${s[2]} on ${c.name} at ${time(s[0])}`, onclick: () => show(c, s) }));
    }));
    if (!all.length) $("found").replaceChildren(make("li", { class: "none", text: "No show in the next hours matches. To record one whenever it comes, add it by name on the Recordings page." }));
  }
  $("grid").hidden = !mine.length;
  $("says").hidden = mine.length > 0 || !!q; $("says").textContent = channels.length ? "No channels here." : "There are no channels yet.";
  rows.items = mine; draw();
}

/* One show */
async function show(c, s) {
  open = { c, s }; $("wrong").textContent = "";
  tell();
  if (!$("show").open) $("show").showModal();
  // Those from the search only have a title.
  if (s.length < 5) { await fetchShows(c); const whole = listing(c).find(x => x[0] === s[0] && x[2] === s[2]); if (whole && open && open.s === s) { open.s = whole; tell(); } }
}
function tell() {
  const { c, s } = open, p = plan(c, s), t = now(), may = shelf && shelf.may_change, says = [];
  const about = details(s); about[about.length - 1].querySelector("h2").id = "showname";
  about[about.length - 1].querySelector(".info").textContent = [`${dayOf(s[0])}, ${time(s[0])} to ${time(s[1])}`, facts(s, false)].filter(Boolean).join(" \u00b7 ");
  $("about").replaceChildren(...about); $("onwhat").textContent = `${c.number}  ${c.name}`;
  const over = s[1] <= t, shared = p.item && p.item.why === "shared", planned = p.item && !p.item.why, does = [];
  if (over) says.push("It's over.");
  else if (p.tape) says.push("It's being recorded.");
  else if (planned) says.push(p.item.clash ? `It will be recorded, but that's more at once than your provider allows (${p.item.allowed}). It starts as soon as a channel is free.` : "It will be recorded.");
  else if (shared) says.push("It's shared with you, so it can only be watched.");
  else if (p.part) says.push(`It will be recorded with ${p.part.title || p.part.name}, ${time(p.part.from)} to ${time(p.part.to)}.`);
  else if (p.item) says.push({ skipped: "You took this one out.", had: "It's recorded already, or comes earlier.", again: "It's a repeat, so it's left out.", same: "It's recorded from another channel." }[p.item.why] || "");
  if (p.rule && !shared) says.push(p.rule.channel ? "Every episode on this channel is recorded." : "Every episode on any channel is recorded.");
  const looks = p.rule && !p.item && !p.tape && !over && shelf.looking;
  if (looks) says.push("Looking in the guide\u2026");
  if (shelf && !may && !over) says.push("Only the computer that Heparin runs on may record. Its Settings can let others do so.");
  $("state").textContent = says.join(" ");
  const button = (text, path, what, done, main) => make("button", { type: "button", class: main && "main", text, onclick: e => take(e.target, path, what, done) });
  if (may && !over && !shared) {
    if (p.rule) does.push(button("End the series", "/api/unrule", { id: p.rule.id }, "Ended"));
    else does.push(button("Every episode", "/api/rule", { title: s[2], channel: c.id }, "The series is on"));
    if (p.tape) does.push(button("Stop recording", "/api/stop", { id: p.tape.id }, "Stopped"));
    else if (planned) does.push(button("Don't record", "/api/skip", { key: p.item.key, skip: true }, "Taken out"));
    else if (p.item) does.push(button("Record it", "/api/skip", { key: p.item.key, skip: false }, "It's planned", true));
    else if (!p.part && !looks) does.push(button("Record", "/api/record", { channel: c.id, title: s[2], sub: s[3] || "", about: s[4] || "", episode: s[5] || "", from: s[0], to: s[1] }, "It's planned", true));
  }
  if (s[0] <= t && !over) does.push(make("a", { class: "button", href: `/#${c.id}`, text: "Watch" }));
  $("does").replaceChildren(make("button", { text: "Close" }), ...does);
}
async function take(button, path, what, done) {
  for (const b of $("does").querySelectorAll("button")) b.disabled = true;
  try { await send(path, what); $("wrong").textContent = ""; toast(done); } catch (e) { $("wrong").textContent = first(e.message) + "."; }
  await plans();
  if (open) { tell(); const b = $("does").querySelector("button"); if (b) b.focus(); }
}

/* Keeping up */
async function plans() {
  clearTimeout(plans.timer);
  const was = shelf && JSON.stringify([shelf.planned, shelf.rules, shelf.tapes.map(t => [t.id, t.state])]);
  try { shelf = await get("/api/recordings"); } catch {}
  if (shelf) {
    $("manage").hidden = !shelf.may_change && !shelf.locked; $("settings").hidden = $("mine").hidden = $("log").hidden = !shelf.may_set && !shelf.locked;
    if (was !== JSON.stringify([shelf.planned, shelf.rules, shelf.tapes.map(t => [t.id, t.state])])) { sift(); if (open && $("show").open) tell(); }
  }
  plans.timer = setTimeout(() => document.hidden ? (plans.late = true) : plans(), shelf && shelf.looking ? 2000 : 15000);
}
async function load() {
  clearTimeout(load.timer);
  try {
    const [a, b] = await Promise.all([get("/api/channels"), get("/api/soon").catch(() => soon)]);
    channels = a.channels; soon = b; for (const c of channels) c.plain = plain(c.name);
    groups($("group"), channels); sift();
  } catch (e) { if (!channels.length) { $("says").hidden = false; $("says").textContent = `The guide can't be loaded: ${e.message}`; } }
  load.timer = setTimeout(load, channels.length ? 300000 : 5000);
}
document.addEventListener("visibilitychange", () => { if (!document.hidden) { draw(); if (plans.late) { plans.late = false; plans(); } } });
setInterval(() => { if (!document.hidden && channels.length) draw(); }, 60000);

/** With the arrow keys from show to show, and past the edge to another time. */
$("list").addEventListener("keydown", e => {
  const at = e.target.closest(".airs button"), way = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -1, ArrowDown: 1 }[e.key];
  if (!at || !way || e.altKey || e.ctrlKey || e.metaKey) return;
  e.preventDefault();
  if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
    const next = way > 0 ? at.nextElementSibling : at.previousElementSibling;
    if (next && next.tagName === "BUTTON") { next.focus(); return; }
    const key = at.closest(".line").dataset.key, was = from;
    go(from + way * (span() - HALF));
    if (from === was) return;
    const all = [...$("list").querySelectorAll(".line")].find(x => x.dataset.key === key), b = all && all.querySelectorAll(".airs button");
    if (b && b.length) b[way > 0 ? 0 : b.length - 1].focus();
    return;
  }
  const row = at.closest(".line"), x = at.getBoundingClientRect().left + 8, i = +row.dataset.at + way;
  const other = [...$("list").querySelectorAll(".line")].find(l => +l.dataset.at === i);
  if (!other) return;
  const all = [...other.querySelectorAll(".airs button")], b = all.find(z => z.getBoundingClientRect().right > x) || all[all.length - 1];
  if (b) { b.focus({ preventScroll: true }); b.scrollIntoView({ block: "nearest" }); }
});
$("search").addEventListener("input", sift); $("group").addEventListener("change", sift); $("all").addEventListener("change", sift);
$("earlier").addEventListener("click", () => go(from - span() + HALF)); $("later").addEventListener("click", () => go(from + span() - HALF)); $("today").addEventListener("click", () => go(0));
$("day").addEventListener("change", () => go(plus(from, +$("day").value - apart(from, now()))));
$("show").addEventListener("close", () => { if (!$("show").open) open = null; });
let wide = 0;
new ResizeObserver(() => { const n = span(); if (n !== wide) { wide = n; if (channels.length) draw(); } }).observe($("list"));
load(); plans();
