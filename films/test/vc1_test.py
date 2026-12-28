"""Puts made-up VC-1 into MKV as copies of Blu-rays have it, and compares each picture with FFmpeg's. Needs FFmpeg, and `blood build films.main -o films/build/films`."""
import os, shutil, struct, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); FILMS = os.environ.get("FILMS", os.path.join(HERE, "../build/films")); D = tempfile.mkdtemp(prefix="vc1-")
W, H, TIMES, N = 128, 96, 30, 1920 * 1080

def kind(u, woven):
    """0 whole, 1 from the one before, 2 and 3 between others."""
    b = "".join(f"{x:08b}" for x in u[4:8]); p = 0
    if woven:
        if b[:2] == "11": k = int(b[2:5], 2); return 2 if k > 3 else 0 if k < 2 else 1
        p = 1 if b[0] == "0" else 2
    return next(k for k, c in ((1, "0"), (2, "10"), (0, "110"), (3, "1110"), (1, "1111")) if b[p:].startswith(c))

def packets(d):
    """Splits a stream into packets, and says when each is shown."""
    at, marks = -1, []
    while (at := d.find(b"\0\0\1", at + 1)) >= 0: marks.append(at)
    units = [d[a:b] for a, b in zip(marks, marks[1:] + [len(d)])]; out = [[]]
    for u in units:
        if u[3] in (13, 14, 15) and any(v[3] == 13 for v in out[-1]): out.append([])
        out[-1].append(u)
    kinds = [next(kind(u, units[0][9] >> 6 & 1) for u in p if u[3] == 13) for p in out]
    return out, kinds

def shown(kinds):
    at, t, last = [0] * len(kinds), 0, None
    for i, k in enumerate(kinds):
        if k > 1: at[i] = t; t += 1
        else:
            if last is not None: at[last] = t; t += 1
            last = i
    at[last] = t
    return at

def el(name, b): return bytes.fromhex(name) + struct.pack(">Q", len(b) | 1 << 56) + b
def num(name, n): return el(name, n.to_bytes(max(1, (n.bit_length() + 7) // 8), "big"))

def mkv(path, parts, kinds, decoding, bare):
    """`decoding`: with the times in the order they're decoded in. `bare`: without marks in front of pictures."""
    heads = b"".join(u for u in parts[0] if u[3] in (14, 15)); parts, kinds = parts * TIMES, kinds * TIMES; at = range(len(parts)) if decoding else shown(kinds)
    old = struct.pack("<IiiHH4sIiiII", 41 + len(heads), W, H, 1, 24, b"WVC1", W * H * 3, 0, 0, 0, 0) + b"\0" + heads
    track = num("d7", 1) + num("73c5", 1) + num("83", 1) + el("86", b"V_MS/VFW/FOURCC") + el("63a2", old) + el("e0", num("b0", W) + num("ba", H))
    body = el("1549a966", num("2ad7b1", 1000000) + el("4489", struct.pack(">d", len(parts) * 40.0))) + el("1654ae6b", el("ae", track)); step = 6
    for g in range(0, len(parts), step):
        blocks = b""
        for i in range(g, g + step):
            data = b"".join(u[4:] if bare and len(parts[i]) == 1 else u for u in (parts[i] if i == 0 or not bare else [u for u in parts[i] if u[3] not in (14, 15)] or parts[i]))
            blocks += el("a3", b"\x81" + struct.pack(">hB", (at[i] - g) * 40, 0x80 if kinds[i] == 0 else 0) + data)
        body += el("1f43b675", num("e7", g * 40) + blocks)
    open(path, "wb").write(el("1a45dfa3", el("4282", b"matroska")) + el("18538067", body))

def one(job):
    name, decoding, bare = job; raw = os.path.join(HERE, f"../../angiogram/test/vc1/{name}.vc1"); f = f"{D}/{name}{decoding}{bare}.mkv"
    parts, kinds = packets(open(raw, "rb").read()); mkv(f, parts, kinds, decoding, bare)
    want = subprocess.run(["ffmpeg", "-v", "error", "-i", raw, "-fps_mode", "passthrough", "-vf", "scale=1440:1080:flags=bicubic,pad=1920:1080:240:0", "-pix_fmt", "yuv420p", "-f", "rawvideo", "-"], capture_output=True).stdout
    want = [want[i:i + N:997] for i in range(0, len(want), N * 3 // 2)]; got = []
    for k in (0, 1, 2, 3, 4, 5, 61, 62, 100, 101, 123, 178, 179):
        r = subprocess.run([FILMS, f, str(k * 40 + 21), f + ".out"], capture_output=True)
        if r.returncode: return job, r.stderr.decode().strip()
        a = open(f + ".out", "rb").read()[:N:997]; far = [sum((p - q) ** 2 for p, q in zip(a, w)) / len(a) for w in want]
        if far[k % 6] > min(far): got.append(f"at {k} it's {far.index(min(far))} instead of {k % 6}")
        elif far[k % 6] > 100: got.append(f"{k} is {far[k % 6]:.0f} off")
    return job, "; ".join(got)

with ThreadPoolExecutor(6) as pool: done = list(pool.map(one, [(n, d, b) for n in ("whole2", "whole4", "whole5", "whole8") for d in (False, True) for b in (False, True)]))
for job, wrong in done: print("BAD " if wrong else "ok  ", *job, wrong)
shutil.rmtree(D); bad = any(w for _, w in done); print("FAIL" if bad else "PASS"); sys.exit(bad)
