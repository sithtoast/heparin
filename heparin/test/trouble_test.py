#!/usr/bin/env python3
"""Limits, channels that don't work, a provider that's gone, and programs that are killed."""
import os, signal, socket, tempfile, time
from provider import *
tmp = tempfile.mkdtemp(prefix="heparin-trouble-"); check = Checks(); tv = Provider(3, tmp, limit=2)
s = Heparin(tmp, playlist=tv.url("/get.php"), streams=2, network=True, cushion=2)
try:
    s.ready(); ids = s.ids(); one, two, three = (ids[f"Channel {n}, HD"] for n in (1, 2, 3))
    mine = at_home(s.port); code, text = s.get("/playlist.m3u", mine or "127.0.0.1")
    if mine: check("others at home can reach it", code == 200 and f"http://{mine}:{s.port}/channel/".encode() in text)
    check("odd requests", s.get("/channel/../../etc/passwd")[0] == 404 and s.get("/channel/0.ts")[0] == 404 and s.get("/x")[0] == 404)
    mute = [socket.create_connection(("127.0.0.1", s.port)) for _ in range(20)]
    a, b = Viewer(s, one, 12), Viewer(s, two, 5); time.sleep(4)
    code, why = s.get(three); check("a third channel is refused while two are in use", code == 503, why)
    b.join(); c = Viewer(s, three, 3); c.join()
    check("it plays once one is free, and the provider's limit holds", c.code == 200 and c.total > 0 and tv.most == 2, f"after {c.first - c.asked:.1f} s, the provider refused {tv.refused}")
    a.join(); check("the first one never noticed", a.gap() < 1 and not a.ended, f"longest wait {a.gap():.2f} s")
    t = time.time(); d = [Viewer(s, ids[n], 1) for n in ("Dead", "List")]; [v.join() for v in d]
    check("channels that don't work say why", all(v.code == 503 for v in d) and "404" in d[0].why and "HLS" in d[1].why, f"{[v.why for v in d]} after {time.time() - t:.0f} s")
    mute[0].settimeout(1); check("those who say nothing are sent away", mute[0].recv(1) == b"")
    end = time.time() + 25
    while s.children() and time.time() < end: time.sleep(0.5)
    check("channels stop when nobody watches", not s.children() and sum(tv.open.values()) == 0, [l[:150] for _, l in s.children()] or tv.open)
    v = Viewer(s, one, 30); time.sleep(5); kids = [p for p, _ in s.children()]
    tv.off = True; s.p.kill(); s.p.wait(); s.begin(); time.sleep(0.5)
    check("after a crash it starts again at once, without the provider", s.p.poll() is None and s.ids() == ids)
    time.sleep(3); gone = [p for p in kids if subprocess.run(["ps", "-p", str(p)], capture_output=True).returncode]
    check("no channel is left behind", kids and gone == kids, f"{len(gone)} of {len(kids)} ended")
    end = time.time() + 25
    while not s.status()["refresh"]["notes"] and time.time() < end: time.sleep(0.5)
    st = s.status(); check("a provider that's gone doesn't cost any channels", st["channels"] == 5 and s.get("/guide.xml")[0] == 200, st["refresh"]["notes"])
finally: s.p.terminate(); print("log:", *[l for _, l in s.log], sep="\n     ")
check.end(tmp)
