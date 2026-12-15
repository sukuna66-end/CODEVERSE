"""Runs user code in a separate restricted process.

Two backends, chosen automatically (override with CODEVERSE_SANDBOX=subprocess|fork):
  subprocess - desktop: a fresh isolated interpreter (python -I runner.py).
  fork       - Android: python-for-android ships no standalone `python` executable, so the
               child is created with os.fork() and runs the same runner in-process, with its
               stdio redirected to files, OS resource limits and a SIGKILL watchdog.
Neither is a hardened security boundary; see runner.py for the layered controls.
"""
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass

from . import runner as _runner

RUNNER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "runner.py")
MAX_RETURNED_CHARS = 20000


@dataclass
class RunResult:
    stdout: str
    stderr: str
    exit_code: int
    timed_out: bool = False
    cancelled: bool = False
    duration: float = 0.0
    call_ok: bool = False
    call_value: object = None


def backend_name():
    forced = os.environ.get("CODEVERSE_SANDBOX", "auto")
    if forced in ("subprocess", "fork"):
        return forced
    on_android = "ANDROID_ARGUMENT" in os.environ or "ANDROID_ROOT" in os.environ and "ANDROID_DATA" in os.environ
    return "fork" if on_android and hasattr(os, "fork") else "subprocess"


def _env():
    env = {"PATH": os.environ.get("PATH", "")}
    if os.environ.get("SYSTEMROOT"):
        env["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
    return env


def _read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read(MAX_RETURNED_CHARS)
    except OSError:
        return ""


def _payload(code, call, result_path, timeout, memory_mb, relative):
    return {"code": code, "call": call, "result_path": result_path, "memory_mb": memory_mb,
            "memory_relative": relative, "cpu_seconds": int(timeout) + 1, "max_output": 50000}


def _finish(res, result_path):
    if os.path.exists(result_path):
        with open(result_path, encoding="utf-8") as f:
            data = json.load(f)
        res.call_ok = bool(data.get("ok"))
        res.call_value = data.get("value")
    return res


def _watch(is_done, kill, timeout, cancel):
    """Polls until `is_done()`; kills on timeout/cancel. Returns (timed_out, cancelled)."""
    started = time.monotonic()
    while not is_done():
        if cancel is not None and cancel.is_set():
            kill()
            return False, True
        if time.monotonic() - started > timeout:
            kill()
            return True, False
        time.sleep(0.02)
    return False, False


def _run_subprocess(code, stdin, call, timeout, memory_mb, cancel):
    with tempfile.TemporaryDirectory() as workdir:
        payload_path = os.path.join(workdir, "payload.json")
        result_path = os.path.join(workdir, "result.json")
        stdin_path = os.path.join(workdir, "stdin.txt")
        with open(payload_path, "w", encoding="utf-8") as f:
            json.dump(_payload(code, call, result_path, timeout, memory_mb, False), f)
        with open(stdin_path, "w", encoding="utf-8") as f:
            f.write(stdin)
        started = time.monotonic()
        with open(stdin_path, encoding="utf-8") as stdin_file:
            proc = subprocess.Popen([sys.executable, "-I", RUNNER, payload_path], stdin=stdin_file,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                                    errors="replace", cwd=workdir, env=_env())
            flags = {}

            def done():
                try:
                    flags["io"] = proc.communicate(timeout=0.02)
                    return True
                except subprocess.TimeoutExpired:
                    return False
            timed_out, cancelled = _watch(done, proc.kill, timeout, cancel)
            out, err = flags["io"] if "io" in flags else proc.communicate()
        res = RunResult(out[:MAX_RETURNED_CHARS], err[:MAX_RETURNED_CHARS], proc.returncode, timed_out,
                        cancelled, time.monotonic() - started)
        return _finish(res, result_path)


def _run_fork(code, stdin, call, timeout, memory_mb, cancel):
    with tempfile.TemporaryDirectory() as workdir:
        result_path = os.path.join(workdir, "result.json")
        in_path, out_path, err_path = (os.path.join(workdir, n) for n in ("stdin.txt", "stdout.txt", "stderr.txt"))
        with open(in_path, "w", encoding="utf-8") as f:
            f.write(stdin)
        payload = _payload(code, call, result_path, timeout, memory_mb, True)
        started = time.monotonic()
        pid = os.fork()
        if pid == 0:  # ---- child: never returns into the app
            status = 1
            try:
                os.chdir(workdir)
                sys.stdin = open(in_path, encoding="utf-8")
                sys.stdout = open(out_path, "w", encoding="utf-8")
                sys.stderr = open(err_path, "w", encoding="utf-8")
                _runner.run_payload(payload)
                status = 0
            except SystemExit as exc:
                status = exc.code if isinstance(exc.code, int) else 1
            except BaseException:
                status = 1
            finally:
                for stream in (sys.stdout, sys.stderr):
                    try:
                        stream.flush()
                    except Exception:
                        pass
                os._exit(status)
        state = {}

        def done():
            wpid, wstatus = os.waitpid(pid, os.WNOHANG)
            if wpid:
                state["code"] = os.waitstatus_to_exitcode(wstatus)
                return True
            return False

        def kill():
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        timed_out, cancelled = _watch(done, kill, timeout, cancel)
        if "code" not in state:
            state["code"] = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
        res = RunResult(_read(out_path), _read(err_path), state["code"], timed_out, cancelled,
                        time.monotonic() - started)
        return _finish(res, result_path)


def run_code(code, stdin="", call=None, timeout=3.0, memory_mb=256, cancel=None):
    backend = _run_fork if backend_name() == "fork" else _run_subprocess
    return backend(code, stdin, call, timeout, memory_mb, cancel)
