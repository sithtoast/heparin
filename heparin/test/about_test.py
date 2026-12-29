"""Tests what's told about shows: by a provider's guide, by `.nfo` files, and by a made-up Plex server. All of it has to get to the
pages, to the guide for other players, and to who may see its pictures. It needs FFmpeg. With `stay` it goes on, to look at the pages
and the app; HOME_TOO=1 lets other devices at home in."""
import datetime, json, os, re, shutil, signal, subprocess, sys, tempfile, threading, time, urllib.parse, urllib.request
import xml.etree.ElementTree as X
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from provider import Heparin, at_home
bad = []; TOKEN = "tok-En_9"; STAY = "stay" in sys.argv; LONG = 240 if STAY else 60
def check(ok, what, says=""):
    print(("ok   " if ok else "BAD  ") + what + (f": {says}" if says != "" and not ok else ""), flush=True)
    if not ok: bad.append(what)
def wait(what, seconds=30):
    end = time.time() + seconds
    while time.time() < end:
        if what(): return True
        time.sleep(0.2)
    return False
D = os.path.realpath(tempfile.mkdtemp(prefix="heparin-about-")); L = D + "/TV"
def ff(*a): subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True)
def put(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f: f.write(data)
ff("-f", "lavfi", "-i", "testsrc2=s=640x360:r=25", "-f", "lavfi", "-i", "sine=300,volume=0.05", "-t", str(LONG), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast", "-g", "50", "-c:a", "aac", D + "/one.mkv"); FILM = open(D + "/one.mkv", "rb").read()
ff("-f", "lavfi", "-i", "gradients=s=240x360:c0=0x204080:c1=0xe08040:n=2:d=1", "-frames:v", "1", D + "/face.jpg"); FACE = open(D + "/face.jpg", "rb").read()
SAID = "Doug writes a song for Patti & plays it on the roof, where nobody but Porkchop can hear it. " * 2
thumb = lambda k: f"/library/metadata/{k}/thumb/17"
show = {"ratingKey": "100", "title": "Doug", "year": 1991, "studio": "Nick", "thumb": thumb(100), "summary": "A boy and his diary.", "Genre": [{"tag": "Animation"}, {"tag": "Kids"}]}
part = lambda k: [{"id": k, "Part": [{"id": k, "key": f"/library/parts/{k}/17/file.mkv", "file": f"/data/{k}/a.mkv", "size": len(FILM)}]}]
eps = [{"ratingKey": str(1000 + e), "grandparentRatingKey": "100", "grandparentTitle": "Doug", "grandparentThumb": thumb(100), "thumb": thumb(1000 + e), "parentIndex": 2, "index": e, "title": t, "summary": a, "originallyAvailableAt": f"1992-09-1{e}", "contentRating": "TV-Y7", "Media": part(1000 + e)} for e, t, a in [(1, "Doug's Song", SAID), (2, "Doug's Nothing", "")]]
film = {"ratingKey": "200", "title": "Dune", "year": 1984, "summary": "Spice.", "thumb": thumb(200), "contentRating": "PG-13", "originallyAvailableAt": "1984-12-14", "Genre": [{"tag": "Sci-Fi"}], "Media": part(200)}
now = datetime.datetime.now(datetime.timezone.utc).replace(second=0, microsecond=0); f = lambda m: (now + datetime.timedelta(minutes=m)).strftime("%Y%m%d%H%M%S +0000")
GUIDE = f"""<?xml version="1.0"?><tv><channel id="a.tv"><display-name>Harbour</display-name></channel><channel id="b.tv"><display-name>Plain</display-name></channel>
<programme channel="a.tv" start="{f(-10)}" stop="{f(20)}"><title lang="en">Tom &amp; Boats</title><sub-title>The Long Ferry</sub-title><desc><![CDATA[Six teams & one <bell>.]]></desc><date>19940922</date><category>Comedy</category><category>Drama</category><icon src="https://pictures.example/a.jpg?x=1&amp;y=2"/><episode-num system="xmltv_ns">1.4.</episode-num><star-rating><value>7/10</value></star-rating><rating system="VCHIP"><value>TV-PG</value></rating></programme>
<programme channel="a.tv" start="{f(20)}" stop="{f(60)}"><title>News</title></programme><programme channel="b.tv" start="{f(-10)}" stop="{f(60)}"><title>Only a title</title></programme></tv>"""
class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def say(self, code, data=b"", **more):
        if not isinstance(data, bytes): data = json.dumps({"MediaContainer": data}).encode()
        self.send_response(code); self.send_header("Content-Length", str(len(data)))
        for k, v in more.items(): self.send_header(k.replace("_", "-"), v)
        self.end_headers()
        try: self.wfile.write(data)
        except OSError: pass
    def do_GET(self):
        u = urllib.parse.urlsplit(self.path); p = u.path; q = dict(urllib.parse.parse_qsl(u.query))
        if p == "/list": return self.say(200, f'#EXTM3U url-tvg="{P}/guide"\n#EXTINF:-1 tvg-id="a.tv",Harbour\n{P}/live/a.ts\n#EXTINF:-1 tvg-id="b.tv",Plain\n{P}/live/b.ts\n'.encode())
        if p == "/guide": return self.say(200, GUIDE.encode())
        if p.startswith("/live/"):
            self.send_response(200); self.send_header("Connection", "close"); self.end_headers()
            t = subprocess.Popen(["ffmpeg", "-v", "error", "-re", "-stream_loop", "-1", "-i", D + "/one.mkv", "-c", "copy", "-f", "mpegts", "-flush_packets", "1", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            try:
                while d := t.stdout.read1(65536): self.wfile.write(d)
            except OSError: pass
            finally: t.kill(); t.wait(); self.close_connection = True
            return
        if self.headers.get("X-Plex-Token") != TOKEN: return self.say(401)
        if p == "/identity": return self.say(200, {"machineIdentifier": "0123456789ab"})
        if p == "/photo/:/transcode": return self.say(200, FACE)
        if p.startswith("/library/parts/"):
            a, b = self.headers.get("Range", "bytes=0-")[6:].split("-"); a = int(a); b = min(int(b or len(FILM)), len(FILM) - 1)
            return self.say(206, FILM[a:b + 1], Content_Range=f"bytes {a}-{b}/{len(FILM)}")
        if p == "/library/sections": return self.say(200, {"Directory": [{"key": "1", "type": "movie", "title": "Films"}, {"key": "2", "type": "show", "title": "TV"}]})
        found = [film] if p in ("/library/sections/1/all", "/library/metadata/200") else eps if p.endswith("/allLeaves") or q.get("type") == "4" else [show] if p == "/library/sections/2/all" else None
        if found is None: return self.say(404)
        a = int(q.get("X-Plex-Container-Start", 0)); self.say(200, {"totalSize": len(found), "Metadata": found[a:a + 50]})
class Quiet(ThreadingHTTPServer):
    daemon_threads = True
    def handle_error(self, *a): pass
web = Quiet(("127.0.0.1", 0), H); threading.Thread(target=web.serve_forever, daemon=True).start(); P = f"http://127.0.0.1:{web.server_port}"
def post(path, what):
    with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{s.port}{path}", json.dumps(what).encode(), {"Content-Type": "application/json"}), timeout=20) as u: return u.status
s = None; signal.signal(signal.SIGTERM, lambda *_: sys.exit())
try:
    for e, t in ((1, "Pilot"), (2, "Two")): put(f"{L}/Taxi/Season 1/Taxi S01E0{e} {t}.mkv", FILM)
    put(f"{L}/Taxi/tvshow.nfo", b"<tvshow><title>Taxi</title><genre>Comedy</genre></tvshow>")
    put(f"{L}/Taxi/Season 1/Taxi S01E01 Pilot.nfo", b"<episodedetails><title>Pilot</title><plot>Alex &amp; the cab.</plot><aired>1978-09-12</aired><mpaa>TV-PG</mpaa></episodedetails>")
    plex = "plex:/01234567/show/100/Doug (1991)"; way = {"shuffle": False, "number": 0}
    s = Heparin(D, playlist=P + "/list", plex=P, plex_token=TOKEN, library=[L], stay_awake=False, network=STAY and "HOME_TOO" in os.environ or not STAY,
        folders=[{**way, "path": L, "name": "Cabs"}, {**way, "path": plex, "more": ["plex:/01234567/film/200/Dune (1984).mkv"], "name": "Toons"}]); s.ready()
    check(wait(lambda: [x["films"] for x in s.status()["refresh"]["folders"]] == [2, 3] and not s.status()["refreshing"]), "the channels are there", s.status()["refresh"])
    post("/api/ideas", {}); check(wait(lambda: (i := json.loads(s.get("/api/ideas")[1]))["found"] and not i["busy"]), "and what Plex knows"); post("/api/refresh", {}); time.sleep(1); wait(lambda: not s.status()["refreshing"]); time.sleep(0.5)
    ch = {c["name"]: c for c in json.loads(s.get("/api/channels")[1])["channels"]}; shows = lambda n: json.loads(s.get("/api/shows/" + ch[n]["id"])[1])
    a, b, taxi, doug = (shows(n) for n in ("Harbour", "Plain", "Cabs", "Toons"))
    check(a[0][2:] == ["Tom & Boats", "The Long Ferry", "Six teams & one <bell>.", "S02E05", False, "1994-09-22", "TV-PG", "https://pictures.example/a.jpg?x=1&y=2", "Comedy, Drama"], "all that a provider's guide tells", a[0])
    check(a[1][2:] == ["News", "", "", "", False] and b[0][2] == "Only a title", "and one that only has titles", (a[1], b))
    one, two = (next(x for x in taxi if x[5] == e) for e in ("S01E01", "S01E02"))
    check(one[2:6] == ["Taxi", "Pilot", "Alex & the cab.", "S01E01"] and one[7:9] == ["1978-09-12", "TV-PG"] and one[10] == "Comedy", "an .nfo file, and the show it's of", one)
    check(two[2:6] == ["Taxi", "Two", "", "S01E02"], "an episode that nothing tells about", two)
    song, none, dune = (next(x for x in doug if x[2] + x[5] == e) for e in ("DougS02E01", "DougS02E02", "Dune (1984)"))
    check(song[3:6] == ["Doug's Song", SAID.strip(), "S02E01"] and song[7:] == ["1992-09-11", "TV-Y7", "/art/01234567/100/17.jpg", "Animation, Children"], "an episode on Plex, with the picture of its show", song)
    check(none[4] == "A boy and his diary." and dune[4] == "Spice." and dune[7:] == ["1984-12-14", "PG-13", "/art/01234567/200/17.jpg", "Science fiction"], "the show's own story when the episode has none, and a film", (none, dune))
    soon = json.loads(s.get("/api/soon")[1]); check(soon[ch["Harbour"]["guide"]][0][2:] == ["Tom & Boats", "S02E05 The Long Ferry"] and soon[ch["Plain"]["guide"]][0][2:] == ["Only a title"] and any(x[2:] == ["Doug", "S02E01 Doug's Song"] for x in soon[ch["Toons"]["guide"]]), "lists say which episode it is", soon)

    x = X.fromstring(s.get("/guide.xml")[1]); p = next(e for e in x.iter("programme") if e.get("channel") == ch["Toons"]["guide"] and e.findtext("sub-title") == "Doug's Song")
    check([e.tag for e in p] == ["title", "sub-title", "desc", "date", "category", "category", "episode-num", "episode-num", "rating"] and p.findtext("desc") == SAID.strip() and p.findtext("date") == "19920911" and {e.get("system"): e.text for e in p.iter("episode-num")} == {"onscreen": "S02E01", "xmltv_ns": "1.0."} and p.findtext("rating/value") == "TV-Y7", "other players get it in the guide", X.tostring(p))
    p = next(e for e in x.iter("programme") if e.get("channel") == "a.tv"); check(p.find("icon") is not None and p.findtext("desc") == "Six teams & one <bell>.", "and the provider's as it was")
    before = json.load(open(f"{D}/tv-data/{ch['Toons']['id']}.json"))["airings"]; eps[0]["summary"] = "Another story."; post("/api/refresh", {}); time.sleep(1); wait(lambda: not s.status()["refreshing"]); time.sleep(0.5)
    after = json.load(open(f"{D}/tv-data/{ch['Toons']['id']}.json"))["airings"]; n = {x["from"]: x["file"] for x in after}
    check(any(x[4] == "Another story." for x in shows("Toons")) and all(n.get(x["from"], x["file"]) == x["file"] for x in before if x["to"] > time.time()), "a new story changes nothing about what's on when")

    check(s.get("/art/01234567/100/17.jpg")[1] == FACE, "its picture")
    if not STAY:
        here = at_home(s.port)
        if here: check(s.get("/art/01234567/100/17.jpg", here)[1] == FACE and s.get("/art/01234567/999/17.jpg", here)[0] == 404, "others at home get the pictures of what's on, and no more")
    chosen = lambda: json.loads(s.get("/api/look")[1])["look"]; font = s.get("/letters.ttf")[1]
    check(chosen() == "amiga" and font[:4] == b"\0\1\0\0" and font == open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web", "letters.ttf"), "rb").read(), "how it looks over the picture, and the letters for it", (chosen(), font[:4]))
    if not STAY:
        g = json.loads(s.get("/api/settings")[1]); post("/api/settings", {"mark": g["mark"], "settings": {**g["settings"], "look": "satellite"}})
        check(wait(lambda: chosen() == "satellite", 10) and json.load(open(f"{D}/tv.json"))["look"] == "satellite", "another look", chosen())
        g = json.loads(s.get("/api/settings")[1])
        g = json.loads(s.get("/api/settings")[1]); post("/api/settings", {"mark": g["mark"], "settings": {**g["settings"], "look": "hotdog"}})
        check(wait(lambda: chosen() == "hotdog", 10), "Hot Dog Stand", chosen())
        g = json.loads(s.get("/api/settings")[1])
        for bad_one in ({"look": "pink"}, {"guide_look": "clean"}, {"theme": "pink"}):
            try: post("/api/settings", {"mark": g["mark"], "settings": {**g["settings"], **bad_one}}); no = False
            except urllib.error.HTTPError as e: no = e.code == 400
            check(no and chosen() == "hotdog", "one that there isn't")
        for new in ("web", "recorder"):
            g = json.loads(s.get("/api/settings")[1]); post("/api/settings", {"mark": g["mark"], "settings": {**g["settings"], "look": new}})
            check(wait(lambda: chosen() == new, 10), "the look " + new, chosen())
        dressed = lambda: [re.search(r'<html lang="en" data-theme="([a-z]+)">', s.get(p)[1].decode())[1] for p in ("/", "/guide", "/recordings", "/channels", "/mine", "/category", "/settings", "/log")]
        check(set(dressed()) == {"amiga"}, "the pages are an Amiga at first", dressed())
        for new in ("hotdog", "clean"):
            g = json.loads(s.get("/api/settings")[1]); post("/api/settings", {"mark": g["mark"], "settings": {**g["settings"], "theme": new}})
            check(wait(lambda: set(dressed()) == {new}, 10) and chosen() == "recorder", "all pages have the theme " + new, dressed())
    check(TOKEN.encode() not in b"".join(s.get(u)[1] for u in ("/status", "/api/soon", "/guide.xml", "/api/shows/" + ch["Toons"]["id"], "/api/log")), "the token is in none of it")
    if STAY: print(f"http://127.0.0.1:{s.port}/#{ch['Toons']['id']}", {k: v["id"] for k, v in ch.items()}, flush=True); time.sleep(3600)
finally:
    if s: s.p.terminate(); s.p.wait(10)
    shutil.rmtree(D, ignore_errors=True)
print("PASS" if not bad else f"FAIL: {bad}"); sys.exit(bool(bad))
