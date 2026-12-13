import json
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .errors import explain, last_line
from .process_manager import run_capture

PROTECTED = {"pip", "setuptools", "wheel"}


class PackageError(Exception):
    pass


def normalize(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def base_name(spec):
    return re.split(r"[=<>!~\[;@ ]", spec.strip(), maxsplit=1)[0]


def parse_specs(text):
    specs = text.replace(",\n", "\n").split()
    for spec in specs:
        if spec.startswith("-"):
            raise PackageError("Invalid package name: %s" % spec)
    return specs


def pip_args(python, *args):
    return [python, "-m", "pip", *args]


def install_args(python, specs, upgrade=False):
    args = pip_args(python, "install")
    if upgrade:
        args.append("--upgrade")
    return args + list(specs)


def uninstall_args(python, names):
    return pip_args(python, "uninstall", "-y", *names)


def requirements_args(python, file):
    return pip_args(python, "install", "-r", str(file))


def upgrade_pip_args(python):
    return pip_args(python, "install", "--upgrade", "pip")


def cache_purge_args(python):
    return pip_args(python, "cache", "purge")


def failure(result):
    reason = explain("pip", result.text)
    technical = last_line(result.text)
    return PackageError((reason + "\n" + technical) if reason else technical)


def list_installed(python):
    result = run_capture(pip_args(python, "list", "--format=json"), timeout=180)
    if not result.ok:
        raise failure(result)
    try:
        data = json.loads(result.out)
    except ValueError:
        raise PackageError("Could not read the package list.")
    return sorted(((p["name"], p["version"]) for p in data), key=lambda p: p[0].lower())


def list_outdated(python):
    result = run_capture(pip_args(python, "list", "--outdated", "--format=json"), timeout=900)
    if not result.ok:
        raise failure(result)
    try:
        data = json.loads(result.out)
    except ValueError:
        raise PackageError("Could not read the update list.")
    return {normalize(p["name"]): p["latest_version"] for p in data}


def show_text(python, name):
    result = run_capture(pip_args(python, "show", name), timeout=60)
    if not result.ok:
        raise PackageError("Package %s was not found." % name)
    return result.out.strip()


def freeze(python):
    result = run_capture(pip_args(python, "freeze"), timeout=180)
    if not result.ok:
        raise failure(result)
    return result.out


def write_requirements(python, target):
    text = freeze(python)
    Path(target).write_text(text, encoding="utf-8")
    return len([l for l in text.splitlines() if l.strip()])


def pypi_lookup(name):
    url = "https://pypi.org/pypi/%s/json" % urllib.parse.quote(name.strip())
    request = urllib.request.Request(url, headers={"User-Agent": "PythonManager"})
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            data = json.load(response)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise PackageError("PyPI returned an error code: %d" % exc.code)
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise PackageError("Could not reach the PyPI server: %s" % exc)
    info = data.get("info", {})
    dated = []
    for version, files in data.get("releases", {}).items():
        if not files or all(f.get("yanked") for f in files):
            continue
        stamp = max((f.get("upload_time_iso_8601") or "") for f in files)
        dated.append((version, stamp))
    dated.sort(key=lambda item: item[1], reverse=True)
    return {
        "name": info.get("name", name),
        "version": info.get("version", ""),
        "summary": info.get("summary") or "",
        "requires_python": info.get("requires_python") or "",
        "home": info.get("home_page") or info.get("package_url") or "",
        "versions": [v for v, _ in dated],
    }
