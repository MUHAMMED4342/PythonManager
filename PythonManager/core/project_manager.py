import os
import shlex
from pathlib import Path

from .environment_manager import venv_python
from .settings import settings

ENTRY_NAMES = ("main.py", "app.py", "run.py", "__main__.py")


def norm_path(path):
    return os.path.normcase(os.path.abspath(str(path)))


def list_projects():
    return settings.get("projects", [])


def get_project(path):
    for project in list_projects():
        if norm_path(project["path"]) == norm_path(path):
            return project
    return None


def add_project(path):
    projects = list_projects()
    if any(norm_path(p["path"]) == norm_path(path) for p in projects):
        return None
    folder = os.path.abspath(str(path))
    project = {"name": Path(folder).name, "path": folder, "python": "", "env": "", "entry": "", "args": ""}
    projects.append(project)
    settings.set("projects", projects)
    settings.set("last_project_dir", folder)
    return project


def remove_project(path):
    projects = [p for p in list_projects() if norm_path(p["path"]) != norm_path(path)]
    settings.set("projects", projects)


def update_project(path, **fields):
    projects = list_projects()
    for project in projects:
        if norm_path(project["path"]) == norm_path(path):
            project.update(fields)
            settings.set("projects", projects)
            return project
    return None


def interpreter_for(project):
    env = project.get("env")
    if env:
        python = venv_python(env)
        if python:
            return python
    python = project.get("python")
    if python and Path(python).is_file():
        return python
    return ""


def detect_entry(project):
    folder = Path(project["path"])
    entry = project.get("entry")
    if entry:
        candidate = Path(entry) if Path(entry).is_absolute() else folder / entry
        if candidate.is_file():
            return str(candidate)
    for name in ENTRY_NAMES:
        if (folder / name).is_file():
            return str(folder / name)
    return ""


def split_args(text):
    if not text.strip():
        return []
    return [t[1:-1] if len(t) > 1 and t[0] == t[-1] == '"' else t for t in shlex.split(text, posix=False)]
