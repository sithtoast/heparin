"""Tests channels that only show files of some kinds: from a folder, where each file is looked into, and from a made-up Plex server, which
says it first. It needs FFmpeg. With `stay` it goes on, to look at the pages."""
import json, os, re, shutil, subprocess, sys, tempfile, threading, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from provider import Heparin, Viewer
bad = []; TOKEN = "tok-En_9"
def check(ok, what, says=""):
    print(("ok   " if ok else "BAD  ") + what + (f": {says}" if says != "" else ""), flush=True)
    if not ok: bad.append(what)
def wait(what, seconds=20):
    end = time.time() + seconds
    while time.time() < end:
        if what(): return True
        time.sleep(0.2)
    return False
D = os.path.realpath(tempfile.mkdtemp(prefix="heparin-only-")); F = D + "/films"; os.makedirs(F + "/Show")
MPEG4 = ["-c:v", "mpeg4", "-c:a", "ac3"]; H264 = ["-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac"]; VP9 = ["-c:v", "libvpx-vp9", "-deadline", "realtime", "-cpu-used", "8", "-c:a", "libopus"]
FILES = {"Old.mp4": MPEG4, "New.mkv": H264, "Web.webm": VP9, "Show/Show.S01E01.One.mkv": H264, "Show/Show.S01E02.Two.mkv": MPEG4, "Show/Show.S01E03.Three.mp4": H264}
def film(x): subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=10", "-f", "lavfi", "-i", "sine=300:r=48000", "-t", "12", "-pix_fmt", "yuv420p", "-g", "20", *x[1], f"{F}/{x[0]}"], check=True)
with ThreadPoolExecutor(4) as p: list(p.map(film, FILES.items()))

# Plex has the same ones in another place, as numbers.
CODE = {"mpeg4": "mpeg4", "libx264": "h264", "libvpx-vp9": "vp9"}; parts = {}; read = []
def media(k, n):
    how = FILES[n]; parts[str(k)] = f"{F}/{n}"
    return [{"id": k, "duration": 12000, "videoCodec": CODE[how[1]], "audioCodec": how[-1].replace("lib", ""), "Part": [{"key": f"/library/parts/{k}/17/file.{n.rsplit('.')[-1]}", "file": f"/data/{n}", "size": os.path.getsize(f"{F}/{n}")}]}]
films = [{"ratingKey": str(k), "title": n.split(".")[0], "year": 1990 + k, "Media": media(k, n)} for k, n in enumerate(["Old.mp4", "New.mkv", "Web.webm"], 1)]
episodes = [{"ratingKey": str(10 + k), "grandparentRatingKey": "9", "grandparentTitle": "Show", "parentIndex": 1, "index": k, "title": f"Part {k}", "Media": media(10 + k, n)} for k, n in enumerate(list(FILES)[3:], 1)]
class Plex(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def say(self, code, d, **more):
        d = d if isinstance(d, bytes) else json.dumps(d).encode(); self.send_response(code); self.send_header("Content-Length", str(len(d)))
        for k, v in more.items(): self.send_header(k.replace("_", "-"), v)
        self.end_headers()
        try: self.wfile.write(d)
        except OSError: pass
    def do_GET(self):
        u = urllib.parse.urlsplit(self.path); p = u.path; q = dict(urllib.parse.parse_qsl(u.query)); box = found = None
        if p == "/identity": box = {"machineIdentifier": "AAAA1111bbbb"}
        elif self.headers.get("X-Plex-Token") != TOKEN: return self.say(401, b"")
        elif m := re.fullmatch(r"/library/parts/(\d+)/17/file\.\w+", p):
            read.append(m[1]); d = open(parts[m[1]], "rb").read(); r = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
            if not r: return self.say(200, d)
            a, b = int(r[1]), min(int(r[2] or len(d) - 1), len(d) - 1)
            return self.say(416, b"") if a >= len(d) else self.say(206, d[a:b + 1], Content_Range=f"bytes {a}-{b}/{len(d)}")
        elif p == "/library/sections": box = {"Directory": [{"key": "1", "type": "movie", "title": "Films"}, {"key": "2", "type": "show", "title": "TV"}]}
        elif p == "/library/sections/1/all": found = films
        elif p == "/library/sections/2/all": found = episodes if q.get("type") == "4" else [{"ratingKey": "9", "title": "Show", "year": 1999}]
        elif p.endswith("/allLeaves"): found = episodes
        elif p.startswith("/library/metadata/"): found = [f for f in films if f["ratingKey"] in p.split("/")[3].split(",")]
        else: return self.say(404, b"")
        if found is not None: a = int(q.get("X-Plex-Container-Start", 0)); box = {"totalSize": len(found), "Metadata": found[a:a + 50]}
        self.say(200, {"MediaContainer": box})
class Server(ThreadingHTTPServer):
    daemon_threads = True
    def handle_error(self, *a):
        if not isinstance(sys.exc_info()[1], ConnectionError): super().handle_error(*a)
plex = Server(("127.0.0.1", 0), Plex); threading.Thread(target=plex.serve_forever, daemon=True).start()

s = None; one = {"path": F, "name": "Test", "number": 901}
def begin():
    s = Heparin(D, playlist="", streams=1, stay_awake=False, recordings=D + "/rec", guide_channel=False, folders=[one])
    try: s.ready(); return s
    except BaseException: s.p.kill(); raise
def post(path, what):
    try: return urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{s.port}{path}", json.dumps(what).encode(), {"Content-Type": "application/json"}), timeout=30).status, ""
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
got = lambda: json.loads(s.get("/api/settings")[1])
def settings(**new): g = got(); return post("/api/settings", {"mark": g["mark"], "settings": {**g["settings"], **new}})
def of(k): return next((x for x in s.status()["refresh"].get("folders") or [] if x["id"] == got()["own"][k]), {})
def plan(k):
    p = json.load(open(f"{D}/tv-data/{got()['own'][k]}.json")); return p, sorted({a["file"].split("/")[-1] for a in p["airings"] if a["to"] > time.time() and a["kind"] == ""})
def shows(k, names):
    """Until the channel has these, and nothing else."""
    ok = wait(lambda: not s.status()["refreshing"] and of(k).get("left") == 0 and of(k)["films"] == len(names) and plan(k)[1] == sorted(names), 40)
    return ok, {x: of(k).get(x) for x in ("films", "all", "left", "apart", "outs", "why")}, plan(k)[1]
names = lambda *part: [n.split("/")[-1] for n in FILES if any(p in n for p in part)]
try:
    s = begin(); r = shows(0, names("")); check(r[0] and r[1]["apart"] == 0, "without any kinds all files are on", r[1])
    known = {f["path"]: (f["video"], f["sound"]) for f in plan(0)[0]["files"]}
    check(known["Old.mp4"] == ("MPEG-4", "AC-3") and known["Web.webm"] == ("VP9", "Opus") and known["Show/Show.S01E03.Three.mp4"] == ("H.264", "AAC"), "it's known what they are", known)
    settings(folders=[{**one, "kinds": ["MPEG-4"]}]); r = shows(0, names("Old", "Two")); check(r[0] and r[1]["apart"] == 4 and r[1]["all"] == 2, "only files in MPEG-4", r[1:])
    settings(folders=[{**one, "kinds": ["MPEG-4", "VP9", "MKV"]}]); r = shows(0, names("Two")); check(r[0], "one of the videos, and that in an MKV", r[1:])
    settings(folders=[{**one, "kinds": ["Opus"]}]); r = shows(0, names("Web")); check(r[0], "by sound", r[1:])
    v = Viewer(s, s.ids()["Test"], 6, D + "/v.ts"); v.join(); check(os.path.getsize(D + "/v.ts") > 20000, "and it can be watched", os.path.getsize(D + "/v.ts"))
    settings(folders=[{**one, "kinds": ["VC-1"]}]); ok = wait(lambda: not s.status()["refreshing"] and of(0).get("films") == 0, 30); check(ok and "of the kinds" in of(0)["why"] and of(0)["apart"] == 6, "with none it says so", of(0).get("why"))
    code, why = settings(folders=[{**one, "kinds": ["AVI"]}]); check(code == 400 and "AVI" in why, "a kind that isn't known is refused", why)

    # A plan from before says nothing about kinds, and a damaged file can't.
    settings(folders=[one]); shows(0, names("")); path = f"{D}/tv-data/{got()['own'][0]}.json"; s.p.terminate(); s.p.wait(20)
    p = json.load(open(path)); [f.pop(k) for f in p["files"] for k in ("video", "sound", "apart")]; p["way"].pop("kinds"); json.dump(p, open(path, "w")); open(F + "/Rubbish.mkv", "wb").write(os.urandom(5000))
    s = begin(); r = shows(0, names("")); check(r[0] and r[1]["outs"] == 1, "a plan of 0.32.0 goes on", r[1])
    settings(folders=[{**one, "kinds": ["H.264", "MKV"]}]); r = shows(0, names("New", "One")); check(r[0] and r[1]["outs"] == 1 and r[1]["apart"] == 4, "and its files are looked at again, once kinds matter", r[1:])
    before = open(path).read(); post("/api/refresh", {}); time.sleep(1); wait(lambda: not s.status()["refreshing"]); a, b = [[(x["file"], x["from"]) for x in json.loads(t)["airings"]] for t in (before, open(path).read())]
    check(all(x in a for x in b[:50] if x[1] < a[-1][1]) and len(b) > 50, "and the plan stays what it is after that")
    os.remove(F + "/Rubbish.mkv")

    # From Plex. It's all known at once there, and what isn't shown isn't even asked for.
    code, why = settings(folders=[], plex=f"http://127.0.0.1:{plex.server_port}", plex_token=TOKEN); post("/api/ideas", {})
    lib = lambda: json.loads(s.get("/api/ideas")[1]); wait(lambda: not lib()["busy"] and lib()["found"] and lib()["found"]["titles"]); lib = lib()["found"]; t = {x["name"]: x for x in lib["titles"]}
    check(lib["form"] == 3 and sorted(t["Old"]["kinds"]) == ["AC-3", "MP4", "MPEG-4"] and set(t["Show"]["kinds"]) == {"H.264", "AAC", "MKV", "MPEG-4", "AC-3", "MP4"} and t["Web"]["kinds"] == ["VP9", "Opus", "WebM"], "Plex says what titles are", {k: x["kinds"] for k, x in t.items()})
    os.makedirs(D + "/more/Alone"); shutil.copy(F + "/New.mkv", D + "/more/Alone (1970).mkv"); shutil.copy(F + "/New.mkv", D + "/more/Alone/Alone S01E01.mkv")
    n = lib["at"]; settings(library=[D + "/more"]); time.sleep(1.1); post("/api/ideas", {}); more = lambda: json.loads(s.get("/api/ideas")[1]); wait(lambda: not more()["busy"] and more()["found"]["at"] > n)
    x = {(x["name"], x["show"]): x["kinds"] for x in more()["found"]["titles"]}; check(x.get(("Alone", False)) == ["MKV"] and x.get(("Alone", True)) == [], "of what's only in folders, a film's ending is known", x); settings(library=[])
    paths = [x["paths"][0] for x in t.values()]; read.clear()
    settings(folders=[{"path": paths[0], "more": paths[1:], "name": "Test", "number": 901, "kinds": ["MPEG-4"]}])
    ok = wait(lambda: not s.status()["refreshing"] and of(0).get("films") == 2 and of(0)["left"] == 0, 40); p, on = plan(0)
    check(ok and of(0)["apart"] == 4 and len(on) == 2 and set(read) == {"1", "12"}, "a channel of them reads only those of its kind", (on, sorted(set(read)), of(0).get("apart")))
    settings(folders=[{**got()["settings"]["folders"][0], "kinds": ["H.264"]}]); ok = wait(lambda: not s.status()["refreshing"] and of(0).get("films") == 3 and of(0)["left"] == 0, 40)
    check(ok and len(plan(0)[1]) == 3 and "3" not in read, "and others once that's changed", plan(0)[1])
    if "stay" in sys.argv: print("http://127.0.0.1:%d/mine" % s.port, flush=True); time.sleep(3600)
finally:
    if s: s.p.terminate(); s.p.wait(20)
    plex.shutdown(); shutil.rmtree(D, ignore_errors=True)
print("PASS" if not bad else f"FAIL: {bad}"); sys.exit(bool(bad))
