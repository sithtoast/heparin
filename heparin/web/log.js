"use strict";
/** The most lines that are shown at once. */
const MOST = 1000;
let size = 0, lines = [], drawn = "";

/** `2026-12-27 13:23:10 ! What happened` */
const parse = l => ({ day: l.slice(0, 10), time: l.slice(11, 19), bad: l[20] === "!", text: l.slice(22), plain: plain(l.slice(22)) });

function draw() {
  const q = plain($("search").value.trim()), bad = $("bad").checked;
  const found = lines.filter(l => (!bad || l.bad) && (!q || l.plain.includes(q))).slice(-MOST).reverse();
  const now = `${lines.length} ${size} ${q} ${bad}`;
  if (now === drawn) return;
  drawn = now;
  const out = [];
  let day = "";
  for (const l of found) {
    if (l.day !== day) { day = l.day; out.push(make("li", { class: "day", text: new Date(`${day}T12:00:00`).toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" }) })); }
    out.push(make("li", { class: l.bad ? "bad" : null }, make("time", { text: l.time }), make("span", { text: l.text })));
  }
  $("lines").replaceChildren(...out);
  $("says").textContent = found.length ? "" : lines.length ? (bad && !q ? "No problems so far." : "Nothing matches.") : "Nothing has happened yet.";
  $("says").hidden = found.length > 0;
}

async function more() {
  try {
    const r = await fetch(`/api/log?from=${size}`);
    if (r.status === 403) {
      $("search").closest(".row").hidden = true;
      $("says").textContent = "The log can only be seen on the computer that this program runs on, at an address that starts with http://127.0.0.1.";
      closed($("says")); return;
    }
    if (!r.ok) throw new Error();
    const from = Number(r.headers.get("X-From")), bytes = await r.arrayBuffer(), got = new TextDecoder().decode(bytes).split("\n").slice(0, -1);
    // Without the beginning, the first line isn't whole.
    if (from !== size) { lines = []; if (from > 0) got.shift(); } else if (!size && from > 0) got.shift();
    size = from + bytes.byteLength;
    lines = lines.concat(got.map(parse)).slice(-20000);
    draw();
  } catch { $("says").hidden = false; $("says").textContent = "The program doesn't answer. Is it running?"; drawn = ""; }
  setTimeout(more, 2000);
}
$("search").addEventListener("input", draw);
$("bad").addEventListener("change", draw);
more();
