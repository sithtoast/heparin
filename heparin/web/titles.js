"use strict";
/* Films and shows, their tags and pictures, for the pages that make channels of them. */
const FRESH = { path: "", name: "", shuffle: false, turns: false, run: 1, number: 0, every: 0, trailers: "", breaks: 0, break_length: 2, more: [], slots: [], logo: "", corner: false, tag: "", kinds: [] };
/** The kinds of files, as `kinds.blood` has them. */
const FILE_KINDS = { video: ["MPEG-2", "MPEG-4", "VC-1", "H.264", "H.265", "VP8", "VP9", "AV1"], sound: ["AAC", "AC-3", "E-AC-3", "DTS", "TrueHD", "FLAC", "Opus", "Vorbis", "MP3", "MP2"], file: ["MKV", "MP4", "MOV", "WebM"] };
const kindText = k => ({ "H.265": "H.265 (HEVC)", "MPEG-4": "MPEG-4 (DivX, Xvid)" })[k] || k;
/** Kinds in words: `VC-1 or MPEG-4 with DTS sound, as MKV`. */
function kindsInWords(kinds) {
  const of = sort => FILE_KINDS[sort].filter(k => kinds.includes(k)), either = new Intl.ListFormat("en", { type: "disjunction" }), [v, s, f] = ["video", "sound", "file"].map(x => either.format(of(x)));
  return [v, s && `${v ? "with " : ""}${s} sound`, f && (v || s ? `as ${f}` : `${f} files`)].filter(Boolean).join(" ");
}

/** Changes the settings at once. `how` gets them as they are now and changes them. Returns what the server has then. */
async function change(how) {
  const got = await get("/api/settings");
  if (got.wrong) throw new Error(`the settings file has a mistake: ${got.wrong}`);
  how(got.settings);
  await send("/api/settings", { mark: got.mark, settings: got.settings });
  return get("/api/settings");
}

const low = s => s.toLowerCase();
/** `80s`, or `2000s`. */
const decade = y => y < 1900 || y > 2100 ? "" : y < 2000 ? `${String(Math.floor(y % 100 / 10) * 10).padStart(2, "0")}s` : `${Math.floor(y / 10) * 10}s`;
/** All that a title can be found by: how it's written, and what kind of tag it is. */
function tagsOf(t) {
  if (t.all) return t.all;
  const all = new Map(), put = (x, kind) => { if (x && !all.has(low(x))) all.set(low(x), { text: x, kind }); };
  for (const x of t.genres) put(x, "genre");
  for (const x of t.lists) put(x, "list");
  if (t.show) put(t.network, "network");
  put(decade(t.year), "years");
  for (const x of t.own) put(x, "tag");
  return t.all = all;
}
/** The tags that a suggestion stands for: one for a genre of some years has two. */
const tagsIn = idea => { const k = idea.name.indexOf(" "); return idea.kind === "both" ? [idea.name.slice(0, k), idea.name[k + 1].toUpperCase() + idea.name.slice(k + 2)] : [idea.name]; };
/** Where the page is for what has all these tags. */
const pageOf = (tags, show) => `/category#${show === undefined ? "all" : show ? "shows" : "films"}${tags.map(t => `/${encodeURIComponent(t)}`).join("")}`;

/** The picture of a title, or its name while there's none. */
function poster(t) {
  const box = make("span", { class: "poster", "aria-hidden": "true" });
  const name = () => box.replaceChildren(make("span", { text: t.name }));
  if (t.art) box.append(make("img", { src: `/art/${t.art}.jpg`, alt: "", loading: "lazy", decoding: "async", width: 160, height: 240, onerror: name })); else name();
  return box;
}

/** The files that a title's kinds are known of, and all those of a show in one. */
const filesOf = t => t.show ? [{ path: "", kinds: t.kinds }] : t.versions;
const isOf = (t, kinds) => !kinds.length || filesOf(t).some(v => kinds.every(k => v.kinds.includes(k)));
/** Where a title is, or of a film with several files, the one of the right kinds. */
const pathsOf = (t, kinds) => { const v = kinds.length && !t.show && t.versions.find(v => kinds.every(k => v.kinds.includes(k))); return v ? [v.path] : t.paths; };

/** A channel made of titles. Shows take turns, as nobody wants all of one first. Films come in any order. */
function channelOf(titles, name, kinds = []) {
  const paths = [...new Set(titles.flatMap(t => pathsOf(t, kinds)))].slice(0, 1001), shows = titles.filter(t => t.show).length;
  return { ...FRESH, path: paths[0], more: paths.slice(1), name, turns: shows > 0, shuffle: shows === 0, kinds };
}
