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
    ("pycache", "__pycache__ folders", True),
    ("pyc", ".pyc files", True),
    ("pyinstaller", "PyInstaller build and dist folders", True),
    ("cache", "Test and analysis cache folders", True),
    ("temp", "Temporary Python folders (system temp)", False),
    ("venv", "Unused virtual environments", False),
]


class CleanupPage(BasePage):
    title = "Cleanup"

    def build(self):
        self.items = []
        self.cancel = threading.Event()
        root = wx.BoxSizer(wx.VERTICAL)
        self.root_dir = add_path_row(self, root, "Folder to scan", "Choose folder", self.pick_root)
        self.checks = {}
        for key, label, default in KINDS:
            self.checks[key] = make_check(self, label, root, default)
        row = wx.WrapSizer(wx.HORIZONTAL)
        make_button(self, "Scan", self.start_scan, row)
        make_button(self, "Stop scan", self.stop_scan, row)
        make_button(self, "Select all", lambda: select_all(self.list), row)
        make_button(self, "Delete selected", self.delete, row)
        make_button(self, "Clear pip cache", self.purge, row)
        root.Add(row, 0, wx.EXPAND)
        self.list = add_labeled(self, root, "Found items",
                                lambda p: make_list(p, [("Type", 200), ("Size", 90), ("Path", 520)], "Found items"), 1)
        self.SetSizer(root)
        self.first_focus = self.root_dir

    def first_show(self):
        self.root_dir.SetValue(settings.get("last_project_dir", "") or str(Path.home()))

    def pick_root(self):
        path = choose_directory(self, "Choose the folder to scan", self.root_dir.GetValue())
        if path:
            self.root_dir.SetValue(path)

    def start_scan(self):
        chosen = {k for k, c in self.checks.items() if c.GetValue()}
        if not chosen:
            show_info(self, "Select at least one type.")
            return
        folder = self.root_dir.GetValue().strip()
        file_kinds = set()
        for key in ("pycache", "pyc", "cache"):
            if key in chosen:
                file_kinds.add(key)
        if "pyinstaller" in chosen:
            file_kinds |= {"build", "dist"}
        if file_kinds and not os.path.isdir(folder):
            show_info(self, "The folder to scan was not found.")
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

        self.say("Scan started.")
        run_bg(work, self.scanned, self.fail)

    def stop_scan(self):
        self.cancel.set()
        self.say("Stopping the scan.")

    def scanned(self, found):
        self.items = sorted(found, key=lambda i: i.path.lower())
        self.show_items()
        total = sum(i.size for i in self.items)
        self.say("%d items found. Total %s." % (len(self.items), cm.human_size(total)))

    def show_items(self):
        fill_list(self.list, [(i.label, cm.human_size(i.size), i.path) for i in self.items])

    def delete(self):
        chosen = [self.items[i] for i in selected_indexes(self.list) if i < len(self.items)]
        if not chosen:
            show_info(self, "Select the items to delete. You can also use the Select all button.")
            return
        total = sum(i.size for i in chosen)
        message = "The following %d items will be permanently deleted. Total size: %s. This cannot be undone." % (len(chosen), cm.human_size(total))
        lines = ["%s: %s (%s)" % (i.label, i.path, cm.human_size(i.size)) for i in chosen]
        if not confirm_list(self, "Confirm deletion", message, lines):
            return
        self.say("Deleting.")
        run_bg(lambda: cm.delete_items(chosen), self.deleted, self.fail)

    def deleted(self, outcome):
        count, freed, failures = outcome
        self.items = [i for i in self.items if os.path.exists(i.path)]
        self.show_items()
        text = "%d items deleted, %s freed." % (count, cm.human_size(freed))
        if failures:
            text += " %d items could not be deleted." % len(failures)
        self.say(text)
        if failures:
            show_text(self, "Items that could not be deleted", "\n".join("%s: %s" % f for f in failures))

    def purge(self):
        python = self.python()
        if python and confirm(self, "Clear the pip cache?", "Cache"):
            self.run_task("Clear pip cache", pm.cache_purge_args(python), explain="pip")
