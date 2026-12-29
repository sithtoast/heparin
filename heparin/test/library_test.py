"""Tests the ideas for channels, from folders, `.nfo` files and a made-up Plex server, and channels made of them: shows that take
turns, single films, and two channels that begin with the same show. It needs FFmpeg. With `stay` it goes on, to look at the pages."""
import re
from concurrent.futures import ThreadPoolExecutor
import json, os, shutil, subprocess, sys, tempfile, threading, time, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from provider import Heparin, Viewer, look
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
D = os.path.realpath(tempfile.mkdtemp(prefix="heparin-library-")); L = D + "/Media"
SHOWS = {"Cheers": (1982, "NBC", ["Comedy", "Drama", "Romance"], 4), "Taxi": (1978, "ABC", ["Comedy", "Drama"], 3), "Night Court": (1984, "NBC", ["Comedy", "Crime", "Drama"], 3), "Miami Vice": (1984, "NBC", ["Action", "Crime", "Drama"], 2), "Alien Farm": (1993, "Fox", ["Sci-Fi", "Comedy"], 2)}
FILMS = {"Dune": (1984, ["Science Fiction", "Adventure"]), "Tron": (1982, ["Science Fiction", "Action"]), "Brazil": (1985, ["Sci-Fi", "Comedy"]), "Clue": (1985, ["Comedy", "Mystery"]), "Big": (1988, ["Comedy"]), "Heat": (1995, ["Crime", "Action"])}
def put(path, data=b""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f: f.write(data)
def one_film(seconds):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=320x180:r=10", "-f", "lavfi", "-i", "sine=300", "-t", str(seconds), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast", "-g", "20", "-c:a", "aac", D + "/one.mkv"], check=True)
    return open(D + "/one.mkv", "rb").read()

# As Plex sees them, in a container of its own, except for one that's nowhere here and one that's at the same place.
items = {"1": [], "2": []}; episodes = []; asked = []; pictures = []; genres = True; JPEG = b"\xff\xd8\xff\xe0" + bytes(400)
for i, (n, (y, net, g, eps)) in enumerate(SHOWS.items()):
    items["2"].append({"ratingKey": str(100 + i), "title": n, "year": y, "studio": net, "thumb": f"/library/metadata/{100 + i}/thumb/17", "summary": f"{n} is " + "a very long story " * 40, "all": g, "Collection": [{"tag": "Bar shows"}] if n in ("Cheers", "Night Court") else []})
    episodes += [{"ratingKey": str(1000 + 10 * i + e), "grandparentRatingKey": str(100 + i), "title": f"Part {e}", "Media": [{"id": 1, "Part": [{"file": f"/data/tv/{n}/Season 01/{n} S01E0{e}.mkv", "size": 5}]}]} for e in range(1, eps + 1)]
for i, (n, (y, g)) in enumerate([*FILMS.items(), ("Lost", (1990, ["Comedy"]))]):
    items["1"].append({"ratingKey": str(200 + i), "title": n, "year": y, "studio": "Orion", "all": g, "Media": [{"videoResolution": "1080", "Part": [{"file": f"/data/films/{n} ({y}).mkv"}]}]})
class Plex(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def do_GET(self):
        u = urllib.parse.urlsplit(self.path); q = dict(urllib.parse.parse_qsl(u.query)); asked.append(self.path); p = u.path.split("/")
        if self.headers.get("X-Plex-Token") == TOKEN and u.path == "/photo/:/transcode":
            pictures.append(q["url"]); m = re.fullmatch(r"/library/metadata/(\d+)/thumb/(\d+)", q["url"])
            return self.say(200, JPEG if m[1] != "101" else b"<html>not a picture</html>" * 9) if m and m[1] != "102" else self.say(404, b"")
        if self.headers.get("X-Plex-Token") != TOKEN or "json" not in self.headers.get("Accept", ""): return self.say(401, b"<html>")
        if u.path == "/identity": return self.box({"machineIdentifier": "0123456789ab"})
        if u.path == "/library/sections": return self.box({"Directory": [{"key": "1", "type": "movie", "title": "Films", "Location": [{"id": 1, "path": "/data/films"}]}, {"key": "2", "type": "show", "title": "TV"}, {"key": "3", "type": "artist", "title": "Music"}]})
        all_ = items[p[3]]; names = sorted({x for i in all_ for x in i["all"]})
        if p[4] == "genre": return self.box({"Directory": [{"key": str(50 + k), "title": n, "fastKey": f"/library/sections/{p[3]}/all?genre={50 + k}"} for k, n in enumerate(names)]}) if genres else self.say(404, b"")
        found = episodes if q.get("type") == "4" else [i for i in all_ if "genre" not in q or names[int(q["genre"]) - 50] in i["all"]]
        # Like the real one, a list has only two genres of each.
        found = [{**{k: v for k, v in i.items() if k != "all"}, "rating": 7.9, "Genre": [{"tag": g} for g in i.get("all", [])[:2]]} for i in found]
        a = int(q.get("X-Plex-Container-Start", 0)); n = min(4, int(q.get("X-Plex-Container-Size", 50)))
        self.box({"totalSize": len(found), "offset": a, "Metadata": found[a:a + n]})
    def box(self, what): self.say(200, json.dumps({"MediaContainer": {"size": 1, "allowSync": False, **what}}).encode())
    def say(self, code, data):
        self.send_response(code); self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
plex = ThreadingHTTPServer(("127.0.0.1", 0), Plex); threading.Thread(target=plex.serve_forever, daemon=True).start(); P = f"http://127.0.0.1:{plex.server_port}"

def post(path, what):
    r = urllib.request.Request(f"http://127.0.0.1:{s.port}{path}", json.dumps(what).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=20) as u: return u.status, u.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
def got(): return json.loads(s.get("/api/settings")[1])
def settings(**new): g = got(); return post("/api/settings", {"mark": g["mark"], "settings": {**g["settings"], **new}})
def calm(): time.sleep(0.6); return wait(lambda: not s.status()["refreshing"], 25)
def up():
    try: return s.status()["channels"] == 0
    except OSError: return False
def ideas():
    time.sleep(0.3); wait(lambda: not json.loads(s.get("/api/ideas")[1])["busy"], 30); f = json.loads(s.get("/api/ideas")[1])["found"]
    return f and {**f, "by": {(i["name"], i["show"]): sorted(f["titles"][k]["name"] for k in i["titles"]) for i in f["ideas"]}, "of": {t["name"]: t for t in f["titles"]}}
s = None
try:
    data = one_film(130)
    for n, (y, _, _, eps) in SHOWS.items():
        for e in range(1, eps + 1): put(f"{L}/TV/{n}/Season 1/{n} S01E0{e}.mkv", data)
    for k, (n, (y, _)) in enumerate(FILMS.items()): put(f"{L}/Films/{n} ({y}).mkv" if k % 2 else f"{L}/Films/{n} ({y})/{n.lower()}.1080p.mkv", data)
    put(f"{L}/Films/Dune (1984)/Featurettes/Making of.mkv", data)
    for k in range(3): put(f"{L}/Ads/ad{k}.mp4", data)
    put(f"{L}/TV/Taxi/tvshow.nfo", b"<tvshow><title>Taxi</title><genre>Comedy</genre><genre>Drama &amp; more</genre><studio>ABC</studio><year>1978</year></tvshow>")
    put(f"{L}/TV/Cheers/tvshow.nfo", b"<tvshow><genre>Comedy</genre></tvshow>")
    s = Heparin(D, playlist="", stay_awake=False); assert wait(up)
    check(ideas() is None, "without folders there are no ideas")
    check(settings(library=["Media"])[0] == 400 and settings(library=[D + "/no"])[0] == 400 and settings(plex=P)[0] == 400 and settings(plex="ftp://a", plex_token="x")[0] == 400 and settings(plex=P, plex_token='x"\nurl="')[0] == 400, "settings that can't work are refused")
    check(settings(library=[L + "/TV/", L + "/Films"])[0] == 200, "folders are taken"); i = ideas()
    check(sorted(i["of"]) == sorted([*SHOWS, *FILMS]) and len(i["titles"]) == 11, "all shows and films are found, without what goes with a film", sorted(i["of"]))
    check(i["by"].get(("Comedy", True)) == ["Cheers", "Taxi"] and i["by"].get(("80s", False)) == ["Big", "Brazil", "Clue", "Dune", "Tron"] and i["of"]["Taxi"]["genres"] == ["Comedy", "Drama & more"], "nfo files give genres, and names give years", list(i["by"]))
    settings(plex=P + "/", plex_token="wrong"); i = ideas()
    check(any("token" in n for n in i["notes"]) and len(i["titles"]) == 11, "a wrong token is said, and the rest goes on", i["notes"])
    check(settings(plex_token=TOKEN)[0] == 200, "the right one is taken"); i = ideas()
    check(i["by"].get(("Comedy", True)) == ["Alien Farm", "Cheers", "Night Court", "Taxi"] and i["by"].get(("Drama", True)) == ["Cheers", "Miami Vice", "Night Court", "Taxi"], "Plex gives all genres, not only the first two", i["by"].get(("Drama", True)))
    check(i["by"].get(("Science fiction", False)) == ["Brazil", "Dune", "Tron"] and i["by"].get(("NBC", True)) == ["Cheers", "Miami Vice", "Night Court"] and i["by"].get(("Bar shows", True)) == ["Cheers", "Night Court"], "genres with two names are one, and there are networks and collections")
    check(all(p.startswith(L) for t in i["titles"] for p in t["paths"]) and any("1 title that Plex has is left out" in n for n in i["notes"]) and len(i["titles"]) == 11, "all have their places on this computer", i["notes"])
    # Their pictures come by way of Heparin, once.
    t = i["of"]["Taxi"]; every = sorted(x["art"] for x in i["titles"] if x["art"]); check(i["form"] == 4 and t["art"].startswith("01234567/10") and 300 < len(t["about"]) <= 404 and t["about"].endswith("long\u2026") or t["about"].endswith("story\u2026") or t["about"].endswith("very\u2026"), "titles have a picture and say what they're about", (t["art"], t["about"][-12:]))
    def art(a):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{s.port}/art/{a}.jpg", timeout=20) as u: return u.status, u.headers["Content-Type"], u.headers["Cache-Control"], u.read()
        except urllib.error.HTTPError as e: return e.code,
    with ThreadPoolExecutor(8) as p: r = dict(zip(every, p.map(art, every)))
    good = [a for a in every if "/101/" not in a and "/102/" not in a]
    check(len(good) >= 3 and all(r[a] == (200, "image/jpeg", "private, max-age=2592000", JPEG) for a in good) and all(r[a] == (404,) for a in every if a not in good), "pictures come from Plex, and only what is one", {a: x[:3] for a, x in r.items()})
    n = len(pictures); check(art(good[0])[0] == 200 and art(next(a for a in every if a not in good))[0] == 404 and len(pictures) == n == len(every), "each is only asked for once", pictures)
    check(all(art(a) == (404,) for a in ("x", "01234567/1/x", "../../x/1/2", "01234567/1", "ffff-1/5/6")) and len(pictures) == n and not [x for x in os.listdir(D + "/tv-data/art") if not x.endswith(".jpg")], "nothing else can be had that way", pictures[n:])

    # Tags of the user's own count at once, without looking again.
    path = {n: t["paths"][0] for n, t in i["of"].items()}; n = len(asked); put(f"{D}/Cartoons/Doug/Doug S01E01.mkv", data)
    code, why = settings(tags=[{"path": path["Taxi"], "add": ["Late night"], "not": ["Drama"]}, {"path": path["Dune"], "add": ["sci-fi", "Late night"], "not": []}, {"path": D + "/Cartoons/", "add": ["Late night"], "not": []}, {"path": path["Big"], "add": [], "not": []}])
    j = json.loads(s.get("/api/ideas")[1])["found"]; by = {(x["name"], x["show"]): sorted(j["titles"][k]["name"] for k in x["titles"]) for x in j["ideas"]}
    check(code == 200 and len(got()["settings"]["tags"]) == 3 and by[("Late night", True)] == ["Cartoons", "Taxi"] and by[("Late night", False)] == ["Dune"] and "Taxi" not in by[("Drama", True)] and len(asked) == n, "the user's own tags count at once", (why, by.get(("Late night", True))))
    check(settings(tags=[{"path": D + "/none", "add": ["x"], "not": []}])[0] == 400 and settings(tags=[{"path": "x", "add": ["x"], "not": []}])[0] == 400 and len(got()["settings"]["tags"]) == 3, "a folder that isn't there can't have any")
    check(settings(tags=[])[0] == 200 and ("Late night", True) not in ideas()["by"], "and they can be taken away")
    genres = False; post("/api/ideas", {}); j = ideas(); genres = True
    check(j["at"] >= i["at"] and j["by"].get(("Comedy", True)), "without the list of genres the first ones do")
    check(TOKEN.encode() not in s.get("/api/log")[1] and TOKEN not in json.dumps(s.status()) and all(TOKEN not in a for a in asked), "the token isn't in the log, the status or an address")

    # Channels of them, two of which begin with the same show, and single films.
    def of(name, show): return [p for k in next(x for x in i["ideas"] if (x["name"], x["show"]) == (name, show))["titles"] for p in i["titles"][k]["paths"]]
    def channel(name, show, **more): p = of(name, show); return {"path": p[0], "more": p[1:], "name": name, "turns": show, "shuffle": not show, **more}
    code, why = settings(folders=[channel("Comedy", True), channel("NBC", True), channel("Science fiction", False)]); g = got()
    looked = lambda n: wait(lambda: len(x := s.status()["refresh"]["folders"]) == n and all(y["films"] and not y["left"] for y in x), 40)
    check(code == 200 and calm() and looked(3) and len(set(g["own"])) == 3 and [f["number"] for f in g["settings"]["folders"]] == [901, 902, 903], "three channels, each with an id of its own", why or g["own"])
    a, b, c = [json.load(open(f"{D}/tv-data/{x}.json")) for x in g["own"]]
    shows = [x["title"] for x in a["airings"][:9]]; first = [x["episode"] for x in a["airings"][:8]]
    check(sorted(shows[:4]) == ["Alien Farm", "Cheers", "Night Court", "Taxi"] and shows[4:8] == shows[:4] and first == ["S01E01"] * 4 + ["S01E02"] * 4, "shows take turns, each in its order", shows)
    check({x["title"] for x in b["airings"]} == {"Cheers", "Miami Vice", "Night Court"}, "the second one has its own plan")
    check(len({x["file"] for x in c["airings"][:3]}) == 3 and len(c["files"]) == 3 and s.status()["refresh"]["folders"][2]["films"] == 3, "single films make a channel", [f["path"] for f in c["files"]])
    v = Viewer(s, s.ids()["Science fiction"], 6, D + "/v.ts"); v.join(); seen = look(D + "/v.ts")
    check(os.path.getsize(D + "/v.ts") > 50000, "and it can be watched", os.path.getsize(D + "/v.ts"))
    check(settings(folders=g["settings"]["folders"][1:])[0] == 200 and got()["own"] == g["own"][1:] and calm() and looked(2), "the others stay what they are without the first")
    check(settings(folders=[*got()["settings"]["folders"], channel("NBC", True)])[0] == 400, "the same channel twice is refused")
    if "stay" in sys.argv: print("http://127.0.0.1:%d/mine" % s.port, flush=True); time.sleep(3600)
finally:
    if s: s.p.terminate(); s.p.wait(10)
    plex.shutdown(); shutil.rmtree(D, ignore_errors=True)
print("PASS" if not bad else f"FAIL: {bad}"); sys.exit(bool(bad))
