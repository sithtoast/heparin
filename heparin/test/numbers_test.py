"""Tests numbers from a provider's list: PDFs of different makes and broken ones, finding the channels, setting the numbers, and going back. Then changing many names at once."""
import json, os, random, subprocess, tempfile, time, urllib.error, urllib.request, zlib
from provider import HEPARIN, Checks, Heparin
D = tempfile.mkdtemp(prefix="heparin-numbers-"); check = Checks()

# What the provider's list says, in two columns.
LIST = [(2, "KTVU Fox"), (35, "ESPN"), (36, "ESPN2"), (48, "A&E"), (60, "Discovery"), (114, "BBC America"), (206, "Télé Québec"), (300, "Quilts")]
OURS = ["US: ESPN HD", "US: ESPN 2 HD", "A&E", "Discovery Channel", "BBC America FHD", "Télé Québec", "Channel 7", "Boats"]
WANT = {"US: ESPN HD": "35", "US: ESPN 2 HD": "36", "A&E": "48", "Discovery Channel": "60", "BBC America FHD": "114", "Télé Québec": "206"}

def pdf(objects, packed=(), trailer="/Root 1 0 R"):
    """A PDF file of numbered objects, some of them packed together as newer programs do it."""
    out = b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n"; at = {}
    for n, body in objects.items():
        if n in packed: continue
        at[n] = len(out); out += b"%d 0 obj\n" % n + body + b"\nendobj\n"
    if packed:
        head, inside = b"", b""
        for n in packed: head += b"%d %d " % (n, len(inside)); inside += objects[n] + b" "
        out += b"900 0 obj\n" + stream(head + inside, b"/Type /ObjStm /N %d /First %d" % (len(packed), len(head))) + b"\nendobj\n"
    x = len(out); out += b"xref\n0 1\n0000000000 65535 f \n" + b"".join(b"%d 1\n%010d 00000 n \n" % (n, a) for n, a in at.items())
    return out + b"trailer\n<< " + trailer.encode() + b" >>\nstartxref\n%d\n%%%%EOF\n" % x
def stream(d, more=b"", pack=True):
    if pack: d = zlib.compress(d); more += b" /Filter /FlateDecode"
    return b"<< /Length %d %s >>\nstream\n" % (len(d), more) + d + b"\nendstream"
def pages(font, content, page=b"", **more):
    o = {1: b"<< /Type /Catalog /Pages 2 0 R >>", 2: b"<< /Type /Pages /Kids [3 0 R] /Count 1 /Resources << /Font << /F1 5 0 R >> >> >>",
         3: b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R " + page + b">>", 4: stream(content), 5: font}
    return o
def spot(i): return 60 + 280 * (i // 4), 700 - 20 * (i % 4)
def quoted(s): return b"(" + s.encode("cp1252").replace(b"\\", b"\\\\").replace(b"(", b"\\(") + b")"
HELVETICA = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"

def simple():
    c = b"BT /F1 16 Tf 60 750 Td (Channel guide, January 2026) Tj ET\n"
    for i, (n, name) in enumerate(LIST): x, y = spot(i); c += b"BT /F1 10 Tf %d %d Td (%d) Tj 40 0 Td " % (x, y, n) + quoted(name) + b" Tj ET\n"
    return pdf(pages(HELVETICA, c))
def pieces():
    """Letters in small pieces, spaces only as gaps, in a form, and objects that are packed together."""
    c = b"BT /F1 1 Tf\n"
    for i, (n, name) in enumerate(LIST):
        x, y = spot(i); c += b"9 0 0 9 %d %d Tm [(%d) -2500 " % (x, y, n)
        for w, word in enumerate(name.split()): c += (b"-300 " if w else b"") + b" 20 ".join(quoted(ch) for ch in word) + b" "
        c += b"] TJ\n"
    o = pages(HELVETICA, b"q 1 0 0 1 0 0 cm /X1 Do Q", b"/Resources << /XObject << /X1 6 0 R >> /Font << /F1 5 0 R >> >> ")
    o[6] = stream(c + b"ET", b"/Type /XObject /Subtype /Form /BBox [0 0 612 792] /Matrix [1 0 0 1 5 5]")
    return pdf(o, packed=(1, 2, 3, 5))
def codes(ways="table"):
    """Letters only by codes of the font's own, as most programs write them."""
    letters = sorted({ch for n, name in LIST for ch in f"{n} {name}"}); code = {ch: i + 3 for i, ch in enumerate(letters)}
    show = lambda s: b"<" + b"".join(b"%04x" % code[ch] for ch in s) + b">"
    c = b"BT /F1 10 Tf\n" + b"".join(b"1 0 0 1 %d %d Tm %s Tj 1 0 0 1 %d %d Tm %s Tj\n" % (*spot(i), show(str(n)), spot(i)[0] + 40, spot(i)[1], show(name)) for i, (n, name) in enumerate(LIST)) + b"ET"
    o = pages(b"<< /Type /Font /Subtype /Type0 /BaseFont /AAAAAA+Some /Encoding /Identity-H /DescendantFonts [6 0 R]" + (b" /ToUnicode 7 0 R >>" if ways == "table" else b" >>"), c)
    o[6] = b"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /AAAAAA+Some /DW 1000 /W [3 [" + b" ".join(b"550" for _ in letters) + b"]] >>"
    if ways == "table":
        k = [b"<%04x> <%04x>" % (code[ch], ord(ch)) for ch in letters]
        o[7] = stream(b"/CIDInit /ProcSet findresource begin begincmap 1 begincodespacerange <0000> <ffff> endcodespacerange\n%d beginbfchar\n" % len(k) + b"\n".join(k) + b"\nendbfchar endcmap end")
    return pdf(o, packed=(1, 2, 3, 5, 6))
def glyphs():
    """Names of letters in place of codes, and a page that's turned."""
    names = {" ": "space", "&": "ampersand", "é": "eacute", **{str(i): n for i, n in enumerate("zero one two three four five six seven eight nine".split())}}
    letters = sorted({ch for n, name in LIST for ch in f"{n} {name}"}); code = {ch: i + 1 for i, ch in enumerate(letters)}
    show = lambda s: b"(" + b"".join(b"\\%03o" % code[ch] for ch in s) + b")"
    c = b"BT /F1 10 Tf\n" + b"".join(b"0 1 -1 0 %d %d Tm %s Tj 0 40 -40 0 %d %d Tm\n0 1 -1 0 %d %d Tm %s Tj\n" % (700 - spot(i)[1], spot(i)[0], show(str(n)), 0, 0, 700 - spot(i)[1], spot(i)[0] + 40, show(name)) for i, (n, name) in enumerate(LIST)) + b"ET"
    f = b"<< /Type /Font /Subtype /TrueType /BaseFont /B /FirstChar 1 /LastChar %d /Widths [" % len(letters) + b"550 " * len(letters) + b"] /Encoding << /Differences [1 " + b" ".join(b"/" + names.get(ch, ch).encode() for ch in letters) + b"] >> >>"
    return pdf(pages(f, c, b"/Rotate 90 "))

entries = "".join(f'#EXTINF:-1 tvg-id="i{i}",{n}\nhttp://127.0.0.1:9/{i}.ts\n' for i, n in enumerate(OURS)); open(D + "/list.m3u", "w").write("#EXTM3U\n" + entries)
s = Heparin(D, playlist=D + "/list.m3u")
def post(path, body, kind="application/json", **head):
    r = urllib.request.Request(f"http://127.0.0.1:{s.port}{path}", body if isinstance(body, bytes) else json.dumps(body).encode(), {"Content-Type": kind, **head})
    try:
        with urllib.request.urlopen(r, timeout=30) as u: return u.status, u.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode().strip()
    except OSError as e: return 0, str(e)
def result(answer):
    if answer[0] != 200: return {"why": answer}
    n = json.loads(answer[1])["job"]
    for _ in range(600):
        g = json.loads(s.get(f"/api/numbers?{n}")[1])
        if not g.get("busy"): return g
        time.sleep(0.05)
    return {"why": "never done"}
def read(data): return result(post("/api/numbers/pdf", data, "application/pdf"))
def find(text, **more): return result(post("/api/numbers/find", {"text": text, **more}))
def listed(): return json.loads(s.get("/api/channels?all")[1])
def numbers(): return {c["name"]: c["number"] for c in listed()["channels"]}
def named(found): ids = {c["id"]: c["name"] for c in listed()["channels"]}; return {ids[m["id"]]: m["number"] for m in found.get("matches", [])}
try:
    s.ready(); before = numbers()
    kinds = {"a simple one": simple(), "in pieces, packed": pieces(), "codes with a table": codes(), "names of letters, turned": glyphs()}
    open(D + "/l.txt", "w").write("Channels\n\n" + "".join(f"{n:<6}{name}\n" for n, name in LIST))
    mac = subprocess.run(["/usr/sbin/cupsfilter", "-i", "text/plain", "-m", "application/pdf", D + "/l.txt"], capture_output=True).stdout if os.path.exists("/usr/sbin/cupsfilter") else b""
    if mac.startswith(b"%PDF"): kinds["made by this Mac"] = mac
    else: print("SKIPPED the one made by this Mac")
    for what, data in kinds.items():
        got = read(data); f = find(got.get("text", "")); check(f"a PDF, {what}", named(f) == WANT, (got.get("why"), got.get("text", "")[:300], named(f)) if named(f) != WANT else f["way"])
    joined = pdf(pages(HELVETICA.replace(b"WinAnsi", b"MacRoman"), b"BT /F1 10 Tf 60 700 Td (72  Sci-\xdf\xde T\x8el\x8e) Tj ET")); got = read(joined); check("letters joined into one, as Macs do it", got["text"].split() == ["72", "Sci-flfi", "Télé"], got)
    check("the file isn't kept", not os.path.exists(D + "/tv-data/numbers.pdf"))
    left = [(l["number"], l["name"]) for l in f["left"]]; check("what isn't among the channels", ("300", "Quilts") in left, left)

    for what, data, word in [("not a PDF", b"hello", "isn't a PDF"), ("protected", simple().replace(b"/Root 1 0 R", b"/Root 1 0 R /Encrypt 9 0 R"), "protected"),
        ("only pictures", pdf(pages(HELVETICA, b"q 612 0 0 792 0 0 cm /I Do Q")), "only pictures"), ("codes without a table", codes("none"), "told apart"), ("cut off", simple()[:40], "damaged")]:
        got = read(data); check(f"says why, {what}", word in str(got.get("why")), got)
    loop = pages(HELVETICA, b"/X1 Do", b"/Resources << /XObject << /X1 6 0 R >> >> "); loop[6] = stream(b"/X1 Do /X1 Do", b"/Subtype /Form"); loop[2] = b"<< /Type /Pages /Kids [3 0 R 2 0 R] >>"
    t = time.time(); got = read(pdf(loop)); check("one that goes round in circles", "why" in got and time.time() - t < 5, (got, round(time.time() - t, 2)))
    bomb = pages(HELVETICA, b""); bomb[4] = stream(b"\0" * 200_000_000); t = time.time(); got = read(pdf(bomb)); check("one that unpacks to 200 MB", "why" in got and time.time() - t < 45, (got, round(time.time() - t, 1)))
    rnd = random.Random(7); odd = 0; t = time.time()
    for i in range(60):
        d = bytearray(list(kinds.values())[i % len(kinds)])
        for _ in range(rnd.choice([1, 5, 40])): d[rnd.randrange(9, len(d))] = rnd.randrange(256)
        if i % 3 == 0: del d[rnd.randrange(len(d) // 2, len(d)):]
        open(D + "/x.pdf", "wb").write(d); p = subprocess.run([HEPARIN, "_numbers"], input=json.dumps({"file": D + "/x.pdf"}), capture_output=True, text=True, timeout=45)
        if p.returncode or not p.stdout.startswith("{"): odd += 1; keep = f"{D}/odd{i}.pdf"; open(keep, "wb").write(d); print("     ", i, p.returncode, p.stderr.strip()[-300:])
    check("60 damaged ones, and none ends it badly", odd == 0, f"{time.time() - t:.0f} s")
    check("still there after all that", s.p.poll() is None and s.get("/")[0] == 200)

    code, why = post("/api/numbers/pdf", b"x" * (20971520 + 1), "application/pdf"); check("too big", code in (0, 413), code)
    check("other kinds and other sites aren't let in", post("/api/numbers/pdf", simple(), "text/plain")[0] == 403 and post("/api/numbers/pdf", simple(), "application/pdf", Origin="http://elsewhere.example")[0] == 403)
    check("someone else's answer isn't given out", "why" in json.loads(s.get("/api/numbers?99999")[1]))

    two = "Name,SD,HD\nESPN,35,1035\nA&E,48,1048\nBBC America,114,1114\n"; f = find(two); g = find(two, pick=1)
    check("a table with SD and HD", named(f) == {"US: ESPN HD": "35", "A&E": "48", "BBC America FHD": "114"} and f["several"] == 2 and set(named(g).values()) == {"1035", "1048", "1114"}, (f, named(g)))
    check("nothing in it", find("hello\nthere")["entries"] == 0 and numbers() == before)

    ids = {c["name"]: c["id"] for c in listed()["channels"]}; put = lambda **k: post("/api/numbers", {"numbers": [{"id": ids[n.replace("_", " ")], "number": v} for n, v in k.items()]})
    check("the first ones have their numbers by order", before["US: ESPN HD"] == "1" and not listed()["numbers_before"], before)
    post("/api/move", {"id": ids["Boats"], "number": "35"}); was = numbers(); check("one has a number that will be taken", was["Boats"] == "35", was)
    for what, k in {"one that isn't a number": {"Boats": "x"}, "the same twice": {"Boats": "5", "Channel_7": "5"}, "none": {}}.items(): check(f"refused, {what}", put(**k)[0] == 400 and numbers() == was)
    code, why = post("/api/numbers", {"numbers": [{"id": ids[n], "number": v} for n, v in WANT.items()]}); after = numbers()
    check("set", code == 200 and {n: after[n] for n in WANT} == WANT and len(set(after.values())) == len(after), (why, after))
    check("in the playlist, too", 'tvg-chno="114"' in s.get("/playlist.m3u")[1].decode())
    post("/api/edit", {"ids": [ids["Channel 7"]], "name": "Seven"}); s.p.terminate(); s.p.wait(10); s.begin(); s.ready()
    check("they stay after a new start", {n: numbers()[n] for n in WANT} == WANT and listed()["numbers_before"])
    code, why = post("/api/numbers/back", {}); back = numbers(); check("and back, without losing another change", code == 200 and back == {("Seven" if n == "Channel 7" else n): v for n, v in was.items()} and not listed()["numbers_before"], (why, back))
    check("nothing to go back to any more", post("/api/numbers/back", {})[0] == 400 and numbers() == back)
    names = lambda: {c["id"]: c["name"] for c in listed()["channels"]}; old = names(); set_ = lambda *k: post("/api/names", {"names": [{"id": i, "name": n} for i, n in k]})
    check("several names at once", set_((ids["US: ESPN HD"], "ESPN HD"), (ids["US: ESPN 2 HD"], "ESPN 2 HD"))[0] == 200 and names() == {**old, ids["US: ESPN HD"]: "ESPN HD", ids["US: ESPN 2 HD"]: "ESPN 2 HD"} and listed()["names_before"] and "US: ESPN" not in s.get("/playlist.m3u")[1].decode())
    check("names that can't be", set_((ids["Boats"], " "))[0] == 400 and set_(("nobody", "X"))[0] == 400 and set_()[0] == 400 and names()[ids["Boats"]] == "Boats")
    check("a list finds them under both names", len(find("35 ESPN\n36 ESPN 2\n")["matches"]) == 2)
    check("the names go back, and one changed before stays", post("/api/names/back", {})[0] == 200 and names() == old and "Seven" in old.values() and not listed()["names_before"] and post("/api/names/back", {})[0] == 400)
    end = time.time() + 15
    while s.children() and time.time() < end: time.sleep(0.2)  # The Mac's own helper that keeps recordings out of backups takes a moment.
    check("nothing is left running", not s.children(), s.children())
finally: s.p.terminate()
check.end(D)
