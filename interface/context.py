import threading
from pathlib import Path

import wx

from accessibility.speech import Speech
from core.history import HistoryStore
from core.process_manager import ProcessManager
from core.python_manager import best_interpreter, discover
from core.settings import settings


class AppContext:
    def __init__(self):
        self.settings = settings
        self.history = HistoryStore()
        self.manager = ProcessManager(self.history)
        self.speech = Speech(settings)
        self.interpreters = []
        self.observers = []
        self.frame = None

    @property
    def python_exe(self):
        path = settings.get("python_exe", "")
        if path and Path(path).is_file():
            return path
        return ""

    def observe(self, callback):
        self.observers.append(callback)

    def set_python(self, path):
        settings.set("python_exe", str(path))
        for callback in list(self.observers):
            try:
                callback(str(path))
            except RuntimeError:
                pass

    def info_for(self, path):
        for item in self.interpreters:
            if item.path == path or item.executable == path:
                return item
        return None

    def scan(self, done=None):
        def work():
            found = discover()
            wx.CallAfter(self.scanned, found, done)

        threading.Thread(target=work, daemon=True).start()

    def scanned(self, found, done):
        self.interpreters = found
        if not self.python_exe:
            best = best_interpreter(found)
            if best:
                self.set_python(best.path)
                self.speech.speak("Python %s was selected as the Python interpreter." % best.version)
        if done:
            try:
                done()
            except RuntimeError:
                pass

    def require_python(self):
        if self.python_exe:
            return self.python_exe
        if self.frame is not None:
            return self.frame.choose_interpreter()
        return ""
