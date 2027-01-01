"""Tests the tuner for Plex with a made-up provider and a made-up Plex: off at first, what it answers, an id that stays, a lineup and a guide
that belong together, playing, all streams in use, the password, and very many channels. It needs FFmpeg. It says nothing about the real Plex."""
import gzip, json, os, re, shutil, subprocess, sys, tempfile, threading, time, urllib.error, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from provider import SECRET, Checks, Heparin, Provider, Viewer, at_home, look
check = Checks(); D = tempfile.mkdtemp(prefix="heparin-tuner-"); WORD = "tuner pass"; NOW = int(time.time()); HOUR = NOW // 3600 * 3600
stamp = lambda t: time.strftime("%Y%m%d%H%M%S +0000", time.gmtime(t))
def when(t): return int(time.mktime(time.strptime(t[:14], "%Y%m%d%H%M%S")) - time.timezone)

class Tv(Provider):
    """Channel 1 has a guide with a hole in it, 2 is found by its name and has little, 3 has none. A fourth has the guide of the first."""
    def playlist(self):
        b = f'#EXTM3U url-tvg="{self.url("/guide.xml.gz")}?password={SECRET}"\n'
        for n, id, name in ((1, "one.tv", "One & Only"), (2, "", "Two"), (3, "", "Three"), (1, "one.tv", "One again")): b += f'#EXTINF:-1 tvg-id="{id}" tvg-logo="http://logo/{n}.png?a=1&b=2" group-title="All",{name}\n{self.url(f"/live/user/{SECRET}/{n}.ts")}\n'
        return (b + f'#EXTINF:-1 group-title="Bad",Dead\n{self.url(f"/live/user/{SECRET}/dead.ts")}\n').encode()
    def guide(self):
        b = '<?xml version="1.0" encoding="UTF-8"?>\n<tv>\n<channel id="one.tv"><display-name>One</display-name></channel>\n<channel id="two.tv"><display-name>Two HD</display-name></channel>\n'
        for i in range(-60, 24 * 7):
            if i not in (3, 4): b += f'<programme start="{stamp(HOUR + i * 3600)}" stop="{stamp(HOUR + i * 3600 + 3600)}" channel="one.tv"><title lang="en">Show {i} &amp; more</title><episode-num system="xmltv_ns">0.{i + 60}.</episode-num></programme>\n'
        b += f'<programme start="{stamp(HOUR)}" stop="{stamp(HOUR + 7200)}" channel="two.tv"><title>Two hours</title></programme>\n'
        return gzip.compress((b + "</tv>\n").encode())

class Plex:
    """Asks as Plex does, as far as that's known: it's given an address, and goes by what it reads there. It has no password."""
    AGENT = "PlexMediaServer/1.43.0 (made up)"
    def __init__(self, address): self.address = address
    def ask(self, url, method="GET", timeout=60):
        if url.startswith("/"): url = f"http://{self.address}{url}"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, method=method, headers={"User-Agent": self.AGENT}), timeout=timeout) as r: return r.status, r.read(), r.headers
        except urllib.error.HTTPError as e: return e.code, e.read(), e.headers
    def add(self):
        self.device = json.loads(self.ask("/discover.json")[1]); return self.device
    def scan(self):
        assert self.ask("/lineup.post?scan=start&source=Cable", "POST")[0] == 200 and json.loads(self.ask("/lineup_status.json")[1])["ScanInProgress"] == 0
        self.lineup = json.loads(self.ask(self.device["LineupURL"])[1]); return self.lineup
    def guide(self):
        """Channel number -> its names, and its shows in order."""
        self.xml = self.ask("/tuner.xml")[1]; tv = ET.fromstring(self.xml); names, shows = {}, {}
        for c in tv.iter("channel"): names[c.get("id")] = [x.text for x in c.iter("display-name")]; shows[c.get("id")] = []
        for p in tv.iter("programme"): shows[p.get("channel")].append((when(p.get("start")), when(p.get("stop")), p.findtext("title")))
        return names, {k: sorted(v) for k, v in shows.items()}
    def tune(self, number, seconds, file=None): return Tuned(self, next(c["URL"] for c in self.lineup if c["GuideNumber"] == number), seconds, file)
class Tuned(threading.Thread):
    def __init__(self, plex, url, seconds, file):
        super().__init__(daemon=True); self.plex, self.url, self.seconds, self.file = plex, url, seconds, file; self.asked = time.time(); self.first = self.total = self.code = 0; self.error = self.why = ""; self.stopped = False; self.start()
    def run(self):
        try:
            with urllib.request.urlopen(urllib.request.Request(self.url, headers={"User-Agent": Plex.AGENT}), timeout=60) as r, open(self.file or os.devnull, "wb") as f:
                self.code = r.status
                while not self.stopped and (not self.first or time.time() < self.first + self.seconds) and (d := r.read1(65536)): self.first = self.first or time.time(); self.total += len(d); f.write(d)
        except urllib.error.HTTPError as e: self.code, self.error, self.why = e.code, e.headers.get("X-HDHomeRun-Error") or "", e.read().decode().strip()
        self.took = time.time() - self.asked

def valid(id):
    """As SiliconDust's own library checks it."""
    t = [0xA, 0x5, 0xF, 0x6, 0x7, 0xC, 0x1, 0xB, 0x9, 0x2, 0x8, 0xD, 0x4, 0x3, 0xE, 0x0]; x = 0
    for i, c in enumerate(id): x ^= t[int(c, 16)] if i % 2 == 0 else int(c, 16)
    return re.fullmatch("[0-9A-F]{8}", id) and x == 0
def post(s, path, what):
    r = urllib.request.Request(f"http://127.0.0.1:{s.port}{path}", json.dumps(what).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=20) as u: return u.status, u.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
def settings(s): return json.loads(s.get("/api/settings")[1])
def save(s, **new): g = settings(s); return post(s, "/api/settings", {"mark": g["mark"], "settings": {**g["settings"], **new}})
def channels(s): return {c["name"]: c for c in json.loads(s.get("/api/channels?all")[1])["channels"]}
def wait(f, seconds=20):
    end = time.time() + seconds
    while time.time() < end:
        try:
            if f(): return True
        except (OSError, ValueError, KeyError, ET.ParseError): pass
        time.sleep(0.1)
    return False
def log(folder=None): return open(f"{folder or D}/tv-data/log.txt").read()
ALL = ["/discover.json", "/lineup.json", "/lineup_status.json", "/device.xml", "/tuner.xml"]
def holes(shows, days):
    """Times of five minutes or more without anything, from now on."""
    at, out = NOW, []
    for a, b, _ in shows:
        if a - at >= 300: out.append((a - at, at))
        at = max(at, b)
    return out + ([("ends", at)] if at < NOW + days * 86400 else [])

tv = Tv(3, D); films = D + "/films"; os.mkdir(films)
for n in (1, 2): subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=480x270:rate=25", "-f", "lavfi", "-i", "sine=330", "-t", "40", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", f"{films}/Film {n} (199{n}).mkv"], check=True)
os.environ["HEPARIN_PASSWORD"] = WORD
s = Heparin(D, playlist=tv.url(f"/get.php?password={SECRET}"), streams=2, network=True, cushion=1, guide_channel=True, folders=[{"path": films, "name": "My films"}])
plex = Plex(f"127.0.0.1:{s.port}")
try:
    s.ready(); there = channels(s); dead = f"/tuner/{there['Dead']['id']}.ts"
    check("it's off at first", settings(s)["settings"]["tuner"] is False and json.load(open(s.path)).get("tuner") is None)
    check("and then nothing of it answers", all(plex.ask(p)[0] == 404 for p in ALL + [f"/tuner/{there['Two']['id']}.ts"]) and plex.ask("/lineup.post?scan=start", "POST")[0] == 405 and not os.path.exists(D + "/tv-data/tuner.xml") and not os.path.exists(D + "/tv-data/tuner.json"))
    check("the log says who asked, and only once", log().count("this computer asked for the tuner for Plex, which is switched off in the settings: PlexMediaServer") == 1)

    check("it's switched on in the settings", save(s, tuner=True)[0] == 200 and json.load(open(s.path))["tuner"] is True)
    d = plex.add(); id = d["DeviceID"]; print("     ", d)
    check("Plex finds a tuner, with an id that's right", valid(id) and d["BaseURL"] == f"http://{plex.address}" and d["LineupURL"] == d["BaseURL"] + "/lineup.json" and d["FriendlyName"] == "Heparin")
    check("with as many tuners as the provider allows", d["TunerCount"] == 2 and settings(s)["tuners"] == 2)
    x = ET.fromstring(plex.ask("/device.xml")[1]); n = "{urn:schemas-upnp-org:device-1-0}"
    check("its description says the same", x.findtext(f".//{n}serialNumber") == id and x.findtext(f"{n}URLBase") == d["BaseURL"] and re.fullmatch(r"uuid:[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", x.findtext(f".//{n}UDN")))
    check("the kinds of answers are right", [plex.ask(p)[2].get("Content-Type").split(";")[0] for p in ALL[:4]] == ["application/json"] * 3 + ["application/xml"] and plex.ask("/discover.json", "HEAD")[0] == 200)
    check("no channel is chosen yet, and the log says so", plex.scan() == [] and "got none, as none is chosen" in log())

    chosen = ["One & Only", "Two", "Three", "One again", "Guide", "My films", "Dead"]
    check("channels are chosen, also those that are made here", post(s, "/api/edit", {"ids": [there[c]["id"] for c in chosen], "plex": True})[0] == 200)
    there = channels(s); number = {c: there[c]["number"] for c in chosen}; lineup = plex.scan(); print("     ", [(c["GuideNumber"], c["GuideName"]) for c in lineup])
    check("Plex gets those, with their numbers", {c["GuideName"]: c["GuideNumber"] for c in lineup} == number and settings(s)["tuned"] == len(chosen))
    check("and addresses here, not those of the provider", all(c["URL"].startswith(d["BaseURL"] + "/tuner/") for c in lineup))
    check("the guide has just the channels of the lineup", wait(lambda: set(plex.guide()[0]) == {c["GuideNumber"] for c in lineup}), number)
    names, shows = plex.guide(); check("with their names and numbers", names == {number[c]: [c, number[c]] for c in chosen}, names)
    one, two, three = (shows[number[c]] for c in chosen[:3])
    check("what's listed is in it, for each channel with that guide", [x for x in one if x[2] == "Show 1 & more"] and [t for t in one if t[2] != "One & Only"] == [t for t in shows[number["One again"]] if t[2] != "One again"] and two[[t[2] for t in two].index("Two hours")][:2] == (HOUR, HOUR + 7200))
    def hd(): return {c["GuideName"] for c in plex.lineup if c.get("HD") == 1}, {p.get("channel") for p in ET.fromstring(plex.ask("/tuner.xml")[1]).iter("programme") if p.findtext("video/quality") == "HDTV"}
    check("channels that were never on count as HD, in the lineup and the guide", hd() == (set(chosen), set(number.values())), hd())
    check("nothing that's long over", min(a[1] for v in shows.values() for a in v) > NOW - 14400)
    check("what isn't listed is filled", {t[2] for t in three} == {"Three"} and [t for t in one if t[2] == "One & Only"][0][0] == HOUR + 3 * 3600 and [t for t in one if t[2] == "One & Only"][-1][1] == HOUR + 5 * 3600)
    check("so no channel has a hole in the next three days", not {k: h for k, v in shows.items() if (h := holes(v, 3))}, {k: h[:3] for k, v in shows.items() if (h := holes(v, 3))})
    check("and nothing overlaps", all(a[1] <= b[0] for v in shows.values() for a, b in zip(v, v[1:])))
    check("films and the guide channel are listed as well", any("Film" in t[2] for t in shows[number["My films"]]) and "What's On" in {t[2] for t in shows[number["Guide"]]})
    check("the log says how many have nothing listed", "the guide for Plex has 7 channels, 2 of them with nothing listed" in log(), [l for l in log().splitlines() if "guide for Plex" in l])

    check("another number", post(s, "/api/move", {"id": there["Three"]["id"], "number": "55.1"})[0] == 200); check("counts in both", "55.1" in {c["GuideNumber"] for c in plex.scan()} and wait(lambda: "55.1" in plex.guide()[0] and set(plex.guide()[0]) == {c["GuideNumber"] for c in plex.lineup}))
    post(s, "/api/edit", {"ids": [there["One again"]["id"]], "hidden": True}); check("a hidden channel isn't for Plex", "One again" not in {c["GuideName"] for c in plex.scan()} and wait(lambda: len(plex.guide()[0]) == 6))
    got = plex.ask(f"/tuner/{there['One again']['id']}.ts"); check("and can't be played by it", got[0] == 404 and got[2]["X-HDHomeRun-Error"].startswith("801"), got[1])
    got = plex.ask("/tuner/0123.ts"); check("nor one that isn't there", got[0] == 404 and got[2]["X-HDHomeRun-Error"].startswith("801")); check("nor anything odd", plex.ask("/tuner/../tv.json")[0] == 404 and plex.ask("/tuner/")[0] == 404)
    post(s, "/api/edit", {"ids": [there["One again"]["id"]], "hidden": False})

    a = plex.tune(number["One & Only"], 14, D + "/a.ts"); time.sleep(3); b = plex.tune(number["Two"], 9); time.sleep(3)
    c = plex.tune("55.1", 3); c.join(); check("with all streams in use, it says so as a tuner does", c.code == 503 and c.error == "805 All Tuners In Use" and "2 streams" in c.why, f"{c.error}: {c.why}, after {c.took:.1f} s")
    check("the log says why, and to whom", re.search(r"! Three: refused to this computer by the tuner: all 2 streams are in use.* PlexMediaServer", log()))
    f = plex.tune(number["My films"], 3, D + "/f.ts"); f.join(); check("what's made here plays all the same", f.code == 200 and look(D + "/f.ts")[0] == [1920], f.why)
    g = plex.tune(number["Guide"], 2, D + "/g.ts"); g.join(); check("so does the guide channel", g.code == 200 and g.total > 1e5, g.why)
    a.join(); b.join(); wide, back, gaps, err, _ = look(D + "/a.ts"); check("a channel plays", a.code == 200 and wide == [336] and not back and not gaps, (wide, back, gaps, err[:2]))
    check("the log says what was started", re.search(r"- One & Only: a player on this computer, by way of the tuner, starts watching: PlexMediaServer", log()) and "by way of the tuner, stops after" in log())
    plex.scan(); small = {"One & Only", "Two"}; was = {"My films", "Guide", "Dead", "One again", "Three"}
    check("once it was on, a small one counts as SD", hd()[0] == was and wait(lambda: hd()[1] == {c["GuideNumber"] for c in plex.lineup if c["GuideName"] not in small}), hd()); check("and the log says so", "Two: is SD, and Plex hears so" in log())
    check("the provider was never asked for too much", tv.most <= 2 and tv.refused == 0, tv.most)
    # The old stream goes a moment after the new one is asked for.
    v = [plex.tune(number["One & Only"], 60), plex.tune(number["Two"], 60)]; wait(lambda: all(x.first for x in v)); n = plex.tune("55.1", 2); time.sleep(1); v[0].stopped = True; n.join(); check("changing channels with all streams in use works", n.code == 200 and n.total > 0, n.why or f"{n.took:.1f} s"); v[1].stopped = True; [x.join() for x in v]
    n = plex.tune(number["Dead"], 2); n.join(); check("a channel that doesn't work has another number", n.code == 503 and n.error.startswith("807") and "404" in n.why, f"{n.error}: {n.why}"); check("and the log says so", "Dead: refused to this computer by the tuner" in log())

    s.p.terminate(); s.p.wait(); s.begin(); s.ready(); check("after a new start it's the same tuner, with the same channels", plex.add()["DeviceID"] == id and len(plex.scan()) == 7 and "Two" not in hd()[0] and "Dead" in hd()[0])
    save(s, streams=1); check("the number of tuners goes along with the setting", plex.add()["TunerCount"] == 1); save(s, streams=0); check("without a limit there are ten", plex.add()["TunerCount"] == 10)

    home = at_home(s.port)
    if home:
        far = Plex(f"{home}:{s.port}"); d = far.add(); check("from another computer it needs no password", d["DeviceID"] == id and d["BaseURL"] == f"http://{home}:{s.port}" and len(far.scan()) == 7 and len(far.guide()[0]) == 7)
        check("and everything else stays closed there", all(far.ask(p)[0] == 403 for p in ("/api/settings", "/api/log", "/api/ideas", "/api/plex")) and not json.loads(far.ask("/api/channels?all")[1])["may_change"])
        v = far.tune(number["Two"], 2); v.join(); check("a channel plays there, too", v.code == 200 and v.total > 0, v.why)
    said = b"".join(plex.ask(p)[1] for p in ALL); check("the provider's address and password are in none of it", SECRET.encode() not in said and str(tv.port).encode() not in said and WORD.encode() not in said and SECRET not in log())

    save(s, tuner=False); check("switched off again, it's gone", all(plex.ask(p)[0] == 404 for p in ALL) and wait(lambda: not os.path.exists(D + "/tv-data/tuner.xml")))
    save(s, tuner=True); check("and on again it's the same, with what was chosen", plex.add()["DeviceID"] == id and len(plex.scan()) == 7 and wait(lambda: len(plex.guide()[0]) == 7))
finally: s.p.terminate(); s.p.wait()

# More channels than Plex is said to manage.
E = D + "/many"; os.mkdir(E); del os.environ["HEPARIN_PASSWORD"]
open(E + "/tv.m3u", "w").write("#EXTM3U\n" + "".join(f"#EXTINF:-1,Channel {n}\nhttp://127.0.0.1:9/{n}.ts\n" for n in range(1, 601)))
s = Heparin(E, playlist=E + "/tv.m3u", tuner=True); plex = Plex(f"127.0.0.1:{s.port}")
try:
    s.ready(); ids = [c["id"] for c in channels(s).values()]; t = time.time(); post(s, "/api/edit", {"ids": ids, "plex": True}); plex.add(); n = len(plex.scan())
    check("600 channels are given to Plex, with a warning in the log", n == 600 and wait(lambda: len(plex.guide()[0]) == 600) and wait(lambda: "Plex may not take so many" in log(E)) and "got 600, which may be more than it can take" in log(E), f"{time.time() - t:.1f} s, a guide of {len(plex.xml) / 1e6:.1f} MB")
finally: s.p.terminate(); s.p.wait()
check.end(D)
