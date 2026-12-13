import os
from pathlib import Path

import wx

from core.python_manager import open_console, probe
from interface.base import (BasePage, fill_list, make_button, make_list, open_file_dialog, run_bg,
                            selected_indexes, show_error, show_info)
from interface.dialogs import show_text


class VersionsPage(BasePage):
    title = "Python Versions"

    def build(self):
        root = wx.BoxSizer(wx.VERTICAL)
        self.list = add_labeled_list(self, root)
        row = wx.WrapSizer(wx.HORIZONTAL)
        make_button(self, "Set as active interpreter", self.activate, row)
        make_button(self, "Show details", self.details, row)
        make_button(self, "Rescan", lambda: self.refresh(True), row)
        make_button(self, "Add from file", self.add_manual, row)
        make_button(self, "Open Python command line", self.console, row)
        make_button(self, "Open install folder", self.open_folder, row)
        root.Add(row, 0, wx.EXPAND)
        self.SetSizer(root)
        self.first_focus = self.list
        self.items = []

    def first_show(self):
        if self.ctx.interpreters:
            self.fill()
        else:
            self.refresh()

    def refresh(self, announce=False):
        if announce:
            self.say("Scanning Python interpreters.")
        self.ctx.scan(done=lambda: self.fill(announce))

    def fill(self, announce=False):
        self.items = list(self.ctx.interpreters)
        current = self.ctx.python_exe
        rows = []
        for item in self.items:
            if not item.available:
                state = "Unavailable"
            elif item.path == current:
                state = "Active"
            else:
                state = "Available"
            rows.append((item.version or "?", item.bits, item.pip or "none", item.kind if item.available else "", state, item.path))
        fill_list(self.list, rows)
        if announce:
            self.say("%d interpreters found." % len(self.items))

    def current(self):
        picked = selected_indexes(self.list)
        if not picked or picked[0] >= len(self.items):
            show_info(self, "Select an interpreter from the list first.")
            return None
        return self.items[picked[0]]

    def activate(self):
        item = self.current()
        if not item:
            return
        if not item.available:
            show_error(self, "This interpreter is unavailable: " + item.error)
            return
        self.ctx.set_python(item.path)
        self.fill()
        self.say("The active interpreter is now Python %s." % item.version)

    def details(self):
        item = self.current()
        if item:
            show_text(self, "Interpreter details", item.details())

    def add_manual(self):
        path = open_file_dialog(self, "Choose the python.exe file", "Python|python.exe;python3.exe|All files|*.*")
        if path:
            run_bg(lambda: probe(path), self.added, self.fail)

    def added(self, info):
        if not info.available:
            show_error(self, "This file could not be run: " + info.error)
            return
        if all(i.path != info.path for i in self.ctx.interpreters):
            self.ctx.interpreters.append(info)
        self.fill()
        self.say("Interpreter added.")

    def console(self):
        item = self.current()
        if item and item.available:
            try:
                open_console(item.path, str(Path.home()))
            except OSError as exc:
                show_error(self, str(exc))

    def open_folder(self):
        item = self.current()
        if item and hasattr(os, "startfile"):
            os.startfile(str(Path(item.path).parent))


def add_labeled_list(page, sizer):
    from interface.base import add_labeled

    columns = [("Version", 90), ("Architecture", 80), ("Pip", 80), ("Type", 100), ("Status", 110), ("Path", 460)]
    return add_labeled(page, sizer, "Installed Python interpreters",
                       lambda p: make_list(p, columns, "Installed Python interpreters", multi=False), 1)
