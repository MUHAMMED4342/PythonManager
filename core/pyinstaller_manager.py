import os
import shutil
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from .process_manager import run_capture


class BuildError(Exception):
    pass


@dataclass
class BuildOptions:
    script: str = ""
    name: str = ""
    onefile: bool = True
    windowed: bool = False
    icon: str = ""
    add_data: list = field(default_factory=list)
    hidden_imports: list = field(default_factory=list)
    upx: bool = False
    upx_dir: str = ""
    work_dir: str = ""
    dist_dir: str = ""
    spec_file: str = ""
    clean: bool = True
    extra_args: str = ""

    @classmethod
    def from_dict(cls, data):
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in (data or {}).items() if k in known})

    def to_dict(self):
        return asdict(self)


def default_cwd(options):
    if options.work_dir:
        return options.work_dir
    source = options.spec_file or options.script
    if source:
        return str(Path(source).parent)
    return str(Path.cwd())


def split_extra(text):
    import shlex

    if not text.strip():
        return []
    return [t[1:-1] if len(t) > 1 and t[0] == t[-1] == '"' else t for t in shlex.split(text, posix=False)]


def build_args(python, options):
    args = [python, "-m", "PyInstaller", "--noconfirm"]
    if options.clean:
        args.append("--clean")
    if options.dist_dir:
        args += ["--distpath", options.dist_dir]
    if options.upx:
        if options.upx_dir:
            args += ["--upx-dir", options.upx_dir]
    else:
        args.append("--noupx")
    if options.spec_file:
        spec = Path(options.spec_file)
        if not spec.is_file() or spec.suffix.lower() != ".spec":
            raise BuildError("The selected .spec file was not found.")
        args.append(str(spec))
        return args
    script = Path(options.script)
    if not options.script or not script.is_file():
        raise BuildError("Select the Python file to build.")
    args.append("--onefile" if options.onefile else "--onedir")
    args.append("--windowed" if options.windowed else "--console")
    args += ["--name", options.name.strip() or script.stem]
    if options.icon:
        if not Path(options.icon).is_file():
            raise BuildError("Icon file not found.")
        args += ["--icon", options.icon]
    for entry in options.add_data:
        source, _, target = entry.partition(";")
        source_path = Path(source.strip())
        if not source_path.exists():
            raise BuildError("File or folder to add was not found: %s" % source)
        target = target.strip() or (source_path.name if source_path.is_dir() else ".")
        args += ["--add-data", "%s;%s" % (source_path, target)]
    for module in options.hidden_imports:
        args += ["--hidden-import", module]
    args += split_extra(options.extra_args)
    args.append(str(script))
    return args


def pyinstaller_version(python):
    result = run_capture([python, "-m", "PyInstaller", "--version"], timeout=40)
    if result.ok:
        return result.out.strip().splitlines()[-1] if result.out.strip() else ""
    return ""


def output_path(options):
    base = Path(options.dist_dir) if options.dist_dir else Path(default_cwd(options)) / "dist"
    if options.spec_file:
        return str(base)
    name = options.name.strip() or Path(options.script).stem
    if options.onefile:
        return str(base / (name + ".exe"))
    return str(base / name / (name + ".exe"))


def remove_dir(path):
    target = Path(path)
    if not target.is_dir():
        raise BuildError("Folder not found.")
    resolved = target.resolve()
    if resolved == Path(resolved.anchor) or resolved == Path.home():
        raise BuildError("This folder cannot be deleted.")
    shutil.rmtree(target, ignore_errors=False)
    return True


def exists_any(paths):
    return [p for p in paths if os.path.isdir(p)]
