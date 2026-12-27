"""Compares the sound decoders with FFmpeg's, over the rates and kinds that TV uses. usage: sound_test.py LISTEN"""
import array, concurrent.futures, math, os, subprocess, sys, tempfile
LISTEN = sys.argv[1]; D = tempfile.mkdtemp()
def ff(*a): return subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, a)], capture_output=True, check=True).stdout
def floats(b): a = array.array("f"); a.frombytes(b[:len(b) // 4 * 4]); return a
def source(ch, rate, noise):
    # Tones and noise, different on each channel, that come and go.
    # AC-3 decoders fill in for noise with noise of their own, so there it can't be compared.
    e = "|".join(f"0.25*sin({2*math.pi*(330+170*i):.3f}*t)*(0.6+0.4*sin({3+i}*t))" + (f"+0.05*(random({i})-0.5)" if noise else "")+f"" for i in range(ch))
    return ["-f", "lavfi", "-i", f"aevalsrc=exprs={e}:channel_layout={ {1:'mono',2:'stereo',6:'5.1'}[ch]}:sample_rate={rate}:duration=2"]
cases = [("mpeg", ".mp2", "mp2", ch, r, kb, []) for r, rates in ((48000, (64, 96, 128, 192, 256, 384)), (44100, (128, 192, 384)), (32000, (96, 192, 320)), (24000, (64, 160))) for ch in (1, 2) for kb in rates if not (ch == 1 and kb > 192) and not (ch == 2 and r > 24000 and kb < 96)]
cases += [("mpeg", ".mp3", "libmp3lame", 2, 48000, 192, []), ("mpeg", ".mp3", "libmp3lame", 1, 48000, 96, [])]
cases += [(k, "." + k, k, ch, r, kb, []) for k in ("ac3", "eac3") for ch, kb in ((1, 96), (2, 192), (6, 384), (6, 640)) for r in (48000, 44100, 32000)]
def run(c):
    kind, ext, codec, ch, rate, kb, more = c
    f = f"{D}/{codec}-{ch}-{rate}-{kb}{ext}"
    ff(*source(ch, rate, "ac3" not in kind), "-c:a", codec, "-b:a", f"{kb}k", *(["-write_xing", 0, "-id3v2_version", 0] if ext == ".mp3" else []), *(["-center_mixlev", 0.707, "-surround_mixlev", 0.707] if ch == 6 else []), f)
    ours = floats(subprocess.run([LISTEN, kind, f], capture_output=True, check=True).stdout)
    # A frame at a time, without leaving out the encoder's delay. No compression of loudness, as with ours.
    opts = ["-flags2", "+skip_manual"] + (["-drc_scale", "0"] if "ac3" in kind else [])
    if ch == 6: theirs = floats(ff(*opts, "-i", f, "-filter:a", "pan=stereo|c0=0.585786*c0+0.414214*c2+0.414214*c4|c1=0.585786*c1+0.414214*c2+0.414214*c5", "-f", "f32le", "-"))
    else: theirs = floats(ff(*opts, "-i", f, "-filter:a", "pan=stereo|c0=c0|c1=c%d" % (ch - 1), "-f", "f32le", "-"))
    gain = math.sqrt(0.5) if "ac3" in kind and ch == 1 else 1
    n = min(len(ours), len(theirs))
    best = None
    for shift in (0, 1152 * 2, 1105 * 2, 529 * 2, 576 * 2):
        for a, b in ((ours, theirs[shift:]), (ours[shift:], theirs)):
            m = min(len(a), len(b), 60000); 
            if m < 40000: continue
            err = math.sqrt(sum((a[i] - max(-1, min(1, b[i] * gain))) ** 2 for i in range(8000, m)) / (m - 8000)); size = math.sqrt(sum(b[i] ** 2 for i in range(8000, m)) / (m - 8000))
            db = 20 * math.log10(max(err, 1e-9) / max(size * gain, 1e-9))
            if best is None or db < best[0]: best = (db, shift)
    return os.path.basename(f), len(ours) // 2, len(theirs) // 2, best
bad = 0
with concurrent.futures.ThreadPoolExecutor(6) as p:
    for name, a, b, best in p.map(run, cases):
        ok = best is not None and best[0] < -60
        bad += not ok
        print(("ok  " if ok else "BAD ") + f"{name:28} {a} {b} difference {best[0] if best else 0:.0f} dB, shift {best[1] if best else '-'}")
print("PASS" if not bad else f"FAIL: {bad} of {len(cases)}"); sys.exit(bad > 0)
