import os
from pathlib import Path

import wx

from core import environment_manager as em
from core import package_manager as pm
from core import project_manager as projects
from core.python_manager import probe
from interface.actions import uninstall_flow
from interface.base import (BasePage, TaskOutput, add_labeled, ask_choice, ask_text, choose_directory,
                            confirm, fill_list, make_button, make_list, open_file_dialog, run_bg,
                            selected_indexes, show_error, show_info)
from interface.dialogs import show_text


class EnvironmentsPage(BasePage):
    title = "Sanal Ortamlar"

    def build(self):
        self.envs = []
        self.packages = []
        root = wx.BoxSizer(wx.VERTICAL)
        self.list = add_labeled(self, root, "Sanal ortamlar",
                                lambda p: make_list(p, [("Ad", 170), ("Python", 100), ("Klasör", 460)], "Sanal ortamlar", multi=False), 2)
        row = wx.WrapSizer(wx.HORIZONTAL)
        make_button(self, "Yeni ortam oluştur", self.create, row)
        make_button(self, "Mevcut ortamı ekle", self.add_existing, row)
        make_button(self, "Ortamı sil", self.delete, row)
        make_button(self, "Ortam ayrıntıları", self.details, row)
        make_button(self, "Etkin yorumlayıcı yap", self.activate, row)
        make_button(self, "Projeyle ilişkilendir", self.associate, row)
        make_button(self, "Klasörü aç", self.open_folder, row)
        make_button(self, "Listeden çıkar", self.unregister, row)
        root.Add(row, 0, wx.EXPAND)
        self.pkg_list = add_labeled(self, root, "Seçili ortamın paketleri",
                                    lambda p: make_list(p, [("Paket", 300), ("Sürüm", 140)], "Seçili ortamın paketleri"), 2)
        self.specs = add_labeled(self, root, "Ortama kurulacak paketler. Boşlukla ayırın", lambda p: wx.TextCtrl(p))
        row2 = wx.WrapSizer(wx.HORIZONTAL)
        make_button(self, "Paketleri listele", self.list_packages, row2)
        make_button(self, "Ortama paket kur", self.install, row2)
        make_button(self, "Seçili paketleri kaldır", self.uninstall, row2)
        make_button(self, "requirements.txt ile hazırla", self.from_requirements, row2)
        root.Add(row2, 0, wx.EXPAND)
        self.output = add_labeled(self, root, "Son işlem çıktısı", lambda p: TaskOutput(p, "Son işlem çıktısı"), 1)
        self.SetSizer(root)
        self.first_focus = self.list

    def first_show(self):
        self.refresh()

    def refresh(self, announce=False):
        self.envs = em.list_envs()
        fill_list(self.list, [(e.name, e.version, e.path) for e in self.envs])
        if announce:
            self.say("%d sanal ortam listelendi." % len(self.envs))

    def current(self):
        picked = selected_indexes(self.list)
        if not picked or picked[0] >= len(self.envs):
            show_info(self, "Önce listeden bir sanal ortam seçin.")
            return None
        return self.envs[picked[0]]

    def create(self):
        interpreters = [i for i in self.ctx.interpreters if i.available and not i.is_venv] or [i for i in self.ctx.interpreters if i.available]
        if not interpreters:
            python = self.python()
            if not python:
                return
            base = python
        else:
            current = self.ctx.python_exe
            default = next((n for n, i in enumerate(interpreters) if i.path == current), 0)
            index = ask_choice(self, "Ortamın temel alacağı Python sürümünü seçin", "Yeni ortam", [i.label for i in interpreters], default)
            if index < 0:
                return
            base = interpreters[index].path
        name = ask_text(self, "Ortam adı:", "Yeni ortam")
        if not name:
            return
        if not em.valid_name(name):
            show_error(self, "Ortam adı geçersiz. Harf, rakam, boşluk, nokta, tire ve alt çizgi kullanın.")
            return
        target = em.env_root() / name
        if target.exists():
            show_error(self, "Bu adla bir klasör zaten var.")
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        self.run_task("Sanal ortam oluştur: " + name, em.create_args(base, target), after=lambda t: self.created(t, target),
                      output=self.output)

    def created(self, task, target):
        if task.returncode == 0:
            self.refresh()

    def add_existing(self):
        path = choose_directory(self, "Sanal ortam klasörünü seçin", str(em.env_root()))
        if not path:
            return
        if not em.is_venv(path):
            show_error(self, "Seçilen klasör bir sanal ortam değil.")
            return
        em.register(path)
        self.refresh()
        self.say("Ortam eklendi.")

    def unregister(self):
        env = self.current()
        if not env:
            return
        if em.under_root(env.path):
            show_info(self, "Bu ortam varsayılan klasörde olduğu için listeden çıkarılamaz. Silmek için Ortamı sil düğmesini kullanın.")
            return
        em.unregister(env.path)
        self.refresh()
        self.say("Ortam listeden çıkarıldı.")

    def delete(self):
        env = self.current()
        if not env:
            return
        message = "Şu sanal ortam ve içindeki tüm paketler kalıcı olarak silinecek:\n%s\nDevam edilsin mi?" % env.path
        if not confirm(self, message, "Ortamı sil"):
            return
        run_bg(lambda: em.delete_env(env.path), lambda _: self.deleted(env), self.fail)

    def deleted(self, env):
        em.unregister(env.path)
        self.refresh()
        self.say("%s ortamı silindi." % env.name)

    def details(self):
        env = self.current()
        if not env:
            return
        if not env.python:
            show_error(self, "Ortamda Python bulunamadı.")
            return
        run_bg(lambda: probe(env.python), lambda info: self.show_details(env, info), self.fail)

    def show_details(self, env, info):
        text = "Ad: %s\nKlasör: %s\nTemel Python: %s\n%s" % (env.name, env.path, env.home, info.details())
        show_text(self, "Ortam ayrıntıları", text)

    def activate(self):
        env = self.current()
        if env and env.python:
            self.ctx.set_python(env.python)
            self.say("Etkin yorumlayıcı %s ortamı oldu." % env.name)

    def associate(self):
        env = self.current()
        if not env:
            return
        items = projects.list_projects()
        if not items:
            show_info(self, "Önce Proje Yöneticisi bölümünden bir proje ekleyin.")
            return
        index = ask_choice(self, "%s ortamı hangi projeyle ilişkilendirilsin?" % env.name, "Projeyle ilişkilendir",
                           [p["name"] for p in items])
        if index >= 0:
            projects.update_project(items[index]["path"], env=env.path)
            self.say("%s ortamı %s projesine atandı." % (env.name, items[index]["name"]))

    def open_folder(self):
        env = self.current()
        if env and hasattr(os, "startfile"):
            os.startfile(env.path)

    def env_python(self):
        env = self.current()
        if not env:
            return None, None
        if not env.python:
            show_error(self, "Ortamda Python bulunamadı.")
            return None, None
        return env, env.python

    def list_packages(self):
        env, python = self.env_python()
        if python:
            run_bg(lambda: pm.list_installed(python), lambda data: self.listed(env, data), self.fail)

    def listed(self, env, data):
        self.packages = data
        fill_list(self.pkg_list, data)
        self.say("%s ortamında %d paket var." % (env.name, len(data)))

    def after_change(self, task):
        if task.returncode == 0:
            self.list_packages()

    def install(self):
        env, python = self.env_python()
        if not python:
            return
        try:
            specs = pm.parse_specs(self.specs.GetValue())
        except pm.PackageError as exc:
            show_error(self, str(exc))
            return
        if not specs:
            show_info(self, "Kurulacak paket adlarını yazın.")
            return
        self.run_task("Ortama paket kur (%s): %s" % (env.name, " ".join(specs)), pm.install_args(python, specs),
                      explain="pip", after=self.after_change, output=self.output)

    def uninstall(self):
        env, python = self.env_python()
        if not python:
            return
        names = [self.packages[i][0] for i in selected_indexes(self.pkg_list) if i < len(self.packages)]
        if not names:
            show_info(self, "Kaldırılacak paketleri paket listesinden seçin.")
            return
        uninstall_flow(self, python, names, self.after_change, self.output)

    def from_requirements(self):
        env, python = self.env_python()
        if not python:
            return
        source = open_file_dialog(self, "requirements.txt seçin", "Metin dosyası|*.txt|Tüm dosyalar|*.*",
                                  self.ctx.settings.get("last_project_dir", ""))
        if source:
            self.run_task("Ortamı hazırla: " + env.name, pm.requirements_args(python, Path(source)),
                          explain="pip", after=self.after_change, output=self.output)
