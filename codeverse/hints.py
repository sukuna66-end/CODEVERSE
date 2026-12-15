"""NEX: five assistance levels and rule-based error analysis (offline)."""

ERROR_KEYS = {
    "SyntaxError": "err.syntax", "IndentationError": "err.indent", "TabError": "err.indent",
    "NameError": "err.name", "UnboundLocalError": "err.name", "TypeError": "err.type",
    "ZeroDivisionError": "err.zero", "IndexError": "err.index", "KeyError": "err.key",
    "ValueError": "err.value", "ImportError": "err.import", "ModuleNotFoundError": "err.import",
    "AttributeError": "err.attr", "EOFError": "err.eof", "MemoryError": "err.limit",
    "RuntimeError": "err.limit",
}
MAX_LEVEL = 5


def explain_error(stderr):
    lines = [l for l in stderr.strip().splitlines() if l.strip()]
    if not lines:
        return "err.generic"
    return ERROR_KEYS.get(lines[-1].split(":")[0].strip(), "err.generic")


def get_hint(mission, level, loc):
    """Return (title, text, code_or_None) for level 1..5."""
    level = max(1, min(MAX_LEVEL, level))
    title = loc.t("hint.title.%d" % level)
    if level == 1:
        return title, loc.pick(mission["description"]), None
    if level == 2:
        return title, loc.t("concept." + mission["concept"]), None
    if level == 3:
        return title, loc.pick(mission["hint"]), None
    if level == 4:
        return title, loc.t("hint.example_intro"), mission["example"]
    return title, loc.t("hint.solution_intro"), mission["solution"]
