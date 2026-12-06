import json
import threading
import time

from .paths import data_dir
from .settings import settings


class HistoryStore:
    def __init__(self, path=None):
        self.path = path or data_dir() / "history.json"
        self.lock = threading.RLock()
        self.records = []
        self.load()

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError):
            return
        if isinstance(data, list):
            self.records = [r for r in data if isinstance(r, dict)]

    def save(self):
        with self.lock:
            temp = self.path.with_suffix(".tmp")
            try:
                temp.write_text(json.dumps(self.records, ensure_ascii=False), encoding="utf-8")
                temp.replace(self.path)
            except OSError:
                pass

    def add(self, task):
        if not settings.get("history.enabled", True):
            return
        output = ""
        if settings.get("history.keep_output", True):
            output = task.output_text()[-40000:]
        record = {
            "id": "%d-%d" % (int((task.started or time.time()) * 1000), task.id),
            "title": task.title,
            "command": task.command_text,
            "args": task.args,
            "cwd": task.cwd or "",
            "started": task.started,
            "ended": task.ended,
            "returncode": task.returncode,
            "status": task.status,
            "output": output,
        }
        limit = max(10, int(settings.get("history.max_items", 200)))
        with self.lock:
            self.records.append(record)
            if len(self.records) > limit:
                self.records = self.records[-limit:]
        self.save()

    def all(self):
        with self.lock:
            return list(reversed(self.records))

    def remove(self, ids):
        wanted = set(ids)
        with self.lock:
            self.records = [r for r in self.records if r.get("id") not in wanted]
        self.save()

    def clear(self):
        with self.lock:
            self.records = []
        self.save()
