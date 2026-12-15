"""All screens. Every screen is rebuilt on entry so language/accent changes apply immediately."""
import datetime
import threading

from kivy.clock import Clock
from kivy.metrics import dp, sp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.screenmanager import Screen
from kivy.uix.slider import Slider
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from codeverse import achievements, daily
from codeverse.content import is_region_unlocked, next_mission, region_missions
from codeverse.feedback import render_feedback
from codeverse.hints import MAX_LEVEL, get_hint
from codeverse.progress import ACCENTS, accent_unlocked, level_for_xp, level_progress, stars_for
from codeverse.sandbox import run_code
from codeverse.templates import TEMPLATES
from codeverse.textshape import shape
from codeverse.validator import validate
from ui.widgets import (CODE_FONT, NeonButton, NexAvatar, Panel, PanelButton, SpaceBackground, StarRow, T,
                        XPBar, LevelBadge, app, card, col, mirror, row, scroll_col, set_accent)

try:
    from kivy.uix.codeinput import CodeInput
    from pygments.lexers import PythonLexer
    from pygments.style import Style
    from pygments.token import Comment, Keyword, Name, Number, Operator, String, Token

    class CodeverseStyle(Style):
        background_color = "#0F1530"
        default_style = ""
        styles = {Token: "#F8FAFC", Comment: "italic #64748B", Keyword: "bold #EC4899", Name.Builtin: "#22D3EE",
                  Name.Function: "#34D399", Name.Class: "#34D399", String: "#FBBF24", Number: "#A78BFA",
                  Operator: "#94A3B8"}
except Exception:  # pygments missing: plain editor
    CodeInput = None


def code_editor(text=""):
    kw = dict(text=text, font_name=CODE_FONT, font_size=sp(15 * app().font_scale), multiline=True,
              auto_indent=True, cursor_color=col("accent"), padding=[dp(10), dp(10)])
    if CodeInput is not None:
        ed = CodeInput(lexer=PythonLexer(), **kw)
        ed.style = CodeverseStyle
        ed.background_color = (0.06, 0.08, 0.19, 1)
    else:
        ed = TextInput(background_color=col("surface"), foreground_color=col("text"), **kw)
    try:
        ed.base_direction = "ltr"
        ed.keyboard_suggestions = False  # predictive text breaks code on phones
    except Exception:
        pass
    return ed


class Page(Screen):
    def on_pre_enter(self, *args):
        self.clear_widgets()
        root = FloatLayout()
        root.add_widget(SpaceBackground())
        self.body = BoxLayout(orientation="vertical", padding=[dp(14), dp(12), dp(14), dp(10)], spacing=dp(10))
        root.add_widget(self.body)
        self.add_widget(root)
        self.build(self.body)

    def topbar(self, body, title, back="hub"):
        a = app()
        btn = NeonButton(a.tr("nav.back"), tone="sub", solid=False, height=44)
        btn.size_hint_x, btn.width = None, dp(96)
        btn.bind(on_press=lambda *_: a.go(back))
        t = T(title, 20, "accent", True, fit=False, valign="middle")
        body.add_widget(row(btn, t, size_hint_y=None, height=dp(44), spacing=dp(10)))


# ---------------------------------------------------------------- hub
class HubScreen(Page):
    def build(self, body):
        a = app()
        xp = a.store.total_xp()
        level, into, need = level_progress(xp)
        sv, box = scroll_col()
        body.add_widget(sv)
        box.add_widget(T("CODEVERSE", 32, "purple", True, halign="center"))
        box.add_widget(T(a.tr("hub.streak", n=a.store.streak()), 13, "amber", halign="center"))

        info = BoxLayout(orientation="vertical", spacing=dp(4))
        info.add_widget(T(a.tr("hub.welcome") + "  -  " + a.tr("hub.level", level=level), 17, "text", True))
        info.add_widget(XPBar(into, need))
        info.add_widget(T(a.tr("hub.xp", xp=xp) + "  |  " + a.tr("hub.xp_next", into=into, needed=need), 12, "sub"))
        player = Panel(border="purple", padding=dp(12), spacing=dp(12), size_hint_y=None, height=dp(96))
        player.add_widget(row(LevelBadge(level, 62), info, spacing=dp(12)))
        box.add_widget(player)

        done = a.store.completed_ids()
        latest = [i for i in achievements.ACHIEVEMENT_IDS if i in a.store.unlocked_achievements()]
        msg = a.tr("hub.nex_greeting")
        if latest:
            msg = a.tr("hub.latest", name=a.tr("ach.%s.name" % latest[-1]))
        nex = Panel(border="accent", padding=dp(12), spacing=dp(12), size_hint_y=None, height=dp(88))
        nex.add_widget(row(NexAvatar(60), T(msg, 14, "text", fit=False, valign="middle"), spacing=dp(12)))
        box.add_widget(nex)

        nxt = next_mission(a.content, done)
        if nxt:
            b = NeonButton(a.tr("hub.continue", title=a.loc.pick(nxt["title"])), tone="accent", height=56)
            b.bind(on_press=lambda *_: a.open_mission(nxt["id"], "hub"))
            box.add_widget(b)
        else:
            box.add_widget(T(a.tr("hub.all_done"), 15, "green", True, halign="center"))

        today = datetime.date.today()
        dm = daily.daily_mission(a.content, len(done), today)
        claimed = a.store.has_bonus(daily.bonus_key(today))
        db = NeonButton(a.tr("hub.daily") + "  -  " + a.loc.pick(dm["title"]), tone="amber", solid=not claimed, height=52)
        db.bind(on_press=lambda *_: a.open_mission(dm["id"], "hub", daily=True))
        box.add_widget(db)
        box.add_widget(T(a.tr("daily.claimed") if claimed else a.tr("daily.bonus", xp=daily.BONUS_XP), 12, "sub", halign="center"))

        grid = GridLayout(cols=2, spacing=dp(10), size_hint_y=None, height=dp(3 * 54 + 2 * 10))
        other = [l for l in a.loc.available() if l != a.loc.lang][0]
        items = [("hub.adventure", "purple", "map"), ("hub.lab", "green", "lab"), ("hub.learn", "accent", "learn"),
                 ("hub.profile", "pink", "profile"), ("hub.settings", "sub", "settings")]
        buttons = []
        for key, tone, target in items:
            bt = NeonButton(a.tr(key), tone=tone, solid=tone != "sub", height=54)
            bt.bind(on_press=lambda _b, t=target: a.go(t))
            buttons.append(bt)
        lb = NeonButton(a.loc._load(other)["_meta"]["name"], tone="amber", solid=False, height=54)
        lb.bind(on_press=lambda *_: (a.set_language(other, user=True), self.on_pre_enter()))
        buttons.append(lb)
        for bt in mirror(buttons, 2):
            grid.add_widget(bt)
        box.add_widget(grid)


# ---------------------------------------------------------------- map
class MapScreen(Page):
    def build(self, body):
        a = app()
        self.topbar(body, a.tr("missions.title"))
        sv, box = scroll_col(12)
        body.add_widget(sv)
        done = a.store.completed_ids()
        for region in a.content["regions"]:
            ms = region_missions(a.content, region["id"])
            unlocked = is_region_unlocked(region, len(done))
            c = card(border="accent" if unlocked else "dim")
            n_done = sum(1 for m in ms if m["id"] in done)
            head = row(T(a.loc.pick(region["name"]), 19, "accent" if unlocked else "sub", True, fit=False, valign="middle"),
                       T("%d/%d" % (n_done, len(ms)), 14, "sub", halign="right" if not a.loc.rtl else "left", fit=False, valign="middle"),
                       size_hint_y=None, height=dp(30))
            c.add_widget(head)
            c.add_widget(T(a.loc.pick(region["story"]), 12, "sub"))
            if not unlocked:
                c.add_widget(T(a.tr("missions.locked", n=region["unlock_after"] - len(done)), 13, "pink", True))
            else:
                c.add_widget(XPBar(n_done, len(ms), "green"))
                for m in ms:
                    c.add_widget(self.mission_row(m))
            box.add_widget(c)

    def mission_row(self, m):
        a = app()
        stars = a.store.stars(m["id"])
        pb = PanelButton(border="green" if stars else "purple", fill="surface2", padding=[dp(12), dp(6)],
                         spacing=dp(8), size_hint_y=None, height=dp(64), radius=12)
        txt = BoxLayout(orientation="vertical")
        txt.add_widget(T(a.loc.pick(m["title"]), 16, "text", True, fit=False, valign="middle"))
        sub = "%s  |  %s  |  %s" % (a.tr("type." + m["type"]), a.tr("difficulty." + m["difficulty"]), a.tr("mission.reward", xp=m["xp"]))
        txt.add_widget(T(sub, 11, "sub", fit=False, valign="middle"))
        anchor = AnchorLayout(size_hint_x=None, width=dp(76))
        anchor.add_widget(StarRow(stars, 3, 17))
        pb.add_widget(row(txt, anchor, spacing=dp(8)))
        pb.bind(on_press=lambda *_: (a.audio.play("click"), a.open_mission(m["id"], "map")))
        return pb


# ---------------------------------------------------------------- mission
class MissionScreen(Page):
    def build(self, body):
        a = app()
        m = self.mission = a.content["missions_by_id"][a.current_mission]
        region = next(r for r in a.content["regions"] if r["id"] == m["region"])
        self.hint_level, self.busy = 0, False
        self.topbar(body, a.loc.pick(m["title"]), a.mission_back)
        chips = "%s  |  %s  |  %s" % (a.tr("type." + m["type"]), a.tr("difficulty." + m["difficulty"]), a.tr("mission.reward", xp=m["xp"]))
        if a.daily_mode:
            chips = a.tr("hub.daily") + "  |  " + chips
        body.add_widget(T(chips, 12, "amber" if a.daily_mode else "sub", halign="center"))

        story = Panel(border="purple", padding=dp(10), spacing=dp(10), size_hint_y=0.27)
        sv, box = scroll_col(6)
        box.add_widget(T(a.loc.pick(region["story"]), 12, "amber"))
        box.add_widget(T(a.loc.pick(m["description"]), 15))
        story.add_widget(row(NexAvatar(48), sv, spacing=dp(10)))
        body.add_widget(story)

        wrap = Panel(border="accent", fill="bg", alpha=1, padding=dp(3), size_hint_y=0.38, radius=12)
        self.editor = code_editor(m["starter"])
        wrap.add_widget(self.editor)
        body.add_widget(wrap)

        check = NeonButton(a.tr("mission.check"), "green", height=48)
        check.bind(on_press=self.check)
        ask = NeonButton(a.tr("mission.hint"), "amber", height=48)
        ask.bind(on_press=self.ask_nex)
        reset = NeonButton(a.tr("mission.reset"), "sub", solid=False, height=48)
        reset.bind(on_press=lambda *_: setattr(self.editor, "text", m["starter"]))
        body.add_widget(row(check, ask, reset, size_hint_y=None, height=dp(48), spacing=dp(8)))

        fb = Panel(border="dim", padding=dp(10), size_hint_y=0.35)
        sv2, self.box = scroll_col(6)
        fb.add_widget(sv2)
        body.add_widget(fb)
        self.show(a.tr("mission.ready"), "sub")

    def show(self, text, tone="text", code=None, next_btn=None):
        self.box.clear_widgets()
        self.box.add_widget(T(text, 14, tone))
        if code:
            self.box.add_widget(T(code, 14, "accent", shaped=False))
        if next_btn is not None:
            self.box.add_widget(next_btn)

    def ask_nex(self, *_):
        a = app()
        self.hint_level = min(MAX_LEVEL, self.hint_level + 1)
        title, text, code = get_hint(self.mission, self.hint_level, a.loc)
        head = a.tr("hint.level_label", n=self.hint_level, title=title)
        tail = "\n" + a.tr("hint.last") if self.hint_level == MAX_LEVEL else ""
        self.show(head + "\n" + text + tail, "amber", code)
        if self.hint_level == MAX_LEVEL:
            a.store.set_flag("curious")
            a.announce(achievements.evaluate(a.store, a.content))

    def check(self, *_):
        if self.busy:
            return
        self.busy = True
        code = self.editor.text
        self.show(app().tr("mission.checking"), "sub")

        def work():
            result = validate(self.mission, code)
            Clock.schedule_once(lambda dt: self.finish(result, code))
        threading.Thread(target=work, daemon=True).start()

    def finish(self, result, code):
        a, m = app(), self.mission
        self.busy = False
        if not result.passed:
            a.audio.play("error")
            self.show(render_feedback(a.loc, result), "pink")
            return
        a.audio.play("success")
        before_done, before_level = a.store.completed_count(), level_for_xp(a.store.total_xp())
        stars = stars_for(code, m["par_lines"])
        gained = a.store.record_completion(m["id"], m["xp"], stars)
        lines = [a.tr("mission.passed", xp=gained, stars=stars) if gained else a.tr("mission.passed_again", stars=stars)]
        today = datetime.date.today()
        a.store.touch_day(today)
        if a.daily_mode and a.store.add_bonus(daily.bonus_key(today), daily.BONUS_XP):
            lines.append(a.tr("daily.bonus", xp=daily.BONUS_XP))
            a.store.set_flag("daily_claimed")
        after_level = level_for_xp(a.store.total_xp())
        if after_level > before_level:
            a.toast(a.tr("toast.level", level=after_level), "purple")
        for r in a.content["regions"]:
            if before_done < r["unlock_after"] <= a.store.completed_count():
                a.toast(a.tr("toast.region", name=a.loc.pick(r["name"])), "green")
                a.audio.play("unlock")
        a.announce(achievements.evaluate(a.store, a.content))
        nxt = next_mission(a.content, a.store.completed_ids())
        btn = None
        if nxt:
            btn = NeonButton(a.tr("mission.next"), "accent", height=46)
            btn.bind(on_press=lambda *_: a.open_mission(nxt["id"], "map"))
        self.show("\n".join(lines), "green", next_btn=btn)


# ---------------------------------------------------------------- lab
class LabScreen(Page):
    def build(self, body):
        a = app()
        self.cancel, self.busy = threading.Event(), False
        self.topbar(body, a.tr("lab.title"))
        body.add_widget(T(a.tr("lab.notice"), 11, "sub"))

        tmpl = Spinner(text=shape(a.tr("lab.templates"), a.loc.rtl, 100), values=list(TEMPLATES), size_hint_y=None,
                       height=dp(40), background_normal="", background_color=col("surface2"), color=col("text"))
        tmpl.bind(text=lambda s, v: v in TEMPLATES and setattr(self.editor, "text", TEMPLATES[v]))
        self.projects = Spinner(text=shape(a.tr("lab.load"), a.loc.rtl, 100), values=a.store.project_names(),
                                size_hint_y=None, height=dp(40), background_normal="", background_color=col("surface2"),
                                color=col("text"))
        self.projects.bind(text=self.load_project)
        if a.font:
            tmpl.font_name = self.projects.font_name = a.font
        body.add_widget(row(tmpl, self.projects, size_hint_y=None, height=dp(40), spacing=dp(8)))

        self.proj_name = TextInput(hint_text=a.tr("lab.hint_name"), multiline=False, size_hint_y=None, height=dp(40),
                              background_color=col("surface"), foreground_color=col("text"), cursor_color=col("accent"),
                              hint_text_color=col("sub"), padding=[dp(10), dp(10)])
        save = NeonButton(a.tr("lab.save"), "purple", height=40)
        save.size_hint_x, save.width = None, dp(90)
        save.bind(on_press=self.save_project)
        minus, plus = NeonButton("A-", "sub", False, 40), NeonButton("A+", "sub", False, 40)
        for b in (minus, plus):
            b.size_hint_x, b.width = None, dp(48)
        minus.bind(on_press=lambda *_: self.font_step(-1))
        plus.bind(on_press=lambda *_: self.font_step(1))
        body.add_widget(row(self.proj_name, save, minus, plus, size_hint_y=None, height=dp(40), spacing=dp(6)))

        wrap = Panel(border="accent", fill="bg", alpha=1, padding=dp(3), size_hint_y=0.4, radius=12)
        self.editor = code_editor(a.store.get_setting("lab_code", TEMPLATES["Hello"]))
        wrap.add_widget(self.editor)
        body.add_widget(wrap)
        body.add_widget(T(a.tr("lab.input"), 11, "sub"))
        self.stdin = TextInput(multiline=True, size_hint_y=None, height=dp(52), font_name=CODE_FONT,
                               background_color=col("surface"), foreground_color=col("text"), cursor_color=col("accent"))
        body.add_widget(self.stdin)
        run = NeonButton(a.tr("lab.run"), "green", height=46)
        run.bind(on_press=self.run)
        stop = NeonButton(a.tr("lab.stop"), "pink", height=46)
        stop.bind(on_press=lambda *_: self.cancel.set())
        clear = NeonButton(a.tr("lab.clear"), "sub", False, 46)
        clear.bind(on_press=self.clear)
        body.add_widget(row(run, stop, clear, size_hint_y=None, height=dp(46), spacing=dp(8)))
        self.status = T("", 12, "sub", fit=False, valign="middle")
        self.status.size_hint_y, self.status.height = None, dp(22)
        body.add_widget(self.status)
        out = Panel(border="dim", fill="bg", alpha=1, padding=dp(8), size_hint_y=0.3, radius=12)
        sv, self.box = scroll_col(4)
        out.add_widget(sv)
        body.add_widget(out)

    def font_step(self, d):
        self.editor.font_size = max(sp(10), min(sp(30), self.editor.font_size + d * sp(2)))

    def save_project(self, *_):
        a = app()
        name = self.proj_name.text.strip()
        if not name:
            a.toast(a.tr("lab.empty_name"), "pink")
            return
        a.store.save_project(name, self.editor.text)
        self.projects.values = a.store.project_names()
        a.toast(a.tr("lab.saved", name=name), "green")

    def load_project(self, spinner, value):
        code = app().store.load_project(value)
        if code is not None:
            self.editor.text = code
            self.proj_name.text = value

    def clear(self, *_):
        self.editor.text = ""
        self.box.clear_widgets()

    def run(self, *_):
        if self.busy:
            return
        a = app()
        self.busy = True
        self.cancel.clear()
        code, stdin = self.editor.text, self.stdin.text
        a.store.set_setting("lab_code", code)
        self.status._raw = a.tr("lab.running")
        self.status.text = self.status._raw
        self.box.clear_widgets()

        def work():
            res = run_code(code, stdin=stdin, timeout=5.0, cancel=self.cancel)
            Clock.schedule_once(lambda dt: self.finish(res))
        threading.Thread(target=work, daemon=True).start()

    def finish(self, r):
        a = app()
        self.busy = False
        status = (a.tr("lab.timeout") if r.timed_out else a.tr("lab.stopped") if r.cancelled
                  else a.tr("lab.done", time="%.2f" % r.duration, code=r.exit_code))
        self.status._raw = status
        self.status.text = shape(status, a.loc.rtl, 60)
        self.box.clear_widgets()
        if r.stdout:
            self.box.add_widget(T(r.stdout, 14, "text", shaped=False))
        if r.stderr:
            self.box.add_widget(T(r.stderr, 14, "pink", shaped=False))
        a.audio.play("error" if (r.exit_code or r.timed_out) else "success")
        a.store.set_flag("lab_used")
        a.announce(achievements.evaluate(a.store, a.content))


# ---------------------------------------------------------------- learning center
class LearnScreen(Page):
    def build(self, body):
        a = app()
        self.topbar(body, a.tr("learn.title"))
        sv, box = scroll_col(12)
        body.add_widget(sv)
        examples = {}
        for m in a.content["missions"]:
            examples.setdefault(m["concept"], m["example"])
        for cid in a.content["concept_order"]:
            c = card()
            c.add_widget(T(a.tr("concept_title." + cid), 18, "accent", True))
            c.add_widget(T(a.tr("concept." + cid), 14))
            if cid in examples:
                c.add_widget(T(examples[cid], 13, "green", shaped=False))
            box.add_widget(c)


# ---------------------------------------------------------------- profile
class ProfileScreen(Page):
    def build(self, body):
        a = app()
        self.topbar(body, a.tr("profile.title"))
        xp = a.store.total_xp()
        level, into, need = level_progress(xp)
        sv, box = scroll_col(12)
        body.add_widget(sv)
        info = BoxLayout(orientation="vertical", spacing=dp(4))
        info.add_widget(T(a.tr("hub.welcome") + "  -  " + a.tr("hub.level", level=level), 18, "text", True))
        info.add_widget(XPBar(into, need))
        info.add_widget(T(a.tr("hub.xp", xp=xp) + "  |  " + a.tr("profile.streak", n=a.store.streak()), 12, "sub"))
        head = Panel(border="purple", padding=dp(12), spacing=dp(12), size_hint_y=None, height=dp(96))
        head.add_widget(row(LevelBadge(level, 62), info, spacing=dp(12)))
        box.add_widget(head)

        box.add_widget(T(a.tr("profile.accent"), 17, "accent", True))
        chips = GridLayout(cols=3, spacing=dp(8), size_hint_y=None, height=dp(2 * 44 + 8))
        chip_buttons = []
        for name, need_lv in ACCENTS:
            ok = accent_unlocked(name, level)
            label = a.tr("accent." + name) + ("" if ok else "  Lv %d" % need_lv)
            b = NeonButton(label, tone=name if ok else "dim", solid=ok and a.accent_name == name, height=44)
            b.font_size = sp(13 * a.font_scale)
            if ok:
                b.bind(on_press=lambda _b, n=name: (a.set_accent(n), self.on_pre_enter()))
            chip_buttons.append(b)
        chip_buttons.append(Widget())
        for b in mirror(chip_buttons, 3):
            chips.add_widget(b)
        box.add_widget(chips)

        box.add_widget(T(a.tr("profile.achievements"), 17, "accent", True))
        have = a.store.unlocked_achievements()
        for aid in achievements.ACHIEVEMENT_IDS:
            got = aid in have
            c = card(border="amber" if got else "dim", fill="surface" if got else "bg")
            c.add_widget(T(a.tr("ach.%s.name" % aid) if got else a.tr("mission.locked_hidden"), 15, "amber" if got else "sub", True))
            c.add_widget(T(a.tr("ach.%s.desc" % aid), 12, "text" if got else "sub"))
            box.add_widget(c)

        box.add_widget(T(a.tr("profile.skills"), 17, "accent", True))
        done = a.store.completed_ids()
        for region in a.content["regions"]:
            ms = region_missions(a.content, region["id"])
            n = sum(1 for m in ms if m["id"] in done)
            c = card(border="green" if n == len(ms) else "dim")
            c.add_widget(T("%s   %d/%d" % (a.loc.pick(region["name"]), n, len(ms)), 14, "text", True))
            c.add_widget(XPBar(n, len(ms), "green"))
            box.add_widget(c)


# ---------------------------------------------------------------- settings
class SettingsScreen(Page):
    def build(self, body):
        a = app()
        self.confirm = False
        self.topbar(body, a.tr("settings.title"))
        sv, box = scroll_col(10)
        body.add_widget(sv)

        box.add_widget(T(a.tr("settings.language"), 17, "accent", True))
        langs = [NeonButton(a.loc._load(l)["_meta"]["name"], "purple", solid=l == a.loc.lang, height=46) for l in a.loc.available()]
        for l, b in zip(a.loc.available(), langs):
            b.bind(on_press=lambda _b, lg=l: (a.set_language(lg, user=True), self.on_pre_enter()))
        box.add_widget(row(*langs, size_hint_y=None, height=dp(46), spacing=dp(8)))

        for key, attr, setting in (("settings.music", "music_volume", "music"), ("settings.sfx", "sfx_volume", "sfx")):
            box.add_widget(T(a.tr(key), 15, "text", True))
            s = Slider(min=0, max=1, value=getattr(a.audio, attr), size_hint_y=None, height=dp(34),
                       value_track=True, value_track_color=col("accent"), cursor_size=(dp(24), dp(24)))
            s.bind(value=lambda _s, v, at=attr, st=setting: a.set_volume(at, st, v))
            box.add_widget(s)

        box.add_widget(T(a.tr("settings.font"), 15, "text", True))
        steps = [0.85, 1.0, 1.15, 1.3]
        btns = []
        for stv in steps:
            b = NeonButton("%d%%" % round(stv * 100), "accent", solid=abs(a.font_scale - stv) < 0.01, height=42)
            b.bind(on_press=lambda _b, v=stv: (a.set_font_scale(v), self.on_pre_enter()))
            btns.append(b)
        box.add_widget(row(*btns, size_hint_y=None, height=dp(42), spacing=dp(6)))

        for key, attr, setting in (("settings.mute", None, "mute"), ("settings.animations", "reduce_anim", "reduce_anim"),
                                   ("settings.battery", "battery", "battery")):
            box.add_widget(self.toggle(key, attr, setting))

        box.add_widget(T(a.tr("settings.about"), 12, "sub"))
        self.reset_btn = NeonButton(a.tr("settings.reset"), "pink", solid=False, height=46)
        self.reset_btn.bind(on_press=self.reset)
        box.add_widget(self.reset_btn)

    def toggle(self, key, attr, setting):
        a = app()
        state = lambda: a.audio.muted if attr is None else getattr(a, attr)
        b = NeonButton("", "green", height=46)

        def refresh():
            on = state()
            b.set_text("%s:  %s" % (a.tr(key), a.tr("settings.on") if on else a.tr("settings.off")))
            b.solid = on
            b._draw()

        def flip(*_):
            a.set_toggle(attr, setting, not state())
            refresh()
        b.bind(on_press=flip)
        refresh()
        return b

    def reset(self, *_):
        a = app()
        if not self.confirm:
            self.confirm = True
            self.reset_btn.set_text(a.tr("settings.reset_confirm"))
            return
        a.store.reset_progress()
        self.confirm = False
        self.reset_btn.set_text(a.tr("settings.reset_done"))
