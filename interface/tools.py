import os
import tempfile
from pathlib import Path

import wx

from core.python_manager import open_console
from interface.base import (BasePage, TaskOutput, add_labeled, add_path_row, make_button, open_file_dialog,
                            show_error, show_info)

CHECK_SCRIPT = (
    "import sys\n"
    "source = open(sys.argv[1], 'rb').read()\n"
    "compile(source, sys.argv[1], 'exec', dont_inherit=True)\n"
    "print('Sözdizimi hatası bulunamadı.')\n"
)

MODULE_SCRIPT = (
    "import importlib.util, sys\n"
    "name = sys.argv[1]\n"
    "try:\n"
    "    spec = importlib.util.find_spec(name)\n"
    "except Exception as exc:\n"
    "    print('Denetlenemedi:', exc)\n"
    "    sys.exit(0)\n"
    "if spec is None:\n"
    "    print('Modül bulunamadı: ' + name)\n"
    "else:\n"
    "    print('Modül bulundu: ' + name)\n"
    "    print('Konum:', spec.origin)\n"
)

INFO_SCRIPTS = {
    "Python sürüm bilgisi": (
        "import sys, platform\n"
        "print('Python sürümü:', sys.version)\n"
        "print('Uygulama:', platform.python_implementation())\n"
        "print('Mimari:', platform.architecture()[0])\n"
        "print('Platform:', platform.platform())\n"
        "print('Yorumlayıcı:', sys.executable)\n"
    ),
    "Python kurulum dizini": (
        "import sys, sysconfig\n"
        "print('Ön ek:', sys.prefix)\n"
        "print('Temel ön ek:', getattr(sys, 'base_prefix', sys.prefix))\n"
        "for key in ('stdlib', 'purelib', 'platlib', 'scripts', 'include'):\n"
        "    print(key + ':', sysconfig.get_paths().get(key))\n"
    ),
    "Modül arama yolları": "import sys\nprint('\\n'.join(sys.path))\n",
    "Ortam değişkenleri": "import os\nprint('\\n'.join(k + '=' + v for k, v in sorted(os.environ.items())))\n",
}

PIP_INFO = ("Pip sürüm bilgisi", "Pip yapılandırması")
INFO_NAMES = ["Python sürüm bilgisi", "Pip sürüm bilgisi", "Python kurulum dizini", "Ortam değişkenleri",
              "Pip yapılandırması", "Modül arama yolları"]


class ToolsPage(BasePage):
    title = "Python Araçları"

    def build(self):
        self.temp_files = []
        root = wx.BoxSizer(wx.VERTICAL)
        self.book = wx.Notebook(self, name="Araç grupları")
        self.build_run()
        self.build_info()
        self.build_code()
        root.Add(self.book, 2, wx.EXPAND | wx.ALL, 4)
        self.output = add_labeled(self, root, "Araç çıktısı", lambda p: TaskOutput(p, "Araç çıktısı"), 3)
        self.SetSizer(root)
        self.first_focus = self.book

    def make_tab(self, title):
        panel = wx.Panel(self.book)
        sizer = wx.BoxSizer(wx.VERTICAL)
        panel.SetSizer(sizer)
        self.book.AddPage(panel, title)
        return panel, sizer

    def build_run(self):
        panel, sizer = self.make_tab("Dosya çalıştır")
        self.script = add_path_row(panel, sizer, "Python dosyası", "Python dosyasını seç", self.pick_script)
        self.args = add_labeled(panel, sizer, "Komut satırı argümanları", lambda p: wx.TextCtrl(p))
        self.runner = add_labeled(panel, sizer, "Çalıştıracak yorumlayıcı", lambda p: wx.Choice(p))
        row = wx.BoxSizer(wx.HORIZONTAL)
        make_button(panel, "Dosyayı çalıştır", self.run_script, row)
        make_button(panel, "Sözdizimini denetle", self.check_syntax, row)
        sizer.Add(row, 0)

    def build_info(self):
        panel, sizer = self.make_tab("Bilgi ve ortam")
        self.info_kind = add_labeled(panel, sizer, "Görüntülenecek bilgi", lambda p: wx.Choice(p, choices=INFO_NAMES))
        self.info_kind.SetSelection(0)
        row = wx.BoxSizer(wx.HORIZONTAL)
        make_button(panel, "Bilgiyi göster", self.show_info, row)
        make_button(panel, "Python komut satırını aç", self.open_shell, row)
        sizer.Add(row, 0)

    def build_code(self):
        panel, sizer = self.make_tab("Modül ve kod testi")
        self.module = add_labeled(panel, sizer, "Denetlenecek modül adı", lambda p: wx.TextCtrl(p))
        make_button(panel, "Modülü denetle", self.check_module, sizer)
        self.code = add_labeled(panel, sizer, "Denenecek Python kodu", lambda p: wx.TextCtrl(p, style=wx.TE_MULTILINE | wx.HSCROLL), 1)
        make_button(panel, "Kodu çalıştır", self.run_code, sizer)

    def first_show(self):
        self.fill_runners()

    def activated(self):
        self.fill_runners()

    def fill_runners(self):
        selection = self.runner.GetSelection()
        names = ["Etkin yorumlayıcı"] + [i.label for i in self.ctx.interpreters if i.available]
        self.runner.Set(names)
        self.runner.SetSelection(selection if 0 <= selection < len(names) else 0)

    def runner_python(self):
        index = self.runner.GetSelection()
        if index <= 0:
            return self.python()
        usable = [i for i in self.ctx.interpreters if i.available]
        return usable[index - 1].path if index - 1 < len(usable) else self.python()

    def pick_script(self):
        path = open_file_dialog(self, "Python dosyasını seçin", "Python dosyaları|*.py;*.pyw|Tüm dosyalar|*.*",
                                self.ctx.settings.get("last_project_dir", ""))
        if path:
            self.script.SetValue(path)
            self.ctx.settings.set("last_script", path)

    def script_path(self):
        path = self.script.GetValue().strip()
        if not path or not Path(path).is_file():
            show_info(self, "Önce var olan bir Python dosyası seçin.")
            return ""
        return path

    def focus_output(self, task):
        self.output.flush()
        self.output.SetFocus()

    def finish_quiet(self, task):
        self.focus_output(task)

    def quiet(self, title, args, cwd=None):
        self.run_task(title, args, cwd=cwd, silent=True, record=False, after=self.finish_quiet, output=self.output)

    def run_script(self):
        python = self.runner_python()
        path = self.script_path()
        if not python or not path:
            return
        from core.project_manager import split_args

        args = [python, path] + split_args(self.args.GetValue())
        self.run_task("Dosyayı çalıştır: " + Path(path).name, args, cwd=str(Path(path).parent),
                      explain="python", output=self.output)

    def check_syntax(self):
        python = self.runner_python()
        path = self.script_path()
        if python and path:
            self.run_task("Sözdizimi denetle: " + Path(path).name, [python, "-c", CHECK_SCRIPT, path],
                          explain="python", output=self.output)

    def show_info(self):
        python = self.python()
        if not python:
            return
        kind = self.info_kind.GetStringSelection()
        if kind == "Pip sürüm bilgisi":
            args = [python, "-m", "pip", "--version"]
        elif kind == "Pip yapılandırması":
            args = [python, "-m", "pip", "config", "debug"]
        else:
            args = [python, "-c", INFO_SCRIPTS[kind]]
        self.quiet(kind, args)

    def open_shell(self):
        python = self.python()
        if python:
            try:
                open_console(python, str(Path.home()))
            except OSError as exc:
                show_error(self, str(exc))

    def check_module(self):
        python = self.python()
        name = self.module.GetValue().strip()
        if not python:
            return
        if not name:
            show_info(self, "Denetlenecek modül adını yazın.")
            self.module.SetFocus()
            return
        self.quiet("Modül denetle: " + name, [python, "-c", MODULE_SCRIPT, name])

    def run_code(self):
        python = self.python()
        code = self.code.GetValue()
        if not python:
            return
        if not code.strip():
            show_info(self, "Çalıştırılacak kodu yazın.")
            self.code.SetFocus()
            return
        handle, path = tempfile.mkstemp(suffix=".py", prefix="pm_kod_")
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            stream.write(code)
        self.run_task("Kod testi", [python, path], explain="python",
                      after=lambda task: self.code_done(task, path), output=self.output)

    def code_done(self, task, path):
        try:
            os.remove(path)
        except OSError:
            pass
