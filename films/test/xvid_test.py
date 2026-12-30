"""MPEG-4 as Xvid and DivX left it in old files, which people put into MKV: with four letters for its name, nothing said about it outside
of the pictures, times in the order that pictures are decoded in, and sometimes two pictures in one packet. Writes such files from what FFmpeg
encodes, and sees whether each moment shows the right picture. Needs FFmpeg, and `blood build films.main -o films/build/films`."""
import os, shutil, struct, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); FILMS = os.environ.get("FILMS", os.path.join(HERE, "../build/films")); D = tempfile.mkdtemp(prefix="xvid-")
W, H, N, COUNT = 640, 360, 1920 * 1080, 100; MARK = b"\0\0\1\xb6"
EMPTY = MARK + bytes([0b01010000, 0b01000111])  # Moved, no whole second, tick 0 in five bits, and nothing in it.

def el(name, b): return bytes.fromhex(name) + struct.pack(">Q", len(b) | 1 << 56) + b
def num(name, n): return el(name, n.to_bytes(max(1, (n.bit_length() + 7) // 8), "big"))
def pictures(d):
    """The pictures, each with what's in front of it."""
    out, at = [], 0
    while True:
        k = d.find(MARK, at); k = -1 if k < 0 else d.find(b"\0\0\1", k + 4)
        if k < 0: return out + [d[at:]]
        out.append(d[at:k]); at = k
def kind(p): return p[p.find(MARK) + 4] >> 6
def shown(kinds):
    """When each is shown: one that's between others at once, and others once the next of them comes."""
    at, t, last = [0] * len(kinds), 0, None
    for i, k in enumerate(kinds):
        if k == 2: at[i] = t; t += 1
        else:
            if last is not None: at[last] = t; t += 1
            last = i
    at[last] = t; return at

def mkv(path, parts, times, name, setup):
    old = struct.pack("<IiiHH4sIiiII", 40 + len(setup), W, H, 1, 24, name, W * H * 3, 0, 0, 0, 0) + setup
    track = num("d7", 1) + num("73c5", 1) + num("83", 1) + el("86", b"V_MS/VFW/FOURCC") + el("63a2", old) + el("e0", num("b0", W) + num("ba", H))
    body = el("1549a966", num("2ad7b1", 1000000) + el("4489", struct.pack(">d", COUNT * 40.0))) + el("1654ae6b", el("ae", track)); step = 6
    for g in range(0, len(parts), step):
        body += el("1f43b675", num("e7", g * 40) + b"".join(el("a3", b"\x81" + struct.pack(">hB", (times[i] - g) * 40, 0x80 if kind(parts[i]) == 0 else 0) + parts[i]) for i in range(g, min(g + step, len(parts)))))
    open(path, "wb").write(el("1a45dfa3", el("4282", b"matroska")) + el("18538067", body))

def packed(parts):
    """Each picture that others are shown before comes with the first of those, and an empty one takes up the last place."""
    out, i = [], 0
    while i < len(parts):
        j = i + 1
        while j < len(parts) and kind(parts[j]) == 2: j += 1
        out += [parts[i]] if j == i + 1 else [parts[i] + parts[i + 1]] + parts[i + 2:j] + [EMPTY]; i = j
    return out

def one(job):
    between, name, how = job; f = f"{D}/{between}{name}{how}.mkv"; raw = f"{D}/{between}.m4v"; parts = pictures(open(raw, "rb").read()); kinds = [kind(p) for p in parts]
    if len(parts) != COUNT or (2 in kinds) != (between > 0): return job, f"{len(parts)} pictures"
    if how == "packed": parts = packed(parts)
    first = parts[0]; setup = b""
    if how == "told": setup = first[:first.find(MARK)]
    if len(parts) != COUNT: return job, f"{len(parts)} packets"
    mkv(f, parts, shown(kinds) if how == "shown" else range(COUNT), name.encode(), setup)
    want = WANT[between]; got = []
    for k in (0, 1, 2, 3, 4, 11, 12, 13, 47, 50, 73, 98, 99):
        r = subprocess.run([FILMS, f, str(k * 40 + 21), f + ".out"], capture_output=True)
        if r.returncode: return job, r.stderr.decode().strip()
        a = open(f + ".out", "rb").read()[:N:997]; far = [sum((p - q) ** 2 for p, q in zip(a, w)) / len(a) for w in want]; best = far.index(min(far))
        if best != k: got.append(f"at {k} it's {best}")
        elif far[k] > 20: got.append(f"{k} is {far[k]:.0f} off")
    os.remove(f); return job, "; ".join(got)

WANT = {}
for b in (0, 2):
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=size={W}x{H}:rate=25", "-frames:v", str(COUNT), "-c:v", "mpeg4", "-bf", str(b), "-g", "12", "-q:v", "3", "-f", "m4v", f"{D}/{b}.m4v"], check=True)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", f"{D}/{b}.m4v", "-fps_mode", "passthrough", "-vf", "scale=1920:1080:flags=bicubic:out_color_matrix=bt709", "-pix_fmt", "yuv420p", "-f", "rawvideo", "-"], stdout=subprocess.PIPE); WANT[b] = []
    while x := p.stdout.read(N * 3 // 2): WANT[b].append(x[:N:997])
    assert p.wait() == 0 and len(WANT[b]) == COUNT, len(WANT[b])
with ThreadPoolExecutor(6) as pool: done = list(pool.map(one, [(0, "XVID", "bare"), (2, "XVID", "bare"), (2, "xvid", "told"), (2, "DX50", "packed"), (2, "FMP4", "shown"), (0, "DIVX", "told")]))
for job, wrong in done: print("BAD " if wrong else "ok  ", *job, wrong)
shutil.rmtree(D); bad = any(w for _, w in done); print("FAIL" if bad else "PASS"); sys.exit(bad)
