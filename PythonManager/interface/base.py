import threading
import time

import wx


def format_time(stamp):
    if not stamp:
        return ""
    return time.strftime("%d.%m.%Y %H:%M:%S", time.localtime(stamp))


def message_box(parent, text, title, style):
    dialog = wx.MessageDialog(parent, text, title, style)
    try:
        if style & wx.YES_NO:
            dialog.SetYesNoLabels("Evet", "Hayır")
        else:
            dialog.SetOKLabel("Tamam")
        return dialog.ShowModal()
    finally:
        dialog.Destroy()


def show_info(parent, text, title="Python Manager"):
    message_box(parent, text, title, wx.OK | wx.ICON_INFORMATION)


def show_error(parent, text, title="Hata"):
    message_box(parent, text, title, wx.OK | wx.ICON_ERROR)


def confirm(parent, text, title="Onay", default_yes=False):
    style = wx.YES_NO | wx.ICON_QUESTION | (wx.YES_DEFAULT if default_yes else wx.NO_DEFAULT)
    return message_box(parent, text, title, style) == wx.ID_YES


def ask_text(parent, message, title, default=""):
    dialog = wx.TextEntryDialog(parent, message, title, default)
    try:
        if dialog.ShowModal() == wx.ID_OK:
            return dialog.GetValue().strip()
        return ""
    finally:
        dialog.Destroy()


def ask_choice(parent, message, title, choices, selection=0):
    dialog = wx.SingleChoiceDialog(parent, message, title, choices)
    dialog.SetSelection(max(0, selection))
    try:
        if dialog.ShowModal() == wx.ID_OK:
            return dialog.GetSelection()
        return -1
    finally:
        dialog.Destroy()


def open_file_dialog(parent, title, wildcard="Tüm dosyalar|*.*", default_dir=""):
    dialog = wx.FileDialog(parent, title, defaultDir=default_dir, wildcard=wildcard,
                           style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
    try:
        return dialog.GetPath() if dialog.ShowModal() == wx.ID_OK else ""
    finally:
        dialog.Destroy()


def save_file_dialog(parent, title, default_name, wildcard="Tüm dosyalar|*.*", default_dir=""):
    dialog = wx.FileDialog(parent, title, defaultDir=default_dir, defaultFile=default_name,
                           wildcard=wildcard, style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT)
    try:
        return dialog.GetPath() if dialog.ShowModal() == wx.ID_OK else ""
    finally:
        dialog.Destroy()


def choose_directory(parent, title, default_dir=""):
    dialog = wx.DirDialog(parent, title, defaultPath=default_dir, style=wx.DD_DEFAULT_STYLE | wx.DD_DIR_MUST_EXIST)
    try:
        return dialog.GetPath() if dialog.ShowModal() == wx.ID_OK else ""
    finally:
        dialog.Destroy()


def copy_text(text):
    if wx.TheClipboard.Open():
        try:
            wx.TheClipboard.SetData(wx.TextDataObject(text))
        finally:
            wx.TheClipboard.Close()
        return True
    return False


def default_fail(exc):
    show_error(None, str(exc) or exc.__class__.__name__)


def run_bg(func, done=None, fail=None):
    def work():
        try:
            result = func()
        except Exception as exc:
            wx.CallAfter(fail or default_fail, exc)
            return
        if done:
            wx.CallAfter(done, result)

    threading.Thread(target=work, daemon=True).start()


def make_button(parent, label, handler, sizer=None):
    button = wx.Button(parent, label=label, name=label)
    button.Bind(wx.EVT_BUTTON, lambda event: handler())
    if sizer is not None:
        sizer.Add(button, 0, wx.ALL, 3)
    return button


def make_check(parent, label, sizer, value=False):
    box = wx.CheckBox(parent, label=label, name=label)
    box.SetValue(value)
    sizer.Add(box, 0, wx.ALL, 6)
    return box


def add_labeled(parent, sizer, label, factory, proportion=0):
    sizer.Add(wx.StaticText(parent, label=label), 0, wx.LEFT | wx.RIGHT | wx.TOP, 6)
    control = factory(parent)
    sizer.Add(control, proportion, wx.EXPAND | wx.ALL, 4)
    return control


def add_path_row(parent, sizer, label, button_label, handler):
    sizer.Add(wx.StaticText(parent, label=label), 0, wx.LEFT | wx.RIGHT | wx.TOP, 6)
    row = wx.BoxSizer(wx.HORIZONTAL)
    entry = wx.TextCtrl(parent, name=label)
    row.Add(entry, 1, wx.EXPAND | wx.RIGHT, 4)
    make_button(parent, button_label, handler, row)
    sizer.Add(row, 0, wx.EXPAND | wx.ALL, 4)
    return entry


def readonly_text(parent):
    return wx.TextCtrl(parent, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.HSCROLL)


def make_list(parent, columns, name, multi=True):
    style = wx.LC_REPORT | wx.BORDER_SUNKEN
    if not multi:
        style |= wx.LC_SINGLE_SEL
    control = wx.ListCtrl(parent, style=style, name=name)
    for index, (title, width) in enumerate(columns):
        control.InsertColumn(index, title, width=width)
    return control


def fill_list(control, rows):
    control.Freeze()
    try:
        control.DeleteAllItems()
        for row in rows:
            index = control.InsertItem(control.GetItemCount(), str(row[0]))
            for column, value in enumerate(row[1:], 1):
                control.SetItem(index, column, str(value))
    finally:
        control.Thaw()
    if control.GetItemCount():
        control.Focus(0)
        control.Select(0)


def selected_indexes(control):
    result = []
    index = control.GetFirstSelected()
    while index != -1:
        result.append(index)
        index = control.GetNextSelected(index)
    return result


def select_all(control):
    for index in range(control.GetItemCount()):
        control.Select(index)


class TaskOutput(wx.TextCtrl):
    def __init__(self, parent, name="Çıktı"):
        super().__init__(parent, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.HSCROLL, name=name)
        self.task = None
        self.index = 0
        self.streams = None
        self.timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, lambda event: self.flush(), self.timer)
        self.Bind(wx.EVT_WINDOW_DESTROY, self.on_destroy)

    def on_destroy(self, event):
        if event.GetEventObject() is self:
            self.timer.Stop()
        event.Skip()

    def attach(self, task, streams=None):
        self.task = task
        self.index = 0
        self.streams = streams
        self.Clear()
        self.flush()
        if not self.timer.IsRunning():
            self.timer.Start(250)

    def flush(self):
        if self.task is None:
            return
        entries = self.task.snapshot(self.index)
        self.index += len(entries)
        text = "\n".join(t for s, t in entries if self.streams is None or s in self.streams)
        if text:
            position = self.GetInsertionPoint()
            self.AppendText(text + "\n")
            self.SetInsertionPoint(position)
        if not entries and not self.task.running:
            self.timer.Stop()


class BasePage(wx.Panel):
    title = ""

    def __init__(self, parent, ctx):
        super().__init__(parent, style=wx.TAB_TRAVERSAL)
        self.ctx = ctx
        self.loaded = False
        self.first_focus = None
        self.build()
        ctx.observe(self.python_changed)

    def build(self):
        pass

    def first_show(self):
        pass

    def activated(self):
        pass

    def refresh(self, announce=False):
        pass

    def on_show(self):
        if not self.loaded:
            self.loaded = True
            self.first_show()
        self.activated()

    def python_changed(self, path):
        if self.loaded:
            self.refresh()

    def focus_first(self):
        if self.first_focus is not None:
            self.first_focus.SetFocus()
        else:
            self.SetFocus()

    def python(self):
        return self.ctx.require_python()

    def say(self, text, interrupt=False):
        self.ctx.speech.speak(text, interrupt)

    def fail(self, exc):
        show_error(self, str(exc) or exc.__class__.__name__)

    def run_task(self, title, args, cwd=None, explain=None, after=None, output=None, silent=False, record=True):
        callback = None
        if after is not None:
            callback = lambda task: wx.CallAfter(self.run_after, after, task)
        task = self.ctx.manager.start(title, args, cwd=cwd, on_done=callback, explain=explain,
                                      silent=silent, record=record)
        if output is not None:
            output.attach(task)
        return task

    def run_after(self, function, task):
        try:
            function(task)
        except RuntimeError:
            pass
