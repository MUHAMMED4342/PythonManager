import os
import threading
from pathlib import Path

import wx

from core import cleanup_manager as cm
from core import package_manager as pm
from core.settings import settings
from interface.base import (BasePage, add_labeled, add_path_row, choose_directory, confirm, fill_list,
                            make_button, make_check, make_list, run_bg, select_all, selected_indexes,
                            show_info)
from interface.dialogs import confirm_list, show_text

KINDS = [
    ("pycache", "__pycache__ klasörleri", True),
    ("pyc", ".pyc dosyaları", True),
    ("pyinstaller", "PyInstaller build ve dist klasörleri", True),
    ("cache", "Test ve analiz önbellek klasörleri", True),
    ("temp", "Geçici Python klasörleri (sistem temp)", False),
    ("venv", "Kullanılmayan sanal ortamlar", False),
]


class CleanupPage(BasePage):
    title = "Temizlik"

    def build(self):
        self.items = []
        self.cancel = threading.Event()
        root = wx.BoxSizer(wx.VERTICAL)
        self.root_dir = add_path_row(self, root, "Taranacak klasör", "Klasör seç", self.pick_root)
        self.checks = {}
        for key, label, default in KINDS:
            self.checks[key] = make_check(self, label, root, default)
        row = wx.WrapSizer(wx.HORIZONTAL)
        make_button(self, "Tara", self.start_scan, row)
        make_button(self, "Taramayı durdur", self.stop_scan, row)
        make_button(self, "Tümünü seç", lambda: select_all(self.list), row)
        make_button(self, "Seçilenleri sil", self.delete, row)
        make_button(self, "Pip önbelleğini temizle", self.purge, row)
        root.Add(row, 0, wx.EXPAND)
        self.list = add_labeled(self, root, "Bulunan öğeler",
                                lambda p: make_list(p, [("Tür", 200), ("Boyut", 90), ("Yol", 520)], "Bulunan öğeler"), 1)
        self.SetSizer(root)
        self.first_focus = self.root_dir

    def first_show(self):
        self.root_dir.SetValue(settings.get("last_project_dir", "") or str(Path.home()))

    def pick_root(self):
        path = choose_directory(self, "Taranacak klasörü seçin", self.root_dir.GetValue())
        if path:
            self.root_dir.SetValue(path)

    def start_scan(self):
        chosen = {k for k, c in self.checks.items() if c.GetValue()}
        if not chosen:
            show_info(self, "En az bir tür seçin.")
            return
        folder = self.root_dir.GetValue().strip()
        file_kinds = set()
        for key in ("pycache", "pyc", "cache"):
            if key in chosen:
                file_kinds.add(key)
        if "pyinstaller" in chosen:
            file_kinds |= {"build", "dist"}
        if file_kinds and not os.path.isdir(folder):
            show_info(self, "Taranacak klasör bulunamadı.")
            return
        self.cancel = threading.Event()
        cancel = self.cancel

        def work():
            found = []
            if file_kinds:
                found += cm.scan(folder, file_kinds, cancel)
            if "temp" in chosen:
                found += cm.scan_temp()
            if "venv" in chosen:
                found += cm.scan_unused_envs()
            return found

        self.say("Tarama başladı.")
        run_bg(work, self.scanned, self.fail)

    def stop_scan(self):
        self.cancel.set()
        self.say("Tarama durduruluyor.")

    def scanned(self, found):
        self.items = sorted(found, key=lambda i: i.path.lower())
        self.show_items()
        total = sum(i.size for i in self.items)
        self.say("%d öğe bulundu. Toplam %s." % (len(self.items), cm.human_size(total)))

    def show_items(self):
        fill_list(self.list, [(i.label, cm.human_size(i.size), i.path) for i in self.items])

    def delete(self):
        chosen = [self.items[i] for i in selected_indexes(self.list) if i < len(self.items)]
        if not chosen:
            show_info(self, "Silinecek öğeleri seçin. Tümünü seç düğmesi de kullanılabilir.")
            return
        total = sum(i.size for i in chosen)
        message = "Aşağıdaki %d öğe kalıcı olarak silinecek. Toplam boyut: %s. Bu işlem geri alınamaz." % (len(chosen), cm.human_size(total))
        lines = ["%s: %s (%s)" % (i.label, i.path, cm.human_size(i.size)) for i in chosen]
        if not confirm_list(self, "Silme onayı", message, lines):
            return
        self.say("Siliniyor.")
        run_bg(lambda: cm.delete_items(chosen), self.deleted, self.fail)

    def deleted(self, outcome):
        count, freed, failures = outcome
        self.items = [i for i in self.items if os.path.exists(i.path)]
        self.show_items()
        text = "%d öğe silindi, %s yer açıldı." % (count, cm.human_size(freed))
        if failures:
            text += " %d öğe silinemedi." % len(failures)
        self.say(text)
        if failures:
            show_text(self, "Silinemeyen öğeler", "\n".join("%s: %s" % f for f in failures))

    def purge(self):
        python = self.python()
        if python and confirm(self, "Pip önbelleği temizlensin mi?", "Önbellek"):
            self.run_task("Pip önbelleğini temizle", pm.cache_purge_args(python), explain="pip")
