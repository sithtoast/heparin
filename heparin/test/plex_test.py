"""Tests signing in to Plex and playing from the user's own server, with a made-up plex.tv and made-up servers: one at home, one
that's off, one that only claims to be it, and one that someone else shares. Then the server drops out while a channel is watched.
`share` uses a library of someone else, whose server is slow and must never be asked more than it has to, and in `away` that drops
out and moves. It needs FFmpeg. In `slow` the server takes its time, which must
never be blamed on a film. The parts are `play`, `drop`, `share`, `away`, `slow`, `refused`,
where someone else's server can't send one of its files, and `tight` and `narrow`, where its connection is just fast enough for a film, and too slow. Nothing here ever asks the real Plex. With `stay` it goes on, to look at the page."""
import json, os, re, shutil, subprocess, sys, tempfile, threading, time, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
if not {"play", "drop", "share", "away", "slow", "refused", "tight", "narrow", "stay"} & set(sys.argv):
    both = [subprocess.Popen([sys.executable, __file__, x], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for x in ("play", "drop", "share", "away", "slow", "refused", "tight", "narrow")]
    for b in both: print(b.communicate()[0], end="")
    ok = not any(b.returncode for b in both); print("PASS" if ok else "FAIL"); sys.exit(not ok)
part = sys.argv[1]; bad = []; ACCOUNT, TOKEN = "acc-Ount_1", "ser-Ver_9.x"
def check(ok, what, says=""):
    print(("ok   " if ok else "BAD  ") + what + (f": {says}" if says != "" else ""), flush=True)
    if not ok: bad.append(what)
def wait(what, seconds=20):
    end = time.time() + seconds
    while time.time() < end:
        if what(): return True
        time.sleep(0.1)
    return False
D = os.path.realpath(tempfile.mkdtemp(prefix="heparin-plex-")); files = {}
def film(name, seconds, *how):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=25", "-f", "lavfi", "-i", "sine=300", "-t", str(seconds), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast", "-g", "50", *how, "-c:a", "aac", f"{D}/{name}"], check=True)
    files[name] = open(f"{D}/{name}", "rb").read()

class Web(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def say(self, code, data=b"", **more):
        if not isinstance(data, bytes): data = json.dumps(data).encode()
        self.send_response(code); self.send_header("Content-Length", str(len(data)))
        for k, v in more.items(): self.send_header(k.replace("_", "-"), v)
        self.end_headers()
        try: self.wfile.write(data)
        except OSError: pass
class Server(ThreadingHTTPServer):
    daemon_threads = True
    # Whoever has enough of a file hangs up.
    def handle_error(self, *a):
        if not isinstance(sys.exc_info()[1], ConnectionError): super().handle_error(*a)
def serve(kind): w = Server(("127.0.0.1", 0), kind); threading.Thread(target=w.serve_forever, daemon=True).start(); return w, f"http://127.0.0.1:{w.server_port}"

# The servers.
show = lambda k, n, y, g: {"ratingKey": str(k), "title": n, "year": y, "studio": "NBC", "Genre": [{"tag": x} for x in g]}
def media(name, key): return [{"id": 1, "Part": [{"id": key, "key": f"/library/parts/{key}/17/file.{name.rsplit('.', 1)[1]}", "file": f"/data/{key}/{name}", "size": len(files.get(name, b""))}]}]
home = {"mode": "", "pictures": 0, "asked": [], "tokens": set(), "ranges": 0, "wait": 0, "token": TOKEN, "id": "AAAA1111bbbb"}
line = threading.Lock()
class Home(Web):
    me = home
    def trickle(self, d, a, b):
        """Sends a part as a connection with so many bits a second does, which all that's asked for at once have to share."""
        self.send_response(206); self.send_header("Content-Length", str(b - a + 1)); self.send_header("Content-Range", f"bytes {a}-{b}/{len(d)}"); self.end_headers()
        while a <= b:
            n = min(32768, b - a + 1)
            with line: self.me["free"] = t = max(self.me.get("free", 0), time.time()) + n * 8 / self.me["line"]
            time.sleep(max(0, t - time.time()))
            try: self.wfile.write(d[a:a + n])
            except OSError: return
            a += n
    def do_GET(self):
        home = self.me; time.sleep(home["wait"]); FILMS = home["films"]; SHOWS = home["shows"]; EPISODES = home["episodes"]
        u = urllib.parse.urlsplit(self.path); p = u.path; home["asked"].append(self.path)
        if home["mode"] == "off": return self.say(503)
        if p == "/identity": return self.say(200, {"MediaContainer": {"machineIdentifier": home["id"], "claimed": True}})
        home["tokens"].add(self.headers.get("X-Plex-Token"))
        if self.headers.get("X-Plex-Token") != home["token"]: return self.say(401)
        if p == "/photo/:/transcode": home["pictures"] += 1; return self.say(200, face(int(self.path.split("%2F")[3]))) if "stay" in sys.argv else self.say(404)
        m = re.fullmatch(r"/library/parts/(\d+)/17/file\.(\w+)", p)
        if m:
            d = files[{"30": "long.mkv", "40": "far.mkv"}.get(m[1], f"short.{m[2]}")]; r = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
            if not r or home["mode"] == "whole": return self.say(200, d)
            if home["mode"] == "broken" and m[1] == "40": return self.say(500, b"<h1>500</h1>")
            if home["mode"] == "slow": time.sleep(1.6 if m[1] != "2003" else 30)
            a = int(r[1]); b = min(int(r[2] or len(d) - 1), len(d) - 1); home["ranges"] += 1; time.sleep((b - a) / home.get("speed", 1e12))
            if home.get("line") and a < len(d): return self.trickle(d, a, b)
            return self.say(416) if a >= len(d) else self.say(206, d[a:b + 1], Content_Range=f"bytes {a}-{b}/{len(d)}")
        q = dict(urllib.parse.parse_qsl(u.query)); kind = q.get("type")
        if p == "/library/sections": found = None; box = {"Directory": [{"key": "1", "type": "movie", "title": "Films"}, {"key": "2", "type": "show", "title": "TV"}]}
        elif p.endswith("/genre"): return self.say(404)
        elif p == "/library/sections/1/all": found = FILMS
        elif p == "/library/sections/2/all": found = EPISODES if kind == "4" else SHOWS
        elif p.endswith("/allLeaves"): found = [e for e in EPISODES if e["grandparentRatingKey"] == p.split("/")[3]]
        elif p.startswith("/library/metadata/"): found = [f for f in FILMS if f["ratingKey"] in p.split("/")[3].split(",")]
        else: return self.say(404)
        if found is not None:
            if not found: return self.say(404)
            a = int(q.get("X-Plex-Container-Start", 0)); box = {"totalSize": len(found), "Metadata": found[a:a + 3]}
        self.say(200, {"MediaContainer": box})
def face(key):
    f = f"{D}/face{key}.jpg"
    if not os.path.exists(f): subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"gradients=s=240x360:c0=0x{key * 7919 % 0xffffff:06x}:c1=0x{key * 104729 % 0xffffff:06x}:n=2:d=1", "-frames:v", "1", f])
    return open(f, "rb").read()
other = []
class Impostor(Web):
    def do_GET(self): other.append((self.path, self.headers.get("X-Plex-Token"))); self.say(200, {"MediaContainer": {"machineIdentifier": "someoneelse"}})

# plex.tv itself.
tv = {"approved": False, "mode": "", "asked": [], "ids": set(), "two": True}
class Tv(Web):
    def head(self): tv["asked"].append((self.command, self.path)); tv["ids"].add(self.headers.get("X-Plex-Client-Identifier")); return self.headers.get("X-Plex-Product") == "Heparin" and self.headers.get("Accept") == "application/json"
    def do_POST(self):
        if not self.head() or self.path != "/api/v2/pins?strong=true": return self.say(400)
        self.say(201, {"id": 77, "code": "abcDEF123", "trusted": False, "expiresIn": 1800, "authToken": None})
    def do_GET(self):
        if not self.head(): return self.say(400)
        if self.path == "/api/v2/pins/77":
            if tv["mode"] == "expired": return self.say(404, {"errors": [{"code": 1020}]})
            return self.say(200, {"id": 77, "code": "abcDEF123", "authToken": ACCOUNT if tv["approved"] else None})
        if self.path.startswith("/api/v2/resources") and self.headers.get("X-Plex-Token") == ACCOUNT:
            way = lambda url, **k: {"protocol": "http", "address": "127.0.0.1", "port": 1, "uri": url, "local": True, "relay": False, **k}
            mine = [{"name": "Living room", "provides": "server", "owned": True, "clientIdentifier": "AAAA1111bbbb", "accessToken": TOKEN, "connections": [way(R, local=False, relay=True), way(I), way(P)]}]
            if tv["two"]: mine.append({"name": "Attic", "provides": "client,server", "owned": True, "clientIdentifier": "cccc", "accessToken": TOKEN, "connections": [way("http://127.0.0.1:1")]})
            return self.say(200, [{"name": "TV set", "provides": "player", "owned": True, "clientIdentifier": "p", "accessToken": None, "connections": []}, *mine,
                {"name": "A friend's", "provides": "server", "owned": False, "sourceTitle": "anna", "home": False, "clientIdentifier": "ffff2222", "accessToken": "fri-End_7", "connections": [way(R, local=False, relay=True), way(I, local=False), way(tv["friend"], local=False)]}])
        self.say(401)
friend = {"mode": "", "pictures": 0, "asked": [], "tokens": set(), "ranges": 0, "wait": 0.1, "speed": 6e6, "token": "fri-End_7", "id": "ffff2222"}; shared = friend["asked"]; relayed = []
class Friend(Home): me = friend
class Relay(Web):
    def do_GET(self): relayed.append(self.path); self.say(200, {"MediaContainer": {"machineIdentifier": "AAAA1111bbbb"}})
_, P = serve(Home); _, I = serve(Impostor); _, F = serve(Friend); _, R = serve(Relay); _, T = serve(Tv); tv["friend"] = F
os.environ["HEPARIN_PLEX"] = T
from provider import HEPARIN, Heparin, Viewer, look

def seen_of(path, seconds):
    """What was seen, without the last picture, which isn't all there."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-t", str(seconds), "-c", "copy", path + ".cut.ts"]); w, back, gaps, err, p = look(path + ".cut.ts")
    return w[:1], back, gaps, [x for x in err if "monoton" not in x and "repeated" not in x]
def post(path, what):
    r = urllib.request.Request(f"http://127.0.0.1:{s.port}{path}", json.dumps(what).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=20) as u: return u.status, u.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
def got(): return json.loads(s.get("/api/settings")[1])
def settings(**new): g = got(); return post("/api/settings", {"mark": g["mark"], "settings": {**g["settings"], **new}})
def state(): return json.loads(s.get("/api/plex")[1])
def do(what, **more): return post("/api/plex", {"what": what, **more})
def log(): return s.get("/api/log")[1].decode()
def up():
    try: return s.status()["channels"] == 0
    except OSError: return False
def folders(): return s.status()["refresh"]["folders"]
def args(): return subprocess.run(["ps", "-axo", "args="], capture_output=True, text=True).stdout
s = None
try:
    film("short.mkv", 40, "-b:v", "500k"); film("short.mp4", 40, "-b:v", "500k"); film("long.mkv", 90, "-b:v", "9M", "-minrate", "9M", "-maxrate", "9M", "-bufsize", "9M", "-x264-params", "nal-hrd=cbr")
    SHOWS = [show(10, "Taxi", 1978, ["Comedy"]), show(11, "Cheers", 1982, ["Comedy", "Drama"]), show(12, "Old AVIs", 1980, ["Comedy"])]
    EPISODES = [{"ratingKey": str(100 * k + e), "grandparentRatingKey": str(k), "grandparentTitle": n, "parentIndex": 1, "index": e, "title": t, "Media": media(f, 100 * k + e)} for k, n, e, t, f in [(10, "Taxi", 1, "Like/Father", "short.mkv"), (10, "Taxi", 2, "Blind Date", "short.mp4"), (11, "Cheers", 1, "Pilot", "short.mkv"), (12, "Old AVIs", 1, "One", "one.avi")]]
    FILMS = [{**show(20 + k, n, y, ["Science Fiction"]), "Media": media(f, 20 + k if n != "Long" else 30)} for k, (n, y, f) in enumerate([("Dune", 1984, "short.mkv"), ("Tron", 1982, "short.mp4"), ("Long", 1985, "long.mkv"), ("Lost", 1990, "lost.avi")])]
    home.update(films=FILMS, shows=SHOWS, episodes=EPISODES)
    if part in ("share", "away", "refused", "tight", "narrow", "stay"):
        film("far.mkv", 30, "-b:v", "9M", "-minrate", "9M", "-maxrate", "9M", "-bufsize", "9M", "-x264-params", "nal-hrd=cbr")
        about = lambda f, key, ms, video="h264": [{**media(f, key)[0], "duration": ms, "bitrate": 9000, "videoCodec": video, "audioCodec": "aac"}]
        friend.update(films=[{**show(40, "Ran", 1985, ["Drama"]), "Media": about("far.mkv", 40, 30000)}, {**show(41, "Dune", 1984, ["Drama"]), "Media": about("short.mkv", 41, 40000)}, {**show(42, "Odd", 1986, ["Drama"]), "Media": about("odd.mkv", 42, 40000, "msmpeg4v3")}],
            shows=[show(50, "Wings", 1990, ["Comedy"])], episodes=[{"ratingKey": "501", "grandparentRatingKey": "50", "grandparentTitle": "Wings", "parentIndex": 1, "index": 1, "title": "Pilot", "Media": about("short.mkv", 501, 40000)}])
    s = Heparin(D, playlist="", stay_awake=False); assert wait(up)
    check(state() == {"busy": False, "asking": "", "done": False, "url": "", "why": "", "servers": [], "before": "", "after": ""} and not tv["asked"], "nothing asks plex.tv by itself")
    r = urllib.request.Request(f"http://127.0.0.1:{s.port}/api/plex", b'{"what":"sign"}', {"Content-Type": "application/json", "Origin": "http://evil.example"})
    try: code = urllib.request.urlopen(r).status
    except urllib.error.HTTPError as e: code = e.code
    check(code == 403 and do("other")[0] == 400 and do("take", server="AAAA1111bbbb")[0] == 400 and not tv["asked"], "another page can't start signing in")

    check(do("sign")[0] == 200 and wait(lambda: state()["url"]), "signing in begins"); u = state()["url"]; me = urllib.parse.parse_qs(u.split("#?")[1])
    check(u.startswith("https://app.plex.tv/auth#?") and me["code"] == ["abcDEF123"] and me["clientID"] == list(tv["ids"]) and len(me["clientID"][0]) == 32, "it's done on Plex's own page", u)
    time.sleep(3); check(state()["busy"] and not state()["servers"], "it waits for a yes")
    tv["approved"] = True; check(wait(lambda: state()["done"], 30) and [(x["name"], x["there"], x["owned"], x["by"]) for x in state()["servers"]] == [("Living room", True, True, ""), ("Attic", False, True, ""), ("A friend's", False, False, "anna")], "it finds the user's own servers, which one answers, and what others share", state())
    check(not shared and not relayed and other == [("/identity", None)] and got()["settings"]["plex"] == "", "it leaves those of others alone, and tells an impostor nothing", (shared, relayed, other))
    before = got()["mark"]; home["wait"] = 0.1 if part == "share" else 0; check(do("take", server="cccc")[0] == 400 and do("take", server="ffff2222")[0] == 400 and do("take", server="AAAA1111bbbb")[0] == 200, "one is chosen"); g = got(); x = state()
    check((g["settings"]["plex"], g["settings"]["plex_token"]) == (P, TOKEN) and (x["before"], x["after"]) == (before, g["mark"]) and TOKEN not in json.dumps(x), "it's in the settings, and the page knows that it changed")
    kept = "".join(open(os.path.join(a, f), errors="replace").read() for a, _, b in os.walk(D) for f in b if not f.endswith(("mkv", "mp4")))
    check(ACCOUNT not in kept, "the token of the account isn't kept")

    ideas = lambda: json.loads(s.get("/api/ideas")[1])
    if part == "share":
        steps = []
        while (x := json.loads(s.get("/api/ideas?brief")[1]))["busy"]: steps.append((x["part"], x["at"])); time.sleep(0.02)
        parts = [p for p, _ in steps]; home["wait"] = 0
        check("found" not in x and parts == sorted(parts) and len(set(parts)) >= 4 and parts[-1] > 800 and any("“TV”: episodes, 3 of 4" in t for _, t in steps), "it says how far looking is", sorted(set(steps)))
    check(wait(lambda: ideas()["found"] and not ideas()["busy"], 30), "it looks for ideas by itself"); i = ideas()["found"]; of = {t["name"]: t["paths"] for t in i["titles"]}
    check(of == {"Taxi": ["plex:/aaaa1111/show/10/Taxi (1978)"], "Cheers": ["plex:/aaaa1111/show/11/Cheers (1982)"], "Dune": ["plex:/aaaa1111/film/20/Dune (1984).mkv"], "Tron": ["plex:/aaaa1111/film/21/Tron (1982).mp4"], "Long": ["plex:/aaaa1111/film/22/Long (1985).mkv"]}, "titles that are only on Plex have their place there", of)
    check(any("2 titles that Plex has are left out" in n for n in i["notes"]) and any("5 of them are played from your Plex server" in n for n in i["notes"]), "it says what can't be read", i["notes"])

    FRESH = {"shuffle": False, "number": 0}
    if part == "slow":
        # A show whose files each need several answers. All of them together take much longer than one may.
        about = lambda k, video="h264": [{**media("short.mkv", 2000 + k)[0], "duration": 40000, "videoCodec": video, "audioCodec": "aac"}]
        home["shows"] = [show(60, "Slow", 1990, ["Drama"])]; home["episodes"] = [{"ratingKey": str(2000 + k), "grandparentRatingKey": "60", "grandparentTitle": "Slow", "parentIndex": 1, "index": k, "title": f"Part {k}", "Media": about(k, "msmpeg4v3" if k == 9 else "h264")} for k in range(1, 13)]
        home["mode"] = "slow"; n = home["ranges"]; code, why = settings(folders=[{**FRESH, "path": "plex:/aaaa1111/show/60/Slow (1990)", "name": "Slow"}]); begun = time.time()
        check(code == 200 and wait(lambda: folders() and folders()[0]["films"], 75), "a channel is there", why); f = folders()[0]; check(f["films"] == 11 and f["all"] == 12 and [(x["n"], "DivX 3" in x["why"]) for x in f["whys"]] == [(1, True)], "with all that can be shown, by what Plex says, before each file was looked into", f)
        check(wait(lambda: folders() and not folders()[0]["left"], 150), "all are looked into in the end", f"{time.time() - begun:.0f} s"); f = folders()[0]
        check(f["films"] == 11 and f["outs"] == 1 and home["ranges"] - n > 20, "and a slow server isn't blamed on them", (f, home["ranges"] - n)); raise SystemExit
    if part == "refused":
        friend["mode"] = "broken"; do("look", server="ffff2222"); wait(lambda: not state()["busy"]); do("share", server="ffff2222", libraries=["1"]); time.sleep(0.5); wait(lambda: not ideas()["busy"], 30)
        code, why = settings(folders=[{**FRESH, "path": of["Dune"][0], "more": ["plex:/ffff2222-1/film/40/Ran (1985).mkv", of["Tron"][0]], "name": "Mix"}]); check(code == 200 and wait(lambda: folders() and folders()[0]["films"] == 3 and not s.status()["refreshing"], 40), "a channel with something shared", (why, folders()))
        own = got()["own"][0]; plan = lambda: json.load(open(f"{D}/tv-data/{own}.json"))["airings"]; ran = next(a for a in plan() if a["title"].startswith("Ran") and a["from"] > time.time() + 1)
        # Someone comes while it should be on.
        time.sleep(max(0, ran["from"] + 1 - time.time())); v = Viewer(s, s.ids()["Mix"], 60, f"{D}/r.ts")
        check(wait(lambda: any(a["from"] == ran["from"] and not a["title"].startswith("Ran") for a in plan()), 20), "the plan says what's shown instead", [(a["title"], a["from"] - ran["from"]) for a in plan()][:4]); now = time.time()
        on = next(x for x in json.loads(s.get(f"/api/shows/{own}")[1]) if x[1] > now); check(not on[2].startswith("Ran") and on[0] == ran["from"], "and so does the guide", (on, ran["title"]))
        p = plan(); check(not any(a["title"].startswith("Ran") and a["to"] > now for a in p) and all(a["to"] == b["from"] for a, b in zip(p, p[1:])) and folders()[0]["whys"] == [{"why": "the server that it's on can't send it", "n": 1}], "it's left out from then on", folders()[0])
        v.join(); x = seen_of(f"{D}/r.ts", 57); check(x == ([1920], 0, [], []), "it plays without a gap", x); x = json.loads(s.get("/api/replaced")[1])["all"]; check(x and x[0]["title"].startswith("Ran") and x[0]["instead"] and x[0]["from"] == ran["from"] and "500" in x[0]["why"], "the pages say why", x); n = sum("/parts/40/" in a for a in shared); check(0 < n < 20, "and isn't asked for again and again", n)
        f = json.load(open(f"{D}/tv-data/refused.json")); f["all"][0]["at"] -= 90000; json.dump(f, open(f"{D}/tv-data/refused.json", "w")); friend["mode"] = ""; g = got()["settings"]["folders"]; g[0]["name"] = "Mixed"; settings(folders=g)
        check(wait(lambda: folders()[0]["films"] == 3, 30), "a day later it gets another chance", folders()[0])
        # Without anything of the user's own, it goes on with the next one that's shared, and doesn't ask all the time. With only that one it says why.
        friend["mode"] = "broken"; os.remove(f"{D}/tv-data/refused.json"); lent = lambda k, n: f"plex:/ffff2222-1/film/{k}/{n}.mkv"
        settings(folders=[{**FRESH, "path": lent(40, "Ran (1985)"), "more": [lent(41, "Dune (1984)")], "name": "Lent"}, {**FRESH, "path": lent(40, "Ran (1985)"), "name": "Alone"}]); check(wait(lambda: len(folders()) == 2 and [x["films"] for x in folders()] == [2, 1] and not s.status()["refreshing"], 40), "two channels with only what's shared", folders())
        own = got()["own"][0]; ran = next(a for a in plan() if a["title"].startswith("Ran") and a["to"] > time.time() + 4); time.sleep(max(0, ran["from"] + 1 - time.time())); shared.clear(); v = Viewer(s, s.ids()["Lent"], 34, f"{D}/l.ts")
        check(wait(lambda: [x["films"] for x in folders()] == [1, 0], 20), "it's left out there, too", folders()); v.join(); n = sum("/parts/40/" in a for a in shared); m = sum("/parts/41/" in a for a in shared); check(0 < n < 20 and m > 0, "the next one comes, and nobody is asked again and again", (n, m))
        x = [x for x in json.loads(s.get("/api/replaced")[1])["all"] if x["name"] == "Lent"]; check(x and x[0]["to"] - x[0]["at"] <= 25 and "500" in x[0]["why"], "a card only says so for a moment", x)
        check(folders()[1]["whys"] == [{"why": "the server that it's on can't send it", "n": 1}] and "can be shown" in folders()[1]["why"], "with nothing else it says why", folders()[1]); raise SystemExit
    if part in ("tight", "narrow"):
        # It has about 9 Mbit/s. Someone comes in the middle of it.
        do("look", server="ffff2222"); wait(lambda: not state()["busy"]); do("share", server="ffff2222", libraries=["1"]); time.sleep(0.5); wait(lambda: not ideas()["busy"], 30)
        settings(folders=[{**FRESH, "path": "plex:/ffff2222-1/film/40/Ran (1985).mkv", "name": "Big"}]); check(wait(lambda: folders() and folders()[0]["films"] == 1 and not s.status()["refreshing"], 40), "a channel with a big film", folders())
        own = got()["own"][0]; a = next(a for a in json.load(open(f"{D}/tv-data/{own}.json"))["airings"] if a["from"] > time.time() + 1); time.sleep(a["from"] + 2 - time.time()); shared.clear(); friend["line"] = 12e6 if part == "tight" else 6e6
        v = Viewer(s, s.ids()["Big"], 26 if part == "tight" else 18, f"{D}/b.ts"); on = lambda: [x["what"] for x in json.loads(s.get(f"/api/state/{own}")[1])["carries"]]; said = lambda: json.loads(s.get("/api/replaced")[1])["all"]
        if part == "tight": check(wait(lambda: any("Shared by anna" in w for w in on()), 20), "it begins, though that takes a while", (on(), said())); v.join(); check(not said() and v.gap() < 1.5, "and goes on", (said(), v.gap()))
        else: check(wait(said, 18) and re.fullmatch(r"the server sends only about [4-7] Mbit/s, and this film needs (9|10|11)", said()[0]["why"]), "it says that the server is too slow, and how fast it would have to be", said()); v.join(); check(v.gap() < 1.5, "a card is there meanwhile", v.gap())
        raise SystemExit
    if part in ("share", "away"):
        # Nothing of others is used until it's chosen, and then only that.
        check(not shared and do("look", server="nobody")[0] == 400 and do("look", server="ffff2222")[0] == 200 and state()["asking"] == "ffff2222" and wait(lambda: not state()["busy"]), "someone else's server is asked once the user wants to know")
        x = state()["servers"]; check(len(x) == 1 and x[0]["there"] and [(l["key"], l["title"], l["show"]) for l in x[0]["libraries"]] == [("1", "Films", False), ("2", "TV", True)] and shared == ["/identity", "/library/sections"], "and says what's on it", (x, shared))
        check(all(t is None for _, t in other) and not relayed and "fri-End_7" not in json.dumps(x), "nobody else gets its token, and films don't go by way of Plex", (other, relayed))
        check(do("share", server="ffff2222", libraries=["9"])[0] == 400 and do("share", server="ffff2222", libraries=["1"])[0] == 200 and [l["title"] for l in got()["settings"]["shared"][0]["libraries"]] == ["Films"], "one library is chosen")
        check(wait(lambda: not ideas()["busy"], 30), "it looks again"); i = ideas()["found"]; of = {t["name"]: (t["paths"], t["by"]) for t in i["titles"]}
        check(of["Ran"] == (["plex:/ffff2222-1/film/40/Ran (1985).mkv"], "anna") and of["Dune"][1] == "" and "Wings" not in of and "Odd" not in of and any("1 of them is shared with you" in n for n in i["notes"]), "its films are there, but not what the user has, or what isn't chosen", (of, i["notes"]))
        check(not any("/sections/2" in a or "/parts/" in a for a in shared), "nothing else is asked for", shared)
        far = of["Ran"][0][0]; mine = {"shuffle": False, "number": 0, "path": of["Dune"][0][0], "more": [far], "name": "One"}; n = len(shared)
        code, why = settings(folders=[mine, {**mine, "path": of["Tron"][0][0], "name": "Two"}, {**mine, "path": far, "more": [], "name": "Only"}]); begun = time.time()
        check(code == 200 and wait(lambda: len(folders()) == 3 and folders()[0]["films"] == 2 and folders()[2]["films"] == 1 and not s.status()["refreshing"], 40), "channels are made with it", (why, folders()))
        check(not any("/parts/" in a for a in shared), "no film is looked into for that", shared[n:])
        ids = got()["own"]; a, b, c = [json.load(open(f"{D}/tv-data/{x}.json")) for x in ids]; far_on = lambda p: [x for x in p["airings"] if x["title"].startswith("Ran")]
        if part == "share":
            n = s.ids(); v = [Viewer(s, n["One"], 74, f"{D}/0.ts")]; time.sleep(4); v.append(Viewer(s, n["Two"], 70, f"{D}/1.ts"))
            # Meanwhile, what recording and the guide do with it.
            on = far_on(a)[1]; code, why = post("/api/record", {"channel": ids[0], "title": on["title"], "from": on["from"], "to": on["to"]}); check(code == 400 and "only be watched" in why, "it can't be recorded", why)
            t = time.localtime(time.time() + 7200); post("/api/rule", {"title": "Hours", "channel": ids[0], "timed": True, "start": t.tm_hour * 60 + t.tm_min, "length": 60})
            x = json.loads(s.get("/api/recordings")[1])["planned"]; check(x and x[0]["why"] == "shared" and post("/api/skip", {"key": x[0]["key"], "skip": False})[0] == 400, "nor by the clock", x[:1])
            peeks = subprocess.run([HEPARIN, "_peek"], input=json.dumps({"folder": f"{D}/tv-data", "id": ids[2], "port": s.port, "ahead_ms": 1000}).encode(), capture_output=True, timeout=10).stdout; check(peeks == b"", "the guide has no picture of it")
            for x in v: x.join()
            for j in range(2): x = seen_of(f"{D}/{j}.ts", [71, 67][j]); check(x == ([1920], 0, [], []), f"channel {j + 1} plays without a gap", x)
            said = [l for l in log().splitlines() if "instead of the shared" in l]
            check(any("/parts/40/" in a for a in shared) and said and all("one at a time" in l for l in said) and len({l.split("! ")[1].split(":")[0] for l in said}) >= 1, "only one shows what's shared, and the other something of the user's own", said)
            x = json.loads(s.get("/api/replaced")[1])["all"]; check(x and all(a["title"].startswith("Ran") and a["lent"] and a["instead"] and not a["instead"].startswith("Ran") and "one at a time" in a["why"] for a in x), "the pages say what was on instead, and why", x)
            check(not any(l.split("! ")[1].startswith("One") and l.split("! ")[1].split(":")[0] in {m.split("! ")[1].split(":")[0] for m in said if "Two" in m} for l in said), "they don't both go without")
            # A channel goes on for 15 s after the last one left.
            n1 = len(shared); time.sleep(17); quiet = len(shared); time.sleep(5); check(len(shared) == quiet, "nothing is fetched when nobody watches", shared[n1:][-3:])
        if part == "away":
            # Whoever comes in the middle sees a card until it's there.
            v = Viewer(s, s.ids()["Only"], 50, f"{D}/4.ts"); time.sleep(8); seen = args(); badges = json.loads(s.get("/api/state/" + s.ids()["Only"][9:-3])[1])["carries"]; playing = {x["id"]: x for x in json.loads(s.get("/api/connections")[1])["servers"]}; v.join(); x = seen_of(f"{D}/4.ts", 47); big = os.path.getsize(f"{D}/4.ts")
            check(x == ([1920], 0, [], []) and any("/parts/40/" in a for a in shared) and "instead of the shared" not in log() and big > 2.5e7, "it plays, also from the middle and again and again", (x, big, [l for l in log().splitlines() if "instead" in l]))
            check(badges and badges[-1]["what"][-1] == "Shared by anna", "a badge says who shares it", badges)
            links = lambda: {x["id"]: x for x in json.loads(s.get("/api/connections")[1])["servers"]}; check(playing["ffff2222"]["plays"] == [{"channel": "Only", "title": "Ran (1985)"}] and playing["ffff2222"]["by"] == "anna" and playing[""]["plays"] == [], "the list of connections says what plays from whom", playing)
            check(wait(lambda: links()["ffff2222"]["plays"] == [], 25), "and no longer once nobody watches")
            for mode in ("", "off"):
                friend["mode"] = mode; n = len(shared); time.sleep(6); check(len(shared) == n, "nobody is asked for that all the time", shared[n:]); do("check"); wait(lambda: links()["ffff2222"]["answer"], 15); x = links(); check(bool(x["ffff2222"]["answer"]["why"]) == (mode == "off") and x[""]["answer"]["why"] == "", "it says whether they answer", x)
            friend["mode"] = ""
            # Its server is away.
            friend["mode"] = "off"; v = Viewer(s, s.ids()["One"], 45, f"{D}/2.ts"); w = Viewer(s, s.ids()["Only"], 30, f"{D}/3.ts"); v.join(); w.join(); more = [l for l in log().splitlines() if "instead of the shared" in l]
            x = seen_of(f"{D}/2.ts", 42); y = seen_of(f"{D}/3.ts", 27); check(x == ([1920], 0, [], []) and y == x and any("One:" in l and "503" in l or "One:" in l and "taking" not in l for l in more), "without its server something of the user's own is on, or a card", (x, y, more))
            # That one still had its film. Whoever comes later sees a card.
            v = Viewer(s, s.ids()["Only"], 24); v.join()
            x = json.loads(s.get("/api/replaced")[1])["all"]; check(any(a["name"] == "One" and a["instead"] for a in x) and any(a["name"] == "Only" and not a["instead"] for a in x) and all(a["why"] for a in x), "which the pages say, too", x)
            # It moves, and signing in again finds it.
            _, F2 = serve(Friend); tv["friend"] = F2; friend["mode"] = ""; do("sign"); check(wait(lambda: got()["settings"]["shared"][0]["base"] == F2, 30), "its new address is found by signing in again"); wait(lambda: state()["done"])
            where = {"log": "fri-End_7" in log(), "status": "fri-End_7" in json.dumps(s.status()), "addresses": any("fri-End_7" in x for x in shared), "arguments": "fri-End_7" in seen, "own": home["tokens"], "friend": friend["tokens"]}
            check(where == {"log": False, "status": False, "addresses": False, "arguments": False, "own": {TOKEN}, "friend": {"fri-End_7"}}, "each server only gets its own token", where)
            # Nothing is left of it when the user doesn't want it any more.
            w = Viewer(s, s.ids()["Only"], 30, f"{D}/5.ts"); time.sleep(12); begun = any("/parts/" in a for a in shared[-5:])
            check(do("share", server="ffff2222", libraries=[])[0] == 200 and got()["settings"]["shared"] == [] and len(got()["settings"]["folders"]) == 3, "it can be given up"); time.sleep(0.5); n = len(shared)
            w.join(); wait(lambda: not s.status()["refreshing"] and not ideas()["busy"], 30); check(begun and not w.ended and len(shared) == n and "Ran" not in {t["name"] for t in ideas()["found"]["titles"]} and "that's connected" in folders()[2]["why"], "then it isn't asked any more, not even for who's watching", (begun, w.ended, shared[n:], folders()[2]["why"]))
        raise SystemExit
    code, why = settings(folders=[{**FRESH, "path": of["Taxi"][0], "more": of["Cheers"], "name": "Sitcoms", "turns": True}, {**FRESH, "path": of["Dune"][0], "more": of["Tron"], "name": "Space"}, {**FRESH, "path": of["Long"][0], "name": "Long one"}])
    check(code == 200 and wait(lambda: len(folders()) == 3 and all(f["films"] and not f["left"] for f in folders()), 40), "channels are made of them", why)
    ids = got()["own"]; a, b, c = [json.load(open(f"{D}/tv-data/{x}.json")) for x in ids]
    check([(x["title"], x["episode"], x["sub"]) for x in a["airings"][:3]] == [("Cheers", "S01E01", "Pilot"), ("Taxi", "S01E01", "Like-Father"), ("Cheers", "S01E01", "Pilot")] and a["files"][1]["at"].startswith("/library/parts/"), "with their names, in turn", [(x["title"], x["episode"], x["sub"]) for x in a["airings"][:3]])
    check({x["title"] for x in b["airings"]} == {"Dune (1984)", "Tron (1982)"} and settings(folders=[{**FRESH, "path": "plex:/a/show/1?x/N", "name": "x"}])[0] == 400, "films, too, and no made-up places")

    if part == "play":
        # All kinds at once, over the change from one film to the next.
        n = s.ids(); v = [Viewer(s, n[k], 20, f"{D}/{j}.ts") for j, k in enumerate(["Sitcoms", "Space", "Long one"])]
        check(wait(lambda: all((c := json.loads(s.get("/api/state/" + n[k][9:-3])[1])["carries"]) and c[-1]["what"][-1] == "Plex" for k in ("Sitcoms", "Space", "Long one")), 12), "a badge says that it's from Plex")
        links = lambda: json.loads(s.get("/api/connections")[1]); do("check"); check(wait(lambda: links()["servers"][0]["answer"] and not links()["busy"], 10), "its server is asked whether it's there"); x = links()
        check(len(x["servers"]) == 1 and x["servers"][0]["id"] == "" and x["servers"][0]["answer"]["why"] == "" and sorted(p["channel"] for p in x["servers"][0]["plays"]) == ["Long one", "Sitcoms", "Space"] and all(p["title"] for p in x["servers"][0]["plays"]) and TOKEN not in json.dumps(x) and P not in json.dumps(x), "the list of connections says what plays from it", x)
        job = json.dumps({"folder": f"{D}/tv-data", "id": ids[2], "port": s.port, "ahead_ms": 1000, "plex": {"base": P, "token": TOKEN}})
        peek = subprocess.Popen([HEPARIN, "_peek"], stdin=subprocess.PIPE, stdout=subprocess.PIPE); peek.stdin.write(job.encode()); peek.stdin.close(); some = peek.stdout.read(8 + 312 * 176 * 3 // 2)
        check(len(some) == 82376 and len(set(some[8:8 + 312 * 176])) > 20, "the guide gets its small picture"); peek.stdout.close(); peek.wait(10)
        seen = args()
        for x in v: x.join()
        for j in range(3): x = seen_of(f"{D}/{j}.ts", 18); check(x == ([1920], 0, [], []), f"channel {j + 1} plays without a gap", x)
        where = {"arguments": TOKEN in seen, "addresses": any(TOKEN in x for x in home["asked"]), "log": TOKEN in log(), "status": TOKEN in json.dumps(s.status()), "others": sorted(map(str, home["tokens"]))}
        check(where == {"arguments": False, "addresses": False, "log": False, "status": False, "others": [TOKEN]}, "the token isn't in arguments, addresses, the log or the status", where)
        check(home["ranges"] < 200, "it isn't asked too often", home["ranges"])

    if part == "drop":
        # Plex drops out: for a moment, then for longer.
        v = Viewer(s, s.ids()["Long one"], 48, f"{D}/out.ts"); time.sleep(6); home["mode"] = "off"; time.sleep(4); home["mode"] = ""; time.sleep(5)
        check("stopped giving" not in log(), "a short time without Plex isn't noticed")
        home["mode"] = "off"; ok = wait(lambda: "Plex stopped giving Long (1985)" in log(), 25); check(ok, "a longer one is in the log", [l for l in log().splitlines() if "stopped giving" in l][:1])
        asked = len(home["asked"]); home["mode"] = ""; back_on = wait(lambda: any("/parts/30/" in x for x in home["asked"][asked:]), 20); v.join()
        x = seen_of(f"{D}/out.ts", 40); check(back_on and x == ([1920], 0, [], []) and "broke off" not in log(), "the channel goes on all the time, and the film comes back", (back_on, x, [l for l in log().splitlines() if "broke off" in l][:2]))

    if part == "play":
        # When its files are looked for while it's away, nothing is lost.
        def renew(): t = s.status()["refresh"]; g = got()["settings"]["folders"]; g[0]["name"] += "."; settings(folders=g); time.sleep(1); return wait(lambda: not s.status()["refreshing"], 20)
        home["mode"] = "off"; renew(); f = folders()
        check(all("still starting" in x["why"] + str(x["notes"]) for x in f) and f[0]["films"] == 3 and len(json.load(open(f"{D}/tv-data/{ids[0]}.json"))["airings"]) > 100, "without Plex the plans stay", [(x["why"], x["notes"]) for x in f][:2])
        home["mode"] = ""; home["id"] = "bbbb2222"; renew(); check("another Plex server" in folders()[0]["why"] + str(folders()[0]["notes"]), "another server isn't taken for it", folders()[0]["notes"]); home["id"] = "AAAA1111bbbb"
        home["mode"] = "whole"; t0 = time.time(); out = subprocess.run([HEPARIN, "_look"], input=json.dumps({"files": ["plex:/library/parts/30/17/file.mkv", "plex:/other"], "plex": {"base": P, "token": TOKEN}}).encode(), capture_output=True, timeout=30).stdout.decode().splitlines(); home["mode"] = ""
        took = time.time() - t0; check(len(out) == 2 and all("couldn't send it" in x for x in out) and took < 5, "a server that only gives whole files is left soon, and the files aren't blamed", (out, round(took, 1)))

        check(do("forget")[0] == 200 and got()["settings"]["plex"] == "" and got()["settings"]["plex_token"] == "" and len(got()["settings"]["folders"]) == 3, "disconnecting leaves the channels")
        renew(); check("isn't connected" in folders()[2]["why"], "and they say why they have nothing", folders()[2]["why"])
        tv["mode"] = "expired"; do("sign"); check(wait(lambda: state()["done"], 15) and "Sign in again" in state()["why"], "one that took too long is told", state()["why"])
        tv["mode"] = ""; tv["approved"] = False; do("sign"); wait(lambda: state()["url"]); do("stop"); time.sleep(0.5); n = len(tv["asked"]); time.sleep(3)
        check(len(tv["asked"]) == n and not state()["busy"] and state()["url"] == "", "it can be stopped")
        tv["approved"] = True; tv["two"] = False; do("sign"); check(wait(lambda: state()["after"], 20) and got()["settings"]["plex"] == P and len(tv["ids"]) == 1, "with one server there's nothing to choose, and Heparin keeps its name")
    if "stay" in sys.argv: tv["two"] = True; tv["approved"] = False; do("forget"); print("http://127.0.0.1:%d/mine" % s.port, D, flush=True); threading.Thread(target=lambda: [time.sleep(1) or tv.update(approved=os.path.exists(D + "/yes")) for _ in range(3000)], daemon=True).start(); time.sleep(3000)
except SystemExit: pass
finally:
    if s: s.p.terminate(); s.p.wait(10)
    shutil.rmtree(D, ignore_errors=True)
print("PASS" if not bad else f"FAIL: {bad}"); sys.exit(bool(bad))
