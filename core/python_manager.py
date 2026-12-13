import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .process_manager import run_capture

PROBE = (
    "import sys, json, platform\n"
    "try:\n"
    "    from importlib import metadata\n"
    "    pip_version = metadata.version('pip')\n"
    "except Exception:\n"
    "    pip_version = ''\n"
    "print(json.dumps({'version': platform.python_version(), 'bits': platform.architecture()[0],"
    " 'machine': platform.machine(), 'prefix': sys.prefix,"
    " 'base_prefix': getattr(sys, 'base_prefix', sys.prefix), 'executable': sys.executable,"
    " 'pip': pip_version, 'implementation': platform.python_implementation()}))\n"
)


class Interpreter:
    def __init__(self, path):
        self.path = str(path)
        self.version = ""
        self.bits = ""
        self.machine = ""
        self.pip = ""
        self.prefix = ""
        self.executable = ""
        self.implementation = ""
        self.available = False
        self.is_venv = False
        self.error = ""

    @property
    def kind(self):
        return "Virtual environment" if self.is_venv else "System"

    @property
    def label(self):
        return "Python %s %s, %s" % (self.version, self.bits, self.path)

    def details(self):
        lines = [
            "Path: " + self.path,
            "Status: " + ("Available" if self.available else "Unavailable. " + self.error),
        ]
        if self.available:
            lines += [
                "Version: " + self.version,
                "Implementation: " + self.implementation,
                "Architecture: %s (%s)" % (self.bits, self.machine),
                "pip version: " + (self.pip or "not installed"),
                "Type: " + self.kind,
                "Install folder: " + self.prefix,
            ]
        return "\n".join(lines)


def version_key(text):
    return tuple(int(n) for n in re.findall(r"\d+", text or "")[:3])


def probe(path):
    info = Interpreter(path)
    result = run_capture([path, "-c", PROBE], timeout=40)
    if not result.ok:
        lines = [l for l in result.text.splitlines() if l.strip()]
        info.error = lines[-1] if lines else "Could not be run."
        return info
    try:
        data = json.loads(result.out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        info.error = "Unexpected output received."
        return info
    info.version = data.get("version", "")
    info.bits = data.get("bits", "")
    info.machine = data.get("machine", "")
    info.pip = data.get("pip", "")
    info.prefix = data.get("prefix", "")
    info.executable = data.get("executable", "") or str(path)
    info.implementation = data.get("implementation", "")
    info.is_venv = data.get("prefix") != data.get("base_prefix")
    info.available = True
    return info


def launcher_paths():
    result = run_capture(["py", "-0p"], timeout=20)
    if not result.ok:
        return []
    return re.findall(r"[A-Za-z]:\\[^\r\n]*?python\.exe", result.text, re.IGNORECASE)


def registry_paths():
    if os.name != "nt":
        return []
    import winreg

    paths = []
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                root = winreg.OpenKey(hive, r"SOFTWARE\Python\PythonCore", 0, winreg.KEY_READ | view)
            except OSError:
                continue
            with root:
                index = 0
                while True:
                    try:
                        name = winreg.EnumKey(root, index)
                    except OSError:
                        break
                    index += 1
                    try:
                        with winreg.OpenKey(root, name + r"\InstallPath") as key:
                            try:
                                exe = winreg.QueryValueEx(key, "ExecutablePath")[0]
                            except OSError:
                                exe = str(Path(winreg.QueryValueEx(key, "")[0]) / "python.exe")
                            paths.append(exe)
                    except OSError:
                        continue
    return paths


def where(name):
    if os.name != "nt":
        found = shutil.which(name)
        return [found] if found else []
    result = run_capture(["where", name], timeout=15)
    if not result.ok:
        return []
    return [line.strip() for line in result.out.splitlines() if line.strip()]


def common_paths():
    roots = []
    local = os.environ.get("LOCALAPPDATA")
    if local:
        roots.append(Path(local) / "Programs" / "Python")
    for variable in ("ProgramFiles", "ProgramFiles(x86)"):
        value = os.environ.get(variable)
        if value:
            roots.append(Path(value))
    roots.append(Path("C:/"))
    found = []
    for root in roots:
        try:
            found.extend(str(p / "python.exe") for p in root.glob("Python3*"))
        except OSError:
            continue
    return found


def discover():
    sources = launcher_paths() + registry_paths() + where("python") + where("python3") + common_paths()
    if not getattr(sys, "frozen", False):
        sources.append(sys.executable)
    unique = {}
    for item in sources:
        if not item or "\\windowsapps\\" in item.lower() or not os.path.isfile(item):
            continue
        unique.setdefault(os.path.normcase(os.path.realpath(item)), item)
    with ThreadPoolExecutor(max_workers=6) as pool:
        probed = list(pool.map(probe, unique.values()))
    result = []
    seen = set()
    for info in probed:
        key = os.path.normcase(info.executable or info.path)
        if key in seen:
            continue
        seen.add(key)
        result.append(info)
    result.sort(key=lambda i: (not i.available, tuple(-n for n in version_key(i.version))))
    return result


def best_interpreter(items):
    usable = [i for i in items if i.available]
    system = [i for i in usable if not i.is_venv] or usable
    if not system:
        return None
    return max(system, key=lambda i: version_key(i.version))


def is_virtual(path):
    base = Path(path).parent
    return (base / "pyvenv.cfg").is_file() or (base.parent / "pyvenv.cfg").is_file()


def open_console(python, cwd=None):
    flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
    subprocess.Popen([python], cwd=cwd or None, creationflags=flags)
