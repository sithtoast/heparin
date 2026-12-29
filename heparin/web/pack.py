"""Puts the pages into the program: writes `src/web.blood` from the files here. Run it after changing one of them, and also after
changing the version of Blood or of a package: it writes `src/made.blood`, too."""
import base64, os
import letters, made
here = os.path.dirname(os.path.abspath(__file__))
out = ["/// The pages. `web/pack.py` makes this file from those in `web`, so change them there.", "namespace heparin.web", ""]
for name, file in (("WATCH", "watch.html"), ("MANAGE", "channels.html"), ("SETTINGS", "settings.html"), ("MINE", "mine.html"), ("CATEGORY", "category.html"), ("CATEGORY_JS", "category.js"), ("TITLES_JS", "titles.js"), ("LOG", "log.html"), ("RECORDINGS", "recordings.html"), ("GUIDE", "guide.html"), ("GUIDE_JS", "guide.js"), ("SHOWS_JS", "shows.js"), ("COMMON_JS", "common.js"), ("WATCH_JS", "watch.js"), ("MANAGE_JS", "channels.js"), ("SETTINGS_JS", "settings.js"), ("MINE_JS", "mine.js"), ("LOG_JS", "log.js"), ("RECORDINGS_JS", "recordings.js"), ("STYLE", "style.css"), ("MANIFEST", "app.webmanifest")):
    text = open(os.path.join(here, file), encoding="utf-8").read()
    assert '"##' not in text, file
    out += [f'pub const {name}: str = r##"{text}"##', ""]
out += ["/// `icon.png`, as Base64.", f'pub const ICON: str = "{base64.b64encode(open(os.path.join(here, "icon.png"), "rb").read()).decode()}"', ""]
out += ["/// The guide channel's letters as a font, as Base64.", f'pub const LETTERS: str = "{base64.b64encode(letters.make()).decode()}"', ""]
open(os.path.join(here, "..", "src", "web.blood"), "w", encoding="utf-8").write("\n".join(out))
made.write()
