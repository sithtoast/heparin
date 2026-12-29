"""Tests the password for settings from other computers, and what's different in a container."""
import json, os, shutil, sys, tempfile, time, urllib.error, urllib.request
from provider import SECRET, Provider, Heparin, at_home
bad = []
def check(ok, what, says=""):
    print(("ok   " if ok else "BAD  ") + what + (f": {says}" if says != "" else ""), flush=True)
    if not ok: bad.append(what)
def ask(path, what=None, host="127.0.0.1", key="", **headers):
    data = None if what is None else json.dumps(what).encode()
    h = {**({"Content-Type": "application/json"} if data is not None else {}), **({"Cookie": f"other=1; heparin_key={key}"} if key else {}), **{k.replace("_", "-"): v for k, v in headers.items()}}
    try:
        with urllib.request.urlopen(urllib.request.Request(f"http://{host}:{s.port}{path}", data, h), timeout=20) as u: return u.status, u.read().decode(), u.headers
    except urllib.error.HTTPError as e: return e.code, e.read().decode(), e.headers
def key_of(got): return (got[2].get("Set-Cookie") or "").split(";")[0].partition("=")[2]
def start(**env):
    for k in ("HEPARIN_PASSWORD", "HEPARIN_PORT", "HEPARIN_RECORDINGS"): os.environ.pop(k, None)
    os.environ.update(env)
WORD = "a pass \"word\" with é"
CLOSED = ["/api/settings", "/api/log", "/api/ideas", "/api/plex"]

D = tempfile.mkdtemp(); p = Provider(3, D); start(HEPARIN_PASSWORD=WORD)
s = Heparin(D, playlist=p.url(f"/get.php?password={SECRET}"), network=True)
try:
    s.ready(); there = at_home(s.port)
    if not there: print("SKIPPED: this computer can't be reached at an address of its own"); sys.exit(0)
    door = lambda **k: json.loads(ask("/api/door", host=there, **k)[1])
    check(door() == {"locked": True, "open": False, "near": False, "contained": False}, "another computer is told that there's a password", door())
    check(all(ask(x, host=there)[0] == 403 for x in CLOSED) and ask("/api/edit", {"ids": [], "hidden": True}, host=there)[0] == 403, "without it, settings, log, Plex and changes are closed")
    check(ask("/")[0] == 200 and ask("/playlist.m3u", host=there)[0] == 200, "watching needs none")
    check(ask("/api/settings")[0] == 200, "and this computer doesn't need it at all")

    got = ask("/api/enter", {"password": "wrong"}, host=there); check(got[0] == 403 and not key_of(got), "a wrong one doesn't open it", got[1].strip())
    check(ask("/api/enter", {"password": WORD}, host=there, Origin="http://evil.example")[0] == 403, "not for another site either")
    got = ask("/api/enter", {"password": WORD}, host=there); key = key_of(got); says = got[2].get("Set-Cookie") or ""
    check(got[0] == 200 and len(key) == 64 and "HttpOnly" in says and "SameSite=Strict" in says, "the right one does", says.replace(key, "…"))
    check(all(ask(x, host=there, key=key)[0] == 200 for x in CLOSED) and door(key=key)["open"], "now all of that is open")
    check(all(ask(x, host=there, key=key[:-1] + ("0" if key[-1] != "0" else "1"))[0] == 403 for x in CLOSED), "but not with another key")

    g = json.loads(ask("/api/settings", host=there, key=key)[1]); send = lambda **new: ask("/api/settings", {"mark": json.loads(ask("/api/settings")[1])["mark"], "settings": {**g["settings"], **new}}, host=there, key=key)
    check(g["addresses"] == [f"http://{there}:{s.port}"] and not g["near"], "the address it gives is the one that worked", g["addresses"])
    check(send(cushion=7)[0] == 200 and json.load(open(s.path))["cushion"] == 7, "settings can be saved from there")
    got = send(network=False); check(got[0] == 400 and "shut you out" in got[1] and ask("/", host=there)[0] == 200, "but not so that it shuts itself out", got[1])
    check(json.loads(ask("/api/channels?all", host=there, key=key)[1])["may_change"], "channels can be changed, too")
    check(ask("/api/enter", {}, host=there, key=key)[0] == 200 and ask("/api/settings", host=there, key=key)[0] == 403, "after signing out it's closed again")

    for _ in range(5): got = ask("/api/enter", {"password": "guess"}, host=there)
    got = ask("/api/enter", {"password": WORD}, host=there); check(got[0] == 429, "after five wrong ones even the right one has to wait", got[1].strip())
    log = open(f"{D}/tv-data/log.txt").read(); check("wrong password" in log and WORD not in log and not any(WORD in t for _, t in s.log), "the log has the tries, but not the password")
    check(WORD not in "".join(open(os.path.join(a, f), errors="replace").read() for a, _, b in os.walk(D) for f in b if os.path.getsize(os.path.join(a, f)) < 1 << 20), "and it's in no file")

    s.p.terminate(); s.p.wait(); start(HEPARIN_PORT=str(s.port), HEPARIN_RECORDINGS=D + "/tapes"); s.begin(); s.ready()
    check(door()["contained"] and not door()["locked"] and ask("/api/enter", {"password": ""}, host=there)[0] == 200 and ask("/api/settings", host=there)[0] == 403, "without a password it stays closed, also for an empty one")
    got = ask("/api/enter", {"password": "x"}, host=there); check(got[0] == 403 and not key_of(got), "and for any other", got[1].strip())
    g = json.loads(ask("/api/settings")[1]); got = ask("/api/settings", {"mark": g["mark"], "settings": {**g["settings"], "port": s.port + 1, "network": False}}); time.sleep(1)
    check(got[0] == 200 and ask("/", host=there)[0] == 200, "a container keeps its port and stays open, whatever the settings say", got[1].strip())
    check(json.loads(ask("/api/recordings")[1])["folder"] == D + "/tapes", "recordings go where the container has room for them")
finally: s.p.terminate(); s.p.wait(); shutil.rmtree(D, ignore_errors=True)
print("PASS" if not bad else f"FAIL: {bad}"); sys.exit(bool(bad))
