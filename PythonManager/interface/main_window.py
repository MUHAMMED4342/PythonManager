import time

import wx

from interface.base import confirm, show_info
from interface.cleanup import CleanupPage
from interface.console import ConsolePage
from interface.dependencies import DependenciesPage
from interface.dialogs import InterpreterDialog, show_text
from interface.environments import EnvironmentsPage
from interface.exe_builder import ExeBuilderPage
from interface.history import HistoryPage
from interface.home import HomePage
from interface.packages import PackagesPage
from interface.projects import ProjectsPage
from interface.python_versions import VersionsPage
from interface.settings import SettingsPage
from interface.tools import ToolsPage

PAGES = [
    ("Ana Sayfa", HomePage),
    ("Paket Yöneticisi", PackagesPage),
    ("EXE Oluşturucu", ExeBuilderPage),
    ("Sanal Ortamlar", EnvironmentsPage),
    ("Python Sürümleri", VersionsPage),
    ("Python Araçları", ToolsPage),
    ("Proje Yöneticisi", ProjectsPage),
    ("Bağımlılık Analizi", DependenciesPage),
    ("Temizlik", CleanupPage),
    ("Komut Merkezi", ConsolePage),
    ("İşlem Geçmişi", HistoryPage),
    ("Ayarlar", SettingsPage),
]

KEYS = ["Ctrl+1", "Ctrl+2", "Ctrl+3", "Ctrl+4", "Ctrl+5", "Ctrl+6", "Ctrl+7", "Ctrl+8", "Ctrl+9", "Ctrl+0",
        "Ctrl+Shift+1", "Ctrl+Shift+2"]

SHORTCUTS = """Bölümler: Ctrl+1 ile Ctrl+9 arası ilk dokuz bölüm, Ctrl+0 Komut Merkezi, Ctrl+Shift+1 İşlem Geçmişi, Ctrl+Shift+2 Ayarlar.
F6: bölüm listesi ile içerik arasında geçer.
F5: sayfayı yeniler.
Ctrl+Y: Python yorumlayıcısı seçer.
Ctrl+Shift+C: çalışan son işlemi iptal eder.
Ctrl+Q: programdan çıkar.
Bölüm listesinde Enter: içeriğe geçer.
Paket listesinde Enter: paket bilgisi, Delete: seçili paketleri kaldırır.
Sekmeli alanlarda Ctrl+Sekme veya sol ve sağ ok tuşları sekme değiştirir.
Listelerde Ctrl+A tümünü seçer."""


class MainWindow(wx.Frame):
    def __init__(self, ctx):
        size = ctx.settings.get("ui.window", [1100, 720])
        super().__init__(None, title="Python Manager", size=(int(size[0]), int(size[1])))
        self.ctx = ctx
        ctx.frame = self
        self.pages = []
        self.current = -1
        panel = wx.Panel(self)
        root = wx.BoxSizer(wx.HORIZONTAL)
        left = wx.BoxSizer(wx.VERTICAL)
        left.Add(wx.StaticText(panel, label="Bölümler"), 0, wx.ALL, 4)
        self.nav = wx.ListBox(panel, choices=[t for t, _ in PAGES], style=wx.LB_SINGLE, name="Bölümler")
        left.Add(self.nav, 1, wx.EXPAND | wx.ALL, 4)
        root.Add(left, 0, wx.EXPAND)
        self.content = wx.Panel(panel)
        self.content_sizer = wx.BoxSizer(wx.VERTICAL)
        for title, cls in PAGES:
            page = cls(self.content, ctx)
            self.content_sizer.Add(page, 1, wx.EXPAND)
            self.content_sizer.Show(page, False)
            self.pages.append(page)
        self.content.SetSizer(self.content_sizer)
        root.Add(self.content, 1, wx.EXPAND)
        panel.SetSizer(root)
        self.CreateStatusBar(2)
        self.SetStatusWidths([-3, -2])
        self.build_menu()
        self.nav.Bind(wx.EVT_LISTBOX, lambda event: self.show_page(self.nav.GetSelection()))
        self.nav.Bind(wx.EVT_LISTBOX_DCLICK, lambda event: self.focus_content())
        self.nav.Bind(wx.EVT_KEY_DOWN, self.on_nav_key)
        self.Bind(wx.EVT_CLOSE, self.on_close)
        ctx.manager.add_listener(lambda event, task: wx.CallAfter(self.on_task_event, event, task))
        ctx.observe(self.on_python_changed)
        self.timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self.on_timer, self.timer)
        self.timer.Start(5000)
        last = int(ctx.settings.get("ui.last_page", 0))
        last = last if 0 <= last < len(PAGES) else 0
        self.nav.SetSelection(last)
        self.show_page(last)
        self.update_status()
        self.nav.SetFocus()
        ctx.scan(done=self.after_scan)

    def build_menu(self):
        bar = wx.MenuBar()
        file_menu = wx.Menu()
        quit_item = file_menu.Append(wx.ID_EXIT, "Çıkış\tCtrl+Q")
        self.Bind(wx.EVT_MENU, lambda event: self.Close(), quit_item)
        bar.Append(file_menu, "&Dosya")
        view = wx.Menu()
        for index, (title, _) in enumerate(PAGES):
            item = view.Append(wx.ID_ANY, "%s\t%s" % (title, KEYS[index]))
            self.Bind(wx.EVT_MENU, lambda event, n=index: self.goto(n), item)
        view.AppendSeparator()
        refresh = view.Append(wx.ID_ANY, "Sayfayı yenile\tF5")
        toggle = view.Append(wx.ID_ANY, "Bölüm listesi ile içerik arasında geç\tF6")
        self.Bind(wx.EVT_MENU, lambda event: self.refresh_page(), refresh)
        self.Bind(wx.EVT_MENU, lambda event: self.toggle_focus(), toggle)
        bar.Append(view, "&Görünüm")
        python = wx.Menu()
        choose = python.Append(wx.ID_ANY, "Yorumlayıcı seç\tCtrl+Y")
        rescan = python.Append(wx.ID_ANY, "Yorumlayıcıları yeniden tara")
        cancel = python.Append(wx.ID_ANY, "Son çalışan işlemi iptal et\tCtrl+Shift+C")
        self.Bind(wx.EVT_MENU, lambda event: self.choose_interpreter(), choose)
        self.Bind(wx.EVT_MENU, lambda event: self.rescan(), rescan)
        self.Bind(wx.EVT_MENU, lambda event: self.cancel_last(), cancel)
        bar.Append(python, "&Python")
        help_menu = wx.Menu()
        keys = help_menu.Append(wx.ID_ANY, "Klavye kısayolları\tF1")
        about = help_menu.Append(wx.ID_ANY, "Hakkında")
        self.Bind(wx.EVT_MENU, lambda event: self.show_shortcuts(), keys)
        self.Bind(wx.EVT_MENU, lambda event: show_info(self, "Python Manager\nPython yönetim merkezi.", "Hakkında"), about)
        bar.Append(help_menu, "&Yardım")
        self.SetMenuBar(bar)

    def show_shortcuts(self):
        show_text(self, "Klavye kısayolları", SHORTCUTS)

    def show_page(self, index):
        if index < 0 or index == self.current:
            return
        if self.current >= 0:
            self.content_sizer.Show(self.pages[self.current], False)
        self.content_sizer.Show(self.pages[index], True)
        self.content.Layout()
        self.current = index
        self.ctx.settings.set("ui.last_page", index)
        self.SetStatusText(PAGES[index][0], 0)
        self.pages[index].on_show()

    def goto(self, index):
        self.nav.SetSelection(index)
        self.show_page(index)
        self.pages[index].focus_first()

    def focus_content(self):
        if self.current >= 0:
            self.pages[self.current].focus_first()

    def toggle_focus(self):
        if self.FindFocus() is self.nav:
            self.focus_content()
        else:
            self.nav.SetFocus()

    def on_nav_key(self, event):
        if event.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            self.focus_content()
        else:
            event.Skip()

    def refresh_page(self):
        if self.current >= 0:
            self.pages[self.current].refresh(True)

    def choose_interpreter(self):
        dialog = InterpreterDialog(self, self.ctx)
        try:
            if dialog.ShowModal() == wx.ID_OK and dialog.selected:
                self.ctx.set_python(dialog.selected)
                info = self.ctx.info_for(dialog.selected)
                self.ctx.speech.speak("Etkin yorumlayıcı Python %s." % info.version if info else "Yorumlayıcı seçildi.")
                return dialog.selected
        finally:
            dialog.Destroy()
        return ""

    def rescan(self):
        self.ctx.speech.speak("Yorumlayıcılar taranıyor.")
        self.ctx.scan(done=lambda: self.ctx.speech.speak("%d yorumlayıcı bulundu." % len(self.ctx.interpreters)))

    def after_scan(self):
        if not self.ctx.python_exe and not self.ctx.interpreters:
            show_info(self, "Bilgisayarda Python bulunamadı. Python Sürümleri bölümünden python.exe dosyasını elle ekleyebilirsiniz.")
        self.update_status()

    def on_python_changed(self, path):
        self.update_status()

    def update_status(self):
        python = self.ctx.python_exe
        info = self.ctx.info_for(python) if python else None
        if info:
            text = "Python %s" % info.version
        else:
            text = python or "Yorumlayıcı seçilmedi"
        self.SetStatusText(text, 1)

    def cancel_last(self):
        running = self.ctx.manager.running_tasks()
        if running and self.ctx.manager.cancel(running[-1]):
            return
        show_info(self, "İptal edilecek çalışan işlem yok.")

    def on_task_event(self, event, task):
        if task.silent:
            return
        settings = self.ctx.settings
        if event == "started":
            self.SetStatusText("%s başladı." % task.title, 0)
            if settings.get("speech.announce_progress", True):
                self.ctx.speech.speak("%s başladı." % task.title)
            return
        if task.status == "done":
            text = "%s tamamlandı." % task.title
            speak = settings.get("speech.announce_results", True)
        elif task.status == "cancelled":
            text = "%s iptal edildi." % task.title
            speak = settings.get("speech.announce_errors", True)
        else:
            text = "%s başarısız oldu. Çıkış kodu %s." % (task.title, task.returncode)
            if task.explanation:
                text += " " + task.explanation
            speak = settings.get("speech.announce_errors", True)
        self.SetStatusText(text, 0)
        if speak:
            self.ctx.speech.speak(text)

    def on_timer(self, event):
        settings = self.ctx.settings
        if not settings.get("speech.announce_progress", True):
            return
        interval = int(settings.get("speech.progress_interval", 30))
        now = time.time()
        for task in self.ctx.manager.running_tasks():
            if task.silent or not task.started:
                continue
            if now - max(task.started, task.last_announce) >= interval:
                task.last_announce = now
                self.ctx.speech.speak("%s sürüyor, %d saniye geçti." % (task.title, now - task.started))

    def on_close(self, event):
        running = self.ctx.manager.running_tasks()
        if running:
            if not confirm(self, "%d işlem hâlâ çalışıyor. Çıkılırsa iptal edilecek. Çıkılsın mı?" % len(running), "Çıkış"):
                if event.CanVeto():
                    event.Veto()
                    return
            self.ctx.manager.cancel_all()
        elif self.ctx.settings.get("ui.confirm_exit", True) and event.CanVeto():
            if not confirm(self, "Python Manager kapatılsın mı?", "Çıkış", True):
                event.Veto()
                return
        width, height = self.GetSize()
        self.ctx.settings.set("ui.window", [width, height])
        self.timer.Stop()
        self.Destroy()
