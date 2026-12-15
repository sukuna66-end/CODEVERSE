"""Validation engine: structured tests, alternative solutions, construct checks."""
import ast
import json
from dataclasses import dataclass, field

from .sandbox import run_code

CONSTRUCTS = {"for": ast.For, "while": ast.While, "if": ast.If, "def": ast.FunctionDef,
              "class": ast.ClassDef, "list_comp": ast.ListComp, "f_string": ast.JoinedStr,
              "try": ast.Try, "import": (ast.Import, ast.ImportFrom)}


def _has_recursion(tree):
    for fn in ast.walk(tree):
        if isinstance(fn, ast.FunctionDef):
            for node in ast.walk(fn):
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                        and node.func.id == fn.name):
                    return True
    return False


@dataclass
class Validation:
    passed: bool
    key: str
    params: dict = field(default_factory=dict)
    stderr: str = ""


def _norm(text):
    return "\n".join(l.rstrip() for l in text.replace("\r\n", "\n").split("\n")).strip()


def _has_construct(tree, spec):
    def found(alt):
        if alt == "recursion":
            return _has_recursion(tree)
        return any(isinstance(n, CONSTRUCTS[alt]) for n in ast.walk(tree))
    return any(found(alt) for alt in spec.split("|"))


def validate(mission, code, runner=run_code, timeout=3.0):
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return Validation(False, "feedback.syntax", {"line": str(exc.lineno or "?"), "msg": exc.msg})
    for spec in mission.get("must_use", []):
        if not _has_construct(tree, spec):
            return Validation(False, "feedback.missing", {"name": spec})
    for index, test in enumerate(mission["tests"], 1):
        hidden = test.get("hidden", False)
        if test["type"] == "output":
            res = runner(code + "\n" + test.get("append", ""), stdin=test.get("stdin", ""), timeout=timeout)
        else:
            res = runner(code, call={"name": test["function"], "args": test["args"]}, timeout=timeout)
        if res.timed_out:
            return Validation(False, "feedback.timeout")
        if res.exit_code != 0:
            return Validation(False, "feedback.runtime", {}, res.stderr)
        if test["type"] == "output":
            if _norm(res.stdout) != _norm(test["expected"]):
                if hidden:
                    return Validation(False, "feedback.hidden_fail", {"n": str(index)})
                return Validation(False, "feedback.wrong_output", {
                    "n": str(index), "expected": _norm(test["expected"]), "actual": _norm(res.stdout)})
        else:
            if not res.call_ok:
                return Validation(False, "feedback.no_function", {"name": test["function"]})
            if json.loads(json.dumps(res.call_value)) != test["expected"]:
                if hidden:
                    return Validation(False, "feedback.hidden_fail", {"n": str(index)})
                call = "%s(%s)" % (test["function"], ", ".join(repr(a) for a in test["args"]))
                return Validation(False, "feedback.wrong_return", {
                    "n": str(index), "call": call, "expected": repr(test["expected"]),
                    "actual": repr(res.call_value)})
    return Validation(True, "feedback.pass")
