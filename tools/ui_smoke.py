"""Opens every screen in English and Persian and saves screenshots to ./screenshots.

Usage: python tools/ui_smoke.py        (works on a normal desktop; on Linux CI use xvfb-run)
Uses a throw-away data folder, so your real progress is untouched.
"""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
os.environ["KIVY_NO_ARGS"] = "1"
DATA = tempfile.mkdtemp()
os.environ["CODEVERSE_DATA_DIR"] = DATA

from codeverse.progress import ProgressStore  # noqa: E402

store = ProgressStore(os.path.join(DATA, "codeverse.db"))
for mid, xp, stars in (("origin_01", 50, 3), ("origin_02", 60, 2), ("data_01", 70, 3), ("data_02", 80, 1)):
    store.record_completion(mid, xp, stars)
store.unlock("first_steps")
store.set_setting("lab_code", 'name = input("Name: ")\nfor i in range(3):\n    print("Hi", name, i)\n')
store.close()

import main  # noqa: E402  (must come first: it sets the window size)
from kivy.clock import Clock  # noqa: E402
from kivy.core.window import Window  # noqa: E402

OUT = os.path.join(ROOT, "screenshots")
os.makedirs(OUT, exist_ok=True)
STEPS = [("hub", None), ("map", None), ("mission", "logic_01"), ("lab", None), ("learn", None),
         ("profile", None), ("settings", None)]
app = main.CodeverseApp()
plan = [(lang, s) for lang in ("en", "fa") for s in STEPS]


def step(i):
    if i >= len(plan):
        app.stop()
        return
    lang, (screen, mission) = plan[i]
    if app.loc.lang != lang:
        app.set_language(lang)
    if screen == "mission":
        app.open_mission(mission, "map")
    else:
        app.go(screen)
    Clock.schedule_once(lambda dt: snap(i), 0.6)


def snap(i):
    lang, (screen, _) = plan[i]
    path = Window.screenshot(name=os.path.join(OUT, "tmp.png"))
    os.replace(path, os.path.join(OUT, "%s_%s.png" % (lang, screen)))
    Clock.schedule_once(lambda dt: step(i + 1), 0.1)


Clock.schedule_once(lambda dt: step(0), 1.0)
app.run()
print("screenshots saved to", OUT)
