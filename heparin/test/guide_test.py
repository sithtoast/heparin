"""Tests the guide channel: how it starts, looks and sounds, that it takes none of the provider's streams, and that it goes on. It needs FFmpeg."""
import datetime, gzip, json, os, re, shutil, signal, subprocess, sys, tempfile, threading, time, urllib.request, xml.dom.minidom
from provider import Heparin, Provider, Viewer
bad = []
def check(ok, what, says=""):
    print(("ok   " if ok else "BAD  ") + what + (f": {says}" if says != "" else ""), flush=True)
    if not ok: bad.append(what)
class Now(Provider):
    """Its guide says what's on now."""
    def guide(self):
        now = datetime.datetime.now(datetime.timezone.utc).replace(minute=0, second=0, microsecond=0); f = lambda t: t.strftime("%Y%m%d%H%M%S +0000"); b = ["<tv>"]
        for n in range(1, 4):
            b.append(f'<channel id="ch{n}.tv"><display-name>Channel {n}, HD</display-name></channel>')
            for k in range(-3, 40): b.append(f'<programme start="{f(now + datetime.timedelta(minutes=40 * k))}" stop="{f(now + datetime.timedelta(minutes=40 * k + 40))}" channel="ch{n}.tv"><title>Show {k} &amp; café</title><desc>About it.</desc></programme>')
        return gzip.compress("\n".join(b + ["</tv>\n"]).encode())
D = tempfile.mkdtemp(prefix="heparin-guide-"); M = D + "/music/album"; os.makedirs(M)
def song(name, rate, channels, bits): subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"sine=441:r={rate}", "-t", "4", "-ac", str(channels), "-b:a", bits, "-metadata", "title=" + "x" * 300, f"{M}/{name}.mp3"], check=True)
p = Now(3, D, limit=1); [song(*x) for x in (("a", 44100, 2, "192k"), ("b", 22050, 1, "64k"))]; open(M + "/broken.MP3", "wb").write(b"\xff" * 5000)
s = Heparin(D, playlist=p.url("/get.php"), streams=1, guide_channel=True, guide_music=D + "/music", stay_awake=False, recordings=D + "/rec")
def post(path, what):
    r = urllib.request.Request(f"http://127.0.0.1:{s.port}{path}", json.dumps(what).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=20) as u: return u.status, u.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
def settings(**new):
    g = json.loads(s.get("/api/settings")[1]); return post("/api/settings", {"mark": g["mark"], "settings": {**g["settings"], **new}})
def wait(what, seconds=15):
    end = time.time() + seconds
    while time.time() < end:
        if what(): return True
        time.sleep(0.2)
    return False
def run(*a): return subprocess.run(a, capture_output=True)
def casts(): return [i for i, l in s.children() if l.endswith(" _guide")]
def gaps(v): t = [a for a, _ in v.arrivals]; return max(b - a for a, b in zip(t, t[1:]))
W, H, F = 1280, 720, 1280 * 720
def look(file):
    """The brightness of each picture, as bytes."""
    d = run("ffmpeg", "-v", "error", "-i", file, "-pix_fmt", "gray", "-f", "rawvideo", "-").stdout; return [d[i * F:(i + 1) * F] for i in range(len(d) // F)]
def apart(a, b): return sum(abs(x - y) for x, y in zip(a[::97], b[::97])) / (len(a) / 97)
try:
    s.ready(); ids = s.ids(); G = ids.get("Guide", ""); ID = G[9:-3]
    check(G and list(ids)[0] == "Guide" and b'tvg-chno="0"' in s.get("/playlist.m3u")[1], "it's in the playlist, before the others", G)
    x = xml.dom.minidom.parseString(s.get("/guide.xml")[1]); own = [e for e in x.getElementsByTagName("programme") if e.getAttribute("channel") == "heparin.guide"]
    check(len(own) >= 24 and any(e.getAttribute("id") == "heparin.guide" for e in x.getElementsByTagName("channel")) and json.loads(s.get(f"/api/shows/{ID}")[1])[0][2] == "What's On", "other players' guides have it, too", len(own))
    v = Viewer(s, G, 24, D + "/g.ts"); o = Viewer(s, ids["Channel 1, HD"], 12); now = int(time.time()); kept = post("/api/record", {"channel": ID, "title": "Taped", "from": now, "to": now + 8, "exact": True}); time.sleep(9)
    check(len(casts()) == 1, "one program makes it")
    web = Viewer(s, f"/watch/{ID}.mp4", 6, D + "/g.mp4"); live = s.get(f"/live/{ID}/index.m3u8")
    check(live[0] == 200 and b"#EXTINF" in live[1] and len(casts()) == 1, "phones get it, from the same program", live[0])
    web.join(); r = run("ffprobe", "-v", "error", "-show_entries", "stream=codec_name", "-of", "csv=p=0", D + "/g.mp4").stdout.decode().split(); check(web.code == 200 and sorted(set(r)) == ["aac", "h264"], "and browsers", r)
    os.kill(casts()[0], signal.SIGKILL); killed = time.time(); v.join(); o.join()
    check(v.code == 200 and v.first - v.asked < 3, "it starts quickly", f"{v.first - v.asked:.1f} s")
    check(o.code == 200 and o.total > 300000 and p.refused == 0, "it takes none of the provider's streams", (o.code, o.total, p.refused))
    check(gaps(v) < 1.5 and not v.ended and wait(lambda: len(casts()) == 1, 3), "it goes on when the program that makes it ends", f"longest silence {gaps(v):.1f} s")
    whole = run("ffmpeg", "-v", "error", "-y", "-i", D + "/g.ts", "-t", "8", "-c", "copy", D + "/a.ts"); f = look(D + "/a.ts")
    check(not run("ffmpeg", "-v", "error", "-i", D + "/a.ts", "-f", "null", "-").stderr and 230 <= len(f) <= 245, "30 whole pictures a second", len(f))
    bar = 328 * W; part = lambda f, x, y, w, h: b''.join(f[r * W + x:r * W + x + w] for r in range(y, y + h))  # Where the channels begin; and a piece of a picture.
    changes = [i for i in range(1, len(f)) if apart(part(f[i], 20, 100, 300, 64), part(f[i - 1], 20, 100, 300, 64)) > 0.7]; steps = {b - a for a, b in zip(changes, changes[1:])}
    check(6 <= len(changes) <= 9 and steps <= {29, 30, 31}, "the clock goes on each second", sorted(steps))
    turns = [apart(part(f[i], 330, 84, 160, 180), part(f[i - 1], 330, 84, 160, 180)) for i in range(1, 90)]; check(min(turns) > 1, "the drop spins in every picture", f"{min(turns):.1f} to {max(turns):.1f} apart")
    # With few channels it goes up by one line of the big picture for each picture shown.
    # Each half hour all rows are drawn anew, so it's measured at two times, and the better one counts.
    still, moved = min(((apart(f[i][bar + 60 * W:], f[i + 60][bar + 60 * W:]), apart(f[i][bar + 60 * W:], f[i + 60][bar:F - 60 * W])) for i in (30, 120)), key=lambda x: x[1])
    check(moved < 2 < still, "the channels go up evenly", f"{moved:.1f} apart where they should be, {still:.1f} if they stood still")
    a = run("ffmpeg", "-v", "error", "-i", D + "/a.ts", "-ac", "1", "-ar", "48000", "-f", "s16le", "-").stdout; import array; a = array.array("h", a); n = 48000
    loud = [i for i in range(0, len(a) - n // 4, n // 4) if max(a[i:i + n // 4]) > 500 and min(max(a[k:k + 480]) for k in range(i, i + n // 4, 480)) > 500]
    pitch = [sum(1 for k in range(i + 1, i + n // 4) if a[k - 1] < 0 <= a[k]) * 4 for i in loud]
    check(len(loud) >= 8 and all(abs(q - 441) <= 5 for q in pitch), "music plays at the right pitch, from files of two kinds", pitch[:12])
    check(abs(len(a) / n - len(f) / 30) < 0.15, "sound and picture are of the same length", f"{len(a) / n:.2f} s, {len(f) / 30:.2f} s")
    tapes = [os.path.join(d, x) for d, _, fs in os.walk(D + "/rec") for x in fs if x.endswith(".ts")]; n = len(look(tapes[0])) if tapes else 0
    check(kept[0] == 200 and len(tapes) == 1 and n > 180, "it can be recorded, besides a channel of the provider's", f"{n / 30:.1f} s")
    # Settings and changes.
    check(settings(guide_music="songs")[0] == 400 and settings(guide_music=D + "/nowhere")[0] == 400, "a folder that isn't there is refused")
    check(post("/api/edit", {"ids": [ID], "name": "What's on"})[0] == 200 and post("/api/move", {"id": ID, "number": "99"})[0] == 200 and list(s.ids())[-1] == "What's on", "its name and number can be changed", list(s.ids()))
    check(settings(guide_channel=False)[0] == 200 and "What's on" not in s.ids() and wait(lambda: b"heparin.guide" not in s.get("/guide.xml")[1]), "it can be turned off")
    check(settings(guide_channel=True, guide_music="")[0] == 200 and "What's on" in s.ids() and wait(lambda: b"heparin.guide" in s.get("/guide.xml")[1]), "and on again, as it was")
    # Each look, while someone watches. The channel reads the setting every 5 seconds, so a look that's gone sooner may not show.
    v = Viewer(s, G, 32, D + "/l.ts"); time.sleep(3)
    for k in ("hotdog", "satellite", "web", "recorder"): check(settings(guide_look=k)[0] == 200, "the look " + k); time.sleep(5.5)
    v.join(); f = look(D + "/l.ts"); mean = lambda x: sum(x[::97]) / (len(x) / 97); bars = [mean(part(x, 0, 6, W, 20)) for x in f[::30]]; kinds = [bars[0]]
    for b in bars:
        if abs(b - kinds[-1]) > 2.5: kinds.append(b)
    check(len(casts()) == 1 and len(kinds) >= 4 and min(gaps(v), 9) < 1.5, "it changes while someone watches, without a break", [round(k) for k in kinds])
    if os.environ.get("LOOKS"): [run("ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", D + "/l.ts", "-frames:v", "1", os.environ["LOOKS"] + f"/g{t}.png") for t in range(1, 26, 3)]
    settings(guide_look="amiga"); s.get(f"/live/{ID}/leave")  # A phone that only goes away may be asleep, and is waited for.
    check(wait(lambda: not casts() and not s.status()["running"], 45), "nothing goes on once nobody watches", s.status()["running"])
    v = Viewer(s, G, 3, D + "/q.ts"); v.join(); q = run("ffmpeg", "-i", D + "/q.ts", "-af", "volumedetect", "-vn", "-f", "null", "-").stderr.decode()
    check(v.code == 200 and re.search(r"max_volume: -(9\d|\d{3})", q), "without a folder it's silent", (re.findall(r"max_volume: \S+", q) or [q[-200:]])[0])
finally: s.p.terminate(); s.p.wait(); shutil.rmtree(D, ignore_errors=True)
print("PASS" if not bad else f"FAIL: {bad}"); sys.exit(bool(bad))
