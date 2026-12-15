import os
import tempfile
import threading
import time
import sys
import unittest

from codeverse import hints, progress
from codeverse.content import load_language_module
from codeverse.feedback import render_feedback
from codeverse.i18n import Localizer
from codeverse.sandbox import run_code
from codeverse.validator import validate

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = load_language_module(os.path.join(ROOT, "content"), "python")
LOC = Localizer(os.path.join(ROOT, "locales"))


class SandboxTests(unittest.TestCase):
    def test_print_and_input(self):
        r = run_code("print(input().upper())", stdin="hi\n")
        self.assertEqual((r.stdout, r.exit_code), ("HI\n", 0))

    def test_infinite_loop_times_out(self):
        r = run_code("while True: pass", timeout=1)
        self.assertTrue(r.timed_out)
        self.assertLess(r.duration, 3)

    def test_cancel(self):
        ev = threading.Event()
        threading.Timer(0.3, ev.set).start()
        r = run_code("while True: pass", timeout=10, cancel=ev)
        self.assertTrue(r.cancelled)

    def test_no_file_access(self):
        r = run_code('open("/etc/passwd")')
        self.assertNotEqual(r.exit_code, 0)
        self.assertIn("NameError", r.stderr)

    def test_blocked_imports(self):
        for mod in ("os", "subprocess", "sys", "socket"):
            r = run_code("import %s" % mod)
            self.assertNotEqual(r.exit_code, 0, mod)
            self.assertIn("not available", r.stderr)

    def test_allowed_import(self):
        self.assertEqual(run_code("import math\nprint(math.sqrt(16))").stdout, "4.0\n")

    @unittest.skipIf(sys.platform == "win32", "memory limit needs POSIX resource module")
    def test_memory_limit(self):
        r = run_code("x = [0] * (10 ** 9)", memory_mb=128)
        self.assertNotEqual(r.exit_code, 0)
        self.assertIn("MemoryError", r.stderr)

    def test_output_flood_is_capped(self):
        r = run_code('while True: print("x" * 1000)', timeout=3)
        self.assertTrue(r.timed_out or r.exit_code != 0)
        self.assertLessEqual(len(r.stdout), 20000)

    def test_traceback_hides_runner_internals(self):
        r = run_code("x = 1\nprint(y)")
        self.assertIn("line 2", r.stderr)
        self.assertNotIn("runner.py", r.stderr)


@unittest.skipIf(sys.platform == "win32", "fork backend is POSIX (Android/Linux) only")
class ForkSandboxTests(SandboxTests):
    """Same checks, but through the os.fork() backend that Android uses."""

    def setUp(self):
        self._old = os.environ.get("CODEVERSE_SANDBOX")
        os.environ["CODEVERSE_SANDBOX"] = "fork"

    def tearDown(self):
        if self._old is None:
            os.environ.pop("CODEVERSE_SANDBOX", None)
        else:
            os.environ["CODEVERSE_SANDBOX"] = self._old

    def test_validator_works_through_fork(self):
        for mid in ("origin_01", "logic_01", "obj_02", "master_02"):
            m = DATA["missions_by_id"][mid]
            self.assertTrue(validate(m, m["solution"]).passed, mid)
        self.assertFalse(validate(DATA["missions_by_id"]["origin_01"], 'print("x")').passed)

    def test_parent_process_is_untouched(self):
        run_code("x = 1")
        self.assertEqual(run_code("print(2)").stdout, "2\n")


class ValidatorTests(unittest.TestCase):
    def test_every_reference_solution_passes(self):
        for m in DATA["missions"]:
            res = validate(m, m["solution"])
            self.assertTrue(res.passed, "%s: %s %s" % (m["id"], res.key, res.params))

    def test_every_starter_fails(self):
        for m in DATA["missions"]:
            self.assertFalse(validate(m, m["starter"]).passed, m["id"])

    def test_alternative_solutions_accepted(self):
        by = DATA["missions_by_id"]
        alts = {
            "logic_01": "def is_even(n):\n    return not n & 1",
            "loop_01": "i = 1\nwhile i <= 5:\n    print(i)\n    i += 1",
            "coll_01": "def longest(words):\n    best = ''\n    for w in words:\n        if len(w) > len(best):\n            best = w\n    return best",
            "data_01": "n = input()\nprint(f'Welcome, {n}!')",
        }
        for mid, code in alts.items():
            res = validate(by[mid], code)
            self.assertTrue(res.passed, "%s: %s %s" % (mid, res.key, res.params))

    def test_feedback_kinds(self):
        by = DATA["missions_by_id"]
        self.assertEqual(validate(by["origin_01"], "print(").key, "feedback.syntax")
        self.assertEqual(validate(by["loop_01"], "print(1)").key, "feedback.missing")
        self.assertEqual(validate(by["loop_01"], "while True: pass").key, "feedback.timeout")
        self.assertEqual(validate(by["origin_02"], by["origin_02"]["starter"]).key, "feedback.runtime")
        self.assertEqual(validate(by["logic_01"], "x = 1").key, "feedback.no_function")
        self.assertEqual(validate(by["logic_01"], "def is_even(n):\n    return True").key, "feedback.wrong_return")
        self.assertEqual(validate(by["origin_01"], 'print("nope")').key, "feedback.wrong_output")

    def test_hidden_test_does_not_leak_expected_value(self):
        m = DATA["missions_by_id"]["logic_01"]
        res = validate(m, "def is_even(n):\n    return True")
        self.assertEqual(res.key, "feedback.wrong_return")  # visible test fails with details
        res2 = validate(m, "def is_even(n):\n    return n % 2 == 0 and n != 0")
        self.assertEqual(res2.key, "feedback.hidden_fail")
        self.assertNotIn("expected", res2.params)


class LocalizationTests(unittest.TestCase):
    def test_locale_key_parity(self):
        en, fa = LOC._load("en"), LOC._load("fa")
        self.assertEqual(set(en), set(fa))

    def test_rtl_flags_and_fallback(self):
        LOC.set_language("fa")
        self.assertTrue(LOC.rtl)
        self.assertEqual(LOC.t("missing.key"), "missing.key")
        LOC.set_language("en")
        self.assertFalse(LOC.rtl)

    def test_all_content_is_bilingual_and_keys_exist(self):
        en = LOC._load("en")
        for m in DATA["missions"]:
            for f in ("title", "description", "hint"):
                self.assertTrue(m[f]["en"] and m[f]["fa"], (m["id"], f))
            self.assertIn("concept." + m["concept"], en)
        for r in DATA["regions"]:
            self.assertTrue(r["name"]["en"] and r["name"]["fa"])
        for key in hints.ERROR_KEYS.values():
            self.assertIn(key, en)

    def test_format_placeholders_match_between_languages(self):
        import re
        en, fa = LOC._load("en"), LOC._load("fa")
        for k, v in en.items():
            if isinstance(v, str):
                self.assertEqual(set(re.findall(r"{(\w+)}", v)), set(re.findall(r"{(\w+)}", fa[k])), k)

    def test_runtime_feedback_is_explained_in_both_languages(self):
        res = validate(DATA["missions_by_id"]["origin_02"], DATA["missions_by_id"]["origin_02"]["starter"])
        for lang in ("en", "fa"):
            LOC.set_language(lang)
            self.assertIn(LOC.t("err.name"), render_feedback(LOC, res))
        LOC.set_language("en")


class HintTests(unittest.TestCase):
    def test_five_levels(self):
        m = DATA["missions_by_id"]["logic_02"]
        titles = [hints.get_hint(m, n, LOC)[0] for n in range(1, 6)]
        self.assertEqual(len(set(titles)), 5)
        self.assertIsNone(hints.get_hint(m, 3, LOC)[2])
        self.assertEqual(hints.get_hint(m, 5, LOC)[2], m["solution"])

    def test_error_analysis(self):
        self.assertEqual(hints.explain_error("Traceback...\nNameError: name 'x' is not defined"), "err.name")
        self.assertEqual(hints.explain_error("IndentationError: bad"), "err.indent")
        self.assertEqual(hints.explain_error(""), "err.generic")


class ProgressTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.dir.name, "t.db")
        self.stores = []

    def open_store(self):
        store = progress.ProgressStore(self.path)
        self.stores.append(store)
        return store

    def tearDown(self):
        for store in self.stores:
            store.close()
        self.dir.cleanup()

    def test_levels(self):
        self.assertEqual(progress.level_for_xp(0), 1)
        self.assertEqual(progress.level_for_xp(99), 1)
        self.assertEqual(progress.level_for_xp(100), 2)
        self.assertEqual(progress.level_for_xp(400), 3)
        self.assertEqual(progress.level_progress(150), (2, 50, 300))

    def test_xp_paid_once_stars_keep_best(self):
        s = self.open_store()
        self.assertEqual(s.record_completion("a", 50, 1), 50)
        self.assertEqual(s.record_completion("a", 50, 3), 0)
        self.assertEqual((s.total_xp(), s.stars("a"), s.completed_count()), (50, 3, 1))

    def test_persistence_and_reset_keeps_language(self):
        s = self.open_store()
        s.set_setting("language", "fa")
        s.record_completion("a", 70, 2)
        s2 = self.open_store()
        self.assertEqual((s2.get_setting("language"), s2.total_xp()), ("fa", 70))
        s2.reset_progress()
        self.assertEqual((s2.total_xp(), s2.get_setting("language")), (0, "fa"))

    def test_stars_ignore_hints(self):
        self.assertEqual(progress.stars_for("a\nb", 2), 3)
        self.assertEqual(progress.stars_for("a\nb\nc\nd", 2), 2)
        self.assertEqual(progress.stars_for("\n".join("x" * 7), 2), 1)


if __name__ == "__main__":
    unittest.main()
