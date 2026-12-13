import wx

from core import environment_manager as envs
from core.project_manager import list_projects
from core.python_manager import probe
from interface.base import BasePage, add_labeled, make_button, readonly_text, run_bg


class HomePage(BasePage):
    title = "Ana Sayfa"

    def build(self):
        root = wx.BoxSizer(wx.VERTICAL)
        self.summary = add_labeled(self, root, "Genel durum", readonly_text, 1)
        row = wx.WrapSizer(wx.HORIZONTAL)
        make_button(self, "Python yorumlayıcısı seç", self.choose, row)
        make_button(self, "Durumu yenile", self.refresh, row)
        make_button(self, "Klavye kısayollarını göster", self.shortcuts, row)
        root.Add(row, 0, wx.EXPAND)
        self.SetSizer(root)
        self.first_focus = self.summary

    def first_show(self):
        self.refresh()

    def activated(self):
        if self.loaded:
            self.show_lines(self.ctx.info_for(self.ctx.python_exe))

    def choose(self):
        self.ctx.frame.choose_interpreter()

    def shortcuts(self):
        self.ctx.frame.show_shortcuts()

    def refresh(self, announce=False):
        python = self.ctx.python_exe
        if not python:
            self.show_lines(None)
            return
        run_bg(lambda: self.ctx.info_for(python) or probe(python), self.show_lines)

    def show_lines(self, info):
        python = self.ctx.python_exe
        lines = []
        if not python:
            lines.append("Python yorumlayıcısı seçilmedi. Ctrl+Y ile seçin.")
        elif info is not None:
            lines.append("Etkin yorumlayıcı: " + python)
            if info.available:
                lines.append("Python sürümü: %s, %s" % (info.version, info.bits))
                lines.append("pip sürümü: " + (info.pip or "kurulu değil"))
                lines.append("Tür: " + info.kind)
            else:
                lines.append("Yorumlayıcı çalıştırılamadı: " + info.error)
        tasks = self.ctx.manager.tasks
        lines.append("Kayıtlı proje sayısı: %d" % len(list_projects()))
        lines.append("Sanal ortam sayısı: %d" % len(envs.list_envs()))
        lines.append("Çalışan işlem sayısı: %d" % len(self.ctx.manager.running_tasks()))
        if tasks:
            last = tasks[-1]
            lines.append("Son işlem: %s, %s" % (last.title, last.status))
        lines.append("Ekran okuyucu konuşması: " + ("kullanılabilir" if self.ctx.speech.available else "kullanılamıyor"))
        self.summary.SetValue("\n".join(lines))
        self.summary.SetInsertionPoint(0)
