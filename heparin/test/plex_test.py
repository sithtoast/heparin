"""Tests signing in to Plex and playing from the user's own server, with a made-up plex.tv and made-up servers: one at home, one
that's off, one that only claims to be it, and one that someone else shares. Then the server drops out while a channel is watched.
It needs FFmpeg. The parts are `play` and `drop`. Nothing here ever asks the real Plex. With `stay` it goes on, to look at the page."""
import json, os, re, shutil, subprocess, sys, tempfile, threading, time, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
if not {"play", "drop", "stay"} & set(sys.argv):
    both = [subprocess.Popen([sys.executable, __file__, x], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for x in ("play", "drop")]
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
home = {"mode": "", "asked": [], "tokens": set(), "ranges": 0}
class Home(Web):
    def do_GET(self):
        u = urllib.parse.urlsplit(self.path); p = u.path; home["asked"].append(self.path)
        if home["mode"] == "off": return self.say(503)
        if p == "/identity": return self.say(200, {"MediaContainer": {"machineIdentifier": home.get("id", "AAAA1111bbbb"), "claimed": True}})
        home["tokens"].add(self.headers.get("X-Plex-Token"))
        if self.headers.get("X-Plex-Token") != TOKEN: return self.say(401)
        m = re.fullmatch(r"/library/parts/(\d+)/17/file\.(\w+)", p)
        if m:
            d = files["long.mkv" if m[1] == "30" else f"short.{m[2]}"]; r = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
            if not r or home["mode"] == "whole": return self.say(200, d)
            a = int(r[1]); b = min(int(r[2] or len(d) - 1), len(d) - 1); home["ranges"] += 1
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
                {"name": "A friend's", "provides": "server", "owned": False, "clientIdentifier": "ffff", "accessToken": "friend", "connections": [way(F)]}])
        self.say(401)
shared = []; relayed = []
class Friend(Web):
    def do_GET(self): shared.append(self.path); self.say(200, {"MediaContainer": {"machineIdentifier": "ffff"}})
class Relay(Web):
    def do_GET(self): relayed.append(self.path); self.say(200, {"MediaContainer": {"machineIdentifier": "AAAA1111bbbb"}})
_, P = serve(Home); _, I = serve(Impostor); _, F = serve(Friend); _, R = serve(Relay); _, T = serve(Tv)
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
    s = Heparin(D, playlist="", stay_awake=False); assert wait(up)
    check(state() == {"busy": False, "done": False, "url": "", "why": "", "servers": [], "before": "", "after": ""} and not tv["asked"], "nothing asks plex.tv by itself")
    r = urllib.request.Request(f"http://127.0.0.1:{s.port}/api/plex", b'{"what":"sign"}', {"Content-Type": "application/json", "Origin": "http://evil.example"})
    try: code = urllib.request.urlopen(r).status
    except urllib.error.HTTPError as e: code = e.code
    check(code == 403 and do("other")[0] == 400 and do("take", server="AAAA1111bbbb")[0] == 400 and not tv["asked"], "another page can't start signing in")

    check(do("sign")[0] == 200 and wait(lambda: state()["url"]), "signing in begins"); u = state()["url"]; me = urllib.parse.parse_qs(u.split("#?")[1])
    check(u.startswith("https://app.plex.tv/auth#?") and me["code"] == ["abcDEF123"] and me["clientID"] == list(tv["ids"]) and len(me["clientID"][0]) == 32, "it's done on Plex's own page", u)
    time.sleep(3); check(state()["busy"] and not state()["servers"], "it waits for a yes")
    tv["approved"] = True; check(wait(lambda: state()["done"], 30) and state()["servers"] == [{"id": "AAAA1111bbbb", "name": "Living room", "there": True}, {"id": "cccc", "name": "Attic", "there": False}], "it finds the user's own servers, and which one answers", state())
    check(not shared and not relayed and other == [("/identity", None)] and got()["settings"]["plex"] == "", "it leaves those of others alone, and tells an impostor nothing", (shared, relayed, other))
    before = got()["mark"]; check(do("take", server="cccc")[0] == 400 and do("take", server="AAAA1111bbbb")[0] == 200, "one is chosen"); g = got(); x = state()
    check((g["settings"]["plex"], g["settings"]["plex_token"]) == (P, TOKEN) and (x["before"], x["after"]) == (before, g["mark"]) and TOKEN not in json.dumps(x), "it's in the settings, and the page knows that it changed")
    kept = "".join(open(os.path.join(a, f), errors="replace").read() for a, _, b in os.walk(D) for f in b if not f.endswith(("mkv", "mp4")))
    check(ACCOUNT not in kept, "the token of the account isn't kept")

    ideas = lambda: json.loads(s.get("/api/ideas")[1])
    check(wait(lambda: ideas()["found"] and not ideas()["busy"], 30), "it looks for ideas by itself"); i = ideas()["found"]; of = {t["name"]: t["paths"] for t in i["titles"]}
    check(of == {"Taxi": ["plex:/aaaa1111/show/10/Taxi (1978)"], "Cheers": ["plex:/aaaa1111/show/11/Cheers (1982)"], "Dune": ["plex:/aaaa1111/film/20/Dune (1984).mkv"], "Tron": ["plex:/aaaa1111/film/21/Tron (1982).mp4"], "Long": ["plex:/aaaa1111/film/22/Long (1985).mkv"]}, "titles that are only on Plex have their place there", of)
    check(any("2 titles that Plex has are left out" in n for n in i["notes"]) and any("5 of them are played from Plex" in n for n in i["notes"]), "it says what can't be read", i["notes"])

    FRESH = {"shuffle": False, "number": 0}
    code, why = settings(folders=[{**FRESH, "path": of["Taxi"][0], "more": of["Cheers"], "name": "Sitcoms", "turns": True}, {**FRESH, "path": of["Dune"][0], "more": of["Tron"], "name": "Space"}, {**FRESH, "path": of["Long"][0], "name": "Long one"}])
    check(code == 200 and wait(lambda: len(folders()) == 3 and all(f["films"] and not f["left"] for f in folders()), 40), "channels are made of them", why)
    ids = got()["own"]; a, b, c = [json.load(open(f"{D}/tv-data/{x}.json")) for x in ids]
    check([(x["title"], x["episode"], x["sub"]) for x in a["airings"][:3]] == [("Cheers", "S01E01", "Pilot"), ("Taxi", "S01E01", "Like-Father"), ("Cheers", "S01E01", "Pilot")] and a["files"][1]["at"].startswith("/library/parts/"), "with their names, in turn", [(x["title"], x["episode"], x["sub"]) for x in a["airings"][:3]])
    check({x["title"] for x in b["airings"]} == {"Dune (1984)", "Tron (1982)"} and settings(folders=[{**FRESH, "path": "plex:/a/show/1?x/N", "name": "x"}])[0] == 400, "films, too, and no made-up places")

    if part == "play":
        # All kinds at once, over the change from one film to the next.
        n = s.ids(); v = [Viewer(s, n[k], 20, f"{D}/{j}.ts") for j, k in enumerate(["Sitcoms", "Space", "Long one"])]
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
        home["mode"] = "whole"; out = subprocess.run([HEPARIN, "_look"], input=json.dumps({"files": ["plex:/library/parts/30/17/file.mkv", "plex:/other"], "plex": {"base": P, "token": TOKEN}}).encode(), capture_output=True, timeout=30).stdout.decode().splitlines(); home["mode"] = ""
        check(len(out) == 2 and all("can't be read" in x for x in out), "a server that only gives whole files is left soon", out)

        check(do("forget")[0] == 200 and got()["settings"]["plex"] == "" and got()["settings"]["plex_token"] == "" and len(got()["settings"]["folders"]) == 3, "disconnecting leaves the channels")
        renew(); check("isn't connected" in folders()[2]["why"], "and they say why they have nothing", folders()[2]["why"])
        tv["mode"] = "expired"; do("sign"); check(wait(lambda: state()["done"], 15) and "Sign in again" in state()["why"], "one that took too long is told", state()["why"])
        tv["mode"] = ""; tv["approved"] = False; do("sign"); wait(lambda: state()["url"]); do("stop"); time.sleep(0.5); n = len(tv["asked"]); time.sleep(3)
        check(len(tv["asked"]) == n and not state()["busy"] and state()["url"] == "", "it can be stopped")
        tv["approved"] = True; tv["two"] = False; do("sign"); check(wait(lambda: state()["after"], 20) and got()["settings"]["plex"] == P and len(tv["ids"]) == 1, "with one server there's nothing to choose, and Heparin keeps its name")
    if "stay" in sys.argv: tv["two"] = True; tv["approved"] = False; do("forget"); print("http://127.0.0.1:%d/mine" % s.port, D, flush=True); threading.Thread(target=lambda: [time.sleep(1) or tv.update(approved=os.path.exists(D + "/yes")) for _ in range(3000)], daemon=True).start(); time.sleep(3000)
finally:
    if s: s.p.terminate(); s.p.wait(10)
    shutil.rmtree(D, ignore_errors=True)
print("PASS" if not bad else f"FAIL: {bad}"); sys.exit(bool(bad))
