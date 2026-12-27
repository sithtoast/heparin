"use strict";
const $ = id => document.getElementById(id);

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
