import wx

from core.process_manager import STATUS_TEXT
from interface.base import (BasePage, add_labeled, confirm, copy_text, fill_list, format_time,
                            make_button, make_list, readonly_text, save_file_dialog, selected_indexes, show_info)


class HistoryPage(BasePage):
    title = "İşlem Geçmişi"

    def build(self):
        self.records = []
        root = wx.BoxSizer(wx.VERTICAL)
        columns = [("Tarih", 150), ("İşlem", 340), ("Durum", 110), ("Çıkış kodu", 90)]
        self.list = add_labeled(self, root, "Kayıtlı işlemler", lambda p: make_list(p, columns, "Kayıtlı işlemler"), 2)
        self.list.Bind(wx.EVT_LIST_ITEM_SELECTED, lambda event: self.show_detail())
        self.detail = add_labeled(self, root, "Seçili işlemin ayrıntısı", readonly_text, 2)
        row = wx.WrapSizer(wx.HORIZONTAL)
        make_button(self, "Çıktıyı kopyala", self.copy_output, row)
        make_button(self, "Komutu kopyala", self.copy_command, row)
        make_button(self, "Komutu yeniden çalıştır", self.rerun, row)
        make_button(self, "Seçilenleri sil", self.delete, row)
        make_button(self, "Geçmişi temizle", self.clear, row)
        make_button(self, "Dosyaya aktar", self.export, row)
        root.Add(row, 0, wx.EXPAND)
        self.SetSizer(root)
        self.first_focus = self.list

    def activated(self):
        self.refresh()

    def refresh(self, announce=False):
        self.records = self.ctx.history.all()
        rows = [(format_time(r.get("started")), r.get("title", ""), STATUS_TEXT.get(r.get("status"), r.get("status", "")),
                 r.get("returncode", "")) for r in self.records]
        fill_list(self.list, rows)
        if not rows:
            self.detail.SetValue("")

    def chosen(self):
        return [self.records[i] for i in selected_indexes(self.list) if i < len(self.records)]

    def one(self):
        items = self.chosen()
        if len(items) != 1:
            show_info(self, "Listeden tek bir işlem seçin.")
            return None
        return items[0]

    def show_detail(self):
        items = self.chosen()
        if not items:
            return
        record = items[0]
        text = "\n".join([
            "İşlem: " + record.get("title", ""),
            "Komut: " + record.get("command", ""),
            "Başlangıç: " + format_time(record.get("started")),
            "Bitiş: " + format_time(record.get("ended")),
            "Çıkış kodu: %s" % record.get("returncode"),
            "",
            record.get("output", ""),
        ])
        self.detail.SetValue(text)
        self.detail.SetInsertionPoint(0)

    def copy_output(self):
        record = self.one()
        if record and copy_text(record.get("output", "")):
            self.say("Çıktı kopyalandı.")

    def copy_command(self):
        record = self.one()
        if record and copy_text(record.get("command", "")):
            self.say("Komut kopyalandı.")

    def rerun(self):
        record = self.one()
        if not record or not record.get("args"):
            return
        if confirm(self, "Şu komut yeniden çalıştırılacak:\n" + record["command"], "Yeniden çalıştır"):
            self.ctx.manager.start(record["title"], record["args"], cwd=record.get("cwd") or None)

    def delete(self):
        items = self.chosen()
        if not items:
            show_info(self, "Silinecek kayıtları seçin.")
            return
        if confirm(self, "%d kayıt silinsin mi?" % len(items), "Kayıt sil"):
            self.ctx.history.remove([r["id"] for r in items])
            self.refresh()
            self.say("Kayıtlar silindi.")

    def clear(self):
        if confirm(self, "Tüm işlem geçmişi silinsin mi?", "Geçmişi temizle"):
            self.ctx.history.clear()
            self.refresh()
            self.say("Geçmiş temizlendi.")

    def export(self):
        if not self.records:
            show_info(self, "Dışa aktarılacak kayıt yok.")
            return
        target = save_file_dialog(self, "Geçmişi kaydet", "islem-gecmisi.txt", "Metin dosyası|*.txt")
        if not target:
            return
        blocks = []
        for r in self.records:
            blocks.append("%s | %s | %s | kod %s\n%s\n%s\n" % (format_time(r.get("started")), r.get("title"),
                          STATUS_TEXT.get(r.get("status"), ""), r.get("returncode"), r.get("command"), r.get("output", "")))
        try:
            with open(target, "w", encoding="utf-8") as handle:
                handle.write("\n".join(blocks))
        except OSError as exc:
            show_info(self, "Dosya yazılamadı: %s" % exc)
            return
        self.say("Geçmiş dosyaya aktarıldı.")
