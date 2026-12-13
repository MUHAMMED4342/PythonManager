import os
import re
import shutil
import stat
import sys
from pathlib import Path

from .settings import settings


class EnvInfo:
    def __init__(self, path):
        self.path = str(path)
        self.name = Path(path).name
        self.python = venv_python(path)
        config = read_cfg(path)
        self.version = config.get("version") or config.get("version_info", "")
        self.home = config.get("home", "")


def env_root():
    value = settings.get("env_root", "")
    return Path(value) if value else Path.home() / "PythonManagerEnvironments"


def venv_python(path):
    base = Path(path)
    for relative in ("Scripts/python.exe", "bin/python"):
        candidate = base / relative
        if candidate.is_file():
            return str(candidate)
    return ""


def is_venv(path):
    return (Path(path) / "pyvenv.cfg").is_file()


def read_cfg(path):
    values = {}
    try:
        text = (Path(path) / "pyvenv.cfg").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return values
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        if sep:
            values[key.strip()] = value.strip()
    return values


def norm(path):
    return os.path.normcase(os.path.abspath(str(path)))


def list_envs():
    found = {}
    root = env_root()
    if root.is_dir():
        try:
            children = sorted(root.iterdir())
        except OSError:
            children = []
        for child in children:
            if child.is_dir() and is_venv(child):
                found.setdefault(norm(child), child)
    for extra in settings.get("environments", []):
        path = Path(extra)
        if path.is_dir() and is_venv(path):
            found.setdefault(norm(path), path)
    return [EnvInfo(p) for p in found.values()]


def register(path):
    items = settings.get("environments", [])
    if norm(path) not in {norm(p) for p in items}:
        items.append(str(path))
        settings.set("environments", items)


def unregister(path):
    items = [p for p in settings.get("environments", []) if norm(p) != norm(path)]
    settings.set("environments", items)


def under_root(path):
    root = norm(env_root())
    return norm(path).startswith(root + os.sep)


def valid_name(name):
    return bool(re.fullmatch(r"[\w][\w .\-]*", name)) and not name.endswith((" ", "."))


def create_args(python, target, system_site=False):
    args = [python, "-m", "venv"]
    if system_site:
        args.append("--system-site-packages")
    args.append(str(target))
    return args


def _force(function, path, error):
    os.chmod(path, stat.S_IWRITE)
    function(path)


def delete_env(path):
    target = Path(path)
    if not is_venv(target):
        raise OSError("This folder is not a virtual environment.")
    resolved = target.resolve()
    if resolved == Path(resolved.anchor) or resolved == Path.home():
        raise OSError("This folder cannot be deleted.")
    if sys.version_info >= (3, 12):
        shutil.rmtree(target, onexc=lambda f, p, e: _force(f, p, e))
    else:
        shutil.rmtree(target, onerror=_force)
