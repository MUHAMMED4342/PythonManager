import os
import tempfile
import time
import shutil
import sys
from pathlib import Path

from . import environment_manager as envs
from .project_manager import list_projects, norm_path
from .settings import settings

EXCLUDED = {".git", ".venv", "venv", ".hg", ".svn", "node_modules", "site-packages", ".idea", ".vscode", ".tox", ".nox"}
CACHE_DIRS = {".pytest_cache", ".mypy_cache", ".ruff_cache", ".ipynb_checkpoints"}

KIND_LABELS = {
    "pycache": "__pycache__ klasörü",
    "pyc": "Derlenmiş dosya",
    "build": "PyInstaller build klasörü",
    "dist": "PyInstaller dist klasörü",
    "cache": "Önbellek klasörü",
    "temp": "Geçici klasör",
    "venv": "Kullanılmayan sanal ortam",
}


class CleanItem:
    def __init__(self, path, kind, size):
        self.path = str(path)
        self.kind = kind
        self.size = size

    @property
    def label(self):
        return KIND_LABELS.get(self.kind, self.kind)


def human_size(size):
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return ("%d %s" % (value, unit)) if unit == "B" else ("%.1f %s" % (value, unit))
        value /= 1024


def path_size(path, cancel=None):
    path = Path(path)
    if path.is_file():
        try:
            return path.stat().st_size
        except OSError:
            return 0
    total = 0
    for current, _, files in os.walk(path):
        if cancel is not None and cancel.is_set():
            break
        for name in files:
            try:
                total += os.path.getsize(os.path.join(current, name))
            except OSError:
                continue
    return total


def pyinstaller_build(path):
    try:
        for child in Path(path).iterdir():
            if child.is_dir() and (any(child.glob("warn-*.txt")) or any(child.glob("*.pkg"))):
                return True
    except OSError:
        pass
    return False


def pyinstaller_dist(path):
    parent = Path(path).parent
    try:
        return any(parent.glob("*.spec")) or pyinstaller_build(parent / "build")
    except OSError:
        return False


def scan(root, kinds, cancel=None):
    items = []
    for current, dirs, files in os.walk(root):
        if cancel is not None and cancel.is_set():
            break
        here = Path(current)
        keep = []
        for name in dirs:
            full = here / name
            if name in EXCLUDED or envs.is_venv(full):
                continue
            kind = None
            if name == "__pycache__" and "pycache" in kinds:
                kind = "pycache"
            elif name in CACHE_DIRS and "cache" in kinds:
                kind = "cache"
            elif name == "build" and "build" in kinds and pyinstaller_build(full):
                kind = "build"
            elif name == "dist" and "dist" in kinds and pyinstaller_dist(full):
                kind = "dist"
            if kind:
                items.append(CleanItem(full, kind, path_size(full, cancel)))
            else:
                keep.append(name)
        dirs[:] = keep
        if "pyc" in kinds:
            for name in files:
                if name.endswith((".pyc", ".pyo")):
                    full = here / name
                    items.append(CleanItem(full, "pyc", path_size(full)))
    return items


def scan_temp(max_age_hours=24):
    items = []
    base = Path(tempfile.gettempdir())
    current_mei = os.path.normcase(str(getattr(sys, "_MEIPASS", "")))
    limit = time.time() - max_age_hours * 3600
    try:
        children = list(base.iterdir())
    except OSError:
        return items
    for child in children:
        if not child.is_dir() or not child.name.startswith(("_MEI", "pip-")):
            continue
        if current_mei and os.path.normcase(str(child)) == current_mei:
            continue
        try:
            if child.stat().st_mtime > limit:
                continue
        except OSError:
            continue
        items.append(CleanItem(child, "temp", path_size(child)))
    return items


def last_activity(path):
    times = []
    base = Path(path)
    for relative in ("pyvenv.cfg", "Lib/site-packages", "lib"):
        try:
            times.append((base / relative).stat().st_mtime)
        except OSError:
            continue
    return max(times) if times else 0


def scan_unused_envs(days=None):
    days = days or int(settings.get("cleanup.unused_days", 60))
    limit = time.time() - days * 86400
    used = {norm_path(p["env"]) for p in list_projects() if p.get("env")}
    active = norm_path(settings.get("python_exe", "") or "")
    items = []
    for info in envs.list_envs():
        key = norm_path(info.path)
        if key in used or (active and active.startswith(key + os.sep)):
            continue
        if last_activity(info.path) < limit:
            items.append(CleanItem(info.path, "venv", path_size(info.path)))
    return items


def valid_item(item):
    path = Path(item.path)
    name = path.name
    if item.kind == "pycache":
        return name == "__pycache__"
    if item.kind == "pyc":
        return path.suffix in (".pyc", ".pyo")
    if item.kind == "build":
        return name == "build"
    if item.kind == "dist":
        return name == "dist"
    if item.kind == "cache":
        return name in CACHE_DIRS
    if item.kind == "temp":
        return name.startswith(("_MEI", "pip-"))
    if item.kind == "venv":
        return envs.is_venv(path)
    return False


def delete_items(items):
    deleted = 0
    freed = 0
    failures = []
    for item in items:
        path = Path(item.path)
        if not valid_item(item):
            failures.append((item.path, "Beklenmeyen öğe, atlandı."))
            continue
        try:
            if item.kind == "venv":
                envs.delete_env(path)
            elif path.is_dir():
                shutil.rmtree(path)
            elif path.exists():
                path.unlink()
            else:
                continue
            deleted += 1
            freed += item.size
        except OSError as exc:
            failures.append((item.path, str(exc)))
    return deleted, freed, failures
