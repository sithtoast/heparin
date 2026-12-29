"""Writes `src/made.blood`: which Blood the program is made with, and which packages are in it. `pack.py` does it along with the pages,
since a program can't ask that itself. `test/settings_test.py` says when it's not true any more."""
import json, os, re, shutil, subprocess
here = os.path.dirname(os.path.abspath(__file__)); top = os.path.realpath(os.path.join(here, "..", ".."))
# These are only for Heparin. The others are packages for any program.
PARTS = {"heparin", "relay", "films"}

def packages():
    """All that `heparin` needs, also by way of others: name to version."""
    text = {}
    for folder in re.findall(r'"([^"]+)"', open(os.path.join(top, "workspace.blood")).read()):
        t = open(os.path.join(top, folder, "package.blood")).read(); text[re.search(r'^    name: "([^"]+)"', t, re.M)[1]] = t
    found, next = {}, ["heparin"]
    while next:
        n = next.pop()
        if n in found: continue
        found[n] = re.search(r'^    version: "([^"]+)"', text[n], re.M)[1]
        next += re.findall(r'Dep \{\s*name: "([^"]+)"', text[n])
    return found

def made():
    blood = shutil.which("blood") or os.path.expanduser("~/.blood/bin/blood")
    said = subprocess.run([blood, "--version"], cwd=top, capture_output=True, text=True, check=True).stdout
    all = sorted(packages().items())
    return {"blood": re.match(r"blood (\S+)", said)[1], "packages": [list(x) for x in all if x[0] not in PARTS], "parts": [list(x) for x in all if x[0] in PARTS - {"heparin"}]}

def write():
    m = made(); line = f"Blood {m['blood']}, " + ", ".join(" ".join(x) for x in m["packages"] + m["parts"])
    open(os.path.join(here, "..", "src", "made.blood"), "w").write("\n".join([
        "/// What this program is made with. `web/made.py` writes this file, and `web/pack.py` calls that.", "namespace heparin", "",
        "/// As JSON, for the Settings page.", f'pub const MADE: str = r##"{json.dumps(m, separators=(",", ":"))}"##', "",
        "/// In a line, for the log.", f'pub const MADE_WITH: str = "{line}"', ""]))
if __name__ == "__main__": write()
