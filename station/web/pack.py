"""Puts the pages into the program: writes `src/web.blood` from the files here. Run it after changing one of them."""
import os
here = os.path.dirname(os.path.abspath(__file__))
out = ["/// The pages. `web/pack.py` makes this file from those in `web`, so change them there.", "namespace station.web", ""]
for name, file in (("WATCH", "watch.html"), ("MANAGE", "channels.html"), ("SETTINGS", "settings.html"), ("LOG", "log.html"), ("RECORDINGS", "recordings.html"), ("COMMON_JS", "common.js"), ("WATCH_JS", "watch.js"), ("MANAGE_JS", "channels.js"), ("SETTINGS_JS", "settings.js"), ("LOG_JS", "log.js"), ("RECORDINGS_JS", "recordings.js"), ("STYLE", "style.css")):
    text = open(os.path.join(here, file), encoding="utf-8").read()
    assert '"##' not in text, file
    out += [f'pub const {name}: str = r##"{text}"##', ""]
open(os.path.join(here, "..", "src", "web.blood"), "w", encoding="utf-8").write("\n".join(out))
