import os
import sys
from functools import lru_cache
from pathlib import Path


def app_dir():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def _writable(path):
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".yazma_denemesi"
        probe.write_text("x", encoding="utf-8")
        probe.unlink()
        return True
    except OSError:
        return False


@lru_cache(maxsize=1)
def data_dir():
    primary = app_dir() / "data"
    if _writable(primary):
        return primary
    fallback = Path(os.environ.get("APPDATA", str(Path.home()))) / "PythonManager"
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback
