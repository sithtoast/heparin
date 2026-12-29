"""Tests several playlists at once: channels, numbers, guides (packed ones, too), streams for each provider, and outages. It needs FFmpeg."""
import gzip, http.server, json, os, shutil, sys, tempfile, threading, time, urllib.error, urllib.request, xml.etree.ElementTree as ET
from provider import SECRET, Checks, Heparin, Provider, Viewer
D = tempfile.mkdtemp(prefix="heparin-lists-"); check = Checks()
for n in "ab": os.mkdir(f"{D}/{n}")
a, b = Provider(2, D + "/a"), Provider(2, D + "/b")

# The second provider has the same names, one id that means something else with it, and a number that's taken.
def at(s): return time.strftime("%Y%m%d%H%M%S +0000", time.gmtime(time.time() + s))
def show(id, title): return f'<programme start="{at(-600)}" stop="{at(3000)}" channel="{id}"><title>{title}</title></programme>'
def guide(*all): return ('<?xml version="1.0" encoding="UTF-8"?><tv>' + "".join(f'<channel id="{i}"><display-name>{n}</display-name></channel>' for i, n, _ in all) + "".join(show(i, t) for i, _, t in all) + "</tv>").encode()
two = guide(("ch1.tv", "Boats", "Boats all day"), ("5", "Only Here", "Something else"))
def second(*names): return ("#EXTM3U\n" + "".join(f'#EXTINF:-1 tvg-id="{i}" tvg-chno="{no}" group-title="{g}",{n}\n{b.url(f"/live/user/{SECRET}/{c}.ts")}\n' for i, no, g, n, c in names)).encode()
full = second(("ch1.tv", "1", "Water", "Boats", 1), ("5", "77", "Water", "Only Here", 2), ("", "", "Group 1", "Channel 1, HD", 1), ("", "", "Group 1", "Channel 2, HD", 2))
state = {"list": full, "asked": []}
class Web(http.server.BaseHTTPRequestHandler):
    def log_message(self, *x): pass
    def do_GET(self):
        path = self.path.split("?")[0]; state["asked"].append(path); d = state["list"] if path == "/list" else gzip.compress(two)
        if d is None: self.send_error(403); return
        self.send_response(200); self.send_header("Content-Length", str(len(d)))
        # Some servers say that the file is packed, and some don't.
        if path == "/told.xml.gz": self.send_header("Content-Encoding", "gzip")
        self.end_headers(); self.wfile.write(d)
w = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Web); threading.Thread(target=w.serve_forever, daemon=True).start(); web = f"http://127.0.0.1:{w.server_port}"

s = Heparin(D, playlist=a.url(f"/get.php?password={SECRET}"), cushion=1)
def post(path, what):
    r = urllib.request.Request(f"http://127.0.0.1:{s.port}{path}", json.dumps(what).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=20) as u: return u.status, u.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode().strip()
def now(): return json.loads(s.get("/api/settings")[1])
def save(**new): g = now(); return post("/api/settings", {"mark": g["mark"], "settings": {**g["settings"], **new}})
def listed(): return json.loads(s.get("/api/channels?all")[1])
def wait(f, seconds=20):
    end = time.time() + seconds
    while time.time() < end:
        if f(): return True
        time.sleep(0.1)
    return False
def read(): time.sleep(0.3); return wait(lambda: not s.status()["refreshing"])
def ours(tag): return [c for c in listed()["channels"] if c.get("from", "") == tag]
def brief(cs): return [(c["id"], c["number"], c["name"], c["guide"]) for c in cs]
def titles(): x = ET.fromstring(s.get("/guide.xml")[1]); return [c.get("id") for c in x.iter("channel")], {p.get("channel"): p.findtext("title") for p in x.iter("programme")}
try:
    s.ready(); first = brief(listed()["channels"]); check("one playlist, as before", len(first) == 4 and listed()["playlists"] == [["", "First playlist"]], first)
    for what, new in {"without an address": {"name": "Boats"}, "a file that isn't there": {"name": "Boats", "playlist": "/no/such.m3u"}, "a guide that isn't there": {"name": "Boats", "playlist": web + "/list", "guides": ["/no/such.xml.gz"]}}.items():
        code, why = save(more_playlists=[new]); check(f"refused, {what}", code == 400 and "Boats" in why, why)

    more = {"name": "Boats", "playlist": web + "/list", "guides": [web + "/guide?x=1"]}
    check("a second playlist", save(more_playlists=[more])[0] == 200 and read() and brief(ours("")) == first, brief(ours("")))
    k = now()["settings"]["more_playlists"]; check("it has a tag now", k[0]["tag"] == "2" and json.load(open(s.path))["more_playlists"] == k, k)
    seconds = ours("2"); by = {c["name"]: c for c in seconds}
    check("the same names are channels of their own", len(seconds) == 4 and not {c["id"] for c in seconds} & {i for i, *_ in first}, brief(seconds))
    numbers = [c["number"] for c in listed()["channels"]]; check("no number is taken from the first", by["Only Here"]["number"] == "77" and len(set(numbers)) == 8, numbers)
    ids, shows = titles()
    check("an id that both guides have is two channels", by["Boats"]["guide"] == "ch1.tv~2" and shows["ch1.tv~2"] == "Boats all day" and shows["ch1.tv"].startswith("Show ") and len(ids) == len(set(ids)), ids)
    check("what its guide doesn't have is in the other one", by["Channel 1, HD"]["guide"] == "ch1.tv" and by["Only Here"]["guide"] == "5" and shows["5"] == "Something else")
    soon = json.loads(s.get("/api/soon")[1]); check("and it's on the pages", soon["ch1.tv~2"][0][2] == "Boats all day")
    check("no address or password for the pages and players", SECRET not in json.dumps(listed()) + s.get("/playlist.m3u")[1].decode() and web not in json.dumps(listed()))

    # Packed guides, however they come.
    open(D + "/two.xml.gz", "wb").write(gzip.compress(two)); open(D + "/parts.xml.gz", "wb").write(gzip.compress(two[:300]) + gzip.compress(two[300:])); open(D + "/plain.xml", "wb").write(two)
    for what, g in {"a server that says it's packed": web + "/told.xml.gz", "a packed file": D + "/two.xml.gz", "one in several parts": D + "/parts.xml.gz", "one that isn't packed": D + "/plain.xml"}.items():
        ok = save(more_playlists=[{**now()["settings"]["more_playlists"][0], "guides": [g]}])[0] == 200 and read()
        check(f"guide: {what}", ok and titles()[1].get("ch1.tv~2") == "Boats all day" and not s.status()["refresh"]["notes"], s.status()["refresh"]["notes"])

    # Each provider has its own limit, and changing that reads nothing again.
    n = len(state["asked"]); m = {**now()["settings"]["more_playlists"][0], "streams": 1, "name": "Boats & more"}
    check("limits for both", save(streams=1, more_playlists=[m])[0] == 200 and (time.sleep(1.5) or len(state["asked"]) == n and not s.status()["refreshing"]))
    A = [f"/channel/{i}.ts" for i, _, name, _ in first if name.startswith("Channel")]; B = [f"/channel/{by[x]['id']}.ts" for x in ("Boats", "Only Here")]
    v = [Viewer(s, A[0], 8), Viewer(s, B[0], 8)]; check("one of each at the same time", wait(lambda: all(x.first for x in v)), [x.code for x in v])
    one, other = s.get(A[1]), s.get(B[1])
    check("and no second one of either", one[0] == other[0] == 503 and b"with the first playlist" in one[1] and b"with Boats & more" in other[1], (one[1], other[1]))
    [x.join() for x in v]; check("neither provider had more than one", a.most == b.most == 1 and not any(x.ended for x in v), (a.most, b.most))

    # One provider is away.
    was = brief(ours("2")); state["list"] = None; post("/api/refresh", {}); read(); r = s.status()["refresh"]
    check("one that's away keeps its channels", r["ok"] and brief(ours("2")) == was and brief(ours("")) == first and any("Boats & more" in x and "last good one" in x for x in r["notes"]), r["notes"])
    save(more_playlists=[{**now()["settings"]["more_playlists"][0], "playlist": "http://127.0.0.1:1/x"}]); read(); r = s.status()["refresh"]
    check("also at an address that was never read", r["ok"] and [x[:3] for x in brief(ours("2"))] == [x[:3] for x in was] and any("can't connect" in x for x in r["notes"]), r["notes"])
    state["list"] = full; m = {**now()["settings"]["more_playlists"][0], "playlist": web + "/list"}
    save(more_playlists=[{**m, "groups": ["water"]}]); read(); check("its own groups", [c["name"] for c in ours("2")] == ["Boats", "Only Here"] and len(ours("")) == 4)
    save(more_playlists=[{**m, "groups": ["Nothing"]}]); read(); check("a group that isn't there is told", any("Boats & more: no channel" in x for x in s.status()["refresh"]["notes"]) and brief(ours("")) == first, s.status()["refresh"]["notes"])
    save(more_playlists=[]); read(); check("taken out again", brief(listed()["channels"]) == first)
    save(more_playlists=[m]); read(); check("and back, with the same numbers", brief(ours("2")) == was)
    check("only the second one", save(playlist="")[0] == 200 and read() and [x[:3] for x in brief(listed()["channels"])] == [x[:3] for x in was])
    left = brief(listed()["channels"]); check("with only its own guide", [x[3] for x in left] == ["ch1.tv", "", "", "5"] and titles()[1]["ch1.tv"] == "Boats all day", left)
    check("not none at all by mistake", save(more_playlists=[])[0] == 400)
    s.p.terminate(); s.p.wait(); s.begin(); s.ready(); check("it's all there after a new start", brief(listed()["channels"]) == left)
finally: s.p.terminate(); s.p.wait()
check.end(D)
