"""Visual building blocks: space background, neon panels/buttons, NEX avatar, stars."""
import math
import random

from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.graphics import Color, Ellipse, Line, Mesh, Rectangle, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget
from kivy.utils import get_color_from_hex as hexc

from codeverse.textshape import shape

PALETTE = dict(bg="#0B1020", surface="#151D35", surface2="#1E2A50", purple="#8B5CF6", cyan="#22D3EE",
               pink="#EC4899", green="#34D399", amber="#FBBF24", text="#F8FAFC", sub="#94A3B8", dim="#475569")
C = dict(PALETTE, accent=PALETTE["cyan"])
CODE_FONT = "RobotoMono-Regular"


def app():
    return App.get_running_app()


def col(name, alpha=None):
    r, g, b, a = hexc(C[name])
    return (r, g, b, a if alpha is None else alpha)


def set_accent(name):
    C["accent"] = PALETTE[name]


def T(text, size=16, tone="text", bold=False, shaped=True, halign=None, fit=True, valign="top"):
    """Label that re-wraps (and re-shapes Persian) whenever its width changes."""
    a = app()
    lab = Label(color=col(tone), font_size=sp(size * a.font_scale), bold=bold, valign=valign,
                halign=halign or (a.align if shaped else "left"), markup=False)
    if shaped and a.font:
        lab.font_name = a.font
    if not shaped:
        lab.font_name = CODE_FONT
    lab._raw = text

    def relayout(*_):
        w = lab.width
        if shaped and a.loc.rtl:
            lab.text = shape(lab._raw, True, max(10, int(w / (lab.font_size * 0.6))))
        else:
            lab.text = lab._raw
        lab.text_size = (w, None)
    lab.bind(width=relayout)
    if fit:
        lab.size_hint_y = None
        lab.bind(texture_size=lambda w, s: setattr(w, "height", s[1] + dp(4)))
    relayout()
    return lab


def row(*widgets, **kw):
    r = BoxLayout(orientation="horizontal", **kw)
    for w in (reversed(widgets) if app().loc.rtl else widgets):
        r.add_widget(w)
    return r


def scroll_col(spacing=10):
    sv = ScrollView(bar_width=dp(3), bar_color=col("accent", 0.5), scroll_type=["bars", "content"])
    box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(spacing), padding=[0, 0, 0, dp(8)])
    box.bind(minimum_height=box.setter("height"))
    sv.add_widget(box)
    return sv, box


class SpaceBackground(Widget):
    def __init__(self, **kw):
        super().__init__(**kw)
        a = app()
        n = 0 if a.battery else (22 if a.reduce_anim else 46)
        self.stars = [[random.random(), random.random(), random.uniform(dp(1), dp(2.6)),
                       random.uniform(0.004, 0.02), random.random()] for _ in range(n)]
        self.bind(pos=self.redraw, size=self.redraw)
        if n and not a.reduce_anim:
            Clock.schedule_interval(self.tick, 1 / 20)

    def tick(self, dt):
        if self.parent is None:
            return False
        for s in self.stars:
            s[1] -= s[3] * dt
            if s[1] < 0:
                s[1], s[0] = 1.0, random.random()
            s[4] = (s[4] + dt * 0.4) % 1.0
        self.redraw()

    def redraw(self, *_):
        self.canvas.clear()
        x, y, w, h = self.x, self.y, self.width, self.height
        with self.canvas:
            Color(*col("bg"))
            Rectangle(pos=self.pos, size=self.size)
            Color(0.55, 0.36, 0.96, 0.13)
            Ellipse(pos=(x - w * 0.35, y + h * 0.62), size=(w * 1.1, w * 1.1))
            Color(0.13, 0.83, 0.93, 0.09)
            Ellipse(pos=(x + w * 0.25, y - w * 0.45), size=(w * 1.2, w * 1.2))
            Color(0.93, 0.28, 0.6, 0.05)
            Ellipse(pos=(x + w * 0.5, y + h * 0.45), size=(w * 0.7, w * 0.7))
            for sx, sy, size, _, tw in self.stars:
                Color(1, 1, 1, 0.2 + 0.6 * abs(math.sin(tw * math.pi)))
                Ellipse(pos=(x + sx * w, y + sy * h), size=(size, size))


class Panel(BoxLayout):
    def __init__(self, border="accent", fill="surface", alpha=0.9, radius=16, glow=True, **kw):
        super().__init__(**kw)
        self.border, self.fill, self.alpha, self.radius = border, fill, alpha, dp(radius)
        with self.canvas.before:
            self._fc = Color(*col(fill, alpha))
            self._fr = RoundedRectangle(radius=[self.radius])
            self._bc = Color(*col(border, 0.55))
            self._bl = Line(width=1.2)
        self.bind(pos=self._upd, size=self._upd)

    def _upd(self, *_):
        self._fr.pos, self._fr.size = self.pos, self.size
        self._fr.radius = [self.radius]
        self._bl.rounded_rectangle = (self.x, self.y, self.width, self.height, self.radius)


class PanelButton(ButtonBehavior, Panel):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.bind(state=self._press)

    def _press(self, *_):
        self._fc.rgba = col(self.border, 0.22) if self.state == "down" else col(self.fill, self.alpha)


class NeonButton(ButtonBehavior, Label):
    def __init__(self, text="", tone="accent", solid=True, height=50, **kw):
        a = app()
        super().__init__(**kw)
        self.tone, self.solid = tone, solid
        self.set_text(text)
        self.font_size = sp(16 * a.font_scale)
        self.bold = True
        if a.font:
            self.font_name = a.font
        self.size_hint_y = None
        self.height = dp(height)
        self.halign, self.valign = "center", "middle"
        self.bind(size=lambda w, s: setattr(w, "text_size", s))
        with self.canvas.before:
            self._fc = Color()
            self._fr = RoundedRectangle()
            self._bc = Color()
            self._bl = Line(width=1.4)
        self.bind(pos=self._draw, size=self._draw, state=self._draw)
        self.bind(on_press=lambda *_: a.audio.play("click"))
        self._draw()

    def set_text(self, text):
        self.text = shape(text, app().loc.rtl, 200)

    def _draw(self, *_):
        down = self.state == "down"
        base = col(self.tone)
        radius = dp(14)
        if self.solid:
            self._fc.rgba = (base[0], base[1], base[2], 0.72 if down else 1)
            self.color = col("bg")
        else:
            self._fc.rgba = (base[0], base[1], base[2], 0.3 if down else 0.1)
            self.color = base
        self._fr.pos, self._fr.size, self._fr.radius = self.pos, self.size, [radius]
        self._bc.rgba = (base[0], base[1], base[2], 0.9)
        self._bl.rounded_rectangle = (self.x, self.y, self.width, self.height, radius)


class StarRow(Widget):
    def __init__(self, filled=0, total=3, star=18, **kw):
        super().__init__(**kw)
        self.filled, self.total, self.star = filled, total, dp(star)
        self.size_hint = (None, None)
        self.size = (self.star * 1.25 * total, self.star)
        self.bind(pos=self.redraw, size=self.redraw)
        self.redraw()

    def redraw(self, *_):
        self.canvas.clear()
        with self.canvas:
            for i in range(self.total):
                cx = self.x + self.star * 0.5 + i * self.star * 1.25
                cy = self.y + self.star * 0.5
                Color(*(col("amber") if i < self.filled else col("dim")))
                big, small = self.star * 0.5, self.star * 0.22
                verts = [cx, cy, 0, 0]
                for k in range(11):
                    ang = math.pi / 2 + k * math.pi / 5
                    rad = big if k % 2 == 0 else small
                    verts += [cx + rad * math.cos(ang), cy + rad * math.sin(ang), 0, 0]
                Mesh(vertices=verts, indices=list(range(12)), mode="triangle_fan")


class XPBar(Widget):
    def __init__(self, value=0, maximum=1, tone="accent", **kw):
        super().__init__(**kw)
        self.ratio = 0 if maximum <= 0 else max(0.0, min(1.0, value / maximum))
        self.tone = tone
        self.size_hint_y = None
        self.height = dp(12)
        self.bind(pos=self.redraw, size=self.redraw)

    def redraw(self, *_):
        self.canvas.clear()
        r = self.height / 2
        with self.canvas:
            Color(*col("surface2"))
            RoundedRectangle(pos=self.pos, size=self.size, radius=[r])
            if self.ratio > 0:
                w = max(self.height, self.width * self.ratio)
                x = self.right - w if app().loc.rtl else self.x
                Color(*col(self.tone))
                RoundedRectangle(pos=(x, self.y), size=(w, self.height), radius=[r])


class NexAvatar(Widget):
    def __init__(self, size_dp=64, **kw):
        super().__init__(size_hint=(None, None), size=(dp(size_dp), dp(size_dp)), **kw)
        self.t, self.blink = 0.0, False
        self.bind(pos=self.redraw, size=self.redraw)
        a = app()
        if not (a.reduce_anim or a.battery):
            Clock.schedule_interval(self.tick, 1 / 12)

    def tick(self, dt):
        if self.parent is None:
            return False
        self.t += dt
        blink = 3.0 < (self.t % 3.4) < 3.18
        if blink != self.blink:
            self.blink = blink
            self.redraw()

    def redraw(self, *_):
        self.canvas.clear()
        s, x, y = self.width, self.x, self.y
        with self.canvas:
            Color(*col("accent", 0.16))
            Ellipse(pos=(x - s * 0.08, y - s * 0.08), size=(s * 1.16, s * 1.16))
            Color(*col("surface2"))
            RoundedRectangle(pos=(x + s * 0.1, y + s * 0.06), size=(s * 0.8, s * 0.68), radius=[s * 0.22])
            Color(*col("accent"))
            Line(rounded_rectangle=(x + s * 0.1, y + s * 0.06, s * 0.8, s * 0.68, s * 0.22), width=1.5)
            Line(points=[x + s * 0.5, y + s * 0.74, x + s * 0.5, y + s * 0.88], width=1.5)
            Ellipse(pos=(x + s * 0.43, y + s * 0.86), size=(s * 0.14, s * 0.14))
            eh = s * 0.17 * (0.12 if self.blink else 1)
            for ex in (0.28, 0.58):
                RoundedRectangle(pos=(x + s * ex, y + s * 0.44 - eh / 2 + s * 0.08), size=(s * 0.14, eh), radius=[s * 0.05])
            Line(points=[x + s * 0.36, y + s * 0.22, x + s * 0.64, y + s * 0.22], width=1.5)


class LevelBadge(FloatLayout):
    def __init__(self, level, size_dp=64, **kw):
        super().__init__(size_hint=(None, None), size=(dp(size_dp), dp(size_dp)), **kw)
        a = app()
        self.bind(pos=self.redraw, size=self.redraw)
        self.lab = Label(text=str(level), font_size=sp(size_dp * 0.38), bold=True, color=col("text"),
                         pos_hint={"center_x": 0.5, "center_y": 0.5})
        self.add_widget(self.lab)
        self.redraw()

    def redraw(self, *_):
        self.canvas.before.clear()
        s, x, y = self.width, self.x, self.y
        with self.canvas.before:
            Color(*col("purple", 0.35))
            Ellipse(pos=(x - s * 0.06, y - s * 0.06), size=(s * 1.12, s * 1.12))
            Color(*col("surface2"))
            Ellipse(pos=self.pos, size=self.size)
            Color(*col("accent"))
            Line(circle=(x + s / 2, y + s / 2, s / 2), width=2)


def card(border="accent", fill="surface", **kw):
    p = Panel(orientation="vertical", border=border, fill=fill, padding=dp(12), spacing=dp(6),
              size_hint_y=None, **kw)
    p.bind(minimum_height=p.setter("height"))
    return p


def mirror(items, cols):
    """Reverse each grid row for right-to-left languages."""
    if not app().loc.rtl:
        return list(items)
    out = []
    for i in range(0, len(items), cols):
        out += list(reversed(items[i:i + cols]))
    return out
