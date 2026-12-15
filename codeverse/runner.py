"""Child-process runner for user code.

NOT a security boundary by itself. The real controls are: separate process,
isolated interpreter (-I), OS resource limits (POSIX), wall-clock timeout, empty
environment and a throw-away working directory. The restricted builtins only
reduce accidental misuse.
"""
import builtins
import json
import sys
import traceback

SAFE_NAMES = (
    "abs all any bin bool bytes callable chr classmethod complex dict divmod enumerate "
    "filter float format frozenset getattr hasattr hash hex id input int isinstance "
    "issubclass iter len list map max min next object oct ord pow print property range "
    "repr reversed round set setattr slice sorted staticmethod str sum super tuple type "
    "zip NotImplemented Ellipsis __build_class__"
).split()
ALLOWED_MODULES = {"math", "random", "string", "itertools", "functools",
                   "collections", "datetime", "re", "json"}


class CappedWriter:
    def __init__(self, target, limit):
        self.target, self.limit, self.count = target, limit, 0

    def write(self, text):
        self.count += len(text)
        if self.count > self.limit:
            raise RuntimeError("Output limit exceeded")
        return self.target.write(text)

    def flush(self):
        self.target.flush()


def build_builtins(real_import):
    safe = {n: getattr(builtins, n) for n in SAFE_NAMES if hasattr(builtins, n)}
    for name, value in vars(builtins).items():
        if isinstance(value, type) and issubclass(value, BaseException):
            safe[name] = value

    def guarded_import(name, globals=None, locals=None, fromlist=(), level=0):
        if level != 0 or name.split(".")[0] not in ALLOWED_MODULES:
            raise ImportError("Module '%s' is not available in the restricted environment" % name)
        return real_import(name, globals, locals, fromlist, level)

    safe["__import__"] = guarded_import
    return safe


def _current_vm_bytes():
    try:
        with open("/proc/self/statm") as f:
            import resource
            return int(f.read().split()[0]) * resource.getpagesize()
    except (OSError, ValueError, ImportError):
        return 0


def apply_limits(payload):
    try:
        import resource
    except ImportError:
        return
    try:
        mem = int(payload["memory_mb"]) * 1024 * 1024
        if payload.get("memory_relative"):
            # forked child inherits the parent's address space (huge inside an Android app),
            # so the limit is "what the parent already maps + memory_mb".
            mem += _current_vm_bytes()
        resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
        cpu = int(payload["cpu_seconds"])
        resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 1))
    except (ValueError, OSError):
        pass


def format_error(exc, lines):
    out = []
    frames = [f for f in traceback.extract_tb(exc.__traceback__) if f.filename == "<mission>"]
    if frames and not isinstance(exc, SyntaxError):
        out.append("Traceback (most recent call last):")
        for f in frames:
            out.append("  line %d, in %s" % (f.lineno, f.name))
            if 0 < f.lineno <= len(lines):
                out.append("    " + lines[f.lineno - 1].strip())
    out.extend(s.rstrip("\n") for s in traceback.format_exception_only(type(exc), exc))
    return "\n".join(out) + "\n"


def write_result(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)


def main():
    with open(sys.argv[1], encoding="utf-8") as f:
        payload = json.load(f)
    run_payload(payload)


def run_payload(payload):
    apply_limits(payload)
    code = payload["code"]
    lines = code.splitlines()
    real_import = builtins.__import__
    sys.stdout = CappedWriter(sys.stdout, payload["max_output"])
    namespace = {"__builtins__": build_builtins(real_import), "__name__": "__main__"}
    try:
        exec(compile(code, "<mission>", "exec"), namespace)
        call = payload.get("call")
        if call:
            fn = namespace.get(call["name"])
            if not callable(fn):
                write_result(payload["result_path"], {"ok": False, "error": "missing"})
                return
            value = fn(*call.get("args", []))
            try:
                json.dumps(value)
            except TypeError:
                value = repr(value)
            write_result(payload["result_path"], {"ok": True, "value": value})
    except BaseException as exc:  # report every failure of user code
        try:
            sys.stdout.flush()
        except Exception:
            pass
        sys.stderr.write(format_error(exc, lines))
        sys.stderr.flush()
        sys.exit(1)


if __name__ == "__main__":
    main()
