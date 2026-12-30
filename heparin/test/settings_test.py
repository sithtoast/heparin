"""Tests the settings page's part of the program: a start without a playlist, saving, what takes effect, and who may. It needs FFmpeg."""
import http.server, json, os, re, shutil, socket, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request
from provider import HEPARIN, SECRET, Provider, Heparin, at_home, free_port
bad = []
def check(ok, what, says=""):
    print(("ok   " if ok else "BAD  ") + what + (f": {says}" if says != "" else ""), flush=True)
    if not ok: bad.append(what)
def ask(path, what=None, host="127.0.0.1", port=None, **headers):
    data = None if what is None else (what if isinstance(what, bytes) else json.dumps(what).encode())
    r = urllib.request.Request(f"http://{host}:{port or s.port}{path}", data, {**({"Content-Type": "application/json"} if data is not None else {}), **{k.replace("_", "-"): v for k, v in headers.items()}})
    try:
        with urllib.request.urlopen(r, timeout=20) as u: return u.status, u.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
    except OSError as e: return 0, str(e)
def now(): return json.loads(ask("/api/settings")[1])
def save(**new):
    g = now(); code, text = ask("/api/settings", {"mark": g["mark"], "settings": {**g["settings"], **new}}); return code, text.strip()
def wait(f, seconds=10):
    end = time.time() + seconds
    while time.time() < end:
        try:
            if f(): return True
        except (OSError, ValueError): pass
        time.sleep(0.1)
    return False
def notes(): r = s.status(); return [] if r["refreshing"] else r["refresh"]["notes"]

D = tempfile.mkdtemp(); p = Provider(3, D)
asked = []
class Moody(http.server.BaseHTTPRequestHandler):
    """Refuses, breaks off in the middle, or is only busy the first time."""
    def log_message(self, *a): pass
    def do_GET(self):
        asked.append(self.path)
        if self.path == "/no" or (self.path == "/busy" and asked.count("/busy") == 1): self.send_error(403 if self.path == "/no" else 503); return
        b = p.playlist(); self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b[:len(b) // 2] if self.path == "/half" else b)
m = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Moody); threading.Thread(target=m.serve_forever, daemon=True).start(); moody = f"http://127.0.0.1:{m.server_port}"
s = Heparin(D, playlist="", network=True, cushion=1); file = D + "/tv.json"
try:
    check(wait(lambda: ask("/")[0] == 200), "it starts without a playlist")
    check(json.loads(ask("/api/channels")[1])["set_up"] is False and "/settings" in ask("/playlist.m3u")[1], "and says where to put one")

    # Refused, and the file stays as it was.
    was = open(file).read()
    for name, new in {"another scheme": dict(playlist="ftp://x/y"), "no such file": dict(playlist="/no/such.m3u"), "a space": dict(playlist="http://a b/c"), "a bad guide": dict(playlist=p.url("/get.php"), guides=["nope.xml"]),
                      "a taken port": dict(port=p.port), "port 0": dict(port=0), "a long delay": dict(cushion=61), "a negative number": dict(streams=-1), "text for a number": dict(streams="2")}.items():
        code, why = save(**new); check(code == 400 and why != "", f"refused, {name}", why)
    check(open(file).read() == was, "and the file is as it was")

    # What went wrong with a playlist.
    for path, says in (("http://127.0.0.1:1/x", "can't connect"), (moody + "/no", "refused"), (moody + "/half", "broke off")):
        check(save(playlist=path)[0] == 200 and wait(lambda: any(says in n for n in notes())), f"the reason is given: {says}", notes())
    check(save(playlist=moody + "/busy")[0] == 200 and wait(lambda: s.status()["channels"] == 5) and asked.count("/busy") == 2, "it tries again when a provider is only busy", asked.count("/busy"))
    # A download that hangs doesn't hold up the next one.
    q = socket.socket(); q.bind(("127.0.0.1", 0)); q.listen(); save(playlist=f"http://127.0.0.1:{q.getsockname()[1]}/x"); wait(lambda: s.status()["refreshing"]); t = time.time()
    check(save(playlist=p.url(f"/get.php?password={SECRET}"), guides=["  ", " " + p.url("/guide.xml.gz") + " "])[0] == 200 and wait(lambda: (r := s.status())["channels"] == 5 and r["refresh"]["with_guide"] >= 2 and not r["refreshing"]), "a new playlist takes over from one that hangs", f"{time.time() - t:.1f} s"); q.close()
    g = now()["settings"]; check(g["guides"] == [p.url("/guide.xml.gz")] and json.load(open(file)) == g, "the file has it, tidied up")
    check(os.stat(file).st_mode & 0o777 == 0o600, "and only this user can read it")
    check(save(playlist="")[0] == 400, "the playlist can't be taken away by mistake")

    # Changed by hand in the meantime.
    g = now(); d = json.load(open(file)); d["streams"] = 7; json.dump(d, open(file, "w"))
    code, why = ask("/api/settings", {"mark": g["mark"], "settings": g["settings"]}); check(code == 400 and "meantime" in why and json.load(open(file))["streams"] == 7, "a change by hand isn't overwritten")
    check(now()["settings"]["streams"] == 7 and save(streams=1)[0] == 200, "after loading again it goes on from there")
    open(file, "w").write("{oops"); g = now(); check(g["wrong"] != "" and g["settings"]["streams"] == 1 and save(streams=1)[0] == 200 and json.load(open(file))["streams"] == 1, "a broken file is reported, and can be replaced")

    # Taking effect: the limit at once, and a new port without stopping who's watching.
    ids = [c["id"] for c in json.loads(ask("/api/channels")[1])["channels"]]; got = {"n": 0, "last": 0.0, "gap": 0.0, "end": False}
    def watch():
        with urllib.request.urlopen(f"http://127.0.0.1:{s.port}/channel/{ids[0]}.ts", timeout=20) as u:
            while not got["end"] and (b := u.read1(65536)):
                t = time.time(); got["gap"] = max(got["gap"], t - got["last"] if got["last"] else 0); got["last"] = t; got["n"] += len(b)
    w = threading.Thread(target=watch); w.start(); wait(lambda: got["n"] > 0)
    check("in use" in ask(f"/channel/{ids[1]}.ts")[1], "the limit counts at once")
    old, new = s.port, free_port(); check(save(port=new)[0] == 200, "another port"); s.port = new
    check(wait(lambda: ask("/")[0] == 200, 5) and ask("/", port=old)[0] == 0, "it answers there, and no longer at the old one")
    n = got["n"]; time.sleep(2.5); check(got["n"] > n and got["gap"] < 1, "who was watching noticed nothing", f"longest gap {got['gap']:.2f} s"); got["end"] = True; w.join()

    # Who may.
    g = now(); body = {"mark": g["mark"], "settings": g["settings"]}
    check(ask("/api/settings", body, Origin="http://evil.example")[0] == 403 and ask("/api/settings", Host="evil.example")[0] == 403 and ask("/api/settings", body, Content_Type="text/plain")[0] == 403, "nothing for other sites")
    own = at_home(s.port)
    if own:
        check(save(manage_from_network=True)[0] == 200, "letting others change channels")
        g = now(); body = {"mark": g["mark"], "settings": {**g["settings"], "playlist": "/etc/passwd"}}
        a, b, c = ask("/api/settings", host=own), ask("/api/settings", body, host=own), json.loads(ask("/api/channels?all", host=own)[1])
        check(a[0] == b[0] == 403 and SECRET not in a[1] and c["may_change"] and not c["may_set"], "that doesn't let them see or change settings", own)
        check(save(network=False)[0] == 200 and wait(lambda: ask("/", host=own)[0] == 0, 5) and ask("/api/settings")[0] == 200, "shutting others out works at once")
        check(save(network=True)[0] == 200 and wait(lambda: ask("/", host=own)[0] == 200, 5) and ask("/api/settings", host=own)[0] == 403, "and letting them in again")
    else:
        # At least that it goes there and back.
        check(save(network=False)[0] == 200 and wait(lambda: ask("/")[0] == 200) and save(network=True)[0] == 200 and wait(lambda: ask("/api/settings")[0] == 200), "shutting others out and letting them in again leaves this computer in")
    k = now()["settings"]; s.p.terminate(); s.p.wait(); s.begin(); s.ready(); check(now()["settings"] == k, "it's all there after a new start")
    here = os.path.dirname(os.path.abspath(__file__)) + "/.."; read = lambda f, how: set(re.findall(how, open(f"{here}/{f}").read()))
    said = json.loads(s.get("/status")[1])["version"]; same = read("package.blood", r'version: "([^"]+)"') | read("apple/Heparin.xcodeproj/project.pbxproj", r"MARKETING_VERSION = ([^;]+);")
    shown = json.loads(ask("/api/settings")[1])["version"]; line = subprocess.run([HEPARIN, "--version"], capture_output=True, text=True).stdout.strip()
    check(same == {said} and re.fullmatch(re.escape(said) + r", built \d{4}-\d\d-\d\d \d\d:\d\d", shown) and line == "heparin " + shown and shown in open(f"{D}/tv-data/log.txt").read(), "the version is the same everywhere", (same, shown, line))
    sys.path.insert(0, f"{here}/web"); import made; g = now(); log = open(f"{D}/tv-data/log.txt").read()
    check(g["made"] == made.made() and f"made with Blood {g['made']['blood']}, angiogram " in log, "it says which Blood and packages it's made with", g["made"])
    check(g["on_mac"] and g["converts"] and g["video"]["what"].startswith("Apple ") and "H.264" in g["video"]["encodes"] and "HEVC" in g["video"]["decodes"], "and which chip there is", g["video"])
    top = re.search(r"^## (\S+) \(\d{4}-\d\d-\d\d\)\n\n- ", open(f"{here}/CHANGELOG.md").read(), re.M); check(top and top[1] == said, "the changelog begins with this version", top and top[1])
    check(not [f for f in os.listdir(D) if f.startswith("tv.json.")], "nothing is left lying around")

    # Someone who has just built it has no settings file yet.
    new = D + "/new"; os.mkdir(new); env = {**os.environ, "HEPARIN_PORT": str(free_port())}
    p = subprocess.Popen([HEPARIN, new + "/tv.json"], stderr=subprocess.DEVNULL, env=env)
    try:
        there = wait(lambda: os.path.exists(new + "/tv.json") and ask("/api/settings", port=int(env["HEPARIN_PORT"]))[0] == 200)
        check(there and json.load(open(new + "/tv.json"))["playlist"] == "" and os.stat(new + "/tv.json").st_mode & 0o777 == 0o600, "without a settings file it makes one, that only this user can read")
    finally: p.terminate(); p.wait()
    r = subprocess.run([HEPARIN, new + "/typo"], capture_output=True, text=True, timeout=10); check(r.returncode == 2 and "can't read" in r.stderr and not os.path.exists(new + "/typo"), "but not from any word", r.stderr.strip()[-60:])
finally: s.p.terminate(); s.p.wait(); shutil.rmtree(D, ignore_errors=True)
print(("PASS" if own else "PASS, but some was skipped") if not bad else f"FAIL: {bad}"); sys.exit(bool(bad))
