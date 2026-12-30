"""Tests what folder channels show when: several folders in one channel, times for shows, marathons, round starting times, ads between
and inside films, logos, and the live picture in the guide channel. It needs FFmpeg.

Without arguments it does its parts at the same time: `plan`, `play` and `guide`."""
import array, glob, json, os, re, shutil, subprocess, sys, tempfile, threading, time, urllib.request, xml.dom.minidom
from provider import Heparin, Provider, Viewer, look
if len(sys.argv) == 1:
    all_ = [subprocess.Popen([sys.executable, __file__, x], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for x in ("plan", "play", "guide")]
    for b in all_: print(b.communicate()[0], end="")
    print("PASS" if not any(b.returncode for b in all_) else "FAIL"); sys.exit(any(b.returncode for b in all_))
PART = sys.argv[1]; bad = []
def check(ok, what, says=""):
    print(("ok   " if ok else "BAD  ") + what + (f": {says}" if says != "" else ""), flush=True)
    if not ok: bad.append(what)
def run(*a): return subprocess.run(a, capture_output=True)
def wait(what, seconds=20):
    end = time.time() + seconds
    while time.time() < end:
        if what(): return True
        time.sleep(0.2)
    return False
D = tempfile.mkdtemp(prefix="heparin-schedule-")
def film(path, seconds, tone=300, rise=True, dark=0, still=0, grey=60):
    """Gets brighter by one step every four seconds. It's dark and quiet for a second at `dark`, and only quiet at `still`."""
    os.makedirs(os.path.dirname(f"{D}/{path}"), exist_ok=True)
    quiet = f"(1-between(t,{dark},{dark + 1}))*(1-between(t,{still},{still + 1}))" if dark else "1"
    light = f"geq=lum='if({'between(T,%d,%d)' % (dark, dark + 1) if dark else '0'},16,{grey}+{'floor(T/4)' if rise else '0'})':cb=128:cr=128"
    r = run("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=black:s=64x36:r=10,{light}", "-f", "lavfi", "-i", f"aevalsrc='0.3*sin(2*PI*{tone}*t)*{quiet}':s=48000", "-t", str(seconds),
        "-c:v", "libx264", "-preset", "ultrafast", "-qp", "12", "-g", "50", "-c:a", "aac", f"{D}/{path}"); assert not r.returncode, r.stderr
def films(*all_): t = [threading.Thread(target=film, args=a, kwargs=k) for a, k in all_]; [x.start() for x in t]; [x.join() for x in t]
def png(name, kind, size="200x100"): run("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"gradients=s={size}:c0=white:c1=0x505050:x0=0:y0=0:x1=200:y1=0:d=1", "-frames:v", "1", "-pix_fmt", kind, "-pred", "mixed", f"{D}/{name}")
def post(path, what):
    r = urllib.request.Request(f"http://127.0.0.1:{s.port}{path}", json.dumps(what).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=20) as u: return u.status, u.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
def settings(**new):
    g = json.loads(s.get("/api/settings")[1]); return post("/api/settings", {"mark": g["mark"], "settings": {**g["settings"], **new}})
def calm(): time.sleep(0.6); return wait(lambda: not s.status()["refreshing"], 25)
def plan(): return json.load(open(glob.glob(D + "/tv-data/own-*.json")[0]))["airings"]
def state(): return s.status()["refresh"]["folders"][0]
def minute(t): x = time.localtime(t); return x.tm_hour * 60 + x.tm_min
s = None
try:
    if PART == "plan":
        films(*[((f"Films/{n}.mkv", l), {}) for n, l in (("a", 60), ("b", 50), ("c", 70))], *[((f"Taxi/Season 1/Taxi.S01E0{i}.mkv", 450), {"dark": 200, "still": 230}) for i in (1, 2, 3)],
            *[((f"Cheers/S01E0{i}.mkv", 100), {}) for i in (1, 2)], *[((f"Films/ads/ad{i}.mp4", 10 * i), {}) for i in (1, 2, 3)])
        now = int(time.time()); at = now + 3600 - now % 60; day = 1 << time.localtime(at + 3600).tm_wday
        one = {"path": D + "/Films", "name": "Retro", "number": 901, "more": [D + "/Taxi", D + "/Cheers"], "trailers": D + "/Films/ads", "breaks": 5, "break_length": 1,
            "slots": [{"show": "Taxi", "start": minute(at)}, {"show": "Cheers/", "days": day, "start": minute(at + 3600), "length": 60}, {"show": "Nothing"}]}
        s = Heparin(D, playlist="", stay_awake=False, folders=[one]); s.ready(); calm(); wait(lambda: state()["films"] == 8); p = plan(); st = state()
        check(st["films"] == 8 and st["extras"] == 3 and set(st["shows"]) == {"Taxi", "Cheers"} and set(st["inside"]) == {"Taxi/", "Cheers/"}, "three folders make one channel, and the ads aren't films", (st["films"], st["extras"]))
        check(any("Nothing" in n for n in st["notes"]), "a time for something that isn't there is told", st["notes"])
        taxi = [a for a in p if a["title"] == "Taxi" and a["kind"] == ""]
        check([a["from"] for a in taxi] == [at + 86400 * i for i in range(len(taxi))] and len(taxi) == 3, "a show comes at its time each day, and at no other")
        check([a["episode"] for a in taxi] == ["S01E01", "S01E02", "S01E03"], "with the next episode each time")
        m = [a for a in p if a["title"] == "Cheers"]; check(m[0]["from"] == at + 3600 and all(at + 3600 <= a["from"] and a["to"] <= at + 7200 for a in m) and 30 <= len(m) <= 36, "a marathon takes its hour, on its day only", len(m))
        check(all(a["to"] == b["from"] for a, b in zip(p, p[1:])), "there's no moment without a plan")
        cut = [a["stop"] for a in p if a["title"] == "Taxi" and a["stop"]]; check(len(cut) == 3 and all(200000 <= c <= 201000 for c in cut), "breaks come where it's dark and quiet, not just quiet", cut)
        i = next(i for i, a in enumerate(p) if a["stop"]); k = next(k for k in range(i + 1, len(p)) if p[k]["kind"] == "part")
        check(all(a["kind"] == "extra" for a in p[i + 1:k]) and k - i > 1 and p[k]["from"] - p[i + 1]["from"] <= 60 and p[k]["skip"] == p[i]["stop"] and p[k]["file"] == p[i]["file"], "with ads in it, and the show goes on where it was", k - i - 1)
        x = xml.dom.minidom.parseString(s.get("/guide.xml")[1]); g = [(e.getElementsByTagName("title")[0].firstChild.data, e.getAttribute("start"), e.getAttribute("stop")) for e in x.getElementsByTagName("programme")]
        t = [e for e in g if e[0] == "Taxi"]; stamp = lambda e, k: time.mktime(time.strptime(e[k][:14], "%Y%m%d%H%M%S")) + (time.localtime().tm_gmtoff - (int(e[k][15:18]) * 3600 + int(e[k][15] + e[k][18:20]) * 60))
        check(len(t) == 3 and 450 < stamp(t[0], 2) - stamp(t[0], 1) <= 520 and all(e[0] in ("a", "b", "c", "Taxi", "Cheers", "Coming up") for e in g), "the guide has a show as one, without the ads", stamp(t[0], 2) - stamp(t[0], 1))
        # Round starting times.
        check(settings(folders=[{**one, "every": 15, "slots": []}])[0] == 200 and calm() and wait(lambda: len([a for a in plan() if a["from"] > time.time() + 120 and a["kind"] == ""]) > 9), "how it goes can be changed")
        p = [a for a in plan() if a["from"] > time.time() + 1]; starts = [a for a in p if a["kind"] == ""]; off = (time.localtime().tm_gmtoff)
        check(all((a["from"] + off) % 900 == 0 for a in starts[1:]), "films begin on the quarter of an hour", len(starts)); ads = [a["file"] for a in p if a["kind"] == "extra"]
        check(sum(a["to"] - a["from"] for a in p if a["kind"] == "gap") < 0.05 * (p[-1]["to"] - p[0]["from"]) and max(ads.count(x) for x in set(ads)) <= min(ads.count(x) for x in set(ads)) * 1.3, "ads fill the time until then, all as often", sorted(ads.count(x) for x in set(ads)))
        # A programming block with two shows, two episodes of each in a row.
        block = {"name": "Late laughs", "shows": ["Taxi", "Cheers/"], "order": "turns", "run": 2, "start": minute(at), "length": 60}
        check(settings(folders=[{**one, "breaks": 0, "slots": [block]}])[0] == 200 and calm() and wait(lambda: any(a["slot"] for a in plan())), "a block can be set")
        p = plan(); b = [a["title"][0] + a["episode"][-1] for a in p if a["slot"] == at and a["kind"] == ""]
        check(b[:8] in (["C1", "C2", "T1", "T2", "C1", "C2", "T3"], ["C1", "C2", "T1", "T2", "C1", "C2", "T3", "C1"]) or b[:6] == ["C1", "C2", "T1", "T2", "C1", "C2"], "its shows take turns, two episodes each", b)
        check(all(a["title"] not in ("Taxi", "Cheers") for a in p if not a["slot"] and a["from"] > now + 5 and a["to"] < at), "and are on at no other time")
        no = {"slots": [{**block, "order": "x"}]}, {"slots": [{**block, "run": 0}]}, {"slots": [{**block, "shows": [""]}]}, {"run": 0}, {"breaks": 5, "trailers": ""}, {"breaks": 2}, {"every": 7}, {"more": ["Films"]}, {"more": [D + "/nowhere"]}, {"more": [D + "/Films"]}, {"slots": [{"days": 0}]}, {"slots": [{"start": 1440}]}, {"trailers": D + "/Films"}, {"logo": "x.png"}
        codes = [settings(folders=[{**one, **n}])[0] for n in no]; check(codes == [400] * len(no), "settings that can't work are refused", codes)
        # Logos.
        wrong = []
        for kind in ("rgba", "rgb24", "gray", "pal8", "monob", "rgb48be", "ya8", "rgba64be"):
            png("Films/logo.png", kind); post("/api/refresh", {}); calm(); url = re.search(r'tvg-logo="http://[^/]*(/logo/[^"]*)"', s.get("/playlist.m3u")[1].decode())
            if state()["notes"] and any("logo" in n for n in state()["notes"]) or not url or s.get(url[1])[1] != open(D + "/Films/logo.png", "rb").read(): wrong.append((kind, state()["notes"]))
        check(not wrong, "logos of all kinds of PNG are taken", wrong); open(D + "/Films/logo.png", "w").write("no picture"); post("/api/refresh", {}); calm()
        check(any("PNG" in n for n in state()["notes"]), "what isn't a picture is told", state()["notes"]); os.remove(D + "/Films/logo.png"); post("/api/refresh", {}); calm(); check(b"tvg-logo" not in s.get("/playlist.m3u")[1], "and without one there's none")
    elif PART == "play":
        films((("F/Film.mkv", 450), {"dark": 220, "still": 240}), *[((f"ads/ad{i}.mp4", 5), {"tone": 900, "rise": False, "grey": 200 + i * 10}) for i in (1, 2)]); png("F/logo.png", "rgb24")
        s = Heparin(D, playlist="", stay_awake=False, folders=[{"path": D + "/F", "name": "F", "number": 901, "trailers": D + "/ads", "breaks": 5, "break_length": 1, "corner": True}]); s.ready(); calm(); wait(lambda: state()["films"] == 1)
        # As if it had begun long ago, so that the break is soon.
        s.p.terminate(); s.p.wait(); f = glob.glob(D + "/tv-data/own-*.json")[0]; p = json.load(open(f)); a = p["airings"]; by = a[0]["to"] - int(time.time()) - 14
        for x in a: x["from"] -= by; x["to"] -= by
        json.dump(p, open(f, "w")); s.begin(); s.ready(); calm(); G = list(s.ids().values())[0]
        v = Viewer(s, G, 34, D + "/v.ts"); v.join(); run("ffmpeg", "-v", "error", "-y", "-i", D + "/v.ts", "-t", "33", "-c", "copy", D + "/w.ts"); widths, back, holes, err, _ = look(D + "/w.ts")
        check(v.code == 200 and widths == [1920] and not back and not holes, "a break is no break in the stream", (widths, back, holes))
        m = run("ffmpeg", "-v", "error", "-i", D + "/w.ts", "-vf", "crop=200:200:200:200,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-", "-an", "-f", "null", "-").stdout.decode()
        pics = [(float(t), float(y)) for t, y in re.findall(r"pts_time:(\S+)\n\S+YAVG=(\S+)", m)]; ad = [t for t, y in pics if y > 195]; first, last = min(ad), max(ad)
        before = [y for t, y in pics if t < first - 1.6]; after = [y for t, y in pics if t > last + 1.4]
        check(9 <= last - first <= 11 and len({round(y / 5) for t, y in pics if y > 195}) == 2, "both ads are shown", f"{last - first:.1f} s")
        check(before and after and 0 <= after[0] - before[-1] <= 1.6 and sorted(after) == after, "the film goes on where it was", f"{before[-1]:.1f} before, {after[0]:.1f} after")
        dark = [t for t, y in pics if y < 30]; check(dark and first - 1.6 <= min(dark) <= first, "it's dark just before the ads", f"{first - min(dark):.2f} s")
        gaps = [b - a for (a, _), (b, _) in zip(pics, pics[1:])]; check(max(gaps) < 0.3, "there's always a picture", f"at most {max(gaps):.2f} s for one")
        pcm = array.array("h", run("ffmpeg", "-v", "error", "-i", D + "/w.ts", "-ac", "1", "-ar", "8000", "-f", "s16le", "-").stdout)
        def pitch(t): q = pcm[int(t * 8000):int(t * 8000) + 4000]; return sum(1 for a, b in zip(q, q[1:]) if a < 0 <= b) * 2
        off = pics[0][0]; heard = [pitch(first - off - 4), pitch(first - off + 2), pitch(last - off - 2), pitch(last - off + 3)]; check(all(abs(a - b) <= 12 for a, b in zip(heard, (300, 900, 900, 300))), "each with its own sound", heard)
        # The logo: 200 by 100, 64 from the edges, and 176 of 256 solid.
        def corner(t): return run("ffmpeg", "-v", "error", "-ss", str(t), "-i", D + "/w.ts", "-frames:v", "1", "-vf", "crop=200:100:1656:916", "-f", "rawvideo", "-pix_fmt", "gray", "-").stdout
        got = corner(first - off - 4); logo = run("ffmpeg", "-v", "error", "-i", D + "/F/logo.png", "-f", "rawvideo", "-pix_fmt", "gray", "-").stdout
        flat = lambda y: (y - 16) * 255 / 219; under = flat(before[-1]); want = [under * (1 - 175 / 255) + l * 175 / 255 for l in logo]; diff = sum(abs(a - b) for a, b in zip(got, want)) / len(want)
        check(len(got) == 20000 and diff < 4, "the logo is in the corner", f"{diff:.1f} apart"); plain = corner(first - off + 2); check(max(plain) - min(plain) < 6, "but not on ads", max(plain) - min(plain))
    else:
        films(*[((f"F/{n}.mkv", 90), {"grey": g}) for n, g in (("a", 90), ("b", 150))]); p = Provider(2, D, limit=1)
        t = lambda x: time.strftime("%Y%m%d%H%M%S +0000", time.gmtime(time.time() + x))
        open(D + "/now.xml", "w").write(f'<tv><channel id="ch1.tv"/><programme channel="ch1.tv" start="{t(-999)}" stop="{t(9999)}"><title>News</title></programme></tv>')
        s = Heparin(D, playlist=p.url("/get.php"), guides=[D + "/now.xml"], streams=1, guide_channel=True, stay_awake=False, folders=[{"path": D + "/F", "name": "Own", "number": 901}]); s.ready(); wait(lambda: len(s.ids()) >= 4); calm()
        G = s.ids()["Guide"]; opened = dict(p.opened)
        def peeks(): return subprocess.run(["ps", "-axo", "args="], capture_output=True, text=True).stdout.count("_peek")
        def photos(name):
            """Of each second whether there's a picture in the window, and how much it moves."""
            raw = run("ffmpeg", "-v", "error", "-i", name, "-vf", "crop=300:160:954:92,fps=2,scale=30:16", "-f", "rawvideo", "-pix_fmt", "yuv444p", "-").stdout; n = 30 * 16; return [raw[i:i + n * 3] for i in range(0, len(raw) - n * 3 + 1, n * 3)]
        # The window is blue where there's nothing, and the films are grey.
        def is_grey(f): n = 480; return sum(abs(b - 128) for b in f[n:]) / (2 * n) < 4
        def is_blue(f): n = 480; return sum(f[n:2 * n]) / n > 160
        v = Viewer(s, G, 26, D + "/g.ts"); v.join(); f = photos(D + "/g.ts"); own = [i for i, x in enumerate(f) if is_grey(x)]
        check(len(own) >= 14 and v.gap() < 1.5, "the guide has a live picture of a channel made of a folder", f"{len(own) / 2:.0f} of {len(f) / 2:.0f} s"); check(p.opened == opened and p.refused == 0, "without asking the provider for anything", p.opened)
        o = Viewer(s, s.ids()["Channel 1, HD"], 50); time.sleep(2); v = Viewer(s, G, 46, D + "/h.ts"); v.join(); f = photos(D + "/h.ts"); other = [i for i, x in enumerate(f) if not is_grey(x) and not is_blue(x)]
        check(len(other) >= 14 and v.gap() < 1.5, "and of one that someone is watching", f"{len(other) / 2:.0f} of {len(f) / 2:.0f} s"); check(p.most <= 1 and p.refused == 0, "over the same connection", (p.most, p.refused))
        o.join(); check(s.get("/channel/" + s.ids()["Channel 1, HD"].split("/")[-1].replace(".ts", "0.ts") + "?peek")[0] == 404, "looking at a channel that nobody watches isn't possible")
        check(settings(guide_picture=False)[0] == 200 and wait(lambda: not [x for x in s.children()], 45), "nothing goes on once nobody watches", len(s.children()))
        v = Viewer(s, G, 6, D + "/i.ts"); v.join(); check(all(is_blue(x) for x in photos(D + "/i.ts")), "it can be turned off")
finally:
    if s: s.p.terminate(); s.p.wait()
    shutil.rmtree(D, ignore_errors=True)
print("-- " + PART + (": fine" if not bad else f": BAD: {bad}")); sys.exit(bool(bad))
