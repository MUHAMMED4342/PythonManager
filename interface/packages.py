import re

import wx

from core import package_manager as pm
from core.dependency_manager import DependencyError, load_graph
from interface.actions import uninstall_flow
from interface.base import (BasePage, TaskOutput, add_labeled, ask_choice, ask_text, confirm, fill_list,
                            make_button, make_list, open_file_dialog, run_bg, save_file_dialog,
                            selected_indexes, show_error, show_info)
from interface.dialogs import show_text


class PackagesPage(BasePage):
    title = "Paket Yöneticisi"

    def build(self):
        self.packages = []
        self.view = []
        self.outdated = {}
        self.timer = None
        root = wx.BoxSizer(wx.VERTICAL)
        self.filter = add_labeled(self, root, "Kurulu paketlerde ara", lambda p: wx.TextCtrl(p))
        self.filter.Bind(wx.EVT_TEXT, lambda event: self.apply_filter(True))
        self.list = add_labeled(self, root, "Kurulu paketler",
                                lambda p: make_list(p, [("Paket", 280), ("Sürüm", 120), ("Güncel sürüm", 140)], "Kurulu paketler"), 3)
        self.list.Bind(wx.EVT_KEY_DOWN, self.on_list_key)
        self.specs = add_labeled(self, root, "Kurulacak paketler. Boşlukla ayırın, sürüm için ad==1.2.3 yazın",
                                 lambda p: wx.TextCtrl(p))
        row = wx.WrapSizer(wx.HORIZONTAL)
        make_button(self, "Kur", self.install, row)
        make_button(self, "Seçilileri kaldır", self.uninstall, row)
        make_button(self, "Seçilileri güncelle", self.upgrade, row)
        make_button(self, "Sürüme düşür", self.downgrade, row)
        make_button(self, "Paket bilgisi", self.details, row)
        make_button(self, "Listeyi yenile", lambda: self.refresh(True), row)
        make_button(self, "Güncel sürümleri denetle", self.check_updates, row)
        make_button(self, "PyPI'de ara", self.pypi_search, row)
        make_button(self, "requirements.txt oluştur", self.export_requirements, row)
        make_button(self, "requirements.txt içe aktar", self.import_requirements, row)
        make_button(self, "Pip'i güncelle", self.upgrade_pip, row)
        make_button(self, "Pip önbelleğini temizle", self.purge_cache, row)
        root.Add(row, 0, wx.EXPAND)
        self.output = add_labeled(self, root, "Son işlem çıktısı", lambda p: TaskOutput(p, "Son işlem çıktısı"), 2)
        self.SetSizer(root)
        self.first_focus = self.filter

    def first_show(self):
        self.refresh()

    def refresh(self, announce=False):
        python = self.python() if announce else self.ctx.python_exe
        if not python:
            return
        run_bg(lambda: pm.list_installed(python), lambda data: self.listed(data, announce), self.fail)

    def listed(self, data, announce):
        self.packages = data
        self.apply_filter()
        if announce:
            self.say("%d paket listelendi." % len(data))

    def apply_filter(self, announce=False):
        needle = self.filter.GetValue().strip().lower()
        self.view = [p for p in self.packages if needle in p[0].lower()]
        fill_list(self.list, [(n, v, self.outdated.get(pm.normalize(n), "")) for n, v in self.view])
        if announce and needle:
            if self.timer is not None:
                self.timer.Stop()
            self.timer = wx.CallLater(900, self.announce_count)

    def announce_count(self):
        try:
            self.say("%d paket bulundu." % len(self.view))
        except RuntimeError:
            pass

    def selected_names(self):
        return [self.view[i][0] for i in selected_indexes(self.list) if i < len(self.view)]

    def target_names(self):
        names = self.selected_names()
        if names:
            return names
        try:
            return [pm.base_name(s) for s in pm.parse_specs(self.specs.GetValue())]
        except pm.PackageError:
            return []

    def on_list_key(self, event):
        key = event.GetKeyCode()
        if key == wx.WXK_DELETE:
            self.uninstall()
        elif key in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            self.details()
        else:
            event.Skip()

    def after_change(self, task):
        if task.returncode == 0:
            self.refresh()

    def install(self):
        python = self.python()
        if not python:
            return
        try:
            specs = pm.parse_specs(self.specs.GetValue())
        except pm.PackageError as exc:
            show_error(self, str(exc))
            return
        if not specs:
            show_info(self, "Kurulacak paket adlarını yazın.")
            self.specs.SetFocus()
            return
        self.run_task("Paket kur: " + " ".join(specs), pm.install_args(python, specs),
                      explain="pip", after=self.after_change, output=self.output)

    def uninstall(self):
        python = self.python()
        if not python:
            return
        names = self.target_names()
        if not names:
            show_info(self, "Kaldırılacak paketleri listeden seçin.")
            return
        uninstall_flow(self, python, names, self.after_change, self.output)

    def upgrade(self):
        python = self.python()
        if not python:
            return
        names = self.target_names()
        if not names:
            show_info(self, "Güncellenecek paketleri listeden seçin.")
            return
        self.run_task("Paket güncelle: " + " ".join(names), pm.install_args(python, names, upgrade=True),
                      explain="pip", after=self.after_change, output=self.output)

    def downgrade(self):
        python = self.python()
        names = self.selected_names()
        if not python:
            return
        if len(names) != 1:
            show_info(self, "Sürümü düşürülecek tek bir paket seçin.")
            return
        name = names[0]
        run_bg(lambda: pm.pypi_lookup(name), lambda info: self.pick_version(python, name, info),
               lambda exc: self.pick_version(python, name, None))

    def pick_version(self, python, name, info):
        version = ""
        if info and info["versions"]:
            versions = info["versions"][:80]
            index = ask_choice(self, "%s paketi için sürüm seçin" % name, "Sürüme düşür", versions)
            if index >= 0:
                version = versions[index]
        else:
            version = ask_text(self, "PyPI'ye ulaşılamadı. Kurulacak sürümü yazın:", "Sürüme düşür")
        if not version:
            return
        self.run_task("Sürüm değiştir: %s==%s" % (name, version), pm.install_args(python, ["%s==%s" % (name, version)]),
                      explain="pip", after=self.after_change, output=self.output)

    def details(self):
        python = self.python()
        names = self.selected_names()
        if not python:
            return
        if len(names) != 1:
            show_info(self, "Bilgisi görüntülenecek tek bir paket seçin.")
            return
        name = names[0]

        def collect():
            text = pm.show_text(python, name)
            try:
                graph = load_graph(python)
                node = graph.get(pm.normalize(name))
                if node:
                    users = [n["name"] for n in graph.values() if pm.normalize(name) in n["requires"]]
                    text += "\n\nGerektirdikleri: " + (", ".join(node["requires"]) or "yok")
                    text += "\nBu paketi gerektirenler: " + (", ".join(sorted(users)) or "yok")
            except DependencyError:
                pass
            return text

        run_bg(collect, lambda text: show_text(self, "Paket bilgisi: " + name, text), self.fail)

    def check_updates(self):
        python = self.python()
        if not python:
            return
        self.say("Güncel sürümler denetleniyor.")
        run_bg(lambda: pm.list_outdated(python), self.updates_ready, self.fail)

    def updates_ready(self, data):
        self.outdated = data
        self.apply_filter()
        self.say("%d paket için güncelleme var." % len(data) if data else "Tüm paketler güncel.")

    def pypi_search(self):
        name = ask_text(self, "PyPI'de aranacak paketin tam adı:", "PyPI'de ara", self.filter.GetValue().strip())
        if not name:
            return
        self.say("PyPI'de aranıyor.")
        run_bg(lambda: pm.pypi_lookup(name), lambda info: self.pypi_result(name, info), self.fail)

    def pypi_result(self, name, info):
        if info is None:
            show_info(self, "PyPI'de '%s' adlı paket bulunamadı. Arama tam ad ile yapılır." % name)
            return
        lines = [
            "Paket: " + info["name"],
            "Son sürüm: " + info["version"],
            "Özet: " + info["summary"],
            "Gerekli Python: " + (info["requires_python"] or "belirtilmemiş"),
            "Adres: " + info["home"],
            "",
            "Son sürümler: " + ", ".join(info["versions"][:25]),
        ]
        self.specs.SetValue(info["name"])
        show_text(self, "PyPI: " + info["name"], "\n".join(lines))

    def export_requirements(self):
        python = self.python()
        if not python:
            return
        target = save_file_dialog(self, "requirements.txt kaydet", "requirements.txt", "Metin dosyası|*.txt",
                                  self.ctx.settings.get("last_project_dir", ""))
        if not target:
            return
        run_bg(lambda: pm.write_requirements(python, target),
               lambda count: self.say("%d paket requirements dosyasına yazıldı." % count), self.fail)

    def import_requirements(self):
        python = self.python()
        if not python:
            return
        source = open_file_dialog(self, "requirements.txt seç", "Metin dosyası|*.txt|Tüm dosyalar|*.*",
                                  self.ctx.settings.get("last_project_dir", ""))
        if not source:
            return
        self.run_task("Gereksinimleri kur: " + re.sub(r".*[\\/]", "", source), pm.requirements_args(python, source),
                      explain="pip", after=self.after_change, output=self.output)

    def upgrade_pip(self):
        python = self.python()
        if python:
            self.run_task("Pip güncelle", pm.upgrade_pip_args(python), explain="pip",
                          after=self.after_change, output=self.output)

    def purge_cache(self):
        python = self.python()
        if python and confirm(self, "Pip önbelleği temizlensin mi?", "Önbellek"):
            self.run_task("Pip önbelleğini temizle", pm.cache_purge_args(python), explain="pip", output=self.output)
