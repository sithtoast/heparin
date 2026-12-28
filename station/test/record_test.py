"""Records made-up channels: once, by the guide, through outages and new starts, and with too little of something. It needs FFmpeg.
usage: record_test.py [once | breaks | series | limits]; without one, all four at the same time."""
import glob, json, os, signal, subprocess, sys, tempfile, time, urllib.error, urllib.request
from provider import SECRET, Checks, Provider, Station, Viewer, at_home, look
PARTS = ("once", "breaks", "series", "limits")
if len(sys.argv) < 2:
    ps = [subprocess.Popen([sys.executable, __file__, k], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for k in PARTS]
    for q in ps: print(q.communicate()[0], end="")
    print("ALL PASS" if not any(q.returncode for q in ps) else "SOME FAILED"); sys.exit(any(q.returncode for q in ps))
PART = sys.argv[1]; tmp = tempfile.mkdtemp(prefix=f"station-record-{PART}-"); check = Checks(); R = tmp + "/My TV"

class Guided(Provider):
    """Shows are (channel, start, end, title, more), in seconds from the moment that `zero` says."""
    shows, zero = [], 0
    def guide(self):
        f = lambda t: time.strftime("%Y%m%d%H%M%S +0000", time.gmtime(self.zero + t)); b = ["<tv>"]
        for n in range(1, self.count + 1): b.append(f'<channel id="ch{n}.tv"><display-name>Channel {n}, HD</display-name></channel>')
        for n, a, z, title, more in self.shows: b.append(f'<programme channel="ch{n}.tv" start="{f(a)}" stop="{f(z)}"><title>{title}</title>{more}</programme>')
        import gzip; return gzip.compress("\n".join(b + ["</tv>\n"]).encode())
    def playlist(self): return super().playlist().replace(b'tvg-id=""', b'tvg-id="ch2.tv"')

def begin(count, limit=0, **more):
    global tv, s, ids
    tv = Guided(count, tmp, limit=limit); tv.zero = int(time.time()); tv.shows = more.pop("shows", [])
    s = Station(tmp, playlist=tv.url(f"/get.php?password={SECRET}"), **{"cushion": 2, "recordings": R, "before": 0, "after": 0, "keep_free": 0, "stay_awake": False, **more}); s.ready()
    ids = {c["name"]: c["id"] for c in json.loads(s.get("/api/channels")[1])["channels"]}; return [ids[f"Channel {n}, HD"] for n in range(1, count + 1)]
def post(path, body, host="127.0.0.1"):
    q = urllib.request.Request(f"http://{host}:{s.port}{path}", json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(q, timeout=10) as r: return r.status, r.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
def shelf(host="127.0.0.1"): return json.loads(s.get("/api/recordings", host)[1])
def until(what, seconds):
    end = time.time() + seconds
    while time.time() < end:
        try:
            if what(): return True
        except (OSError, IndexError, KeyError): pass
        time.sleep(0.2)
    return False
def state(title): return next((t for t in shelf()["tapes"] if t["title"] == title), {"state": None, "bytes": 0, "ms": 0, "trouble": ""})
def length(path): return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True).stdout or 0)
def files(): return sorted(p[len(R) + 1:] for p in glob.glob(glob.escape(R) + "/**/*.ts", recursive=True))
def fetch(path, **headers):
    with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{s.port}{path}", headers=headers), timeout=20) as r: return r.status, r.headers, r.read()
now = lambda: int(time.time()); BASE = (2 ** 33 + 900000) / 90000
s = None
try:
    if PART == "once":
        one, two = begin(2, network=True); v = Viewer(s, s.ids()["Channel 1, HD"], 16); time.sleep(3)
        code, why = post("/api/record", {"channel": one, "title": 'News/At: "Ten"?', "sub": "Boats é", "from": now(), "to": now() + 14, "exact": True}); check("something to record is taken", code == 200, why)
        check("nonsense isn't", [post("/api/record", x)[0] for x in ({"channel": one, "from": 5, "to": 4}, {"channel": "x", "from": now(), "to": now() + 9}, {"channel": one, "from": now() - 99, "to": now() - 9}, {"channel": one, "from": now(), "to": now() + 99999}, {"from": 1})] == [400] * 5)
        check("it begins at once", until(lambda: state('News/At: "Ten"?')["bytes"] > 0, 6))
        # Watching from the beginning while it's still being made.
        t = shelf()["tapes"][0]; time.sleep(4); got = Viewer(s, f"/play/{t['id']}.mp4", 30, tmp + "/early.mp4")
        check("it ends on time", until(lambda: shelf()["tapes"][0]["state"] == "done", 16)); t = shelf()["tapes"][0]
        check("nothing is said to be missing", t["trouble"] == "" and t["ms"] >= 13000, t["trouble"] or t["ms"])
        f = files(); check("its name says what it is", len(f) == 1 and f[0].startswith("News At Ten/News At Ten - 20") and f[0].endswith(" - Boats é.ts"), f)
        width, back, gaps, err, _ = look(f"{R}/{f[0]}"); check("it's the right channel, and time only goes forward", width == [336] and not back and not gaps, (width, back, gaps, err[:2]))
        d = length(f"{R}/{f[0]}"); check("it's as long as it says", abs(d - t["ms"] / 1000) < 0.6 and 13 <= d <= 24, (d, t["ms"]))
        v.join(20); check("the provider saw one connection for both", tv.opened == {1: 1} and v.total > 0, tv.opened)
        got.join(40); check("a browser that began while it was recorded gets it to the end", abs(length(tmp + "/early.mp4") - BASE - d) < 1.2, (length(tmp + "/early.mp4") - BASE, d))
        n = t["id"]; size = t["bytes"]; whole = open(f"{R}/{f[0]}", "rb").read(); check("the file has what's said", len(whole) == size)
        code, h, b = fetch(f"/recording/{n}.ts"); check("players get the file", code == 200 and b == whole and h["Accept-Ranges"] == "bytes")
        code, h, b = fetch(f"/recording/{n}.ts", Range="bytes=1000-1999"); check("or a part of it", code == 206 and b == whole[1000:2000] and h["Content-Range"] == f"bytes 1000-1999/{size}")
        code, h, b = fetch(f"/recording/{n}.ts?save", Range="bytes=-500"); check("also the end", code == 206 and b == whole[-500:] and 'filename="News At Ten - Boats .ts"' in h["Content-Disposition"], h["Content-Disposition"])
        code, h, b = fetch(f"/play/{n}.mp4?at=8500"); open(tmp + "/late.mp4", "wb").write(b)
        check("a browser can start anywhere", b[4:8] == b"ftyp" and 7000 <= int(h["X-Start"]) <= 8500 and int(h["X-Base"]) == BASE * 90000, h["X-Start"])
        w = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "packet=pts_time,stream_index", "-of", "json", tmp + "/late.mp4"], capture_output=True, text=True).stdout)["packets"]
        first, last = (float(w[i]["pts_time"]) for i in (0, -1)); check("with the times of the recording", abs(first - BASE - int(h["X-Start"]) / 1000) < 0.7 and abs(last - BASE - d) < 0.7, (first - BASE, last - BASE))
        check("what isn't there is refused", s.get("/play/999.mp4")[0] == 404 and s.get("/recording/x.ts")[0] == 404 and s.get(f"/recording/{n}/../../x.ts")[0] == 404)
        mine = at_home(s.port)
        if mine: far = shelf(mine); check("others at home may watch, but not change or see where it is", post("/api/delete", {"id": n}, mine)[0] == 403 and far["tapes"][0]["file"] == far["folder"] == "" and s.get(f"/recording/{n}.ts", mine)[0] == 200)
        check("no address of the provider", SECRET not in json.dumps(shelf()) + open(tmp + "/tv-data/recordings.json").read())
        check("deleting it", post("/api/delete", {"id": n})[0] == 200 and until(lambda: not os.path.exists(R + "/News At Ten"), 5) and shelf()["tapes"] == [] and not os.listdir(tmp + "/tv-data/index"), files())
        post("/api/record", {"channel": two, "title": "Cut", "from": now(), "to": now() + 60, "exact": True}); until(lambda: state("Cut")["ms"] > 3000, 12)
        post("/api/stop", {"id": state("Cut")["id"]}); time.sleep(2.5); check("stopping by hand keeps what there is", state("Cut")["state"] == "done" and state("Cut")["trouble"] == "" and len(shelf()["tapes"]) == 1 and shelf()["planned"] == [], state("Cut"))
        time.sleep(1); check("no programs are left over", not [c for c in s.children() if "_record" in c[1] or "_film" in c[1] or "_drop" in c[1]], s.children())

    elif PART == "breaks":
        one, two = begin(2); end = now() + 48; post("/api/record", {"channel": one, "title": "Storm", "from": now(), "to": end, "exact": True}); until(lambda: state("Storm")["ms"] > 5000, 15)
        # The provider fails for a while.
        tv.down.add(1); time.sleep(6); tv.down.discard(1); had = state("Storm")["ms"]; check("it goes on after an outage", until(lambda: state("Storm")["ms"] > had + 3000, 12), had)
        # The program that records is killed, and then the whole program.
        k = [c for c in s.children() if "_record" in c[1]]; os.kill(k[0][0], signal.SIGKILL); had = state("Storm")["ms"]
        check("the recorder is started again", until(lambda: state("Storm")["ms"] > had + 2000, 20), had); had = state("Storm")["ms"]
        kids = s.children(); s.p.kill(); s.p.wait(); time.sleep(3)
        alive = [c for c in kids if subprocess.run(["ps", "-p", str(c[0])], capture_output=True).returncode == 0 and "_record" in c[1]]; check("without the program, nothing records", not alive, alive)
        s.begin(); check("after a new start it goes on", until(lambda: state("Storm")["ms"] > had + 2000, 15), had)
        check("it ends", until(lambda: state("Storm")["state"] == "done", 40), state("Storm")); t = state("Storm"); f = files()
        check("it's one file, and says what's missing", len(f) == 1 and ("missing" in t["trouble"] or t["ms"] > 18000) and t["bytes"] == os.path.getsize(f"{R}/{f[0]}"), (f, t["trouble"], t["ms"]))
        width, back, gaps, err, _ = look(f"{R}/{f[0]}"); d = length(f"{R}/{f[0]}")
        check("time only goes forward, over small holes", width == [336] and not back and all(g < 3 for g in gaps) and abs(d - t["ms"] / 1000) < 1, (width, back, gaps, d, t["ms"]))
        got = fetch(f"/play/{t['id']}.mp4")[2]; open(tmp + "/all.mp4", "wb").write(got); check("a browser gets all of it, over every break", abs(length(tmp + "/all.mp4") - BASE - d) < 1.5, (length(tmp + "/all.mp4") - BASE, d))
        text = open(tmp + "/tv-data/log.txt").read(); check("the log says it all", all(w in text for w in ("recording “Storm” begins", "recorded “Storm”", "ended by itself")) and SECRET not in text)

    elif PART == "series":
        ep = lambda a: f'<episode-num system="xmltv_ns">1.{a}.</episode-num>'
        old = "<previously-shown/>"
        one, two, three = begin(3, shows=[(1, 14, 24, "Boats", "<sub-title>One</sub-title>" + ep(0)), (3, 14, 24, "Boats", "<sub-title>One</sub-title>" + ep(0)), (1, 28, 38, "boats", "<sub-title>Two</sub-title>" + ep(1)), (3, 42, 52, "Boats", ep(0)), (3, 3600, 7200, "Boats", ep(7) + old), (1, 7200, 9000, "Boats", ep(8)), (3, 0, 9000, "Else", "")])
        t0 = tv.zero; g = json.loads(s.get(f"/api/shows/{one}")[1]); check("what a channel shows", [x[2] for x in g] == ["Boats", "boats", "Boats"] and g[0][3:6] == ["One", "", "S02E01"], g[:1])
        check("a series is taken", post("/api/rule", {"title": " Boats ", "new_only": True, "keep": 1})[0] == 200 and post("/api/rule", {"title": "BOATS"})[0] == 400)
        until(lambda: len(shelf()["planned"]) >= 6 and not shelf()["looking"], 15); p = [(i["channel"], i["from"] - t0, i["why"]) for i in shelf()["planned"]]
        check("it finds each episode once, and no repeats", p == [(one, 14, ""), (three, 14, "had"), (one, 28, ""), (three, 42, "had"), (three, 3600, "again"), (one, 7200, "")], p)
        key = [i["key"] for i in shelf()["planned"] if i["from"] == t0 + 7200][0]; post("/api/skip", {"key": key, "skip": True}); check("taking one out", [i["why"] for i in shelf()["planned"]][-1] == "skipped")
        post("/api/skip", {"key": key, "skip": False}); check("and in again", [i["why"] for i in shelf()["planned"]][-1] == "")
        check("the first is recorded", until(lambda: any(t["state"] == "done" and t["episode"] == "S02E01" for t in shelf()["tapes"]), 30)); f = files()
        check("under its season", f == ["Boats/Season 02/Boats - S02E01 - One.ts"], f)
        check("then the second, and the first goes, as one is kept", until(lambda: files() == ["boats/Season 02/boats - S02E02 - Two.ts"] or files() == ["Boats/Season 02/boats - S02E02 - Two.ts"], 25) and [t["episode"] for t in shelf()["tapes"] if t["state"] == "done"] == ["S02E02"], files())
        while time.time() < t0 + 46: time.sleep(0.3)
        check("a deleted episode isn't recorded again", [t["episode"] for t in shelf()["tapes"]] == ["S02E02"], [t["episode"] for t in shelf()["tapes"]])
        # The same show at the same time every day.
        lt = time.localtime(time.time() + 7200); day = 1 << lt.tm_wday; r = {"title": "Every week", "timed": True, "channel": two, "days": day, "start": lt.tm_hour * 60 + lt.tm_min, "length": 30}
        check("by the clock", post("/api/rule", r)[0] == 200); w = [i for i in shelf()["planned"] if i["title"] == "Every week"]
        check("on the right day and time", len(w) in (2, 3) and time.localtime(w[0]["from"])[:5] == lt[:5] and w[1]["from"] - w[0]["from"] in (604800, 601200, 608400) and w[0]["to"] - w[0]["from"] == 1800, len(w))
        rules = shelf()["rules"]; post("/api/unrule", {"id": rules[0]["id"]}); check("ending a series", all(i["title"] == "Every week" for i in shelf()["planned"]) and len(shelf()["tapes"]) == 1)

    elif PART == "limits":
        one, two, three = begin(3, limit=1, streams=1, shows=[]); t0 = now()
        post("/api/record", {"channel": one, "title": "First", "from": t0, "to": t0 + 12, "exact": True}); post("/api/record", {"channel": two, "title": "Second", "from": t0 + 4, "to": t0 + 24, "exact": True})
        check("too many at once are marked", [i["clash"] for i in shelf()["planned"]] == [False, True]); time.sleep(8)
        check("the second says what it waits for", "streams are in use" in state("Second")["trouble"], state("Second")["trouble"]); check("a viewer doesn't take a recording's place", b"streams are in use" in s.get(f"/channel/{three}.ts")[1])
        check("it begins as soon as there's room", until(lambda: state("Second")["ms"] > 0, 15)); check("and both are there", until(lambda: [state(x)["state"] for x in ("First", "Second")] == ["done", "done"], 25) and state("First")["trouble"] == "", (state("First"), state("Second")))
        n = json.load(open(s.path)); s.p.terminate(); s.p.wait(); json.dump({**n, "keep_free": 90000}, open(s.path, "w")); s.begin(); s.ready()
        post("/api/record", {"channel": one, "title": "Full", "from": now(), "to": now() + 30, "exact": True}); check("without room it says so", until(lambda: state("Full")["state"] == "failed", 8) and "GB are free" in state("Full")["trouble"], state("Full")["trouble"])
        # A folder that isn't there and can't be made.
        s.p.terminate(); s.p.wait(); json.dump({**n, "recordings": "/System/nowhere"}, open(s.path, "w")); s.begin(); s.ready()
        post("/api/record", {"channel": one, "title": "Nowhere", "from": now(), "to": now() + 8, "exact": True}); check("nor does it work without a folder", until(lambda: state("Nowhere")["state"] == "failed", 14) and "folder" in state("Nowhere")["trouble"], state("Nowhere")["trouble"])
        # The program isn't running when it should record.
        post("/api/record", {"channel": one, "title": "Asleep", "from": now() + 4, "to": now() + 7, "exact": True}); time.sleep(0.5); s.p.terminate(); s.p.wait(); json.dump(n, open(s.path, "w")); time.sleep(8); s.begin(); s.ready()
        check("what was missed is told", until(lambda: state("Asleep")["state"] == "failed", 6) and "wasn't running" in state("Asleep")["trouble"], state("Asleep")["trouble"])
        # A file that has the name already must stay.
        a = t0 + 100000 - (t0 % 60); os.makedirs(R + "/Same", exist_ok=True); name = time.strftime("Same/Same - %Y-%m-%d %H.%M", time.localtime(now())); open(f"{R}/{name}.ts", "w").write("mine")
        x = now(); post("/api/record", {"channel": one, "title": "Same", "from": x, "to": x + 6, "exact": True}); until(lambda: state("Same")["state"] == "done", 15)
        check("another file with that name stays", open(f"{R}/{name}.ts").read() == "mine" and f"{name} (2).ts" in files(), files())
        s.p.terminate(); s.p.wait(); json.dump({**n, "stay_awake": True}, open(s.path, "w")); s.begin(); s.ready(); time.sleep(1.5); c = lambda: [k for k in s.children() if "caffeinate" in k[1]]
        check("it may sleep with nothing to do", not c()); post("/api/record", {"channel": one, "title": "Later", "from": now() + 7200, "to": now() + 7300, "exact": True}); check("and stays awake with something planned", until(c, 5))
        post("/api/skip", {"key": shelf()["planned"][0]["key"], "skip": True}); check("until that's gone", until(lambda: not c(), 5))
finally:
    if s: s.p.terminate(); s.p.wait()
    if check.bad and s: print(open(tmp + "/tv-data/log.txt").read()[-3500:])
check.end(tmp)
