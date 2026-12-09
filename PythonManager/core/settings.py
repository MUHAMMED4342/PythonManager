import copy
import json
import threading

from .paths import data_dir

DEFAULTS = {
    "python_exe": "",
    "last_project_dir": "",
    "env_root": "",
    "environments": [],
    "projects": [],
    "profiles": {},
    "last_build": {},
    "saved_commands": [],
    "exe_defaults": {
        "onefile": True,
        "windowed": False,
        "upx": False,
        "clean": True,
        "output_dir": "",
    },
    "speech": {
        "enabled": True,
        "announce_results": True,
        "announce_errors": True,
        "announce_progress": True,
        "progress_interval": 30,
    },
    "history": {"enabled": True, "max_items": 200, "keep_output": True},
    "cleanup": {"unused_days": 60},
    "ui": {"confirm_exit": True, "last_page": 0, "window": [1100, 720]},
}


def _merge(base, extra):
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _merge(base[key], value)
        else:
            base[key] = value


class Settings:
    def __init__(self, path=None):
        self.path = path or data_dir() / "settings.json"
        self.lock = threading.RLock()
        self.data = copy.deepcopy(DEFAULTS)
        self.load()

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                loaded = json.load(handle)
        except (OSError, ValueError):
            return
        if isinstance(loaded, dict):
            with self.lock:
                _merge(self.data, loaded)

    def save(self):
        with self.lock:
            temp = self.path.with_suffix(".tmp")
            try:
                temp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
                temp.replace(self.path)
            except OSError:
                return False
        return True

    def get(self, key, default=None):
        with self.lock:
            node = self.data
            for part in key.split("."):
                if not isinstance(node, dict) or part not in node:
                    return default
                node = node[part]
            return copy.deepcopy(node)

    def set(self, key, value, save=True):
        with self.lock:
            parts = key.split(".")
            node = self.data
            for part in parts[:-1]:
                node = node.setdefault(part, {})
            node[parts[-1]] = value
        if save:
            self.save()

    def reset(self):
        with self.lock:
            self.data = copy.deepcopy(DEFAULTS)
        self.save()


settings = Settings()
