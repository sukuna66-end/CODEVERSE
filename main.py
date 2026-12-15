"""CODEVERSE - Kivy front end."""
import datetime
import os

from kivy.config import Config

Config.set("graphics", "width", "480")  # phone-like preview on desktop; ignored on Android
Config.set("graphics", "height", "820")
Config.set("input", "mouse", "mouse,disable_multitouch")

from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.core.text import LabelBase
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.screenmanager import FadeTransition, NoTransition, ScreenManager

from codeverse.audio import AudioManager
from codeverse.content import load_language_module
from codeverse.i18n import Localizer
from codeverse.progress import ProgressStore, accent_unlocked, level_for_xp
from codeverse.textshape import shape
from ui.screens import (HubScreen, LabScreen, LearnScreen, MapScreen, MissionScreen, ProfileScreen, SettingsScreen)
from ui.widgets import Panel, T, col, set_accent

BASE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(BASE, "assets", "fonts")
PARENT = {"map": "hub", "lab": "hub", "learn": "hub", "profile": "hub", "settings": "hub"}


class CodeverseApp(App):
    title = "CODEVERSE"

    def build(self):
        data_dir = os.environ.get("CODEVERSE_DATA_DIR") or self.user_data_dir
        os.makedirs(data_dir, exist_ok=True)
        self.store = ProgressStore(os.path.join(data_dir, "codeverse.db"))
        self.loc = Localizer(os.path.join(BASE, "locales"))
        self.content = load_language_module(os.path.join(BASE, "content"), "python")
        self.current_mission, self.mission_back, self.daily_mode = None, "map", False
        self._toasts = []

        regular, bold = (os.path.join(FONT_DIR, "Vazirmatn-%s.ttf" % w) for w in ("Regular", "Bold"))
        self.font = None
        if os.path.exists(regular):
            LabelBase.register(name="Vazir", fn_regular=regular, fn_bold=bold if os.path.exists(bold) else regular)
            self.font = "Vazir"

        g = self.store.get_setting
        self.audio = AudioManager(float(g("music", "0.5")), float(g("sfx", "0.8")), g("mute", "0") == "1")
        self.reduce_anim, self.battery = g("reduce_anim", "0") == "1", g("battery", "0") == "1"
        self.font_scale = float(g("font_scale", "1.0"))
        self.set_language(g("language", "en"), persist=False)
        level = level_for_xp(self.store.total_xp())
        wanted = g("accent", "cyan")
        self.accent_name = wanted if accent_unlocked(wanted, level) else "cyan"
        set_accent(self.accent_name)
        self.store.touch_day(datetime.date.today())

        try:
            Window.softinput_mode = "below_target"
        except Exception:
            pass
        Window.bind(on_keyboard=self.on_key)
        self.sm = ScreenManager(transition=NoTransition() if self.reduce_anim else FadeTransition(duration=0.16))
        for cls, name in ((HubScreen, "hub"), (MapScreen, "map"), (MissionScreen, "mission"), (LabScreen, "lab"),
                          (LearnScreen, "learn"), (ProfileScreen, "profile"), (SettingsScreen, "settings")):
            self.sm.add_widget(cls(name=name))
        self.overlay = FloatLayout()
        root = FloatLayout()
        root.add_widget(self.sm)
        root.add_widget(self.overlay)
        Clock.schedule_once(lambda dt: self.audio.start_music(), 0.5)
        return root

    # ---- Android lifecycle
    def on_pause(self):
        self.audio.pause()
        return True  # keep the app alive in the background

    def on_resume(self):
        self.audio.apply()

    def on_stop(self):
        try:
            self.store.close()
        except Exception:
            pass

    # ---- text helpers
    def shp(self, text):
        return shape(text, self.loc.rtl)

    def tr(self, key, **kwargs):
        return self.loc.t(key, **kwargs)

    # ---- settings
    def set_language(self, lang, persist=True, user=False):
        changed = lang != self.loc.lang
        self.loc.set_language(lang)
        self.align = "right" if self.loc.rtl else "left"
        if persist:
            self.store.set_setting("language", lang)
        if user and changed:
            self.store.set_flag("lang_switched")
            from codeverse import achievements
            self.announce(achievements.evaluate(self.store, self.content))

    def set_volume(self, attr, setting, value):
        setattr(self.audio, attr, value)
        self.store.set_setting(setting, "%.2f" % value)
        self.audio.apply()

    def set_font_scale(self, value):
        self.font_scale = value
        self.store.set_setting("font_scale", str(value))

    def set_accent(self, name):
        self.accent_name = name
        set_accent(name)
        self.store.set_setting("accent", name)

    def set_toggle(self, attr, setting, value):
        if attr is None:
            self.audio.muted = value
            self.audio.apply()
        else:
            setattr(self, attr, value)
        self.store.set_setting(setting, "1" if value else "0")

    # ---- navigation
    def go(self, name):
        self.sm.transition = NoTransition() if self.reduce_anim else FadeTransition(duration=0.16)
        self.sm.current = name

    def open_mission(self, mission_id, back="map", daily=False):
        self.current_mission, self.mission_back, self.daily_mode = mission_id, back, daily
        if self.sm.current == "mission":
            self.sm.get_screen("mission").on_pre_enter()
        else:
            self.go("mission")

    def on_key(self, window, key, *args):
        if key == 27:  # Esc / Android back
            current = self.sm.current
            target = self.mission_back if current == "mission" else PARENT.get(current)
            if target:
                self.go(target)
                return True
        return False

    # ---- feedback
    def announce(self, ids):
        for aid in ids:
            self.audio.play("achievement")
            self.toast(self.tr("toast.achievement", name=self.tr("ach.%s.name" % aid)), "amber")

    def toast(self, text, tone="amber"):
        slot = len(self._toasts)
        p = Panel(orientation="vertical", border=tone, fill="surface2", alpha=0.97, padding=dp(10),
                  size_hint=(0.92, None), height=dp(58), pos_hint={"center_x": 0.5, "top": 0.985 - slot * 0.085})
        p.add_widget(T(text, 14, tone, True, halign="center", fit=False, valign="middle"))
        p.opacity = 0
        self.overlay.add_widget(p)
        self._toasts.append(p)
        Animation(opacity=1, duration=0.2).start(p)

        def remove(*_):
            self.overlay.remove_widget(p)
            if p in self._toasts:
                self._toasts.remove(p)
        Clock.schedule_once(lambda dt: (Animation(opacity=0, duration=0.3).start(p), Clock.schedule_once(remove, 0.35)), 3.2)


if __name__ == "__main__":
    CodeverseApp().run()
