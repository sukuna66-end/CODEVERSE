"""Persian/Arabic shaping for Kivy labels (needs arabic-reshaper + python-bidi).

Kivy does not run the bidi algorithm, so we do it ourselves. Latin code-like tokens
(is_even(n), print("x"), 42) are protected with private-use placeholders so brackets
inside them are never mirrored or reordered; they are put back after reordering.
"""
import re
import textwrap

try:
    import arabic_reshaper
    from bidi.algorithm import get_display
    _RESHAPER = arabic_reshaper.ArabicReshaper()
except Exception:  # libraries missing: text is shown unshaped
    _RESHAPER = None

_TOKEN = re.compile(r"\S+")
_ARABIC = re.compile(r"[\u0600-\u06FF]")
_LATIN_OR_DIGIT = re.compile(r"[A-Za-z0-9]")
_TRAIL = ".,;:!?\u060c\u061b"
_BASE = 0xE000


def _protect(line):
    tokens = []

    def repl(match):
        tok = match.group(0)
        if _ARABIC.search(tok) or not _LATIN_OR_DIGIT.search(tok):
            return tok
        core = tok.rstrip(_TRAIL)
        tail = tok[len(core):]
        tokens.append(core)
        return chr(_BASE + len(tokens) - 1) + tail
    return _TOKEN.sub(repl, line), tokens


def _restore(line, tokens):
    for i, tok in enumerate(tokens):
        line = line.replace(chr(_BASE + i), tok)
    return line


def shape_line(line):
    protected, tokens = _protect(line)
    shaped = get_display(_RESHAPER.reshape(protected), base_dir="R")
    return _restore(shaped, tokens)


def shape(text, rtl, width=34):
    if _RESHAPER is None or not (rtl or _ARABIC.search(text)):
        return text
    out = []
    for paragraph in text.split("\n"):
        for line in textwrap.wrap(paragraph, width) or [""]:
            out.append(shape_line(line))
    return "\n".join(out)
