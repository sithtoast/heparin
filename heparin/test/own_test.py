"""Tests channels made of folders: which files they take, what the guide says, that films of all kinds run on without a gap and with
sound and picture together, and what happens when files or the program that plays them fail. It needs FFmpeg.

Without arguments it does both of its parts at the same time: `play` and `change`."""
import json, os, re, shutil, signal, subprocess, sys, tempfile, threading, time, urllib.request, xml.dom.minidom
from provider import Heparin, Provider, Viewer, look
if len(sys.argv) == 1:
    both = [subprocess.Popen([sys.executable, __file__, x], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for x in ("play", "change")]
    for b in both: print(b.communicate()[0], end="")
    print("PASS" if not any(b.returncode for b in both) else "FAIL"); sys.exit(any(b.returncode for b in both))
PLAY = sys.argv[1] == "play"
bad = []
def check(ok, what, says=""):
    print(("ok   " if ok else "BAD  ") + what + (f": {says}" if says != "" else ""), flush=True)
    if not ok: bad.append(what)
def run(*a): return subprocess.run(a, capture_output=True)
def wait(what, seconds=15):
    end = time.time() + seconds
    while time.time() < end:
        if what(): return True
        time.sleep(0.2)
    return False
D = tempfile.mkdtemp(prefix="heparin-own-"); F = D + "/films"; os.makedirs(F + "/Show/Season 1"); os.makedirs(F + "/Films")
# Each film is grey in its own way, and each second begins with a flash and a tone.
X264, HEVC = "-c:v libx264 -preset ultrafast -bf 3", "-c:v libx265 -preset ultrafast -x265-params log-level=0 -pix_fmt yuv420p10le"
FILMS = [("Films/Film.1999.1080p.BluRay.mkv", 40, "1280x720", "25", HEVC + " -c:a eac3 -ac 6"), ("Films/Old one.mkv", 60, "720x576", "50", "-vf tinterlace=interleave_top,setsar=16/15 -c:v mpeg2video -flags +ilme+ildct -b:v 5M -c:a ac3"),
    ("Show/Season 1/Show.S01E01.One.mp4", 80, "1920x1080", "24000/1001", X264 + " -c:a aac"), ("Show/Season 1/Show.S01E02.Two.webm", 100, "640x360", "30", "-c:v libvpx-vp9 -deadline realtime -cpu-used 8 -c:a libopus"),
    ("Show/Season 1/Show.S01E10.Ten.mkv", 120, "854x480", "30000/1001", "-c:v libsvtav1 -preset 12 -c:a flac")]
def film(path, grey, size, rate, how, seconds=9, sound=True):
    c = f"color=c=0x{grey:02x}{grey:02x}{grey:02x}:s={size}:r={rate},drawbox=c=white:t=fill:enable='lt(mod(t+0.001,1),0.1)'"
    a = ["-f", "lavfi", "-i", "aevalsrc='0.4*sin(2*PI*1000*t)*lt(mod(t,1),0.1)':s=48000"] if sound else []
    r = run("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", c, *a, "-t", str(seconds), *how.split(), os.path.join(F, path)); assert os.path.exists(os.path.join(F, path)), r.stderr
jobs = [threading.Thread(target=film, args=x) for x in FILMS]; [t.start() for t in jobs]; [t.join() for t in jobs]
open(F + "/Films/broken.mkv", "wb").write(os.urandom(90000)); open(F + "/Films/old.avi", "wb").close(); open(F + "/.hidden.mkv", "wb").close(); os.symlink(F, F + "/round"); os.mkdir(D + "/far"); os.rename(F + "/" + FILMS[1][0], D + "/far/x.mkv"); os.symlink(D + "/far/x.mkv", F + "/" + FILMS[1][0])
whole = open(F + "/" + FILMS[2][0], "rb").read(); open(F + "/Films/cut.mp4", "wb").write(whole[:len(whole) // 2])
p = Provider(2, D, limit=1)
s = Heparin(D, playlist="", streams=1, stay_awake=False, recordings=D + "/rec", folders=[{"path": F, "name": "My \"own\" <films>", "number": 901}])
def post(path, what):
    r = urllib.request.Request(f"http://127.0.0.1:{s.port}{path}", json.dumps(what).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=20) as u: return u.status, u.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
def settings(**new):
    g = json.loads(s.get("/api/settings")[1]); return post("/api/settings", {"mark": g["mark"], "settings": {**g["settings"], **new}})
def players(): return [i for i, l in s.children() if l.endswith(" _own")]
def plan(n=0): return json.load(open(f"{D}/tv-data/{[c for c in s.ids().values() if '/own-' in c][n][9:-3]}.json"))["airings"]
def calm(): return wait(lambda: not s.status()["refreshing"], 25)
def on(t): return next(a for a in plan() if a["from"] <= t < a["to"])
try:
    s.ready(); calm(); ids = s.ids(); G = list(ids.values())[0]; st = s.status()["refresh"]["folders"][0]
    check(len(ids) == 1 and G.startswith("/channel/own-") and b'tvg-chno="901"' in s.get("/playlist.m3u")[1], "a folder is a channel, also without a provider", list(ids))
    check(st["films"] == 5 and st["others"] == 1 and st["outs"] == 2 and all(any(n in x for x in st["out"]) for n in ("broken.mkv", "cut.mp4")), "files that can't be shown are left out, with why", st["out"])
    a = plan(); order = [x["file"] for x in a[:7]]
    check(order == [f[0] for f in FILMS] + [f[0] for f in FILMS[:2]], "they come by name, 2 before 10, and then again")
    check([(x["title"], x["sub"], x["episode"]) for x in a[:3]] == [("Film (1999)", "", ""), ("Old one", "", ""), ("Show", "One", "S01E01")], "titles come from the names of files")
    x = xml.dom.minidom.parseString(s.get("/guide.xml")[1]); g = x.getElementsByTagName("programme"); days = (a[-1]["to"] - time.time()) / 86400
    check(len(g) >= len(a) - 2 and days >= 0.99 and all(b["from"] == c["to"] for c, b in zip(a, a[1:])), "the guide has all of it, without a gap", f"{len(g)} shows, {days:.1f} days")
    if PLAY:
        v = Viewer(s, G, 50, D + "/v.ts"); o = Viewer(s, G, 5); time.sleep(6); t0 = time.time(); n = len(players()); v.join()
        check(v.code == 200 and v.first - v.asked < 3 and not v.ended, "it starts quickly", f"{v.first - v.asked:.1f} s"); check(n == 1 and o.code == 200, "one program makes it for all who watch")
        # The end of what arrived is in the middle of a picture.
        run("ffmpeg", "-v", "error", "-y", "-i", D + "/v.ts", "-t", "48", "-c", "copy", D + "/w.ts"); widths, back, holes, err, packets = look(D + "/w.ts")
        check(widths == [1920] and not back and not holes and not [x for x in err if "monoton" not in x and "repeated" not in x], "films of five kinds run on as one", (widths, back, holes, err[:2]))
        # FFmpeg otherwise counts from the first picture here, and from the first sound below.
        m = run("ffmpeg", "-v", "error", "-copyts", "-i", D + "/w.ts", "-vf", "crop=200:200:860:440,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-", "-an", "-f", "null", "-").stdout.decode()
        pics = [(float(t), float(y)) for t, y in re.findall(r"pts_time:(\S+)\n\S+YAVG=(\S+)", m)]; first = float(next(k["dts_time"] for k in packets if k["codec_type"] == "audio"))
        import array; pcm = array.array("h", run("ffmpeg", "-v", "error", "-i", D + "/w.ts", "-ac", "1", "-ar", "48000", "-f", "s16le", "-").stdout)
        tones, k = [], 0
        while k < len(pcm):
            if abs(pcm[k]) > 2500: tones.append(k / 48000 + first); k += 24000
            else: k += 1
        flashes = [t for (_, y0), (t, y) in zip(pics, pics[1:]) if y > 180 > y0]; greys = [round((y - 16) / 219 * 255) for _, y in pics if y < 180]
        off = [min((t - f for t in tones), key=abs) for f in flashes[1:-1]]
        check(len(flashes) >= 42 and max(map(abs, off)) < 0.045, "sound and picture stay together in all of them", f"{len(flashes)} flashes, {min(off) * 1000:.0f} to {max(off) * 1000:.0f} ms apart")
        seen = []
        for y in greys:
            near = min(FILMS, key=lambda f: abs(f[1] - y))
            if abs(near[1] - y) <= 3 and (not seen or seen[-1] != near[0]): seen.append(near[0])
        want = [f[0] for f in FILMS]; i = want.index(seen[0]); check(len(seen) >= 5 and all(x == want[(i + k) % 5] for k, x in enumerate(seen)), "each is the one that the guide says, in turn", len(seen))
        gaps = [b - a for (a, _), (b, _) in zip(pics, pics[1:])]; check(max(gaps) < 0.3 and pics[-1][0] - pics[0][0] > 46, "and there's always a picture", f"at most {max(gaps):.2f} s for one")
        # A film that makes the program end again and again isn't tried any more.
        v = Viewer(s, G, 24, D + "/k.ts"); wait(players); time.sleep(5)
        for _ in range(3):
            wait(players); [os.kill(i, signal.SIGKILL) for i in players()]; time.sleep(1.2)
        v.join(); log = s.get("/api/log")[1].decode() if s.get("/api/log")[0] == 200 else open(D + "/tv-data/log.txt").read()
        check(not v.ended and v.gap() < 2 and "ended the program twice" in open(D + "/tv-data/log.txt").read(), "it goes on when its program ends, and doesn't try the same film forever", f"longest silence {v.gap():.1f} s")
    else:
        # Together with a provider, whose streams it leaves alone.
        check(settings(playlist=p.url("/get.php"))[0] == 200 and wait(lambda: len(s.ids()) > 3) and calm() and s.ids()['My "own" <films>'] == G, "it stays when a provider is added", list(s.ids()))
        v = Viewer(s, G, 5); o = Viewer(s, s.ids()["Channel 1, HD"], 5); v.join(); o.join(); check(v.total > 1e5 and o.total > 1e5 and p.refused == 0, "it takes none of the provider's streams", (v.total, o.total, p.refused))
        # New files, other folders.
        film("Films/Silent.mp4", 90, "640x480", "25", X264, 9, False); os.remove(F + "/Films/Old one.mkv"); now = on(time.time())["file"]; post("/api/refresh", {}); wait(lambda: any(x["file"] == "Films/Silent.mp4" for x in plan()), 25); calm()
        later = [x["file"] for x in plan() if x["from"] > time.time() + 10900]; check("Films/Silent.mp4" in later and "Films/Old one.mkv" not in [x["file"] for x in plan() if x["from"] > time.time()], "new files are added, and those that are gone aren't planned")
        # Up to 0.11.1 files with MP2 sound were left out, and up to 0.11.2 and 0.12.0 those with MPEG-4 and VC-1 pictures, and that was remembered.
        kept = f"{D}/tv-data/{G[9:-3]}.json"; x = json.load(open(kept)); fine = [f for f in x["files"] if f["why"] == ""][:5]; had = {f["path"]: f["ms"] for f in fine}
        for f, why in zip(fine, ("its sound can't be played: H.265, 1440×1080, MP2 sound that can't be played yet", "its sound is mp2, which can't be played yet", "its pictures are mpeg4, which can't be shown yet", "its pictures are VC-1, which can't be shown yet", "its pictures can't be decoded")): f["ms"], f["why"] = 0, why
        json.dump(x, open(kept, "w")); names = [f["path"] for f in fine]; post("/api/refresh", {}); now = lambda: {f["path"]: (f["ms"], f["why"]) for f in json.load(open(kept))["files"]}
        check(wait(lambda: all(now()[n] == (had[n], "") for n in names[:4]), 25) and now()[names[4]] == (0, "its pictures can't be decoded"), "files that were left out for MP2, MPEG-4 or VC-1 are looked at again, others aren't", now())
        x = json.load(open(kept)); next(f for f in x["files"] if f["path"] == names[4]).update(ms=had[names[4]], why=""); calm(); json.dump(x, open(kept, "w")); post("/api/refresh", {}); calm()
        os.mkdir(D + "/more"); shutil.copy(F + "/" + FILMS[3][0], D + "/more/Alone.webm"); one = {"path": F, "name": 'My "own" <films>', "number": 901, "shuffle": False}
        check(settings(folders=[one, {"path": D + "/nowhere"}])[0] == 400 and settings(folders=[one, {"path": "films"}])[0] == 400 and settings(folders=[one, one])[0] == 400, "folders that aren't there, or twice, are refused")
        check(settings(folders=[{**one, "shuffle": True}, {"path": D + "/more/"}])[0] == 200 and "more" in s.ids() and calm(), "another folder gets its name and number by itself", [f["number"] for f in json.loads(s.get("/api/settings")[1])["settings"]["folders"]])
        wait(lambda: os.path.exists(f"{D}/tv-data/{s.ids()['more'][9:-3]}.json")); far = [x["file"] for x in plan() if x["from"] > time.time() + 10900][:60]
        check(len({tuple(far[i:i + 5]) for i in range(0, 55, 5)}) > 3 and all(a != b for a, b in zip(far, far[1:])) and len(set(far)) == 5 and min(far.count(x) for x in set(far)) >= 8, "in no particular order they still all come", sorted(far.count(x) for x in set(far)))
        os.rename(D + "/more", D + "/away"); post("/api/refresh", {}); time.sleep(1); calm(); st = s.status()["refresh"]["folders"][1]; v = Viewer(s, s.ids()["more"], 5, D + "/c.ts"); v.join()
        c = run("ffmpeg", "-v", "error", "-i", D + "/c.ts", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-").stdout; bright = sum(1 for b in c[::50] if b > 200) / max(1, len(c) / 50)
        check(v.code == 200 and "isn't there" in st["why"] and st["films"] == 1 and 0.005 < bright < 0.3, "a disk that's away: the channel says so, and its plan stays", (st["why"], f"{bright:.3f}"))
        check(settings(folders=[one])[0] == 200 and "more" not in s.ids() and s.ids()[one["name"]] == G, "one can be taken away again")
        check(wait(lambda: not players(), 45), "nothing goes on once nobody watches")
finally: s.p.terminate(); s.p.wait(); shutil.rmtree(D, ignore_errors=True)
print("-- " + sys.argv[1] + (": fine" if not bad else f": BAD: {bad}")); sys.exit(bool(bad))
