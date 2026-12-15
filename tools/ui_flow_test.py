"""Drives the real UI: solves a mission, checks rewards/toasts, runs the Lab, switches language.
Run with a display (or xvfb-run). Exits non-zero on the first failed expectation."""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
os.environ["KIVY_NO_ARGS"] = "1"
os.environ["CODEVERSE_DATA_DIR"] = tempfile.mkdtemp()
import main  # noqa: E402
from kivy.clock import Clock  # noqa: E402

app = main.CodeverseApp()
failures = []


def expect(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        failures.append(msg)


def wait_until(pred, then, timeout=15.0, waited=0.0):
    if pred() or waited >= timeout:
        then(pred())
        return
    Clock.schedule_once(lambda dt: wait_until(pred, then, timeout, waited + 0.2), 0.2)


def t1(_):
    app.open_mission("origin_01", "map")
    Clock.schedule_once(t2, 0.5)


def t2(_):
    scr = app.sm.get_screen("mission")
    scr.editor.text = 'print("nope")'
    scr.check()
    wait_until(lambda: not scr.busy, lambda ok: (expect("Expected" in scr.box.children[-1]._raw, "wrong answer shows expected/actual"), t3()))


def t3():
    scr = app.sm.get_screen("mission")
    scr.editor.text = app.content["missions_by_id"]["origin_01"]["solution"]
    scr.check()
    wait_until(lambda: app.store.completed_count() == 1, lambda ok: (
        expect(ok, "correct solution is recorded"),
        expect(app.store.total_xp() == 50, "XP awarded once (50)"),
        expect("first_steps" in app.store.unlocked_achievements(), "achievement unlocked"),
        expect(len(app._toasts) >= 1, "toast shown"),
        t4()))


def t4():
    scr = app.sm.get_screen("mission")
    scr.check()
    wait_until(lambda: not scr.busy, lambda ok: Clock.schedule_once(lambda dt: (
        expect(app.store.total_xp() == 50, "re-solving pays no extra XP"), t5()), 0.3))


def t5():
    for _ in range(5):
        app.sm.get_screen("mission").ask_nex()
    expect(app.store.get_flag("curious"), "level-5 hint sets curious flag, no XP penalty")
    expect(app.store.total_xp() == 50, "hints cost nothing")
    app.go("lab")
    Clock.schedule_once(t6, 0.5)


def t6(_):
    lab = app.sm.get_screen("lab")
    lab.editor.text = 'n = input()\nprint("Hi", n)'
    lab.stdin.text = "Nex\n"
    lab.run()
    wait_until(lambda: not lab.busy, lambda ok: (
        expect("Hi Nex" in "".join(w._raw for w in lab.box.children), "lab runs code with input"), t7(lab)))


def t7(lab):
    lab.editor.text = "while True: pass"
    lab.run()
    Clock.schedule_once(lambda dt: lab.cancel.set(), 0.8)
    wait_until(lambda: not lab.busy, lambda ok: (expect(lab.status._raw == app.tr("lab.stopped"), "lab stop works"), t8(lab)))


def t8(lab):
    lab.proj_name.text = "demo"
    lab.editor.text = "print(1)"
    lab.save_project()
    expect(app.store.load_project("demo") == "print(1)", "project saved")
    app.set_language("fa", user=True)
    app.go("hub")
    Clock.schedule_once(t9, 0.5)


def t9(_):
    expect(app.loc.rtl and app.store.get_setting("language") == "fa", "language switch persists")
    expect(app.store.get_flag("lang_switched"), "polyglot flag set")
    for name in ("map", "learn", "profile", "settings", "hub"):
        app.go(name)
    expect(True, "all screens open in Persian without errors")
    app.stop()


Clock.schedule_once(t1, 1.0)
app.run()
print("FAILED: %d" % len(failures) if failures else "ALL UI FLOW CHECKS PASSED")
sys.exit(1 if failures else 0)
