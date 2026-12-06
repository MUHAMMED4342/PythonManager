import os
import subprocess
from pathlib import Path

import wx

from core import package_manager as pm
from core import pyinstaller_manager as pi
from core.settings import settings
from interface.base import (BasePage, TaskOutput, add_labeled, add_path_row, ask_text, choose_directory,
                            confirm, make_button, make_check, open_file_dialog, run_bg, show_error,
                            show_info)
from interface.dialogs import show_text


class ExeBuilderPage(BasePage):
    title = "EXE Oluşturucu"

    def build(self):
        self.current = None
        root = wx.BoxSizer(wx.VERTICAL)
        actions = wx.BoxSizer(wx.HORIZONTAL)
        make_button(self, "Derle", self.start_build, actions)
        make_button(self, "Derlemeyi iptal et", self.cancel_build, actions)
        make_button(self, "Derleme komutunu göster", self.show_command, actions)
        self.book = wx.Notebook(self, name="Derleme ayarları")
        self.build_basic()
        self.build_advanced()
        self.build_tools()
        root.Add(self.book, 3, wx.EXPAND | wx.ALL, 4)
        root.Add(actions, 0, wx.EXPAND)
        self.output = add_labeled(self, root, "Canlı derleme çıktısı", lambda p: TaskOutput(p, "Canlı derleme çıktısı"), 2)
        self.SetSizer(root)
        self.first_focus = self.book

    def make_tab(self, title):
        panel = wx.Panel(self.book)
        sizer = wx.BoxSizer(wx.VERTICAL)
        panel.SetSizer(sizer)
        self.book.AddPage(panel, title)
        return panel, sizer

    def build_basic(self):
        panel, sizer = self.make_tab("Temel ayarlar")
        self.script = add_path_row(panel, sizer, "Python dosyası", "Python dosyasını seç", self.pick_script)
        self.name = add_labeled(panel, sizer, "Program adı", lambda p: wx.TextCtrl(p))
        self.icon = add_path_row(panel, sizer, "İkon dosyası (.ico)", "İkon dosyasını seç", self.pick_icon)
        self.dist = add_path_row(panel, sizer, "Çıktı klasörü", "Çıktı klasörünü seç", self.pick_dist)
        self.cwd = add_path_row(panel, sizer, "Çalışma klasörü", "Çalışma klasörünü seç", self.pick_cwd)
        self.onefile = make_check(panel, "Tek dosya EXE oluştur", sizer, True)
        self.windowed = make_check(panel, "Konsol penceresini gizle", sizer)

    def build_advanced(self):
        panel, sizer = self.make_tab("Gelişmiş ayarlar")
        self.data = add_labeled(panel, sizer, "Ek dosya ve klasörler. Her satıra kaynak;hedef yazın",
                                lambda p: wx.TextCtrl(p, style=wx.TE_MULTILINE), 1)
        row = wx.BoxSizer(wx.HORIZONTAL)
        make_button(panel, "Ek dosya ekle", self.add_file, row)
        make_button(panel, "Ek klasör ekle", self.add_folder, row)
        sizer.Add(row, 0)
        self.hidden = add_labeled(panel, sizer, "Hidden import modülleri. Virgülle ayırın", lambda p: wx.TextCtrl(p))
        self.extra = add_labeled(panel, sizer, "Ek PyInstaller seçenekleri", lambda p: wx.TextCtrl(p))
        self.spec = add_path_row(panel, sizer, ".spec dosyası. Seçilirse diğer ayarlar kullanılmaz",
                                 ".spec dosyasını seç", self.pick_spec)
        self.upx = make_check(panel, "UPX ile sıkıştır", sizer)
        self.upx_dir = add_path_row(panel, sizer, "UPX klasörü", "UPX klasörünü seç", self.pick_upx)
        self.clean = make_check(panel, "Derlemeden önce önbelleği temizle", sizer, True)

    def build_tools(self):
        panel, sizer = self.make_tab("Profiller ve araçlar")
        self.profiles = add_labeled(panel, sizer, "Kayıtlı derleme profilleri", lambda p: wx.Choice(p))
        row = wx.WrapSizer(wx.HORIZONTAL)
        make_button(panel, "Profili yükle", self.load_profile, row)
        make_button(panel, "Profili kaydet", self.save_profile, row)
        make_button(panel, "Profili sil", self.delete_profile, row)
        make_button(panel, "PyInstaller kur", lambda: self.install_pyinstaller(False), row)
        make_button(panel, "PyInstaller güncelle", lambda: self.install_pyinstaller(True), row)
        make_button(panel, "Build klasörünü temizle", lambda: self.clean_folder("build"), row)
        make_button(panel, "Dist klasörünü temizle", lambda: self.clean_folder("dist"), row)
        make_button(panel, "Çıktı klasörünü aç", self.open_output, row)
        sizer.Add(row, 0, wx.EXPAND)

    def first_show(self):
        saved = settings.get("last_build", {})
        if saved:
            self.apply(pi.BuildOptions.from_dict(saved))
        else:
            defaults = settings.get("exe_defaults", {})
            self.apply(pi.BuildOptions(onefile=defaults.get("onefile", True), windowed=defaults.get("windowed", False),
                                       upx=defaults.get("upx", False), clean=defaults.get("clean", True),
                                       dist_dir=defaults.get("output_dir", "")))
        self.refresh_profiles()

    def collect(self):
        return pi.BuildOptions(
            script=self.script.GetValue().strip(),
            name=self.name.GetValue().strip(),
            onefile=self.onefile.GetValue(),
            windowed=self.windowed.GetValue(),
            icon=self.icon.GetValue().strip(),
            add_data=[l.strip() for l in self.data.GetValue().splitlines() if l.strip()],
            hidden_imports=[m.strip() for m in self.hidden.GetValue().split(",") if m.strip()],
            upx=self.upx.GetValue(),
            upx_dir=self.upx_dir.GetValue().strip(),
            work_dir=self.cwd.GetValue().strip(),
            dist_dir=self.dist.GetValue().strip(),
            spec_file=self.spec.GetValue().strip(),
            clean=self.clean.GetValue(),
            extra_args=self.extra.GetValue().strip(),
        )

    def apply(self, options):
        self.script.SetValue(options.script)
        self.name.SetValue(options.name)
        self.onefile.SetValue(options.onefile)
        self.windowed.SetValue(options.windowed)
        self.icon.SetValue(options.icon)
        self.data.SetValue("\n".join(options.add_data))
        self.hidden.SetValue(", ".join(options.hidden_imports))
        self.upx.SetValue(options.upx)
        self.upx_dir.SetValue(options.upx_dir)
        self.cwd.SetValue(options.work_dir)
        self.dist.SetValue(options.dist_dir)
        self.spec.SetValue(options.spec_file)
        self.clean.SetValue(options.clean)
        self.extra.SetValue(options.extra_args)

    def start_dir(self):
        return self.cwd.GetValue().strip() or settings.get("last_project_dir", "")

    def pick_script(self):
        path = open_file_dialog(self, "Python dosyasını seçin", "Python dosyaları|*.py;*.pyw|Tüm dosyalar|*.*", self.start_dir())
        if path:
            self.script.SetValue(path)
            if not self.name.GetValue().strip():
                self.name.SetValue(Path(path).stem)
            if not self.cwd.GetValue().strip():
                self.cwd.SetValue(str(Path(path).parent))
            settings.set("last_project_dir", str(Path(path).parent))

    def pick_icon(self):
        path = open_file_dialog(self, "İkon dosyasını seçin", "İkon|*.ico|Tüm dosyalar|*.*", self.start_dir())
        if path:
            self.icon.SetValue(path)

    def pick_dist(self):
        path = choose_directory(self, "Çıktı klasörünü seçin", self.start_dir())
        if path:
            self.dist.SetValue(path)

    def pick_cwd(self):
        path = choose_directory(self, "Çalışma klasörünü seçin", self.start_dir())
        if path:
            self.cwd.SetValue(path)

    def pick_spec(self):
        path = open_file_dialog(self, ".spec dosyasını seçin", "Spec dosyası|*.spec|Tüm dosyalar|*.*", self.start_dir())
        if path:
            self.spec.SetValue(path)

    def pick_upx(self):
        path = choose_directory(self, "UPX klasörünü seçin", self.start_dir())
        if path:
            self.upx_dir.SetValue(path)

    def append_data(self, source):
        current = self.data.GetValue().rstrip("\n")
        line = source + ";" + (Path(source).name if Path(source).is_dir() else ".")
        self.data.SetValue((current + "\n" if current else "") + line)

    def add_file(self):
        path = open_file_dialog(self, "Eklenecek dosyayı seçin", "Tüm dosyalar|*.*", self.start_dir())
        if path:
            self.append_data(path)
            self.say("Dosya eklendi.")

    def add_folder(self):
        path = choose_directory(self, "Eklenecek klasörü seçin", self.start_dir())
        if path:
            self.append_data(path)
            self.say("Klasör eklendi.")

    def refresh_profiles(self, select=""):
        names = sorted(settings.get("profiles", {}))
        self.profiles.Set(names)
        if names:
            self.profiles.SetSelection(names.index(select) if select in names else 0)

    def load_profile(self):
        name = self.profiles.GetStringSelection()
        data = settings.get("profiles", {}).get(name)
        if not data:
            show_info(self, "Yüklenecek profil yok.")
            return
        self.apply(pi.BuildOptions.from_dict(data))
        self.say("%s profili yüklendi." % name)

    def save_profile(self):
        name = ask_text(self, "Profil adı:", "Profili kaydet", self.profiles.GetStringSelection())
        if not name:
            return
        profiles = settings.get("profiles", {})
        profiles[name] = self.collect().to_dict()
        settings.set("profiles", profiles)
        self.refresh_profiles(name)
        self.say("%s profili kaydedildi." % name)

    def delete_profile(self):
        name = self.profiles.GetStringSelection()
        if not name:
            return
        if confirm(self, "%s profili silinsin mi?" % name, "Profili sil"):
            profiles = settings.get("profiles", {})
            profiles.pop(name, None)
            settings.set("profiles", profiles)
            self.refresh_profiles()
            self.say("Profil silindi.")

    def prepared(self):
        python = self.python()
        if not python:
            return None
        options = self.collect()
        try:
            return python, options, pi.build_args(python, options)
        except pi.BuildError as exc:
            show_error(self, str(exc))
            return None

    def show_command(self):
        ready = self.prepared()
        if ready:
            python, options, args = ready
            text = subprocess.list2cmdline(args) + "\n\nÇalışma klasörü: " + pi.default_cwd(options)
            show_text(self, "Derleme komutu", text)

    def start_build(self):
        ready = self.prepared()
        if not ready:
            return
        python, options, args = ready
        if self.current is not None and self.current.running:
            show_info(self, "Devam eden bir derleme var. Önce iptal edin.")
            return
        self.say("PyInstaller denetleniyor.")
        run_bg(lambda: pi.pyinstaller_version(python),
               lambda version: self.checked(version, python, options, args), self.fail)

    def checked(self, version, python, options, args):
        if version:
            self.launch(options, args)
            return
        if confirm(self, "Bu yorumlayıcıda PyInstaller kurulu değil. Şimdi kurulsun mu?", "PyInstaller", True):
            self.run_task("PyInstaller kur", pm.install_args(python, ["pyinstaller"]), explain="pip",
                          after=lambda task: self.launch(options, args) if task.returncode == 0 else None,
                          output=self.output)

    def launch(self, options, args):
        settings.set("last_build", options.to_dict())
        title = "EXE oluştur: " + (options.name or Path(options.script or options.spec_file).stem)
        self.current = self.run_task(title, args, cwd=pi.default_cwd(options), explain="pyinstaller",
                                     after=lambda task: self.built(task, options), output=self.output)

    def built(self, task, options):
        if task.returncode == 0:
            self.say("Çıktı konumu: " + pi.output_path(options))

    def cancel_build(self):
        if self.current is not None and self.ctx.manager.cancel(self.current):
            return
        show_info(self, "İptal edilecek bir derleme yok.")

    def install_pyinstaller(self, upgrade):
        python = self.python()
        if python:
            title = "PyInstaller güncelle" if upgrade else "PyInstaller kur"
            self.run_task(title, pm.install_args(python, ["pyinstaller"], upgrade=upgrade), explain="pip", output=self.output)

    def folder_for(self, kind):
        options = self.collect()
        base = Path(pi.default_cwd(options))
        if kind == "dist" and options.dist_dir:
            return Path(options.dist_dir)
        return base / kind

    def clean_folder(self, kind):
        target = self.folder_for(kind)
        if not target.is_dir():
            show_info(self, "%s klasörü bulunamadı: %s" % (kind, target))
            return
        if not confirm(self, "Şu klasör ve içindekiler kalıcı olarak silinecek:\n%s\nDevam edilsin mi?" % target, "Klasörü temizle"):
            return
        run_bg(lambda: pi.remove_dir(target), lambda _: self.say("%s klasörü silindi." % kind), self.fail)

    def open_output(self):
        options = self.collect()
        target = Path(options.dist_dir) if options.dist_dir else Path(pi.default_cwd(options)) / "dist"
        if not target.is_dir():
            show_info(self, "Çıktı klasörü henüz yok.")
            return
        if hasattr(os, "startfile"):
            os.startfile(str(target))
