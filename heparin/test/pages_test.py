"""Tests what the pages rest on: changes, who may make them, streams for browsers, backups, and a very long list. It needs FFmpeg.
usage: pages_test.py [changes | streams | long]; without one, all three at the same time."""
import json, os, re, shutil, socket, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request
from provider import SECRET, Provider, Heparin, at_home
if len(sys.argv) < 2:
    ps = [subprocess.Popen([sys.executable, __file__, k], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for k in ("changes", "streams", "long")]
    for q in ps: print(q.communicate()[0], end="")
    print("ALL PASS" if not any(q.returncode for q in ps) else "SOME FAILED"); sys.exit(any(q.returncode for q in ps))
PART = sys.argv[1]
def ask(s, path, what=None, host="127.0.0.1", **headers):
    data = None if what is None else (what if isinstance(what, bytes) else json.dumps(what).encode())
    r = urllib.request.Request(f"http://{host}:{s.port}{path}", data, {**({"Content-Type": "application/json"} if data is not None else {}), **{k.replace("_", "-"): v for k, v in headers.items()}})
    try:
        with urllib.request.urlopen(r, timeout=30) as u: return u.status, u.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
bad = []
def check(ok, what, says=""):
    print(("ok   " if ok else "BAD  ") + what + (f": {says}" if says != "" else ""))
    if not ok: bad.append(what)
D = tempfile.mkdtemp(); os.mkdir(D + "/a")
def begin(**more):
    # The provider refuses more than one stream at a time.
    global p, s, ids
    p = Provider(6, D, limit=1); s = Heparin(D + "/a", playlist=p.url(f"/get.php?password={SECRET}"), streams=1, **more); s.ready()
    ids = {c["name"]: c["id"] for c in every()["channels"]}; return [ids[n] for n in ("Channel 1, HD", "Channel 2, HD", "Channel 3, HD", "Dead")]
every = lambda: json.loads(ask(s, "/api/channels?all")[1])
shown = lambda: [(c["number"], c["name"]) for c in json.loads(ask(s, "/api/channels")[1])["channels"]]
s = None
try:
    if PART == "changes":
        one, two, three, dead = begin(network=True); was = shown(); check(len(was) >= 7, "channels are there", len(was))

        # Changes, and that players get them.
        check(ask(s, "/api/move", {"id": three, "number": "1"})[0] == 200 and [n for _, n in shown()][:3] == ["Channel 3, HD", "Channel 1, HD", "Channel 2, HD"], "moving a channel")
        check(ask(s, "/api/edit", {"ids": [two], "name": 'The "Second", <b>', "guide": "ch3.tv"})[0] == 200, "renaming, and another guide")
        check(ask(s, "/api/edit", {"ids": [one], "hidden": True})[0] == 200 and "Channel 1, HD" not in [n for _, n in shown()], "hiding")
        m3u = ask(s, "/playlist.m3u")[1]; check("The 'Second', <b>" in m3u and one not in m3u and SECRET not in m3u, "the players' playlist has the changes")
        check(ask(s, "/api/groups", {"groups": ["Bad"], "hidden": True})[0] == 200 and "Dead" not in [n for _, n in shown()], "hiding a group")
        end = time.time() + 15
        while time.time() < end and not ('channel="ch3.tv"' in (g := ask(s, "/guide.xml")[1]) and 'channel="ch1.tv"' not in g): time.sleep(0.2)
        check('channel="ch3.tv"' in g and 'channel="ch1.tv"' not in g, "the guide follows without a new download")
        check(SECRET not in ask(s, "/api/channels?all")[1] + ask(s, "/status")[1], "no address of the provider in what pages get")
        kept = shown(); s.p.terminate(); s.p.wait(); s.begin(); s.ready(); check(shown() == kept, "changes are there after a new start")
        check(ask(s, "/api/refresh", {})[0] == 200, "reading the playlist again")
        time.sleep(1); s.ready(); check(shown() == kept, "and after a new playlist")

        # Who may change things.
        e = {"ids": [two], "hidden": True}
        check(ask(s, "/api/edit", e, Origin="http://evil.example")[0] == 403, "no change from another site")
        check(ask(s, "/api/edit", e, Content_Type="text/plain")[0] == 403, "no change from a plain form")
        check(ask(s, "/api/edit", e, Host="evil.example")[0] == 403 and ask(s, "/api/channels", Host="evil.example")[0] == 403, "nothing under a strange name")
        check(ask(s, "/api/edit", b'{"ids":[')[0] == 400 and ask(s, "/api/edit", {"ids": ["nope"], "hidden": True})[0] == 400 and ask(s, "/api/move", {"id": two, "number": "1; x"})[0] == 400, "nonsense is refused")
        own = at_home(s.port)
        if own:
            far = json.loads(ask(s, "/api/channels?all", host=own)[1])
            check(ask(s, "/api/edit", e, host=own)[0] == 403 and not far["may_change"] and "report" not in far and len(far["channels"]) == len(kept), "others at home may watch, not change", own)
            check(ask(s, "/", host=own)[0] == 200, "and get the page")
        check(shown() == kept, "and nothing changed by all that")
        g = ask(s, "/guide"); check(g[0] == 200 and all(ask(s, x)[0] == 200 for x in re.findall(r'src="(/[^"]+)"', g[1])) and all('href="/guide"' in ask(s, x)[1] for x in ("/", "/recordings", "/channels", "/mine", "/settings", "/log")), "the guide page and what it needs, and the way there")
        h = urllib.request.urlopen(f"http://127.0.0.1:{s.port}/").headers; check("script-src 'self'" in h["Content-Security-Policy"] and h["X-Content-Type-Options"] == "nosniff", "pages load no scripts from elsewhere")

    elif PART == "streams":
        one, two, three, dead = begin()
        # For browsers, through a provider that allows one stream.
        def watch(path, seconds):
            d = b""; end = time.time() + seconds
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{s.port}{path}", timeout=30) as u:
                    while time.time() < end and (b := u.read1(65536)): d += b
            except urllib.error.HTTPError as x: return x.read()
            return d
        got = {}; ts = [threading.Thread(target=lambda k=k, w=w: got.__setitem__(k, watch(w, 9))) for k, w in enumerate([f"/watch/{three}.mp4", f"/watch/{three}.mp4", f"/channel/{three}.ts"])]
        [t.start() for t in ts]; time.sleep(7); opened = p.opened.get(3); busy = watch(f"/watch/{two}.mp4", 5); [t.join() for t in ts]
        f = D + "/w.mp4"; open(f, "wb").write(got[0]); v = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width", "-of", "csv=p=0", f], capture_output=True, text=True).stdout.split()
        check(v == ["h264,368", "aac"], "a browser gets the right channel", v)
        check(len(got[1]) > 100000 and got[2][:1] == b"G" and opened == 1, "two browsers and a player share one connection to the provider", f"{opened} opened")
        check(b"streams are in use" in busy, "what's too much is refused with a reason", busy.decode("latin1").strip()[:60])
        # With the only stream free again, another channel takes its place at once.
        d = watch(f"/watch/{two}.mp4", 8); check(d[4:8] == b"ftyp" and len(d) > 100000, "an unwatched channel makes room, also where the provider allows only one", f"{len(d):,} bytes")
        check(ask(s, "/api/edit", {"ids": [dead], "backups": [three]})[0] == 200, "setting a backup")
        d = watch(f"/channel/{dead}.ts", 9); open(f, "wb").write(d); v = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width", "-of", "csv=p=0", f], capture_output=True, text=True).stdout.split()
        check(v[:1] == ["368"], "a dead channel goes on with its backup", v)
        check(ask(s, "/api/edit", {"ids": [three], "hidden": True})[0] == 200 and ask(s, "/api/edit", {"ids": [three], "hidden": False})[0] == 200, "hiding a backup and back")
    else:
        # A very long list.
        n = 20000
        open(D + "/long.m3u", "w").write("#EXTM3U\n" + "".join(f'#EXTINF:-1 group-title="Group {i % 200}",Channel number {i}\nhttp://127.0.0.1:9/{i}.ts\n' for i in range(n)))
        open(D + "/a/none.xml", "w").write("<tv></tv>\n")
        s = Heparin(D + "/a", playlist=D + "/long.m3u", guides=[D + "/a/none.xml"])
        s.ready()
        def timed(f): t = time.time(); r = f(); return time.time() - t, r
        a, (_, t) = timed(lambda: ask(s, "/api/channels?all")); c = json.loads(t)["channels"]
        b, r = timed(lambda: ask(s, "/api/move", {"id": c[-1]["id"], "number": "1"}))
        e, q = timed(lambda: ask(s, "/api/groups", {"groups": [f"Group {i}" for i in range(190)], "hidden": True}))
        check(r[0] == q[0] == 200 and s.status()["channels"] == n // 200 * 10, f"{n:,} channels: list {a:.2f} s, moving the last to the front {b:.2f} s, hiding 190 groups {e:.2f} s")
        check(max(a, b, e) < 1, "and nobody waits long for it")
finally:
    if s: s.p.terminate(); s.p.wait()
    shutil.rmtree(D, ignore_errors=True)
print(f"PASS {PART}" if not bad else f"FAIL: {bad}"); sys.exit(bool(bad))
