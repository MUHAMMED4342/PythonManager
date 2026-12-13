import time

import wx

from core.process_manager import STATUS_TEXT
from core.project_manager import split_args
from core.settings import settings
from interface.base import (BasePage, TaskOutput, add_labeled, confirm, copy_text, fill_list,
                            make_button, make_list, selected_indexes, show_info)

FILTERS = [("Tümü", None), ("Yalnızca çıktı", {"out"}), ("Yalnızca hatalar", {"err"})]


class ConsolePage(BasePage):
    title = "Komut Merkezi"

    def build(self):
        self.shown = []
        self.selected = None
        root = wx.BoxSizer(wx.VERTICAL)
        columns = [("Sıra", 50), ("İşlem", 320), ("Durum", 110), ("Başlangıç", 90), ("Çıkış kodu", 90)]
        self.list = add_labeled(self, root, "Bu oturumdaki işlemler", lambda p: make_list(p, columns, "İşlemler", multi=False), 1)
        self.list.Bind(wx.EVT_LIST_ITEM_SELECTED, lambda event: self.select())
        self.filter = add_labeled(self, root, "Çıktı türü", lambda p: wx.Choice(p, choices=[f[0] for f in FILTERS]))
        self.filter.SetSelection(0)
        self.filter.Bind(wx.EVT_CHOICE, lambda event: self.select())
        self.output = add_labeled(self, root, "Seçili işlemin çıktısı", lambda p: TaskOutput(p, "Seçili işlemin çıktısı"), 2)
        row = wx.WrapSizer(wx.HORIZONTAL)
        make_button(self, "İşlemi iptal et", self.cancel, row)
        make_button(self, "Çıktıyı panoya kopyala", self.copy, row)
        make_button(self, "Bitenleri listeden temizle", self.clear_finished, row)
        root.Add(row, 0, wx.EXPAND)
        self.command = add_labeled(self, root, "Çalıştırılacak komut", lambda p: wx.TextCtrl(p))
        row2 = wx.WrapSizer(wx.HORIZONTAL)
        make_button(self, "Komutu çalıştır", self.run_command, row2)
        make_button(self, "Komutu kaydet", self.save_command, row2)
        root.Add(row2, 0, wx.EXPAND)
        self.saved = add_labeled(self, root, "Kayıtlı komutlar", lambda p: wx.Choice(p))
        row3 = wx.WrapSizer(wx.HORIZONTAL)
        make_button(self, "Kayıtlı komutu çalıştır", self.run_saved, row3)
        make_button(self, "Kayıtlı komutu sil", self.delete_saved, row3)
        root.Add(row3, 0, wx.EXPAND)
        self.SetSizer(root)
        self.first_focus = self.list
        self.ctx.manager.add_listener(lambda event, task: wx.CallAfter(self.on_event, event, task))

    def first_show(self):
        self.refresh()
        self.fill_saved()

    def on_event(self, event, task):
        try:
            if not self.loaded:
                return
            follow = event == "started" and (self.selected is None or not self.selected.running)
            self.refresh()
            if follow:
                fill_target = 0
                self.list.Select(fill_target)
        except RuntimeError:
            pass

    def refresh(self, announce=False):
        self.shown = list(reversed(self.ctx.manager.tasks))
        rows = []
        for number, task in enumerate(self.shown, 1):
            started = time.strftime("%H:%M:%S", time.localtime(task.started)) if task.started else ""
            code = "" if task.returncode is None else task.returncode
            rows.append((number, task.title, STATUS_TEXT.get(task.status, task.status), started, code))
        fill_list(self.list, rows)

    def select(self):
        picked = selected_indexes(self.list)
        if not picked or picked[0] >= len(self.shown):
            return
        task = self.shown[picked[0]]
        streams = FILTERS[max(0, self.filter.GetSelection())][1]
        self.selected = task
        self.output.attach(task, streams)

    def cancel(self):
        if self.selected is None or not self.ctx.manager.cancel(self.selected):
            show_info(self, "İptal edilecek çalışan bir işlem seçili değil.")

    def copy(self):
        if self.selected is None:
            show_info(self, "Önce bir işlem seçin.")
            return
        streams = FILTERS[max(0, self.filter.GetSelection())][1]
        if copy_text(self.selected.output_text(streams)):
            self.say("Çıktı panoya kopyalandı.")

    def clear_finished(self):
        manager = self.ctx.manager
        with manager.lock:
            manager.tasks = [t for t in manager.tasks if t.running]
        self.selected = None
        self.output.Clear()
        self.refresh()
        self.say("Biten işlemler listeden temizlendi.")

    def start(self, text):
        try:
            args = split_args(text)
        except ValueError:
            show_info(self, "Komut çözümlenemedi. Tırnak işaretlerini kontrol edin.")
            return
        if not args:
            show_info(self, "Çalıştırılacak komutu yazın.")
            return
        self.ctx.manager.start("Komut: " + text, args)

    def run_command(self):
        self.start(self.command.GetValue().strip())

    def fill_saved(self):
        items = settings.get("saved_commands", [])
        self.saved.Set(items)
        if items:
            self.saved.SetSelection(0)

    def save_command(self):
        text = self.command.GetValue().strip()
        if not text:
            show_info(self, "Kaydedilecek komutu yazın.")
            return
        items = settings.get("saved_commands", [])
        if text not in items:
            items.append(text)
            settings.set("saved_commands", items)
        self.fill_saved()
        self.say("Komut kaydedildi.")

    def run_saved(self):
        text = self.saved.GetStringSelection()
        if text:
            self.start(text)
        else:
            show_info(self, "Kayıtlı komut yok.")

    def delete_saved(self):
        text = self.saved.GetStringSelection()
        if text and confirm(self, "Kayıtlı komut silinsin mi?\n" + text, "Komutu sil"):
            settings.set("saved_commands", [c for c in settings.get("saved_commands", []) if c != text])
            self.fill_saved()
            self.say("Kayıtlı komut silindi.")
