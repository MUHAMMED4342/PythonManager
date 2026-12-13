import itertools
import locale
import os
import subprocess
import sys
import threading
import time

from .errors import explain

NO_WINDOW = 0x08000000 if os.name == "nt" else 0

STATUS_TEXT = {
    "running": "Running",
    "done": "Completed",
    "failed": "Failed",
    "cancelled": "Cancelled",
}


def decode_bytes(data):
    if not data:
        return ""
    for encoding in ("utf-8", locale.getpreferredencoding(False)):
        try:
            return data.decode(encoding)
        except (UnicodeDecodeError, LookupError):
            continue
    return data.decode("utf-8", errors="replace")


def child_env(extra=None):
    env = os.environ.copy()
    for key in list(env):
        if key.startswith("_PYI") or key == "_MEIPASS2":
            env.pop(key, None)
    if getattr(sys, "frozen", False):
        env.pop("PYTHONHOME", None)
        env.pop("PYTHONPATH", None)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUNBUFFERED"] = "1"
    env["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    if extra:
        env.update(extra)
    return env


class Result:
    def __init__(self, code, out="", err=""):
        self.code = code
        self.out = out
        self.err = err

    @property
    def ok(self):
        return self.code == 0

    @property
    def text(self):
        parts = [p for p in (self.out.strip(), self.err.strip()) if p]
        return "\n".join(parts)


def run_capture(args, cwd=None, timeout=60, env=None):
    try:
        completed = subprocess.run(
            [str(a) for a in args],
            cwd=cwd,
            env=env or child_env(),
            capture_output=True,
            stdin=subprocess.DEVNULL,
            timeout=timeout,
            creationflags=NO_WINDOW,
        )
    except subprocess.TimeoutExpired:
        return Result(-2, "", "The operation timed out.")
    except (OSError, ValueError) as exc:
        return Result(-1, "", str(exc))
    return Result(completed.returncode, decode_bytes(completed.stdout), decode_bytes(completed.stderr))


class Task:
    def __init__(self, uid, title, args, cwd=None, silent=False, record=True, explain_kind=None):
        self.id = uid
        self.title = title
        self.args = [str(a) for a in args]
        self.cwd = str(cwd) if cwd else None
        self.silent = silent
        self.record = record
        self.explain_kind = explain_kind
        self.status = "running"
        self.started = None
        self.ended = None
        self.returncode = None
        self.process = None
        self.cancel_requested = False
        self.explanation = ""
        self.last_announce = 0.0
        self.lines = []
        self.lock = threading.Lock()

    @property
    def command_text(self):
        return subprocess.list2cmdline(self.args)

    @property
    def running(self):
        return self.status == "running"

    def add(self, stream, text):
        with self.lock:
            self.lines.append((stream, text))

    def snapshot(self, start=0):
        with self.lock:
            return self.lines[start:]

    def output_text(self, streams=None):
        entries = self.snapshot()
        return "\n".join(t for s, t in entries if streams is None or s in streams)


class ProcessManager:
    def __init__(self, history=None):
        self.history = history
        self.tasks = []
        self.listeners = []
        self.counter = itertools.count(1)
        self.lock = threading.RLock()

    def add_listener(self, listener):
        self.listeners.append(listener)

    def notify(self, event, task):
        for listener in list(self.listeners):
            try:
                listener(event, task)
            except Exception:
                pass

    def running_tasks(self):
        with self.lock:
            return [t for t in self.tasks if t.running]

    def start(self, title, args, cwd=None, on_done=None, env=None, silent=False, record=True, explain=None):
        task = Task(next(self.counter), title, args, cwd, silent, record, explain)
        with self.lock:
            self.tasks.append(task)
        thread = threading.Thread(target=self.run, args=(task, on_done, env), daemon=True)
        thread.start()
        return task

    def run(self, task, on_done, env):
        task.started = time.time()
        task.add("info", "Command: " + task.command_text)
        if task.cwd:
            task.add("info", "Working folder: " + task.cwd)
        self.notify("started", task)
        code = -1
        process = None
        try:
            process = subprocess.Popen(
                task.args,
                cwd=task.cwd,
                env=env or child_env(),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                creationflags=NO_WINDOW,
            )
        except (OSError, ValueError) as exc:
            task.add("err", "Could not start the process: %s" % exc)
        if process is not None:
            task.process = process
            readers = [
                threading.Thread(target=self.pump, args=(task, process.stdout, "out"), daemon=True),
                threading.Thread(target=self.pump, args=(task, process.stderr, "err"), daemon=True),
            ]
            for reader in readers:
                reader.start()
            code = process.wait()
            for reader in readers:
                reader.join(5)
        self.finish(task, code, on_done)

    def pump(self, task, stream, name):
        try:
            for raw in iter(stream.readline, b""):
                text = decode_bytes(raw).rstrip("\r\n")
                if "\r" in text:
                    text = text.split("\r")[-1]
                task.add(name, text)
        except (OSError, ValueError):
            pass

    def finish(self, task, code, on_done):
        task.returncode = code
        task.ended = time.time()
        if task.cancel_requested:
            status = "cancelled"
        elif code == 0:
            status = "done"
        else:
            status = "failed"
        if status == "failed" and task.explain_kind:
            task.explanation = explain(task.explain_kind, task.output_text())
            if task.explanation:
                task.add("info", task.explanation)
        duration = task.ended - (task.started or task.ended)
        task.add("info", "Finished. Exit code: %s. Duration: %.1f seconds." % (code, duration))
        task.status = status
        if task.record and self.history:
            self.history.add(task)
        self.notify("finished", task)
        if on_done:
            try:
                on_done(task)
            except Exception:
                pass

    def cancel(self, task):
        if task is None or not task.running:
            return False
        task.cancel_requested = True
        process = task.process
        if process is not None and process.poll() is None:
            if os.name == "nt":
                subprocess.run(
                    ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                    capture_output=True,
                    creationflags=NO_WINDOW,
                )
            else:
                process.kill()
        return True

    def cancel_all(self):
        for task in self.running_tasks():
            self.cancel(task)
