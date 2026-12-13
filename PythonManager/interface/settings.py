import wx

from core.settings import settings
from interface.base import (BasePage, add_labeled, add_path_row, choose_directory, confirm, make_button,
                            make_check, show_info)


class SettingsPage(BasePage):
    title = "Ayarlar"

    def build(self):
        root = wx.BoxSizer(wx.VERTICAL)
        self.book = wx.Notebook(self, name="Ayar grupları")
        self.build_speech()
        self.build_history()
        self.build_exe()
        self.build_general()
        root.Add(self.book, 1, wx.EXPAND | wx.ALL, 4)
        row = wx.BoxSizer(wx.HORIZONTAL)
        make_button(self, "Ayarları kaydet", self.save, row)
        make_button(self, "Varsayılanlara dön", self.reset, row)
        root.Add(row, 0)
        self.SetSizer(root)
        self.first_focus = self.book

    def make_tab(self, title):
        panel = wx.Panel(self.book)
        sizer = wx.BoxSizer(wx.VERTICAL)
        panel.SetSizer(sizer)
        self.book.AddPage(panel, title)
        return panel, sizer

    def spin(self, panel, sizer, label, low, high):
        return add_labeled(panel, sizer, label, lambda p: wx.SpinCtrl(p, min=low, max=high, initial=low))

    def build_speech(self):
        panel, sizer = self.make_tab("Ekran okuyucu")
        self.speech_on = make_check(panel, "Konuşma duyurularını aç", sizer)
        self.speech_results = make_check(panel, "İşlem sonuçlarını duyur", sizer)
        self.speech_errors = make_check(panel, "Hataları duyur", sizer)
        self.speech_progress = make_check(panel, "Başlangıcı ve uzun işlemlerin ilerlemesini duyur", sizer)
        self.speech_interval = self.spin(panel, sizer, "İlerleme duyuru aralığı, saniye", 5, 3600)
        make_button(panel, "Konuşmayı dene", self.test_speech, sizer)

    def build_history(self):
        panel, sizer = self.make_tab("İşlem geçmişi")
        self.history_on = make_check(panel, "İşlem geçmişini kaydet", sizer)
        self.history_output = make_check(panel, "İşlem çıktılarını da kaydet", sizer)
        self.history_max = self.spin(panel, sizer, "Saklanacak en fazla kayıt sayısı", 10, 5000)

    def build_exe(self):
        panel, sizer = self.make_tab("EXE varsayılanları")
        self.exe_onefile = make_check(panel, "Varsayılan olarak tek dosya oluştur", sizer)
        self.exe_windowed = make_check(panel, "Varsayılan olarak konsol penceresini gizle", sizer)
        self.exe_upx = make_check(panel, "Varsayılan olarak UPX kullan", sizer)
        self.exe_clean = make_check(panel, "Varsayılan olarak önbelleği temizle", sizer)
        self.exe_output = add_path_row(panel, sizer, "Varsayılan çıktı klasörü", "Çıktı klasörünü seç", self.pick_output)

    def build_general(self):
        panel, sizer = self.make_tab("Genel")
        self.confirm_exit = make_check(panel, "Çıkarken onay iste", sizer)
        self.unused_days = self.spin(panel, sizer, "Sanal ortam kaç gün kullanılmazsa kullanılmayan sayılsın", 1, 3650)
        self.env_root = add_path_row(panel, sizer, "Sanal ortamların varsayılan klasörü", "Ortam klasörünü seç", self.pick_env_root)

    def first_show(self):
        self.load()

    def activated(self):
        self.load()

    def pick_output(self):
        path = choose_directory(self, "Çıktı klasörünü seçin", self.exe_output.GetValue())
        if path:
            self.exe_output.SetValue(path)

    def pick_env_root(self):
        path = choose_directory(self, "Ortam klasörünü seçin", self.env_root.GetValue())
        if path:
            self.env_root.SetValue(path)

    def load(self):
        get = settings.get
        self.speech_on.SetValue(get("speech.enabled", True))
        self.speech_results.SetValue(get("speech.announce_results", True))
        self.speech_errors.SetValue(get("speech.announce_errors", True))
        self.speech_progress.SetValue(get("speech.announce_progress", True))
        self.speech_interval.SetValue(int(get("speech.progress_interval", 30)))
        self.history_on.SetValue(get("history.enabled", True))
        self.history_output.SetValue(get("history.keep_output", True))
        self.history_max.SetValue(int(get("history.max_items", 200)))
        self.exe_onefile.SetValue(get("exe_defaults.onefile", True))
        self.exe_windowed.SetValue(get("exe_defaults.windowed", False))
        self.exe_upx.SetValue(get("exe_defaults.upx", False))
        self.exe_clean.SetValue(get("exe_defaults.clean", True))
        self.exe_output.SetValue(get("exe_defaults.output_dir", ""))
        self.confirm_exit.SetValue(get("ui.confirm_exit", True))
        self.unused_days.SetValue(int(get("cleanup.unused_days", 60)))
        self.env_root.SetValue(get("env_root", ""))

    def save(self):
        put = lambda key, value: settings.set(key, value, save=False)
        put("speech.enabled", self.speech_on.GetValue())
        put("speech.announce_results", self.speech_results.GetValue())
        put("speech.announce_errors", self.speech_errors.GetValue())
        put("speech.announce_progress", self.speech_progress.GetValue())
        put("speech.progress_interval", self.speech_interval.GetValue())
        put("history.enabled", self.history_on.GetValue())
        put("history.keep_output", self.history_output.GetValue())
        put("history.max_items", self.history_max.GetValue())
        put("exe_defaults.onefile", self.exe_onefile.GetValue())
        put("exe_defaults.windowed", self.exe_windowed.GetValue())
        put("exe_defaults.upx", self.exe_upx.GetValue())
        put("exe_defaults.clean", self.exe_clean.GetValue())
        put("exe_defaults.output_dir", self.exe_output.GetValue().strip())
        put("ui.confirm_exit", self.confirm_exit.GetValue())
        put("cleanup.unused_days", self.unused_days.GetValue())
        put("env_root", self.env_root.GetValue().strip())
        settings.save()
        self.say("Ayarlar kaydedildi.", True)

    def reset(self):
        if confirm(self, "Tüm ayarlar varsayılana döndürülsün mü? Projeler, profiller ve kayıtlı komutlar da sıfırlanır.", "Varsayılanlara dön"):
            settings.reset()
            self.load()
            self.say("Ayarlar varsayılana döndürüldü.", True)

    def test_speech(self):
        if not self.ctx.speech.available:
            self.say("accessible_output2 kullanılamıyor.")
            show_info(self, "accessible_output2 yüklenemedi. Program konuşma olmadan çalışmaya devam eder.")
            return
        self.ctx.speech.speak("Konuşma çalışıyor.", True, True)
