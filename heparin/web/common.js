"use strict";
const $ = id => document.getElementById(id);
/** Plex is said to manage about so many channels from one tuner. */
const MOST_FOR_PLEX = 480;

/** Makes an element. Text always goes in as text, never as HTML: names come from the provider. */
function make(tag, about = {}, ...inside) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(about)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === "text") e.textContent = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v === true ? "" : v);
  }
  e.append(...inside.filter(x => x));
  return e;
}

/** Without case and accents, for searching. */
const plain = s => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

async function get(path) {
  const r = await fetch(path);
  if (!r.ok) throw new Error((await r.text()).trim() || `the server said ${r.status}`);
  return r.json();
}

/** How the pages look. The program writes the theme into each page, so it's there from the start. */
function dress(theme) {
  document.documentElement.dataset.theme = theme;
  let m = document.querySelector("meta[name=theme-color]"); if (!m) { m = make("meta", { name: "theme-color" }); document.head.append(m); }
  m.content = getComputedStyle(document.querySelector(".top")).backgroundColor;
}
dress(document.documentElement.dataset.theme);
// The corner of a window that's in front closes it. It comes last, so that a form begins with its first field.
for (const d of document.querySelectorAll("dialog")) d.append(make("button", { type: "button", class: "shut", "aria-label": "Close", onclick: () => d.close() }));

const clock = new Intl.DateTimeFormat(undefined, { hour: "numeric", minute: "2-digit" });
const time = t => clock.format(new Date(t * 1000));

/** What's on now and what comes after it. */
function current(shows) {
  const now = Date.now() / 1000;
  return (shows || []).filter(s => s[1] > now);
}

/** A picture of a channel, or its first letters while there's none. */
function logo(c) {
  const box = make("span", { class: "logo", "aria-hidden": "true" });
  const letters = () => box.replaceChildren(document.createTextNode([...c.name.replace(/[^\p{L}\p{N}]/gu, "")].slice(0, 2).join("").toUpperCase()));
  if (!/^https?:\/\//.test(c.logo)) { letters(); return box; }
  box.append(make("img", { src: c.logo, alt: "", loading: "lazy", referrerpolicy: "no-referrer", onerror: letters }));
  return box;
}

/** A list that can have tens of thousands of rows, as only those in sight are there. All have the same height. */
class Rows {
  constructor(box, height, row) {
    this.box = box; this.height = height; this.row = row; this.items = []; this.made = new Map();
    this.inner = make("div", { class: "inner" });
    box.replaceChildren(this.inner);
    const draw = () => { if (!this.due) this.due = requestAnimationFrame(() => { this.due = 0; this.draw(); }); };
    box.addEventListener("scroll", draw, { passive: true });
    window.addEventListener("scroll", draw, { passive: true });
    new ResizeObserver(draw).observe(box);
  }
  set(items) { this.items = items; this.again(); }
  /** Makes all rows anew, but leaves the keyboard where it is. */
  again() {
    const at = document.activeElement, row = at && at.closest && at.closest("[data-at]");
    const back = row && this.inner.contains(row) ? [row.dataset.key, at.dataset.part] : null;
    this.inner.replaceChildren(); this.made.clear();
    this.inner.style.height = this.items.length * this.height + "px";
    this.draw();
    if (back) {
      const r = [...this.inner.children].find(e => e.dataset.key === back[0]);
      const p = r && (r.dataset.part === back[1] ? r : r.querySelector(`[data-part="${back[1]}"]`));
      if (p) p.focus({ preventScroll: true });
    }
  }
  draw() {
    const b = this.inner.getBoundingClientRect(), o = this.box.getBoundingClientRect();
    const top = Math.max(0, o.top), bottom = Math.min(window.innerHeight, o.bottom);
    const from = Math.max(0, Math.floor((top - b.top) / this.height) - 8);
    const to = Math.min(this.items.length, Math.ceil((bottom - b.top) / this.height) + 8);
    for (const [i, e] of this.made) if (i < from || i >= to) { if (e.contains(document.activeElement)) continue; e.remove(); this.made.delete(i); }
    for (let i = from; i < to; i++) {
      if (this.made.has(i)) continue;
      const e = this.row(this.items[i], i);
      e.style.top = i * this.height + "px"; e.dataset.at = i; e.dataset.key = this.items[i].id;
      this.made.set(i, e);
      const next = [...this.inner.children].find(x => +x.dataset.at > i);
      this.inner.insertBefore(e, next || null);
    }
  }
  /** Brings row `i` in sight. */
  reveal(i) {
    if (this.box.scrollHeight > this.box.clientHeight + 1) {
      const y = i * this.height;
      if (y < this.box.scrollTop || y + this.height > this.box.scrollTop + this.box.clientHeight) this.box.scrollTop = y - this.box.clientHeight / 2;
    }
    this.draw();
  }
}

/** Fills a choice of groups, and keeps what was chosen. */
function groups(select, channels) {
  const was = select.value, names = [...new Set(channels.map(c => c.group))].filter(Boolean).sort((a, b) => a.localeCompare(b, undefined, { numeric: true }));
  select.replaceChildren(make("option", { value: "", text: "All groups" }), ...names.map(g => make("option", { value: g, text: g })));
  select.value = names.includes(was) ? was : "";
  select.hidden = names.length === 0;
  return names;
}

function toast(text, wrong) {
  const t = $("toast");
  t.textContent = text; t.classList.toggle("wrong", !!wrong); t.classList.add("up");
  clearTimeout(toast.timer); toast.timer = setTimeout(() => t.classList.remove("up"), Math.max(wrong ? 7000 : 2500, text.length * 60));
}

async function send(path, what) {
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(what) });
  if (!r.ok) throw new Error((await r.text()).trim() || `the server said ${r.status}`);
}

/** For a page that's closed to this browser: a field for the password if there is one. Otherwise `box` keeps its text. */
async function closed(box) {
  box.hidden = false;
  let door; try { door = await get("/api/door"); } catch { return; }
  if (!door.locked) {
    if (door.contained) box.textContent = "This page needs a password. Choose one as HEPARIN_PASSWORD where the container is set up, and start it again.";
    return;
  }
  const field = make("input", { type: "password", id: "password", autocomplete: "current-password", required: "" }), says = make("p", { role: "status" }), go = make("button", { class: "main", text: "Open" });
  const form = make("form", { class: "locked win door" }, make("label", { for: "password", text: "Password" }), make("div", { class: "withbutton" }, field, go), make("p", { text: "It was chosen where Heparin was set up. This browser stays signed in for 30 days, or until Heparin is started again." }), says);
  form.addEventListener("submit", async e => {
    e.preventDefault(); go.disabled = true; says.textContent = "";
    try { await send("/api/enter", { password: field.value }); location.reload(); }
    catch (e) { says.textContent = e.message[0].toUpperCase() + e.message.slice(1) + "."; go.disabled = false; field.select(); }
  });
  box.replaceWith(form); field.focus();
}

/** Reads what describes the stream (`moov`): the name that browsers have for its kinds of video and sound. */
function kindOf(d) {
  const find = name => { for (let i = 0; i + 4 <= d.length; i++) if (d[i] === name.charCodeAt(0) && d[i + 1] === name.charCodeAt(1) && d[i + 2] === name.charCodeAt(2) && d[i + 3] === name.charCodeAt(3)) return i + 4; return -1; };
  const hex = n => n.toString(16).padStart(2, "0"), codecs = [];
  const v = find("avcC"), a = find("esds");
  if (v > 0) codecs.push("avc1." + hex(d[v + 1]) + hex(d[v + 2]) + hex(d[v + 3]));
  if (a > 0) { let i = a; while (i < d.length && !(d[i] === 5 && d[i - 13] === 64)) i++; codecs.push("mp4a.40." + (i < d.length ? d[i + 2] >> 3 : 2)); }
  return `video/mp4; codecs="${codecs.join(", ")}"`;
}

/** Takes a stream of MP4 apart. Only whole boxes come out, and each description of the stream with its kinds of video and sound. */
async function* boxes(body) {
  const reader = body.getReader();
  let rest = new Uint8Array(0), head = null;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) return;
      const d = new Uint8Array(rest.length + value.length); d.set(rest); d.set(value, rest.length);
      let at = 0;
      while (at + 8 <= d.length) {
        const size = new DataView(d.buffer, at, 4).getUint32(0);
        if (size < 8) throw new Error("the stream is damaged");
        if (at + size > d.length) break;
        const name = String.fromCharCode(d[at + 4], d[at + 5], d[at + 6], d[at + 7]), box = d.slice(at, at + size);
        at += size;
        if (name === "ftyp") head = box;
        else if (name === "moov") { const all = new Uint8Array((head ? head.length : 0) + box.length); if (head) all.set(head); all.set(box, head ? head.length : 0); head = null; yield { data: all, kind: kindOf(box) }; }
        else yield { data: box };
      }
      rest = d.slice(at);
    }
  } finally { reader.cancel().catch(() => {}); }
}
