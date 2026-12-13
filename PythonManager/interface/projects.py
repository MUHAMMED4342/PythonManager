import os
from pathlib import Path

import wx

from core import environment_manager as em
from core import package_manager as pm
from core import project_manager as pj
from interface.base import (BasePage, TaskOutput, add_labeled, ask_choice, choose_directory, confirm,
                            fill_list, make_button, make_list, open_file_dialog, run_bg,
                            selected_indexes, show_info)


class ProjectsPage(BasePage):
    title = "Proje Yöneticisi"

    def build(self):
        self.items = []
        root = wx.BoxSizer(wx.VERTICAL)
        columns = [("Proje", 170), ("Giriş dosyası", 150), ("Ortam veya yorumlayıcı", 250), ("Klasör", 380)]
        self.list = add_labeled(self, root, "Projeler", lambda p: make_list(p, columns, "Projeler", multi=False), 2)
        row = wx.WrapSizer(wx.HORIZONTAL)
        make_button(self, "Proje ekle", self.add, row)
        make_button(self, "Projeyi kaldır", self.remove, row)
        make_button(self, "Yorumlayıcı ata", self.assign_python, row)
        make_button(self, "Ortam ata", self.assign_env, row)
        make_button(self, "Giriş dosyasını seç", self.pick_entry, row)
        make_button(self, "requirements.txt oluştur", self.requirements, row)
        make_button(self, "Klasörü aç", self.open_folder, row)
        make_button(self, "Projeyi çalıştır", self.run, row)
        root.Add(row, 0, wx.EXPAND)
        self.output = add_labeled(self, root, "Proje çıktısı", lambda p: TaskOutput(p, "Proje çıktısı"), 2)
        self.SetSizer(root)
        self.first_focus = self.list

    def first_show(self):
        self.refresh()

    def refresh(self, announce=False):
        self.items = pj.list_projects()
        rows = []
        for project in self.items:
            if project.get("env"):
                where = "Ortam: " + Path(project["env"]).name
            elif project.get("python"):
                where = project["python"]
            else:
                where = "Etkin yorumlayıcı"
            entry = Path(pj.detect_entry(project)).name if pj.detect_entry(project) else "seçilmedi"
            rows.append((project["name"], entry, where, project["path"]))
        fill_list(self.list, rows)
        if announce:
            self.say("%d proje listelendi." % len(self.items))

    def current(self):
        picked = selected_indexes(self.list)
        if not picked or picked[0] >= len(self.items):
            show_info(self, "Önce listeden bir proje seçin.")
            return None
        return self.items[picked[0]]

    def add(self):
        path = choose_directory(self, "Proje klasörünü seçin", self.ctx.settings.get("last_project_dir", ""))
        if not path:
            return
        if pj.add_project(path) is None:
            show_info(self, "Bu proje zaten listede.")
            return
        self.refresh()
        self.say("Proje eklendi.")

    def remove(self):
        project = self.current()
        if project and confirm(self, "%s projesi listeden kaldırılsın mı? Klasör silinmez." % project["name"], "Projeyi kaldır"):
            pj.remove_project(project["path"])
            self.refresh()
            self.say("Proje listeden kaldırıldı.")

    def assign_python(self):
        project = self.current()
        usable = [i for i in self.ctx.interpreters if i.available]
        if not project:
            return
        if not usable:
            show_info(self, "Kullanılabilir yorumlayıcı bulunamadı. Python Sürümleri bölümünden tarama yapın.")
            return
        index = ask_choice(self, "Projeye bağlanacak yorumlayıcıyı seçin", "Yorumlayıcı ata", [i.label for i in usable])
        if index >= 0:
            pj.update_project(project["path"], python=usable[index].path, env="")
            self.refresh()
            self.say("Yorumlayıcı projeye bağlandı.")

    def assign_env(self):
        project = self.current()
        if not project:
            return
        envs = em.list_envs()
        if not envs:
            show_info(self, "Sanal ortam yok. Sanal Ortamlar bölümünden oluşturun.")
            return
        index = ask_choice(self, "Projeye atanacak ortamı seçin", "Ortam ata", [e.name for e in envs])
        if index >= 0:
            pj.update_project(project["path"], env=envs[index].path)
            self.refresh()
            self.say("Ortam projeye atandı.")

    def pick_entry(self):
        project = self.current()
        if not project:
            return
        path = open_file_dialog(self, "Giriş dosyasını seçin", "Python dosyaları|*.py;*.pyw|Tüm dosyalar|*.*", project["path"])
        if path:
            pj.update_project(project["path"], entry=path)
            self.refresh()
            self.say("Giriş dosyası seçildi.")

    def python_for(self, project):
        return pj.interpreter_for(project) or self.python()

    def requirements(self):
        project = self.current()
        if not project:
            return
        python = self.python_for(project)
        if not python:
            return
        target = Path(project["path"]) / "requirements.txt"
        if target.exists() and not confirm(self, "requirements.txt zaten var. Üzerine yazılsın mı?", "requirements.txt"):
            return
        run_bg(lambda: pm.write_requirements(python, target),
               lambda count: self.say("%d paket requirements dosyasına yazıldı." % count), self.fail)

    def open_folder(self):
        project = self.current()
        if project and hasattr(os, "startfile"):
            os.startfile(project["path"])

    def run(self):
        project = self.current()
        if not project:
            return
        python = self.python_for(project)
        if not python:
            return
        entry = pj.detect_entry(project)
        if not entry:
            show_info(self, "Giriş dosyası bulunamadı. Giriş dosyasını seç düğmesini kullanın.")
            return
        args = [python, entry] + pj.split_args(project.get("args", ""))
        self.run_task("Proje çalıştır: " + project["name"], args, cwd=project["path"], explain="python", output=self.output)
