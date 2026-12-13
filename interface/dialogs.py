import wx

from core.python_manager import probe
from interface.base import (copy_text, make_list, open_file_dialog, run_bg, selected_indexes,
                            show_error)


class TextDialog(wx.Dialog):
    def __init__(self, parent, title, text):
        super().__init__(parent, title=title, size=(760, 520), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        root = wx.BoxSizer(wx.VERTICAL)
        self.box = wx.TextCtrl(self, value=text, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.HSCROLL, name=title)
        root.Add(self.box, 1, wx.EXPAND | wx.ALL, 10)
        row = wx.BoxSizer(wx.HORIZONTAL)
        copy_button = wx.Button(self, label="Copy to clipboard")
        close_button = wx.Button(self, wx.ID_CANCEL, "Close")
        row.Add(copy_button, 0, wx.ALL, 6)
        row.Add(close_button, 0, wx.ALL, 6)
        root.Add(row, 0, wx.ALIGN_RIGHT)
        self.SetSizer(root)
        copy_button.Bind(wx.EVT_BUTTON, lambda event: copy_text(text))
        close_button.SetDefault()
        self.box.SetFocus()
        self.box.SetInsertionPoint(0)


def show_text(parent, title, text):
    dialog = TextDialog(parent, title, text)
    try:
        dialog.ShowModal()
    finally:
        dialog.Destroy()


def confirm_list(parent, title, message, lines, ok_label="Delete"):
    dialog = wx.Dialog(parent, title=title, size=(760, 540), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
    root = wx.BoxSizer(wx.VERTICAL)
    box = wx.TextCtrl(dialog, value=message + "\n\n" + "\n".join(lines),
                      style=wx.TE_MULTILINE | wx.TE_READONLY | wx.HSCROLL, name=title)
    root.Add(box, 1, wx.EXPAND | wx.ALL, 10)
    row = wx.BoxSizer(wx.HORIZONTAL)
    accept = wx.Button(dialog, wx.ID_OK, ok_label)
    cancel = wx.Button(dialog, wx.ID_CANCEL, "Cancel")
    row.Add(accept, 0, wx.ALL, 6)
    row.Add(cancel, 0, wx.ALL, 6)
    root.Add(row, 0, wx.ALIGN_RIGHT)
    dialog.SetSizer(root)
    cancel.SetDefault()
    box.SetFocus()
    box.SetInsertionPoint(0)
    try:
        return dialog.ShowModal() == wx.ID_OK
    finally:
        dialog.Destroy()


class InterpreterDialog(wx.Dialog):
    def __init__(self, parent, ctx):
        super().__init__(parent, title="Choose Python interpreter", size=(840, 480),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.ctx = ctx
        self.selected = ""
        self.items = []
        root = wx.BoxSizer(wx.VERTICAL)
        root.Add(wx.StaticText(self, label="Found interpreters"), 0, wx.ALL, 8)
        self.list = make_list(self, [("Version", 90), ("Architecture", 80), ("Type", 110), ("Path", 500)],
                              "Found interpreters", multi=False)
        root.Add(self.list, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        row = wx.BoxSizer(wx.HORIZONTAL)
        accept = wx.Button(self, wx.ID_OK, "Select")
        browse = wx.Button(self, label="Add from file")
        rescan = wx.Button(self, label="Rescan")
        cancel = wx.Button(self, wx.ID_CANCEL, "Cancel")
        for button in (accept, browse, rescan, cancel):
            row.Add(button, 0, wx.ALL, 6)
        root.Add(row, 0, wx.ALIGN_RIGHT)
        self.SetSizer(root)
        accept.Bind(wx.EVT_BUTTON, self.on_accept)
        browse.Bind(wx.EVT_BUTTON, self.on_browse)
        rescan.Bind(wx.EVT_BUTTON, self.on_rescan)
        self.list.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.on_accept)
        accept.SetDefault()
        self.fill()
        self.list.SetFocus()

    def fill(self):
        try:
            self.items = [i for i in self.ctx.interpreters if i.available]
            self.list.DeleteAllItems()
            current = self.ctx.python_exe
            chosen = 0
            for position, item in enumerate(self.items):
                index = self.list.InsertItem(position, item.version)
                self.list.SetItem(index, 1, item.bits)
                self.list.SetItem(index, 2, item.kind)
                self.list.SetItem(index, 3, item.path)
                if current and item.path == current:
                    chosen = position
            if self.items:
                self.list.Select(chosen)
                self.list.Focus(chosen)
        except RuntimeError:
            pass

    def on_accept(self, event):
        picked = selected_indexes(self.list)
        if not picked:
            return
        self.selected = self.items[picked[0]].path
        self.EndModal(wx.ID_OK)

    def on_browse(self, event):
        path = open_file_dialog(self, "Choose the python.exe file", "Python|python.exe;python3.exe|All files|*.*")
        if not path:
            return
        run_bg(lambda: probe(path), self.added, self.failed)

    def added(self, info):
        if not info.available:
            show_error(self, "This file could not be run: " + info.error)
            return
        if all(i.path != info.path for i in self.ctx.interpreters):
            self.ctx.interpreters.append(info)
        self.fill()

    def failed(self, exc):
        show_error(self, str(exc))

    def on_rescan(self, event):
        self.ctx.speech.speak("Scanning interpreters.")
        self.ctx.scan(done=self.fill)
