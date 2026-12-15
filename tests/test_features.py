import datetime
import os
import tempfile
import unittest
import wave

from codeverse import achievements, daily
from codeverse.content import is_region_unlocked, load_language_module, next_mission, unlocked_missions
from codeverse.progress import ACCENTS, ProgressStore, accent_unlocked
from codeverse.sandbox import run_code
from codeverse.templates import TEMPLATES
from codeverse.textshape import shape_line
from codeverse.validator import validate

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = load_language_module(os.path.join(ROOT, "content"), "python")


class StoreCase(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.store = ProgressStore(os.path.join(self.dir.name, "t.db"))

    def tearDown(self):
        self.store.close()
        self.dir.cleanup()


class ContentTests(unittest.TestCase):
    def test_regions_and_unlocking(self):
        self.assertEqual(len(DATA["regions"]), 10)
        self.assertEqual(len(DATA["missions"]), 22)
        for region in DATA["regions"]:
            self.assertTrue([m for m in DATA["missions"] if m["region"] == region["id"]], region["id"])
        self.assertTrue(is_region_unlocked(DATA["regions"][0], 0))
        self.assertFalse(is_region_unlocked(DATA["regions"][1], 1))
        self.assertEqual(len(unlocked_missions(DATA, 0)), 2)
        self.assertEqual(len(unlocked_missions(DATA, 22)), 22)

    def test_unlock_thresholds_match_mission_counts(self):
        total = 0
        for region in DATA["regions"]:
            self.assertEqual(region["unlock_after"], total)
            total += len([m for m in DATA["missions"] if m["region"] == region["id"]])

    def test_next_mission_walks_the_whole_game(self):
        done = set()
        for _ in range(22):
            m = next_mission(DATA, done)
            self.assertIsNotNone(m)
            done.add(m["id"])
        self.assertIsNone(next_mission(DATA, done))

    def test_recursion_and_class_requirements_enforced(self):
        fact = DATA["missions_by_id"]["func_03"]
        loop_version = "def factorial(n):\n    r = 1\n    for i in range(2, n + 1):\n        r *= i\n    return r"
        res = validate(fact, loop_version)
        self.assertEqual((res.passed, res.key), (False, "feedback.missing"))
        self.assertTrue(validate(fact, fact["solution"]).passed)

    def test_inheritance_mission_rejects_missing_override(self):
        m = DATA["missions_by_id"]["obj_02"]
        no_override = m["starter"] + "\nclass Scout(Robot):\n    pass\n"
        self.assertFalse(validate(m, no_override).passed)

    def test_inventory_boss_rejects_mutation(self):
        m = DATA["missions_by_id"]["master_02"]
        mutating = "def restock(inventory, item, amount):\n    inventory[item] = inventory.get(item, 0) + amount\n    return inventory"
        self.assertFalse(validate(m, mutating).passed)

    def test_templates_run(self):
        for name, code in TEMPLATES.items():
            res = run_code(code, stdin="Nex\n")
            self.assertEqual(res.exit_code, 0, "%s: %s" % (name, res.stderr))


class ProgressFeatureTests(StoreCase):
    def test_bonus_xp_is_idempotent_and_counts(self):
        self.assertEqual(self.store.add_bonus("daily:2026-12-12", 40), 40)
        self.assertEqual(self.store.add_bonus("daily:2026-12-12", 40), 0)
        self.assertEqual(self.store.total_xp(), 40)

    def test_streak(self):
        d = datetime.date(2026, 12, 10)
        self.assertEqual(self.store.touch_day(d), 1)
        self.assertEqual(self.store.touch_day(d), 1)
        self.assertEqual(self.store.touch_day(d + datetime.timedelta(days=1)), 2)
        self.assertEqual(self.store.touch_day(d + datetime.timedelta(days=2)), 3)
        self.assertEqual(self.store.touch_day(d + datetime.timedelta(days=5)), 1)

    def test_projects_survive_progress_reset(self):
        self.store.save_project("demo", "print(1)")
        self.store.save_project("demo", "print(2)")
        self.store.record_completion("origin_01", 50, 3)
        self.store.add_bonus("daily:x", 40)
        self.store.set_flag("lab_used")
        self.store.touch_day(datetime.date(2026, 12, 12))
        self.store.reset_progress()
        self.assertEqual((self.store.total_xp(), self.store.get_flag("lab_used"), self.store.streak()), (0, False, 0))
        self.assertEqual(self.store.load_project("demo"), "print(2)")
        self.assertEqual(self.store.project_names(), ["demo"])

    def test_accent_unlocks(self):
        self.assertTrue(accent_unlocked("cyan", 1))
        self.assertFalse(accent_unlocked("green", 2))
        self.assertTrue(accent_unlocked("purple", 5))
        self.assertEqual(len(ACCENTS), 5)


class AchievementTests(StoreCase):
    def test_unlock_once_and_by_rule(self):
        self.assertEqual(achievements.evaluate(self.store, DATA), [])
        self.store.record_completion("origin_01", 50, 3)
        first = achievements.evaluate(self.store, DATA)
        self.assertEqual(set(first), {"first_steps", "perfectionist"})
        self.assertEqual(achievements.evaluate(self.store, DATA), [])

    def test_flag_and_boss_achievements(self):
        self.store.set_flag("curious")
        self.store.set_flag("lang_switched")
        self.store.record_completion("func_01", 400, 1)  # level 3 starts at 400 XP
        got = set(achievements.evaluate(self.store, DATA))
        self.assertTrue({"curious", "polyglot", "boss_slayer", "level_3"} <= got)

    def test_every_achievement_has_text_in_both_languages(self):
        import json
        for lang in ("en", "fa"):
            loc = json.load(open(os.path.join(ROOT, "locales", lang + ".json"), encoding="utf-8"))
            for aid in achievements.ACHIEVEMENT_IDS:
                self.assertIn("ach.%s.name" % aid, loc)
                self.assertIn("ach.%s.desc" % aid, loc)


class DailyTests(unittest.TestCase):
    def test_deterministic_and_unlocked_only(self):
        day = datetime.date(2026, 12, 12)
        a = daily.daily_mission(DATA, 0, day)
        self.assertEqual(a, daily.daily_mission(DATA, 0, day))
        self.assertIn(a["id"], {"origin_01", "origin_02"})
        seen = {daily.daily_mission(DATA, 22, day + datetime.timedelta(days=i))["id"] for i in range(22)}
        self.assertEqual(len(seen), 22)


class AssetTests(unittest.TestCase):
    def test_fonts_are_real_ttf(self):
        for name in ("Regular", "Bold"):
            path = os.path.join(ROOT, "assets", "fonts", "Vazirmatn-%s.ttf" % name)
            self.assertGreater(os.path.getsize(path), 50000)
            with open(path, "rb") as f:
                self.assertEqual(f.read(4), b"\x00\x01\x00\x00")

    def test_audio_files_are_valid_wavs(self):
        files = [os.path.join("sfx", n + ".wav") for n in ("click", "success", "error", "achievement", "unlock")]
        files.append(os.path.join("music", "ambient.wav"))
        for rel in files:
            with wave.open(os.path.join(ROOT, "assets", rel)) as w:
                self.assertEqual((w.getnchannels(), w.getsampwidth()), (1, 2))
                self.assertGreater(w.getnframes(), 500)


class ShapingTests(unittest.TestCase):
    def test_code_tokens_survive_bidi(self):
        try:
            import arabic_reshaper  # noqa: F401
            import bidi  # noqa: F401
        except ImportError:
            self.skipTest("bidi libraries not installed")
        out = shape_line("تابع is_even(n) را بنویس")
        self.assertIn("is_even(n)", out)
        self.assertNotIn("\ue000", out)


if __name__ == "__main__":
    unittest.main()
