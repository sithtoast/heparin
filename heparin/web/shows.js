"use strict";
/* What the guide says about a show: `[from, to, title, name of the episode, about, episode, again, day, rating, picture, kinds]`. */
const which = s => [/^S\d/.test(s[5]) && s[5], s[3]].filter(Boolean).join(" ");
const days = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeZone: "UTC" }), weekday = new Intl.DateTimeFormat(undefined, { weekday: "short", month: "numeric", day: "numeric" });
function facts(s, times = true) {
  const day = s[7] || "";
  return [times && `${time(s[0])} to ${time(s[1])}`, day.length === 10 && !isNaN(Date.parse(day)) ? `First shown ${days.format(new Date(day))}` : day.slice(0, 4), s[8], s[10]].filter(Boolean).join(" \u00b7 ");
}
const poster = s => /^(https?:\/\/|\/art\/)/.test(s[9] || "") && make("img", { src: s[9], alt: "", referrerpolicy: "no-referrer", onerror: e => e.target.remove() });
function details(s) {
  return [poster(s), make("div", {}, make("h2", { text: s[2] }), which(s) && make("p", { class: "which", text: which(s) }), make("p", { class: "info", text: facts(s) }), s[4] && make("p", { class: "plot", text: s[4] }))].filter(Boolean);
}
/** What a channel shows instead of what was planned, as that couldn't be played, in a sentence. */
const bold = (title, episode) => `\u201c${title}\u201d${episode ? ` (${episode})` : ""}`;
function replacedSaid(s) {
  const old = bold(s.title, s.episode), why = s.why.replace(/\.$/, "");
  return s.early ? `This is on instead of ${old}: ${why}.` : s.instead ? `${bold(s.instead, s.instead_episode)} is on instead of ${old}: ${why}.` : `${old} can\u2019t be shown right now: ${why}.`;
}
